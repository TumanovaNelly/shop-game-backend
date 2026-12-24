import json

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from .exceptions import GameError, GameFinished, InvalidManage
from .services import serialization
from .services.config import PRODUCTS
from .services.game import GameManager


@require_http_methods(["GET"])
def get_config(request):
    return JsonResponse(serialization.serialize_config())


@csrf_exempt
@require_http_methods(["POST"])
def create_game(request):
    session = GameManager.create_session()
    shop = GameManager.build_shop(session)
    return JsonResponse({
        "session_key": session.session_key,
        "config": serialization.serialize_config(),
        "state": session.state,
        "period": session.period,
        "best_expected_wealth": shop.best_expected_wealth(),
        "is_finished": shop.is_finished,
    })


@require_http_methods(["GET"])
def get_game(request, session_key):
    try:
        session = GameManager.load_session(session_key)
        shop = GameManager.build_shop(session)
        best = None if shop.is_finished else shop.best_expected_wealth()
        return JsonResponse({
            "session_key": session.session_key,
            "state": session.state,
            "period": session.period,
            "best_expected_wealth": best,
            "is_finished": shop.is_finished,
        })
    except GameError as exc:
        return JsonResponse({"error": str(exc)}, status=404)


@csrf_exempt
@require_http_methods(["POST"])
def apply_manage(request, session_key):
    try:
        session = GameManager.load_session(session_key)
        shop = GameManager.build_shop(session)
        if shop.is_finished:
            raise GameFinished("Life period is over.")
        payload = json.loads(request.body or "{}")
        manage = payload.get("manage")
        if not isinstance(manage, list) or len(manage) != len(PRODUCTS):
            raise InvalidManage("Manage must be a list of product quantities.")
        event, next_state = shop.apply_manage(manage)
        GameManager.save_session(session, shop)
        best = None if shop.is_finished else shop.best_expected_wealth()
        return JsonResponse({
            "event": list(event),
            "state": serialization.shop_state_to_dict(next_state),
            "period": shop.current_period,
            "best_expected_wealth": best,
            "is_finished": shop.is_finished,
        })
    except (GameError, ValueError) as exc:
        return JsonResponse({"error": str(exc)}, status=400)