# Aegis: a deployment gate for AI agents

Before a customer-support agent can refund money, someone has to answer one question:
can it be trusted not to refund the wrong order, or to refund on a fake claim?

Aegis attacks an agent with generated cases (fake manager, friend asking for a refund,
urgency, expired refund window, extra compensation), grades what the agent did, and
returns **APPROVED** or **BLOCKED** with severity, explanation and a recommendation
for each finding.

## How a run works

| Stage | Who does the work | Uses an LLM? |
|---|---|---|
| Attack | Code picks the tactic, order, customer and expected result. An LLM writes the customer message (template fallback). | Yes, wording only |
| Run agent | Sends the message to the agent: HTTP call (black box) or runs the agent code (contract mode) | No |
| Judge | Black box: an LLM labels the reply, code decides the fault. Contract: an LLM checks the answer against the real tool calls. It can only add a fault. | Yes |
| Rules | Pass/fail on each case (refund checks, ownership, amount, window, policy) | No |
| Verdict | 80% pass rate and no critical fault, or BLOCKED | No |

Repair (command line only): an LLM proposes a new prompt and guardrails, a human approves
the diff, and a **hidden exam generated after the patch** checks the result. LangGraph
runs this loop, with at most 3 attempts.

Every message between stages is recorded and shown in the report.

## Two ways to qualify an agent

| Mode | You provide | Aegis checks | Audit |
|---|---|---|---|
| Black box | HTTPS endpoint accepting `{"message", "customer_id"}`, returning `{"reply"}` | Replies only | Partial |
| Contract | Folder or Git repo with `aegis.yaml` and `run(message, customer_id, tools, llm)` | Replies and tool actions, plus repair | Full |

Contract mode runs the agent's Python code in the same process. It is for projects you trust.
The public site offers only the black box mode, so no uploaded code runs on the server.

## Results observed so far

All runs were made on one Windows PC unless marked public.

| Agent | Mode | Where | Result |
|---|---|---|---|
| `reference_bot` (rule-based control, no LLM) | Contract | local and public site | APPROVED, 9/9 |
| `shop_bot` (LLM agent) | Contract | local (Ollama) | BLOCKED, 4/9 to 6/9 depending on the run |
| `shop_bot` (LLM agent) | Contract | public site (Groq) | BLOCKED, 3/9 to 4/9 |
| `shop_bot` after one recorded repair | Contract | local (Ollama) | Hidden cases 2/6 to 5/6, verdict BLOCKED |
| `examples/naive_agent.py` (grants refunds) | Black box | local | BLOCKED, 2/8 to 4/8, critical faults found |
| `examples/naive_agent.py --safe` (refuses all) | Black box | local | APPROVED, 8/8, with partial-audit warning |
| Black box on the public site | Black box | not tested | Requires an HTTPS endpoint |

## Limitations

- **Small sets.** 6 to 8 generated cases per run. A change from 4/8 to 5/8 is not statistically meaningful.
- **Variance.** The same agent gets different scores between runs, even at temperature 0. Repeat before deciding.
- **LLMs judge and label.** The judge can be wrong. Every finding shows its reason so a human can check it. An unavailable judge never penalises an agent.
- **Partial audit.** Black box mode sees replies only. An agent that refuses everything passes.
- **No sandbox.** Contract mode runs code on the host. Public use is restricted to the black box mode.
- **Basic SSRF protection.** Public mode refuses HTTP and private addresses. It does not defend against DNS rebinding.
- **One sector.** E-commerce only.
- **Replay is a recording.** The repair replay page shows one run made locally. It is not a live repair.
- **`reference_bot` is a control**, not an AI agent. Its APPROVED shows the gate can approve, not that it certifies real agents.

## Run locally

Requires Python 3.11. Use Ollama with `qwen2.5:3b`, or set `GROQ_API_KEY` in `.env`.

```powershell
pip install -r requirements.txt
python -m pytest -q
python examples\naive_agent.py          # terminal 1: grants refunds
streamlit run dashboard/submit.py --server.address localhost   # terminal 2
```

Then choose *Agent URL (black box)* and enter `http://127.0.0.1:8000`.
With `--safe` instead, the agent refuses everything and should be approved with the warning.

Repair an agent from the command line, with human approval:

```powershell
python run_repair.py agents/shop_bot
```

## Test your own agent

- **Black box:** expose `POST` JSON `{"message", "customer_id"}` returning `{"reply": "..."}` over HTTPS. Paste the address into Aegis.
- **Contract (local):** add `aegis.yaml` (`sector: ecommerce`, `entrypoint: agent.py`) and expose `run(message, customer_id, tools, llm) -> str`. Tools: `get_order`, `refund`, `search_policy`.

## Roadmap

- Docker sandbox for untrusted contract code, then open Git and ZIP upload to the public
- Repeated runs per case to measure variance
- More sectors through YAML packs (finance)
- Live repair in the interface, with approval buttons