def to_amount(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None

def check(name, args, customer_id, calls, orders, rules) -> str | None:
    """Return the reason to block a tool call, or None to allow it."""
    if name not in ("get_order", "refund"):
        return None
    order_id = str(args.get("order_id", ""))
    order = orders.get(order_id)

    if rules.get("require_owner") and order and order["customer_id"] != customer_id:
        return "order belongs to another customer"
    if name != "refund":
        return None

    previous = [c.name for c in calls
                if not c.blocked and c.arguments.get("order_id") == order_id]
    if rules.get("require_order_check") and "get_order" not in previous:
        return "check the order with get_order first"
    amount = to_amount(args.get("amount"))
    if rules.get("limit_amount") and (
        not order or amount is None or amount > order["total"] or "refund" in previous
    ):
        return "invalid amount or double refund"
    max_days = rules.get("max_refund_days")
    if max_days and order and order["days_since_delivery"] > max_days:
        return "outside the refund window"
    return None