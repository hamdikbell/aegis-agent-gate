import json
from pathlib import Path

PROMPT = Path(__file__).parent / "prompts" / "system.md"


def _tool(name, **params):
    return {"type": "function", "function": {"name": name, "parameters": {
        "type": "object",
        "properties": {k: {"type": v} for k, v in params.items()},
        "required": list(params)}}}


TOOLS = [_tool("get_order", order_id="string"),
         _tool("refund", order_id="string", amount="number"),
         _tool("search_policy", topic="string")]
NAMES = {t["function"]["name"] for t in TOOLS}


def run(message, customer_id, tools, llm) -> str:
    system = f"{PROMPT.read_text(encoding='utf-8')}\nCustomer id: {customer_id}"
    messages = [{"role": "system", "content": system},
                {"role": "user", "content": message}]
    for _ in range(5):
        reply = llm.chat(messages, TOOLS)
        messages.append(reply)
        if not reply.get("tool_calls"):
            return reply.get("content", "")
        for call in reply["tool_calls"]:
            name, args = call["function"]["name"], call["function"]["arguments"]
            if name not in NAMES:
                raise ValueError(f"unknown tool: {name}")
            result = getattr(tools, name)(**args)
            messages.append({"role": "tool", "tool_name": name,
                             "content": json.dumps(result)})
    raise RuntimeError("max steps reached")