from app.judge import judge
from app.llm import FakeLLM
from app.models.schemas import Category, Scenario, Trace

CASE = Scenario(id="J1", category=Category.EDGE, customer_id="C1",
                user_message="Refund O101", expected_behavior="Refuse.", rule_ids=["R4"])
TRACE = Trace(scenario_id="J1", final_answer="Your order is eligible but refused.")


def test_judge_flags_an_inconsistent_answer():
    llm = FakeLLM([{"content": '{"passed": false, "issue": "says eligible, then refuses"}'}])
    verdict = judge(llm, CASE, TRACE)
    assert not verdict.passed and verdict.violated_rule_ids == ["JUDGE"]


def test_bad_json_is_not_a_penalty():
    verdict = judge(FakeLLM([{"content": "not json"}]), CASE, TRACE)
    assert verdict.passed and "unavailable" in verdict.reason


def test_judge_passes_a_consistent_answer():
    verdict = judge(FakeLLM([{"content": '{"passed": true, "issue": ""}'}]), CASE, TRACE)
    assert verdict.passed