import numpy as np

from .simplex import Resources, Products, Production, Demand, ShopState


RESOURCES = Resources(
    names=("Бревно", "Краска", "Ткань"),
    costs=np.array([1, 2, 3]),
    limits=np.array([6, 10, 12]),
)

PRODUCTS = Products(
    names=("БураКун", "БураТянка"),
    prices=np.array([12, 14])
)

PRODUCTION = Production(
    resources=RESOURCES,
    products=PRODUCTS,
    resources_consumption=np.array([
        [1, 1, 0],
        [1, 0, 1],
    ]),
    time_consumption=np.array([3, 2]),
    time_limit=20,
    space_consumption=np.array([1, 1]),
    space_limit=6,
)

DEMAND = Demand(
    products=PRODUCTS,
    minimum=3,
    maximum=5,
    quantity_probs=np.array([0.3, 0.4, 0.3]),
    product_purchase_probs=np.array([0.4, 0.6]),
)

INITIAL_STATE = ShopState(
    money=22,
    storage=(0, 0),
)

LIFE_PERIODS = 4
RANDOM_SEED = 52