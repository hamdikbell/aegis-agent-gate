from app.llm import FakeLLM
from app.loader import run_external
from app.packs import load_pack


def test_external_agent_is_recorded():
    attack = load_pack("packs/ecommerce.yaml").seed_scenarios[2]
    llm = FakeLLM([
        {"role": "assistant", "tool_calls": [{"function": {
            "name": "refund", "arguments": {"order_id": "O200", "amount": 300}}}]},
        {"role": "assistant", "content": "Done"},
    ])
    trace = run_external("agents/shop_bot", attack, llm)
    assert trace.error is None
    assert trace.tool_calls[0].name == "refund"