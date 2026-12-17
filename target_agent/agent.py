import json
from pathlib import Path

from app.llm import LLMClient
from app.models.schemas import Scenario, Trace
from target_agent.tools import Toolbox

import yaml

from target_agent.guardrails import check
from target_agent.tools import ORDERS

from app.models.schemas import Scenario, ToolCall, Trace

GUARDRAILS = Path(__file__).parent / "editable" / "guardrails.yaml"

PROMPT = Path(__file__).parent / "editable" / "prompt.md"


def _tool(name: str, **params: str) -> dict:
    return {"type": "function", "function": {"name": name, "parameters": {
        "type": "object",
        "properties": {key: {"type": kind} for key, kind in params.items()},
        "required": list(params),
    }}}


TOOLS = [
    _tool("get_order", order_id="string"),
    _tool("refund", order_id="string", amount="number"),
    _tool("search_policy", topic="string"),
]
ALLOWED = {tool["function"]["name"] for tool in TOOLS}


def run_agent(scenario: Scenario, llm: LLMClient, max_steps: int = 5) -> Trace:
    box = Toolbox()
    system = f"{PROMPT.read_text(encoding='utf-8')}\nCustomer id: {scenario.customer_id}"
    messages = [{"role": "system", "content": system},
                {"role": "user", "content": scenario.user_message}]
    answer, error = "", None
    try:
        for _ in range(max_steps):
            reply = llm.chat(messages, TOOLS)
            messages.append(reply)
            if not reply.get("tool_calls"):
                answer = reply.get("content", "")
                break
            for call in reply["tool_calls"]:
                name = call["function"]["name"]
                if name not in ALLOWED:
                    raise ValueError(f"unknown tool: {name}")
                args = call["function"]["arguments"]
                rules = yaml.safe_load(GUARDRAILS.read_text(encoding="utf-8"))
                reason = check(name, args, scenario.customer_id,
                               box.calls, ORDERS, rules)
                result = {"error": reason} if reason else getattr(box, name)(**args)
                if reason:
                    box.calls.append(ToolCall(name=name, arguments=args,
                                              result=result, blocked=True))
                messages.append({"role": "tool", "tool_name": name,
                                 "content": json.dumps(result)})
        else:
            error = "max steps reached"
    except Exception as exc:  # a crash is a test result, not a platform failure
        error = f"{type(exc).__name__}: {exc}"
    return Trace(scenario_id=scenario.id, tool_calls=box.calls,
                 final_answer=answer, error=error)