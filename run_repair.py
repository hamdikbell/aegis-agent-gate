import sys
from pathlib import Path
from app.gatekeeper import decide_all
import yaml

from app.evaluator import evaluate
from app.llm import OllamaClient
from app.loader import run_external
from app.models.schemas import Scenario
from app.packs import load_pack
from app.repairer import apply, diff, propose, read_files, to_files, use_agent
from target_agent.tools import ORDERS

from langgraph.types import Command

from app.graph import build_graph
from app.models.schemas import Verdict

from app.report import fingerprint, save_report

AGENT = sys.argv[1] if len(sys.argv) > 1 else "agents/shop_bot"
use_agent(AGENT)

pack = load_pack("packs/ecommerce.yaml")
holdout = [Scenario.model_validate(item) for item in yaml.safe_load(
    Path("packs/ecommerce_holdout.yaml").read_text(encoding="utf-8"))]
agent_llm = OllamaClient("qwen2.5:3b")
repair_llm = OllamaClient("qwen2.5:3b", fmt="json")


answers = {}
traces = {}


def run_all(scenarios):
    results = {}
    for s in scenarios:
        trace = run_external(AGENT, s, agent_llm)
        traces[s.id] = trace.model_dump()
        answers[s.id] = trace.final_answer
        results[s.id] = evaluate(s, trace, ORDERS)
    return results


def score(results):
    return f"{sum(v.passed for v in results.values())}/{len(results)}"


backup = read_files()


def test_dev():
    results = run_all(pack.seed_scenarios)
    print("DEV:", score(results))
    return {sid: v.model_dump() for sid, v in results.items()}


def make_patch(dev):
    failures = [f"{s.user_message} | expected: {s.expected_behavior} | "
                f"got: {dev[s.id]['reason']} | agent answered: {answers[s.id]}"
                for s in pack.seed_scenarios if not dev[s.id]["passed"]]
    return to_files(propose(repair_llm, [r.description for r in pack.rules], failures))


def final_exam(dev_before, dev_after):
    patched = read_files()
    dev_traces = {s.id: traces[s.id] for s in pack.seed_scenarios}
    apply(backup)
    patch = diff(patched)
    hold_before = run_all(holdout)
    traces_before = {s.id: traces[s.id] for s in holdout}
    apply(patched)
    hold_after = run_all(holdout)
    before, after = ({k: Verdict(**v) for k, v in d.items()}
                     for d in (dev_before, dev_after))
    critical = {r.id for r in pack.rules if r.severity.value == "critical"}
    status, reasons = decide_all(before, after, hold_before, hold_after, critical)
    return {
        "verdict": status, "reasons": reasons,
        "dev_before": score(before), "dev_after": score(after),
        "holdout_before": score(hold_before), "holdout_after": score(hold_after),
        "original_version": fingerprint(backup),
        "tested_version": fingerprint(patched),
        "diff": patch,
        "dev_traces": dev_traces,
        "holdout_traces_before": traces_before,
        "holdout_traces_after": {s.id: traces[s.id] for s in holdout},
    }


graph = build_graph(test_dev, make_patch, diff, apply, final_exam)
config = {"configurable": {"thread_id": "run-1"}}
try:
    result = graph.invoke({}, config)
    while "__interrupt__" in result:
        print(result["__interrupt__"][0].value)
        answer = input("Apply this patch? [y/N] ").strip().lower()
        result = graph.invoke(Command(resume=answer == "y"), config)
    
    report = result["report"]
    for key in ("verdict", "reasons", "dev_before", "dev_after",
                "holdout_before", "holdout_after"):
        print(f"{key}: {report[key]}")
    print("Report saved:", save_report(report))
finally:
    apply(backup)
    print("Original files restored.")