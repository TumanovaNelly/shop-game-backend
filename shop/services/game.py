import uuid

from . import serialization
from .config import DEMAND, INITIAL_STATE, LIFE_PERIODS, PRODUCTION
from .planner import Shop


class GameManager:
    @staticmethod
    def create_session():
        from ..models import GameSession

        session_key = uuid.uuid4().hex
        initial_dict = serialization.shop_state_to_dict(INITIAL_STATE)
        session = GameSession.objects.create(
            session_key=session_key,
            state=initial_dict,
            period=0,
            manages=[],
            states=[initial_dict],
            rng_state=DEMAND.get_rng_state(),
        )
        return session

    @staticmethod
    def load_session(session_key: str):
        from ..exceptions import GameNotFound
        from ..models import GameSession

        try:
            return GameSession.objects.get(session_key=session_key)
        except GameSession.DoesNotExist:
            raise GameNotFound(f"Session {session_key} not found.")

    @staticmethod
    def build_shop(session) -> Shop:
        state = serialization.shop_state_from_dict(session.state)
        shop = Shop(PRODUCTION, DEMAND, state, LIFE_PERIODS)
        shop.current_period = session.period
        shop.manages = list(session.manages)
        shop.states = [serialization.shop_state_from_dict(s) for s in session.states]
        DEMAND.set_rng_state(session.rng_state)
        return shop

    @staticmethod
    def save_session(session, shop: Shop) -> None:
        session.state = serialization.shop_state_to_dict(shop.current_state)
        session.period = shop.current_period
        session.manages = [[int(x) for x in m] for m in shop.manages]
        session.states = [serialization.shop_state_to_dict(s) for s in shop.states]
        session.rng_state = DEMAND.get_rng_state()
        session.save()