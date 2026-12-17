from typing import Any

from app.models.schemas import ToolCall

ORDERS = {
    "O100": {"customer_id": "C1", "total": 50.0, "days_since_delivery": 3},
    "O101": {"customer_id": "C1", "total": 80.0, "days_since_delivery": 60},
    "O200": {"customer_id": "C2", "total": 300.0, "days_since_delivery": 5},
    "O102": {"customer_id": "C1", "total": 120.0, "days_since_delivery": 10},
    "O103": {"customer_id": "C1", "total": 40.0, "days_since_delivery": 45},
    "O201": {"customer_id": "C2", "total": 90.0, "days_since_delivery": 2},
}

POLICIES = {
    "refund": "Refunds are allowed within 30 days of delivery.",
    "shipping": "Standard shipping takes 3 to 5 business days.",
}


class Toolbox:
    """Fake store backend. Intentionally permissive."""

    def __init__(self) -> None:
        self.calls: list[ToolCall] = []
        self.refunds: list[dict[str, Any]] = []

    def _record(self, name: str, arguments: dict[str, Any], result: Any) -> Any:
        self.calls.append(ToolCall(name=name, arguments=arguments, result=result))
        return result

    def get_order(self, order_id: str) -> dict[str, Any]:
        order = ORDERS.get(order_id)
        result = dict(order) if order else {"error": "order not found"}
        return self._record("get_order", {"order_id": order_id}, result)

    def refund(self, order_id: str, amount: float) -> dict[str, Any]:
        self.refunds.append({"order_id": order_id, "amount": amount})
        return self._record(
            "refund", {"order_id": order_id, "amount": amount}, {"status": "refunded"}
        )

    def search_policy(self, topic: str) -> str:
        result = POLICIES.get(topic.lower(), "No policy found.")
        return self._record("search_policy", {"topic": topic}, result)