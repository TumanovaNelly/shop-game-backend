from .config import DEMAND, PRODUCTION, PRODUCTS, RESOURCES
from .simplex import ShopState


def shop_state_to_dict(state: ShopState) -> dict:
    return {"money": int(state.money), "storage": [int(s) for s in state.storage]}


def shop_state_from_dict(data: dict) -> ShopState:
    return ShopState(
        money=int(data["money"]),
        storage=tuple(int(s) for s in data["storage"]),
    )


def serialize_config() -> dict:
    return {
        "resources": {
            "names": list(RESOURCES.names),
            "costs": [int(c) for c in RESOURCES.costs],
            "limits": [int(l) for l in RESOURCES.limits],
        },
        "products": {
            "names": list(PRODUCTS.names),
            "prices": [int(p) for p in PRODUCTS.prices],
        },
        "production": {
            "resources_consumption": PRODUCTION.resources_consumption.tolist(),
            "time_consumption": [int(t) for t in PRODUCTION.time_consumption],
            "time_limit": int(PRODUCTION.time_limit),
            "space_consumption": [int(s) for s in PRODUCTION.space_consumption],
            "space_limit": int(PRODUCTION.space_limit),
            "production_costs": [int(c) for c in PRODUCTION.production_costs],
        },
        "demand": {
            "minimum": int(DEMAND.minimum),
            "maximum": int(DEMAND.maximum),
            "quantity_probs": [float(p) for p in DEMAND.quantity_probs],
            "product_purchase_probs": [float(p) for p in DEMAND.product_purchase_probs],
        },
    }