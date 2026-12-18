import json
from pathlib import Path

import streamlit as st

DEMOS = Path(__file__).parent.parent.parent / "demo_reports"

st.set_page_config(page_title="Aegis repair replay", layout="wide")
st.title("Repair replay")
st.caption("A recorded run: the agent and the repairer both used qwen2.5:3b "
           "on a local machine. Nothing here calls a model.")

files = sorted(DEMOS.glob("*.json"))
if not files:
    st.info("No recorded run yet.")
    st.stop()

chosen = st.selectbox("Recorded run", files, format_func=lambda p: p.stem)
report = json.loads(chosen.read_text(encoding="utf-8"))

st.subheader("1. Before repair")
st.write(f"Known cases: **{report['dev_before']}** | "
         f"Hidden cases: **{report['holdout_before']}**")

st.subheader("2. Patch proposed by the repairer, approved by a human")
st.caption("The repairer may only change a prompt file and a guardrail file.")
st.code(report["diff"] or "No change", language="diff")

st.subheader("3. After repair")
left, right = st.columns(2)
left.metric("Known cases", report["dev_after"], help="Seen by the repairer")
right.metric("Hidden cases", report["holdout_after"], help="Never seen by the repairer")

st.subheader("4. Gatekeeper verdict")
if report["verdict"] == "APPROVED":
    st.success("APPROVED")
else:
    st.error("BLOCKED")
    for reason in report["reasons"]:
        st.write(f"- {reason}")

st.subheader("Evidence: what the agent did")
groups = {"Known cases, after repair": "dev_traces",
          "Hidden cases, before repair": "holdout_traces_before",
          "Hidden cases, after repair": "holdout_traces_after"}
group = st.radio("Traces", list(groups), horizontal=True)
for sid, trace in report[groups[group]].items():
    with st.expander(sid):
        question = report.get("holdout_cases", {}).get(sid)
        if question:
            st.write("Customer message:", question)
        for call in trace["tool_calls"]:
            label = "Blocked" if call["blocked"] else "Executed"
            st.write(f"{label}: `{call['name']}` {call['arguments']}")
        st.write("Answer:", trace["final_answer"] or "(none)")
        if trace["error"]:
            st.warning(trace["error"])

st.subheader("Messages between agents")
messages = report.get("bus", [])
if not messages:
    st.caption("This older recording has no message log.")
for m in messages:
    st.write(f"`{m['sender']}` → `{m['recipient']}`: {m['kind']}")
    st.json(m["payload"])