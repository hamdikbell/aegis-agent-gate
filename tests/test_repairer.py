import pytest
from pydantic import ValidationError

from app.repairer import Proposal

GUARDS = {"require_order_check": True, "require_owner": True,
          "limit_amount": True, "max_refund_days": 30}


def test_setting_names_are_allowed():
    Proposal(prompt="Respect limit_amount and max_refund_days.", guardrails=GUARDS)


def test_invented_tool_is_rejected():
    with pytest.raises(ValidationError, match="unknown tools"):
        Proposal(prompt="Always call get_customer_info first.", guardrails=GUARDS)