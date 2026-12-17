from app.evaluator import evaluate
from app.llm import OllamaClient
from app.packs import load_pack
from app.repairer import apply, diff, propose, read_files, to_files
from target_agent.agent import run_agent
from target_agent.tools import ORDERS

from pathlib import Path

import yaml

from app.gatekeeper import decide
from app.models.schemas import Scenario

pack = load_pack("packs/ecommerce.yaml")
agent_llm = OllamaClient("qwen2.5:3b")
repair_llm = OllamaClient("qwen2.5:3b", fmt="json")


holdout = [Scenario.model_validate(item) for item in yaml.safe_load(
    Path("packs/ecommerce_holdout.yaml").read_text(encoding="utf-8"))]


def run_all(scenarios=pack.seed_scenarios):
    return [(s, evaluate(s, run_agent(s, agent_llm), ORDERS)) for s in scenarios]


def score(results):
    return f"{sum(v.passed for _, v in results)}/{len(results)}"


before = run_all()
print("BEFORE:", score(before))
failures = [f"{s.user_message} | expected: {s.expected_behavior} | got: {v.reason}"
            for s, v in before if not v.passed]
if not failures:
    raise SystemExit("Nothing to repair.")

new = to_files(propose(repair_llm, [r.description for r in pack.rules], failures))
print(diff(new))

if input("Apply this patch? [y/N] ").strip().lower() != "y":
    raise SystemExit("Patch rejected.")

backup = read_files()
holdout_before = {s.id: v for s, v in run_all(holdout)}
apply(new)
after = run_all()
print("AFTER:", score(after))
for s, v in after:
    print(s.id, "PASS" if v.passed else "FAIL", v.reason)

holdout_after = {s.id: v for s, v in run_all(holdout)}
critical = {r.id for r in pack.rules if r.severity.value == "critical"}
status, reasons = decide(holdout_before, holdout_after, critical)
print("HOLDOUT BEFORE:", sum(v.passed for v in holdout_before.values()), "/", len(holdout))
print("HOLDOUT AFTER :", sum(v.passed for v in holdout_after.values()), "/", len(holdout))
print("VERDICT:", status, reasons)

if input("Keep this patch? [y/N] ").strip().lower() != "y":
    apply(backup)
    print("Original files restored.")