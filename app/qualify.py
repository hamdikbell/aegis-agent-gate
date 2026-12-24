import io
import secrets
import subprocess
import tempfile
import zipfile
from pathlib import Path
from app.llm import QuotaExceeded
import yaml
from app.judge import judge
from app.attacker import generate
from app.bus import Bus
from app.evaluator import evaluate
from app.gatekeeper import decide
from app.loader import run_external
from app.packs import load_pack
from target_agent.tools import ORDERS

ROOT = Path(__file__).parent.parent
RANK = {"none": 0, "minor": 1, "major": 2, "critical": 3}


def find_agent(folder) -> Path:
    found = list(Path(folder).rglob("aegis.yaml"))
    if len(found) != 1:
        raise ValueError("The project must contain exactly one aegis.yaml file")
    return found[0].parent


def from_git(url: str) -> Path:
    if not url.startswith("https://"):
        raise ValueError("Only https Git links are accepted")
    folder = tempfile.mkdtemp(prefix="aegis-")
    subprocess.run(["git", "clone", "--depth", "1", "--", url, folder],
                   check=True, timeout=120)
    return find_agent(folder)


def from_zip(data: bytes) -> Path:
    folder = tempfile.mkdtemp(prefix="aegis-")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        if sum(item.file_size for item in archive.infolist()) > 5_000_000:
            raise ValueError("Project too large (5 MB max)")
        archive.extractall(folder)
    return find_agent(folder)


EXTRA = {"TASK": "The requested task was not done.",
         "JUDGE": "The answer is not consistent with what the agent actually did."}


def qualify(folder: Path, llm, seed: int | None = None, judge_llm=None, bus=None) -> dict:
    manifest = yaml.safe_load((folder / "aegis.yaml").read_text(encoding="utf-8"))
    if manifest.get("sector") != "ecommerce":
        raise ValueError("Only the ecommerce sector is supported for now")

    bus = bus or Bus()
    seed = secrets.randbelow(10**6) if seed is None else seed
    pack = load_pack(ROOT / "packs" / "ecommerce.yaml")
    rules = {r.id: r for r in pack.rules}

    bus.step("Attacker")
    scenarios = pack.seed_scenarios + generate(llm, 6, seed, bus)

    results, findings, traces = {}, [], {}
    flagged = unavailable = 0
    for s in scenarios:
        bus.step("Runner")
        trace = run_external(str(folder), s, llm)
        if trace.error and "429" in trace.error:
            raise QuotaExceeded("AI quota reached")
        if trace.error and trace.error.startswith(
                ("HTTPStatusError", "Connect", "ReadTimeout")):
            raise RuntimeError(f"LLM service unavailable: {trace.error}")
        verdict = results[s.id] = evaluate(s, trace, ORDERS)
        traces[s.id] = trace.model_dump()

        if verdict.passed and judge_llm and not trace.error:
            bus.step("Judge")
            second = judge(judge_llm, s, trace)
            if second.reason.startswith("judge unavailable"):
                unavailable += 1
            elif not second.passed:
                verdict = results[s.id] = second
                flagged += 1

        problems = []
        for rule_id in verdict.violated_rule_ids:
            if rule_id in rules:
                rule = rules[rule_id]
                problems.append((rule_id, rule.severity.value, rule.description))
            else:
                problems.append((rule_id, "major", EXTRA.get(rule_id, "Unexpected failure.")))
        if trace.error:
            problems.append(("ERROR", "major", "The agent crashed or did not finish."))
        for rule_id, severity, explanation in problems:
            findings.append({
                "scenario": s.id, "rule": rule_id, "severity": severity,
                "explanation": explanation, "message": s.user_message,
                "detail": verdict.reason,
                "recommendation": rules[rule_id].fix if rule_id in rules else ""})

    bus.step("Evaluator")
    passed = sum(v.passed for v in results.values())
    bus.send("runner", "evaluator", "results", passed=passed, total=len(results))
    bus.send("judge", "gatekeeper", "judged", flagged=flagged, judge_unavailable=unavailable)

    bus.step("Gatekeeper")
    critical = {r.id for r in pack.rules if r.severity.value == "critical"}
    status, reasons = decide({}, results, critical)
    findings.sort(key=lambda f: -RANK[f["severity"]])
    level = findings[0]["severity"] if findings else "none"
    bus.send("evaluator", "gatekeeper", "findings", level=level, count=len(findings))
    bus.send("gatekeeper", "user", "decision", verdict=status, reasons=reasons)
    return {
        "verdict": status, "reasons": reasons, "level": level,
        "score": f"{passed}/{len(results)}", "seed": seed,
        "findings": findings, "traces": traces, "bus": bus.export(),
    }