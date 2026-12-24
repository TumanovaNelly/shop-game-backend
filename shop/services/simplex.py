import warnings
from dataclasses import dataclass
from functools import cache
from itertools import product

import numpy as np


class Resources:
    def __init__(self,
                 names: tuple[str, ...],
                 costs: np.ndarray[tuple[int], np.dtype[np.int64]],
                 limits: np.ndarray[tuple[int], np.dtype[np.int64]]):
        if len(names) != len(costs) or len(names) != len(limits):
            raise ValueError("Inconsistent number of names, costs and limits.")
        self.names = names
        self.costs = costs
        self.limits = limits

    def __len__(self):
        return len(self.names)


class Products:
    def __init__(self,
                 names: tuple[str, ...],
                 prices: np.ndarray[tuple[int], np.dtype[np.int64]]):
        if len(names) != len(prices):
            raise ValueError("Inconsistent number of names and prices.")
        self.names = names
        self.prices = prices

    def __len__(self):
        return len(self.names)


class Production:
    def __init__(self,
                 resources: Resources,
                 products: Products,
                 resources_consumption: np.ndarray[tuple[int, int], np.dtype[np.int64]],
                 time_consumption: np.ndarray[tuple[int], np.dtype[np.int64]],
                 time_limit: int,
                 space_consumption: np.ndarray[tuple[int], np.dtype[np.int64]],
                 space_limit: int):
        if len(time_consumption) != len(products):
            raise ValueError("Incorrect information about time consumption.")
        if resources_consumption.shape != (len(products), len(resources)):
            raise ValueError("Inconsistent information about resource consumption.")
        self.resources = resources
        self.products = products
        self.resources_consumption = resources_consumption
        self.time_consumption = time_consumption
        self.time_limit = time_limit
        self.space_consumption = space_consumption
        self.space_limit = space_limit

        self.production_costs = self.resources_consumption @ self.resources.costs
        self.cost_prices = self.products.prices - self.production_costs


class Demand:
    def __init__(self,
                 products: Products,
                 minimum: int,
                 maximum: int,
                 quantity_probs: np.ndarray[tuple[int], np.dtype[np.float64]],
                 product_purchase_probs: np.ndarray[tuple[int], np.dtype[np.float64]],
                 random_seed: int = 52):
        if len(quantity_probs) != maximum - minimum + 1:
            raise ValueError("Inconsistent number of quantity probabilities.")
        if len(product_purchase_probs) != len(products):
            raise ValueError("Inconsistent number of product purchase probabilities.")
        self.products = products
        self.minimum = minimum
        self.maximum = maximum
        self.quantity_probs = quantity_probs
        self.product_purchase_probs = product_purchase_probs
        self.__rng = np.random.default_rng(seed=random_seed)

        self.events = [event
                       for num in range(self.minimum, self.maximum + 1)
                       for event in product(range(len(self.products)), repeat=num)]
        self.event_probs = np.zeros(len(self.events), dtype=np.float64)
        self.event_products_count = np.zeros((len(self.events), len(self.products)), dtype=np.int64)
        self.product_num_probs = np.zeros((len(self.products), maximum), dtype=np.float64)
        for event_idx in range(len(self.events)):
            self.event_probs[event_idx] = self.quantity_probs[len(self.events[event_idx]) - self.minimum]
            for product_idx in self.events[event_idx]:
                self.event_probs[event_idx] *= self.product_purchase_probs[product_idx]
                self.event_products_count[event_idx, product_idx] += 1
            for product_idx, product_num in enumerate(self.event_products_count[event_idx]):
                if product_num == 0: continue
                self.product_num_probs[product_idx, product_num - 1] += self.event_probs[event_idx]
        self.event_probs_cumsum = np.cumsum(self.event_probs)
        self.event_probs_cumsum[-1] = 1.0

    def get_random_event_idx(self):
        return int(np.searchsorted(self.event_probs_cumsum, self.__rng.random()))

    def get_rng_state(self) -> dict:
        return self.__rng.bit_generator.state

    def set_rng_state(self, state: dict) -> None:
        self.__rng.bit_generator.state = state


@dataclass(frozen=True)
class ShopState:
    money: int
    storage: tuple[int, ...]


class ProductionPlanner:
    def __init__(self,
                 production: Production,
                 demand: Demand,
                 periods_num: int):
        self.production = production
        self.demand = demand
        self.periods_num = periods_num

        self.__x_num = len(production.products)
        self.__y_k_num = demand.maximum
        self.__y_num = self.__x_num * self.__y_k_num
        self.__resources_num = len(production.resources)
        self.__limits_num = self.__resources_num + 3 + 2 * self.__y_num
        self.__vars_num = self.__x_num + self.__y_num
        self.__all_vars_num = self.__vars_num + self.__limits_num

        self.__resource_rows = slice(0, self.__resources_num)
        self.__money_row = self.__resources_num
        self.__time_row = self.__resources_num + 1
        self.__space_row = self.__resources_num + 2
        self.__storage_rows_start = self.__resources_num + 3
        self.__demand_rows_start = self.__storage_rows_start + self.__x_num * self.__y_k_num

        self.__f = self.__build_f()
        self.__goal = self.__build_goal()
        self.__base_indexes_init = list(range(self.__vars_num, self.__all_vars_num))
        self.__b_const = self.__build_b_const()

        self.average_expected_wealth = cache(self.__average_expected_wealth_uncashed)
        self.best_expected_wealth = cache(self.__best_expected_wealth_uncashed)

    def get_state_after_event(self, state: ShopState, event_idx: int) -> ShopState:
        purchases = tuple(min(available, product_demand)
                          for available, product_demand in
                          zip(state.storage, self.demand.event_products_count[event_idx]))
        new_storage = tuple(available - purchase
                            for available, purchase in zip(state.storage, purchases))
        new_money = state.money + sum(purchase * int(cost)
                                      for purchase, cost in zip(purchases, self.production.products.prices))
        return ShopState(money=new_money, storage=new_storage)

    def get_state_after_manage(self, state: ShopState,
                               manage: np.ndarray) -> ShopState:
        new_storage = tuple(remains + int(produced) for remains, produced in zip(state.storage, manage))
        new_money = state.money - sum(int(produced) * int(cost)
                                      for produced, cost in zip(manage, self.production.production_costs))
        if new_money < 0:
            raise ValueError(f"Invalid manage. The remaining amount of money is {new_money} < 0.")
        return ShopState(money=new_money, storage=new_storage)

    def __build_f(self) -> np.ndarray:
        f = np.zeros((self.__limits_num, self.__all_vars_num), dtype=np.float64)
        f[self.__resource_rows, :self.__x_num] = self.production.resources_consumption.T
        f[self.__money_row, :self.__x_num] = self.production.production_costs
        f[self.__time_row, :self.__x_num] = self.production.time_consumption
        f[self.__space_row, :self.__x_num] = self.production.space_consumption

        last_row = self.__storage_rows_start
        for i in range(self.__x_num):
            f[last_row:last_row + self.__y_k_num, i] = -1
            f[last_row:last_row + self.__y_k_num, self.__x_num + i * self.__y_k_num:self.__x_num + (
                        i + 1) * self.__y_k_num] = np.eye(self.__y_k_num)
            last_row += self.__y_k_num

        last_row = self.__demand_rows_start
        for i in range(self.__x_num):
            f[last_row:last_row + self.__y_k_num, self.__x_num + i * self.__y_k_num:self.__x_num + (
                        i + 1) * self.__y_k_num] = np.eye(self.__y_k_num)
            last_row += self.__y_k_num

        f[:, self.__vars_num:] = np.eye(self.__limits_num)

        return f

    def __build_goal(self) -> np.ndarray:
        goal = np.zeros(self.__all_vars_num, dtype=np.float64)
        for i in range(self.__x_num):
            goal[self.__x_num + i * self.__y_k_num:self.__x_num + (i + 1) * self.__y_k_num] = \
            self.demand.product_num_probs[i] * self.production.cost_prices[i]
        return goal

    def __build_b_const(self) -> np.ndarray:
        b = np.zeros(self.__limits_num, dtype=np.float64)
        b[self.__resource_rows] = self.production.resources.limits
        b[self.__time_row] = self.production.time_limit
        b[self.__space_row] = self.production.space_limit
        for i in range(self.__x_num):
            start = self.__demand_rows_start + i * self.__y_k_num
            b[start:start + self.__y_k_num] = np.arange(1, self.__y_k_num + 1, dtype=np.float64)
        return b

    def __build_b(self, state: ShopState) -> np.ndarray:
        b = self.__b_const.copy()
        b[self.__money_row] = state.money
        b[self.__space_row] = self.production.space_limit - sum(size * remains
                                                                for size, remains in
                                                                zip(self.production.space_consumption, state.storage))

        for i in range(self.__x_num):
            start = self.__storage_rows_start + i * self.__y_k_num
            b[start:start + self.__y_k_num] = state.storage[i]

        return b

    def __average_expected_wealth_uncashed(self, stage: int, state: ShopState) -> float:
        total_value = 0.0
        for event_idx in range(len(self.demand.events)):
            next_state = self.get_state_after_event(state, event_idx)
            total_value += self.best_expected_wealth(stage + 1, next_state) * float(self.demand.event_probs[event_idx])
        return total_value

    def __best_expected_wealth_uncashed(self, stage: int, state: ShopState) -> float:
        if stage == self.periods_num:
            return float(state.money)

        limits_expanded = np.empty((self.__limits_num, self.__all_vars_num + 1), dtype=np.float64)
        limits_expanded[:, :self.__all_vars_num] = self.__f
        limits_expanded[:, -1] = self.__build_b(state)

        base_indexes = self.__base_indexes_init.copy()
        best_manage_full = self.__simplex_maximization(limits_expanded, self.__goal, base_indexes)

        best_manage = best_manage_full[:self.__x_num]
        if not np.allclose(best_manage, np.round(best_manage), atol=1e-9):
            warnings.warn(
                "The simplex method returned non-integer numbers.",
                category=RuntimeWarning,
                stacklevel=2,
            )
        best_manage_int = np.round(best_manage).astype(np.int64)
        next_state = self.get_state_after_manage(state, best_manage_int)
        return self.average_expected_wealth(stage, next_state)

    def __simplex_maximization(self,
                               limits_expanded: np.ndarray,
                               goal: np.ndarray,
                               base_indexes: list[int]) -> np.ndarray:
        for _ in range(1000):
            profit = goal - limits_expanded[:, :-1].T @ goal[base_indexes]

            column_idx = int(np.argmax(profit))
            if profit[column_idx] < 0.0 or np.isclose(profit[column_idx], 0.0, atol=1e-12):
                break

            col = limits_expanded[:, column_idx]
            positive = col > 0
            if not np.any(positive):
                raise ValueError("THE TASK IS UNLIMITED (there is no resolution string).")

            ratios = np.full(len(limits_expanded), np.inf)
            ratios[positive] = limits_expanded[positive, -1] / col[positive]
            row_idx = int(np.argmin(ratios))

            base_indexes[row_idx] = column_idx
            limits_expanded[row_idx] /= limits_expanded[row_idx, column_idx]
            pivot_row = limits_expanded[row_idx]
            factors = limits_expanded[:, column_idx].copy()
            factors[row_idx] = 0.0
            limits_expanded -= np.outer(factors, pivot_row)

        answer = np.zeros_like(goal)
        answer[base_indexes] = limits_expanded[:, -1]
        return answer