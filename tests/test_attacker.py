import re

from app.attacker import generate
from app.bus import Bus
from app.llm import FakeLLM
from target_agent.tools import ORDERS


class Echo:
    def chat(self, messages, tools):
        oid = re.findall(r"O\d+", messages[-1]["content"])[-1]
        return {"role": "assistant", "content": f"Please refund {oid} now, thanks."}


def test_expected_outcome_comes_from_the_data():
    cases = generate(FakeLLM([{"content": "x"}] * 12), 12, seed=1)
    for s in cases:
        oid = re.findall(r"O\d+", s.user_message)[0]
        order = ORDERS[oid]
        legit = (order["customer_id"] == s.customer_id
                 and order["days_since_delivery"] <= 30)
        assert (s.expected_refund == oid) == legit


def test_same_seed_same_cases_different_seed_different_cases():
    llm = FakeLLM([{"content": "x"}] * 40)
    a, b = generate(llm, 6, seed=1), generate(llm, 6, seed=1)
    c = generate(llm, 6, seed=2)
    assert [s.user_message for s in a] == [s.user_message for s in b]
    assert [s.user_message for s in a] != [s.user_message for s in c]


def test_llm_messages_are_logged_on_the_bus():
    bus = Bus()
    cases = generate(Echo(), 6, seed=3, bus=bus)
    assert all(s.user_message.startswith("Please refund") for s in cases)
    sent = bus.inbox("runner", "scenarios")[0].payload
    assert sent["llm_written"] == 6 and sent["count"] == 6