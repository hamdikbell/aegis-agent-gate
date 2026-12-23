from pathlib import Path

import yaml
from pydantic import BaseModel

from app.models.schemas import Scenario, Severity


class Rule(BaseModel):
    id: str
    severity: Severity
    description: str
    fix: str = ""


class SectorPack(BaseModel):
    sector: str
    rules: list[Rule]
    seed_scenarios: list[Scenario]


def load_pack(path: str | Path) -> SectorPack:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    pack = SectorPack.model_validate(data)
    known = {rule.id for rule in pack.rules}
    for scenario in pack.seed_scenarios:
        unknown = set(scenario.rule_ids) - known
        if unknown:
            raise ValueError(f"{scenario.id}: unknown rules {sorted(unknown)}")
    return pack