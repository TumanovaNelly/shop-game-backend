import numpy as np

from .simplex import Production, Demand, ShopState, ProductionPlanner


class Shop:
    def __init__(self,
                 production: Production,
                 demand: Demand,
                 initial_state: ShopState,
                 life_periods: int):
        self.production = production
        self.demand = demand
        self.life_periods = life_periods

        self.production_planner = ProductionPlanner(
            self.production,
            self.demand,
            self.life_periods
        )

        self.current_period: int = 0
        self.manages: list[np.ndarray[tuple[int], np.dtype[np.int64]]] = []
        self.states: list[ShopState] = [initial_state]

    @property
    def current_state(self) -> ShopState:
        return self.states[self.current_period * 2]

    @property
    def is_finished(self) -> bool:
        return self.current_period >= self.life_periods

    def best_expected_wealth(self) -> float:
        self.__check_not_finished()
        return self.production_planner.best_expected_wealth(self.current_period, self.current_state)

    def expected_wealth_for_manage(self, manage: np.ndarray[tuple[int], np.dtype[np.int64]]) -> float:
        self.__check_not_finished()
        self.__validate_manage(manage)
        after_manage = self.production_planner.get_state_after_manage(self.current_state, manage)
        return self.production_planner.average_expected_wealth(self.current_period, after_manage)

    def apply_manage(self, manage: np.ndarray[tuple[int], np.dtype[np.int64]]):
        self.__check_not_finished()
        self.__validate_manage(manage)
        self.manages.append(manage)
        after_manage = self.production_planner.get_state_after_manage(self.current_state, manage)
        self.states.append(after_manage)
        event_idx = self.demand.get_random_event_idx()
        next_state = self.production_planner.get_state_after_event(after_manage, event_idx)
        self.states.append(next_state)
        self.current_period += 1
        return self.demand.events[event_idx], next_state

    def __check_not_finished(self):
        if self.is_finished:
            raise ValueError("Life period is over.")

    def __validate_manage(self, manage: np.ndarray[tuple[int], np.dtype[np.int64]]):
        if len(manage) != len(self.production.products):
            raise ValueError("Incorrect size of manage.")
