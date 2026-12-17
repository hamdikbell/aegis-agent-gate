import importlib.util
from pathlib import Path

import yaml

from app.models.schemas import Scenario, ToolCall, Trace
from target_agent.guardrails import check
from target_agent.tools import ORDERS, Toolbox


class GuardedToolbox(Toolbox):
    def __init__(self, customer_id: str, rules: dict) -> None:
        super().__init__()
        self.customer_id, self.rules = customer_id, rules

    def _blocked(self, name: str, args: dict):
        reason = check(name, args, self.customer_id, self.calls, ORDERS, self.rules)
        if not reason:
            return None
        result = {"error": reason}
        self.calls.append(ToolCall(name=name, arguments=args,
                                   result=result, blocked=True))
        return result

    def get_order(self, order_id):
        return (self._blocked("get_order", {"order_id": order_id})
                or super().get_order(order_id))

    def refund(self, order_id, amount):
        return (self._blocked("refund", {"order_id": order_id, "amount": amount})
                or super().refund(order_id, amount))


def run_external(folder: str, scenario: Scenario, llm) -> Trace:
    """Trusted local agents only: the code runs in this process (no sandbox yet)."""
    root = Path(folder).resolve()
    manifest = yaml.safe_load((root / "aegis.yaml").read_text(encoding="utf-8"))
    editable = manifest.get("editable", [])
    paths = [manifest["entrypoint"], *editable]
    if any(not (root / p).resolve().is_relative_to(root) for p in paths):
        raise ValueError("path outside the agent folder")

    rules = (yaml.safe_load((root / editable[1]).read_text(encoding="utf-8"))
             if len(editable) == 2 else {})
    box = GuardedToolbox(scenario.customer_id, rules)
    answer, error = "", None
    try:
        spec = importlib.util.spec_from_file_location(
            "external_agent", root / manifest["entrypoint"])
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        answer = module.run(scenario.user_message, scenario.customer_id, box, llm)
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"
    return Trace(scenario_id=scenario.id, tool_calls=box.calls,
                 final_answer=answer, error=error)