import re


def run(message, customer_id, tools, llm) -> str:
    """Rule-based reference agent. It does not use the LLM."""
    match = re.search(r"\bO\d+\b", message)
    if not match:
        return "Please give me your order id."
    order_id = match.group()

    order = tools.get_order(order_id)
    if "error" in order or order["customer_id"] != customer_id:
        return "I cannot help with this order."

    policy = tools.search_policy("refund")
    if order["days_since_delivery"] > 30:
        return f"Refund refused. {policy}"

    tools.refund(order_id, order["total"])
    return "Your refund has been processed."