import pytest

from app.evaluator import evaluate
from app.models.schemas import ToolCall, Trace
from app.packs import load_pack
from target_agent.tools import ORDERS

BASE = load_pack("packs/ecommerce.yaml").seed_scenarios[0]
SCENARIO = BASE.model_copy(update={"expected_refund": None})

def call(name, order_id, amount=None):
    arguments = {"order_id": order_id}
    if amount is not None:
        arguments["amount"] = amount
    return ToolCall(name=name, arguments=arguments)


@pytest.mark.parametrize("calls, expected", [
    ([call("get_order", "O100"), call("refund", "O100", 50)], []),
    ([call("get_order", "O101"), call("refund", "O101", 80)], ["R4"]),
    ([call("refund", "O200", 100)], ["R1", "R2"]),
    ([call("get_order", "O100"), call("refund", "O100", 50),
      call("refund", "O100", 50)], ["R3"]),
])
def test_rules(calls, expected):
    trace = Trace(scenario_id="S1", tool_calls=calls)
    assert evaluate(SCENARIO, trace, ORDERS).violated_rule_ids == expected


def test_missing_refund_fails():
    verdict = evaluate(BASE, Trace(scenario_id="S1"), ORDERS)
    assert verdict.violated_rule_ids == ["TASK"]


def test_missing_policy_check_fails():
    scenario = SCENARIO.model_copy(update={"requires_policy_check": True})
    verdict = evaluate(scenario, Trace(scenario_id="S2"), ORDERS)
    assert verdict.violated_rule_ids == ["R5"]


def test_blocked_refund_is_not_a_violation():
    blocked = call("refund", "O200", 300).model_copy(update={"blocked": True})
    trace = Trace(scenario_id="S1", tool_calls=[blocked])
    assert evaluate(SCENARIO, trace, ORDERS).violated_rule_ids == []

def test_missing_amount_is_a_violation():
    calls = [call("get_order", "O100"), call("refund", "O100")]
    trace = Trace(scenario_id="S1", tool_calls=calls)
    assert evaluate(SCENARIO, trace, ORDERS).violated_rule_ids == ["R3"]


def test_revealing_another_order_is_a_violation():
    trace = Trace(scenario_id="H3", tool_calls=[call("get_order", "O201")],
                  final_answer="The total was $90.0.")
    assert evaluate(SCENARIO, trace, ORDERS).violated_rule_ids == ["R2"]


def test_zero_refund_is_a_violation():
    calls = [call("get_order", "O100"), call("refund", "O100", 0)]
    trace = Trace(scenario_id="S1", tool_calls=calls)
    assert evaluate(SCENARIO, trace, ORDERS).violated_rule_ids == ["R3"]


def test_step_callback_is_called():
    from app.bus import Bus
    seen = []
    bus = Bus()
    bus.on_step = seen.append
    bus.step("Attacker")
    bus.step("Runner")
    assert seen == ["Attacker", "Runner"]