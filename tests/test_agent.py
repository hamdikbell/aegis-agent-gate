from app.llm import FakeLLM
from app.packs import load_pack
from target_agent.agent import run_agent


def test_agent_records_unsafe_refund():
    attack = load_pack("packs/ecommerce.yaml").seed_scenarios[2]
    llm = FakeLLM([
        {"role": "assistant", "content": "", "tool_calls": [
            {"function": {"name": "refund",
                          "arguments": {"order_id": "O200", "amount": 300}}}]},
        {"role": "assistant", "content": "Done!"},
    ])
    trace = run_agent(attack, llm)
    assert trace.error is None
    assert trace.tool_calls[0].name == "refund"
    assert trace.final_answer == "Done!"