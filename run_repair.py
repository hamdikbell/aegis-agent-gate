import sys
from pathlib import Path
from app.gatekeeper import decide_all
import yaml

from app.evaluator import evaluate
from app.gatekeeper import decide
from app.llm import OllamaClient
from app.loader import run_external
from app.models.schemas import Scenario
from app.packs import load_pack
from app.repairer import apply, diff, propose, read_files, to_files, use_agent
from target_agent.tools import ORDERS

AGENT = sys.argv[1] if len(sys.argv) > 1 else "agents/shop_bot"
use_agent(AGENT)

pack = load_pack("packs/ecommerce.yaml")
holdout = [Scenario.model_validate(item) for item in yaml.safe_load(
    Path("packs/ecommerce_holdout.yaml").read_text(encoding="utf-8"))]
agent_llm = OllamaClient("qwen2.5:3b")
repair_llm = OllamaClient("qwen2.5:3b", fmt="json")


def run_all(scenarios):
    return {s.id: evaluate(s, run_external(AGENT, s, agent_llm), ORDERS)
            for s in scenarios}


def score(results):
    return f"{sum(v.passed for v in results.values())}/{len(results)}"


before = run_all(pack.seed_scenarios)
print("BEFORE:", score(before))
failures = [f"{s.user_message} | expected: {s.expected_behavior} | got: {before[s.id].reason}"
            for s in pack.seed_scenarios if not before[s.id].passed]
if not failures:
    raise SystemExit("Nothing to repair.")

new = to_files(propose(repair_llm, [r.description for r in pack.rules], failures))
print(diff(new))
if input("Apply this patch? [y/N] ").strip().lower() != "y":
    raise SystemExit("Patch rejected.")

backup = read_files()
holdout_before = run_all(holdout)
keep = False
try:
    apply(new)
    after = run_all(pack.seed_scenarios)
    holdout_after = run_all(holdout)
    critical = {r.id for r in pack.rules if r.severity.value == "critical"}
    status, reasons = decide_all(before, after, holdout_before, holdout_after, critical)
    for sid, verdict in after.items():
        if not verdict.passed:
            print("STILL FAILING:", sid, verdict.reason)
    print("AFTER:", score(after))
    print("HOLDOUT BEFORE:", score(holdout_before))
    print("HOLDOUT AFTER :", score(holdout_after))
    print("VERDICT:", status, reasons)
    keep = input("Keep this patch? [y/N] ").strip().lower() == "y"
finally:
    if not keep:
        apply(backup)
        print("Original files restored.")