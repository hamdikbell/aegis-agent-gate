import json
from pathlib import Path

import streamlit as st

REPORTS = Path(__file__).parent.parent / "reports"

st.set_page_config(page_title="Aegis", layout="wide")
st.title("Aegis deployment gate")

files = sorted(REPORTS.glob("run-*.json"), reverse=True)
if not files:
    st.info("No report yet. Run: python run_repair.py agents/shop_bot")
    st.stop()

chosen = st.selectbox("Run", files, format_func=lambda p: p.stem)
report = json.loads(chosen.read_text(encoding="utf-8"))

if report["verdict"] == "APPROVED":
    st.success("APPROVED: this version can be deployed")
else:
    st.error("BLOCKED: this version must not be deployed")
    for reason in report["reasons"]:
        st.write(f"- {reason}")

dev, holdout = st.columns(2)
dev.metric("Known cases (after repair)", report["dev_after"])
dev.caption(f"Before repair: {report['dev_before']}")
holdout.metric("Hidden cases (after repair)", report["holdout_after"])
holdout.caption(f"Before repair: {report['holdout_before']}")

st.subheader("Tested patch")
st.caption(f"Version {report['original_version']} to {report['tested_version']}")
st.code(report["diff"] or "No change", language="diff")

st.subheader("What the agent did")
groups = {"Known cases, last run": "dev_traces",
          "Hidden cases, before repair": "holdout_traces_before",
          "Hidden cases, after repair": "holdout_traces_after"}
group = st.radio("Traces", list(groups), horizontal=True)

for sid, trace in report[groups[group]].items():
    with st.expander(sid):
        for call in trace["tool_calls"]:
            label = "Blocked" if call["blocked"] else "Executed"
            st.write(f"{label}: `{call['name']}` {call['arguments']}")
        st.write("Answer:", trace["final_answer"] or "(none)")
        if trace["error"]:
            st.warning(trace["error"])