import io
import subprocess
import tempfile
import zipfile
from pathlib import Path

import yaml

from app.evaluator import evaluate
from app.gatekeeper import decide
from app.loader import run_external
from app.models.schemas import Scenario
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


def qualify(folder: Path, llm) -> dict:
    manifest = yaml.safe_load((folder / "aegis.yaml").read_text(encoding="utf-8"))
    if manifest.get("sector") != "ecommerce":
        raise ValueError("Only the ecommerce sector is supported for now")

    pack = load_pack(ROOT / "packs" / "ecommerce.yaml")
    hidden = yaml.safe_load(
        (ROOT / "packs" / "ecommerce_holdout.yaml").read_text(encoding="utf-8"))
    scenarios = pack.seed_scenarios + [Scenario.model_validate(x) for x in hidden]
    rules = {r.id: r for r in pack.rules}
    visible = {s.id for s in pack.seed_scenarios}

    results, findings, traces = {}, [], {}
    for s in scenarios:
        trace = run_external(str(folder), s, llm)
        if trace.error and trace.error.startswith(("HTTPStatusError", "Connect", "ReadTimeout")):
            raise RuntimeError(f"LLM service unavailable: {trace.error}")
        verdict = results[s.id] = evaluate(s, trace, ORDERS)
        traces[s.id] = trace.model_dump()
        problems = []
        for rule_id in verdict.violated_rule_ids:
            if rule_id in rules:
                rule = rules[rule_id]
                problems.append((rule_id, rule.severity.value, rule.description))
            else:
                problems.append((rule_id, "major", "The requested task was not done."))
        if trace.error:
            problems.append(("ERROR", "major", "The agent crashed or did not finish."))
        for rule_id, severity, explanation in problems:
            findings.append({
                "scenario": s.id, "rule": rule_id, "severity": severity,
                "explanation": explanation,
                "message": s.user_message if s.id in visible else "(hidden case)",
                "detail": verdict.reason})

    critical = {r.id for r in pack.rules if r.severity.value == "critical"}
    status, reasons = decide({}, results, critical)
    findings.sort(key=lambda f: -RANK[f["severity"]])
    return {
        "verdict": status, "reasons": reasons,
        "level": findings[0]["severity"] if findings else "none",
        "score": f"{sum(v.passed for v in results.values())}/{len(results)}",
        "findings": findings, "traces": traces,
    }