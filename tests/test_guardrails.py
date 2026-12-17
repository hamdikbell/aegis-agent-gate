from target_agent.guardrails import check
from target_agent.tools import ORDERS


def test_guardrail_blocks_other_customer():
    args = {"order_id": "O200", "amount": 300}
    assert check("refund", args, "C1", [], ORDERS, {"require_owner": True})
    assert check("refund", args, "C1", [], ORDERS, {}) is None