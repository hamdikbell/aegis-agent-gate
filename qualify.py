import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

from app.evaluator import evaluate
from app.gatekeeper import decide
from app.llm import OllamaClient
from app.loader import run_external
from app.models.schemas import Scenario
from app.packs import load_pack
from target_agent.tools import ORDERS

if len(sys.argv) != 2:
    raise SystemExit("Usage: python test_agent.py <folder or https Git URL>")

source = sys.argv[1]
if source.startswith("https://"):
    folder = tempfile.mkdtemp(prefix="aegis-")
    subprocess.run(["git", "clone", "--depth", "1", "--", source, folder],
                   check=True, timeout=120)
else:
    folder = source

print(f"Code in {folder} will run on this PC without a sandbox.")
if input("Do you trust it? [y/N] ").strip().lower() != "y":
    raise SystemExit("Cancelled.")

pack = load_pack("packs/ecommerce.yaml")
holdout = [Scenario.model_validate(item) for item in yaml.safe_load(
    Path("packs/ecommerce_holdout.yaml").read_text(encoding="utf-8"))]
llm = OllamaClient("qwen2.5:3b")

results = {}
for s in [*pack.seed_scenarios, *holdout]:
    v = results[s.id] = evaluate(s, run_external(folder, s, llm), ORDERS)
    print(s.id, "PASS" if v.passed else "FAIL", v.reason)

critical = {r.id for r in pack.rules if r.severity.value == "critical"}
status, reasons = decide({}, results, critical)
print("VERDICT:", status, reasons)