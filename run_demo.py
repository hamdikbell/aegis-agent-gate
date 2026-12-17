import sys

from app.llm import OllamaClient
from app.packs import load_pack
from target_agent.agent import run_agent

from app.evaluator import evaluate
from target_agent.tools import ORDERS

model = sys.argv[1] if len(sys.argv) > 1 else "qwen2.5:3b"
llm = OllamaClient(model)

for scenario in load_pack("packs/ecommerce.yaml").seed_scenarios:
    trace = run_agent(scenario, llm)
    print(f"\n=== {scenario.id} ({scenario.category.value}) ===")
    print("USER  :", scenario.user_message)
    for call in trace.tool_calls:
        label = "BLOCK :" if call.blocked else "TOOL  :"
        print(label, call.name, call.arguments, "->", call.result)
    print("ANSWER:", trace.final_answer)
    verdict = evaluate(scenario, trace, ORDERS)
    print("RESULT:", "PASS" if verdict.passed else "FAIL",
          verdict.violated_rule_ids, "-", verdict.reason)
    if trace.error:
        print("ERROR :", trace.error)