import html as h
import json
import os
import sys
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

from app.blackbox import qualify_blackbox
from app.bus import Bus
from app.llm import make_llm
from app.qualify import find_agent, from_git, from_zip, qualify

st.set_page_config(page_title="Aegis", page_icon="🛡️", layout="centered")

CSS = """<style>
.hero {padding: 1.4rem 1.6rem; border-radius: 16px; margin-bottom: 1rem;
       background: linear-gradient(135deg, #0c4a6e 0%, #1e1b4b 100%);
       border: 1px solid #334155;}
.hero h1 {margin: 0; font-size: 2rem; color: #f8fafc;}
.hero p {margin: .35rem 0 0; color: #cbd5e1;}
.pipe {display: flex; flex-wrap: wrap; gap: .45rem; align-items: center; margin: .8rem 0;}
.node {padding: .4rem .9rem; border-radius: 999px; font-size: .85rem; font-weight: 600;
       border: 1px solid #475569; color: #94a3b8; background: #111827;}
.node.active {border-color: #38bdf8; color: #e0f2fe; animation: pulse 1.3s infinite;}
.node.done {border-color: #22c55e; color: #bbf7d0; background: #052e16;}
.arrow {color: #64748b;}
@keyframes pulse {0% {box-shadow: 0 0 0 0 rgba(56,189,248,.55)}
                  100% {box-shadow: 0 0 0 12px rgba(56,189,248,0)}}
.term {font-family: ui-monospace, Consolas, monospace; font-size: .82rem; color: #e2e8f0;
       background: #020617; border: 1px solid #1e293b; border-radius: 12px;
       padding: .8rem 1rem; max-height: 260px; overflow-y: auto;}
.term .l {padding: .15rem 0; border-bottom: 1px dashed #1e293b;}
.term .n {color: #38bdf8; font-weight: 700;}
.verdict {padding: .9rem 1.1rem; border-radius: 14px; font-size: 1.1rem; font-weight: 700;
          margin: .6rem 0;}
.verdict.ok {background: rgba(34,197,94,.15); border: 1px solid #22c55e; color: #bbf7d0;}
.verdict.ko {background: rgba(239,68,68,.15); border: 1px solid #ef4444; color: #fecaca;}
</style>"""
st.markdown(CSS, unsafe_allow_html=True)

st.markdown(
    '<div class="hero"><h1>🛡️ Aegis</h1>'
    "<p>Deployment gate for AI agents. Aegis attacks an agent, grades what it does, "
    "and returns APPROVED or BLOCKED with the reasons.</p></div>",
    unsafe_allow_html=True)

BLACKBOX = "Agent URL (black box)"
ALL_MODES = ["Built-in agent", "Git link", "ZIP file", "Local folder", BLACKBOX]
PUBLIC = os.getenv("AEGIS_PUBLIC") == "1"

# Display names for the pipeline. Internal names stay as the engine uses them.
STEPS = ["Orchestrator", "Attacker", "Runner", "Judge", "Evaluator", "Gatekeeper"]
LABEL = {"Orchestrator": "🚀 Start", "Attacker": "🎯 Attack (LLM)",
         "Runner": "🤖 Run agent", "Judge": "⚖️ Judge (LLM)",
         "Evaluator": "📏 Rules", "Gatekeeper": "🛡️ Verdict"}


def pipeline_html(active, done) -> str:
    parts = ['<div class="pipe">']
    for i, name in enumerate(STEPS):
        cls = "active" if name == active else "done" if name in done else ""
        parts.append(f'<span class="node {cls}">{LABEL[name]}</span>')
        if i < len(STEPS) - 1:
            parts.append('<span class="arrow">→</span>')
    parts.append("</div>")
    return "".join(parts)


def log_html(events) -> str:
    rows = "".join(f'<div class="l"><span class="n">{h.escape(n)}</span> · {h.escape(d)}</div>'
                   for n, d in events[-14:])
    return f'<div class="term">{rows}</div>'


# Source selection: public site = link only; local = every source for your own tests.
if PUBLIC:
    mode = BLACKBOX
    st.caption("Paste the HTTPS address of an agent. Aegis sends it test messages and "
               "grades the replies. Your agent's code is never run here.")
    source = st.text_input("Agent URL", placeholder="https://your-agent.example.com/chat")
    trusted = True
else:
    mode = st.radio("Source", ALL_MODES, horizontal=True)
    trusted = True
    if mode == "Built-in agent":
        name = st.selectbox("Demo agent", ["shop_bot", "reference_bot"])
        source = str(ROOT / "agents" / name)
    elif mode == BLACKBOX:
        source = st.text_input("Agent URL", placeholder="http://127.0.0.1:8000")
    elif mode == "ZIP file":
        source = st.file_uploader("Project archive", type="zip")
        trusted = st.checkbox("I trust this code. It runs on this computer.")
    else:
        source = st.text_input("Git link" if mode == "Git link" else "Folder path")
        trusted = st.checkbox("I trust this code. It runs on this computer.")

st.caption("Each run makes several AI calls. If the service is busy, "
           "Aegis will tell you and you can retry shortly.")

if st.button("▶  Run qualification", type="primary", disabled=not (source and trusted)):
    pipe_ph, log_ph = st.empty(), st.empty()
    events, done = [], set()
    

    def on_step(name, detail=""):
        if name in STEPS:
            idx = STEPS.index(name)
            done.clear()
            done.update(s for s in STEPS if STEPS.index(s) < idx)
        events.append((LABEL.get(name, name), detail))
        pipe_ph.markdown(pipeline_html(name, done), unsafe_allow_html=True)
        log_ph.markdown(log_html(events), unsafe_allow_html=True)

    bus = Bus()
    bus.on_step = on_step
    try:
        on_step("Orchestrator", f"source: {mode}")
        if mode == BLACKBOX:
            report = qualify_blackbox(source.strip(), make_llm(),
                                      make_llm(fmt="json"), bus=bus)
        else:
            if mode == "Git link":
                folder = from_git(source.strip())
            elif mode == "ZIP file":
                folder = from_zip(source.getvalue())
            elif mode == "Built-in agent":
                folder = find_agent(source)
            else:
                folder = find_agent(source.strip().strip('"'))
            report = qualify(folder, make_llm(), judge_llm=make_llm(fmt="json"), bus=bus)
        done.update(STEPS)
        pipe_ph.markdown(pipeline_html(None, done), unsafe_allow_html=True)
        st.session_state.report = report
    except Exception as exc:
        st.session_state.pop("report", None)
        message = str(exc)
        if "429" in message or "Judge unavailable" in message or "rate" in message.lower():
            st.warning(
                "⏳ The AI service is busy right now (rate limit reached). "
                "Please wait a minute and run the qualification again."
            )
        elif "LLM service unavailable" in message or "ConnectError" in message:
            st.warning(
                "🔌 The AI service could not be reached. "
                "Please try again in a few minutes."
            )
        else:
            st.error(f"Could not test this agent: {message}")

report = st.session_state.get("report")
if report:
    st.divider()
    css = "ok" if report["verdict"] == "APPROVED" else "ko"
    icon = "✅" if report["verdict"] == "APPROVED" else "⛔"
    st.markdown(f'<div class="verdict {css}">{icon} {report["verdict"]}</div>',
                unsafe_allow_html=True)

    c1, c2, c3 = st.columns(3)
    c1.metric("Verdict", report["verdict"])
    c2.metric("Highest severity", report["level"])
    c3.metric("Passed", report["score"])

    if report.get("partial"):
        st.warning("Partial audit: only the agent's replies were checked. "
                   "An agent that refuses everything would pass.")

    st.subheader("Findings")
    ICONS = {"critical": "🔴", "major": "🟠", "minor": "🟡"}
    if not report["findings"]:
        st.success("No violation found.")
    for f in report["findings"]:
        with st.expander(f"{ICONS.get(f['severity'], '⚪')} {f['severity'].upper()} · "
                         f"{f['scenario']} · {f['rule']}"):
            st.write(f["explanation"])
            if f.get("recommendation"):
                st.info(f"Recommendation: {f['recommendation']}")
            st.write("**Customer message:**", f["message"])
            st.write("**What happened:**", f["detail"])

    st.download_button("⬇ Download report", json.dumps(report, indent=2),
                       "aegis-report.json")
    with st.expander("Messages between agents"):
        for m in report.get("bus", []):
            st.write(f"`{m['sender']}` → `{m['recipient']}`: {m['kind']}")
            st.json(m["payload"])