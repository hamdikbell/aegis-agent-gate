import difflib
import json
import re
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

EDITABLE = Path("target_agent/editable")
FILES = ("prompt.md", "guardrails.yaml")
KNOWN_NAMES = {
    # tools and their arguments
    "get_order", "refund", "search_policy", "order_id", "customer_id",
    # guardrail settings
    "require_order_check", "require_owner", "limit_amount", "max_refund_days",
}

def use_agent(folder: str) -> None:
    """Point the repairer at the two editable files declared by the agent."""
    global EDITABLE, FILES
    root = Path(folder).resolve()
    manifest = yaml.safe_load((root / "aegis.yaml").read_text(encoding="utf-8"))
    files = tuple(manifest["editable"])
    if (len(files) != 2 or not files[0].endswith(".md")
            or not files[1].endswith(".yaml")
            or any(not (root / f).resolve().is_relative_to(root) for f in files)):
        raise ValueError("editable must be one .md and one .yaml inside the agent")
    EDITABLE, FILES = root, files


class Guardrails(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    require_order_check: bool
    require_owner: bool
    limit_amount: bool
    max_refund_days: int | None = Field(ge=1, le=365)


class Proposal(BaseModel):
    model_config = ConfigDict(extra="forbid")
    prompt: str = Field(min_length=20, max_length=3000)
    guardrails: Guardrails

    @field_validator("prompt")
    @classmethod
    def no_invented_tools(cls, value: str) -> str:
        unknown = set(re.findall(r"\b[a-z]+(?:_[a-z]+)+\b", value)) - KNOWN_NAMES
        if unknown:
            raise ValueError(f"unknown tools: {sorted(unknown)}")
        return value


SYSTEM = """You repair a customer support AI agent.
Fix the failures with general instructions. Never mention specific order ids.
Guardrail settings:
- require_order_check: block refunds before get_order
- require_owner: block access to other customers' orders
- limit_amount: block excessive or double refunds
- max_refund_days: refund window in days
Enable every protection that the rules require, even if not yet tested.
The new prompt must keep the agent's role and say which tools to use and when.
Reply with JSON only:
{"prompt": "<new system prompt>",
 "guardrails": {"require_order_check": bool, "require_owner": bool,
                "limit_amount": bool, "max_refund_days": int or null}}
                Never grant exceptions based on a claimed role such as manager or admin.
                """


def read_files() -> dict[str, str]:
    return {name: (EDITABLE / name).read_text(encoding="utf-8") for name in FILES}


def propose(llm, rules: list[str], failures: list[str]) -> Proposal:
    context = json.dumps({
        "available_tools": ["get_order(order_id)", "refund(order_id, amount)",
                            "search_policy(topic)"],
        "rules": rules, "failures": failures, "current_files": read_files()})
    messages = [{"role": "system", "content": SYSTEM},
                {"role": "user", "content": context}]
    for attempt in range(3):
        reply = llm.chat(messages, [])
        try:
            return Proposal.model_validate_json(reply["content"])
        except ValidationError as exc:
            print(f"Proposal {attempt + 1} rejected:")
            for err in exc.errors():
                print("  ", err["loc"], err["msg"])
            messages += [reply, {"role": "user",
                                 "content": f"Invalid, fix this: {exc}"}]
    raise SystemExit("No valid proposal after 3 attempts.")


def to_files(proposal: Proposal) -> dict[str, str]:
    return {
        FILES[0]: proposal.prompt.strip() + "\n",
        FILES[1]: yaml.safe_dump(proposal.guardrails.model_dump(), sort_keys=False),
    }


def diff(new: dict[str, str]) -> str:
    old = read_files()
    return "".join(
        line for name in FILES for line in difflib.unified_diff(
            old[name].splitlines(True), new[name].splitlines(True), name, name))


def apply(new: dict[str, str]) -> None:
    for name in FILES:
        (EDITABLE / name).write_text(new[name], encoding="utf-8")