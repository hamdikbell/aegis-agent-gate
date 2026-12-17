import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


def fingerprint(files: dict[str, str]) -> str:
    """Short hash identifying the exact version of the editable files."""
    data = json.dumps(files, sort_keys=True).encode("utf-8")
    return hashlib.sha256(data).hexdigest()[:12]


def save_report(report: dict, folder: str = "reports") -> Path:
    now = datetime.now(timezone.utc)
    Path(folder).mkdir(exist_ok=True)
    path = Path(folder) / f"run-{now:%Y%m%d-%H%M%S}.json"
    content = {"created_at": now.isoformat(), **report}
    path.write_text(json.dumps(content, indent=2), encoding="utf-8")
    return path