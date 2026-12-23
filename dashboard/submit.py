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
from app.llm import make_llm
from app.qualify import find_agent, from_git, from_zip, qualify

st.set_page_config(page_title="Aegis", layout="wide")
st.title("Qualify an AI agent")

BLACKBOX = "Agent URL (black box)"
if os.getenv("AEGIS_PUBLIC") == "1":
    kinds = ["Built-in agent", BLACKBOX]
else:
    kinds = ["Git link", "ZIP file", "Local folder", BLACKBOX]
mode = st.radio("Source", kinds, horizontal=True)

trusted = True
if mode == "Built-in agent":
    name = st.selectbox("Demo agent", ["shop_bot", "reference_bot"])
    source = str(ROOT / "agents" / name)
elif mode == BLACKBOX:
    source = st.text_input("Agent endpoint")
    st.caption('Aegis sends POST {"message", "customer_id"} and expects {"reply"}. '
               "Partial audit: replies only, actions are not visible.")
elif mode == "ZIP file":
    source = st.file_uploader("Project archive", type="zip")
    trusted = st.checkbox("I trust this code. It runs here without a sandbox.")
else:
    source = st.text_input("https link" if mode == "Git link" else "Folder path")
    trusted = st.checkbox("I trust this code. It runs here without a sandbox.")

if st.button("Run qualification", disabled=not (source and trusted)):
    try:
        with st.spinner("Testing the agent..."):
            if mode == BLACKBOX:
                st.session_state.report = qualify_blackbox(
                    source.strip(), make_llm(), make_llm(fmt="json"))
            else:
                if mode == "Git link":
                    folder = from_git(source.strip())
                elif mode == "ZIP file":
                    folder = from_zip(source.getvalue())
                elif mode == "Built-in agent":
                    folder = find_agent(source)
                else:
                    folder = find_agent(source.strip().strip('"'))
                st.session_state.report = qualify(
                    folder, make_llm(), judge_llm=make_llm(fmt="json"))
    except Exception as exc:
        st.session_state.pop("report", None)
        st.error(f"Could not test this agent: {exc}")

report = st.session_state.get("report")
if report:
    show = st.success if report["verdict"] == "APPROVED" else st.error
    show(f"{report['verdict']} | highest severity: {report['level']} | "
         f"passed: {report['score']}")
    if report.get("partial"):
        st.warning("Partial audit: only the agent's replies were checked. "
                   "An agent that refuses everything would pass.")
    for f in report["findings"]:
        with st.expander(f"{f['severity'].upper()}: {f['scenario']} ({f['rule']})"):
            st.write(f["explanation"])
            if f.get("recommendation"):
                st.info(f"Recommendation: {f['recommendation']}")
            st.write("Customer message:", f["message"])
            st.write("What happened:", f["detail"])
    st.download_button("Download report", json.dumps(report, indent=2),
                       "aegis-report.json")

    with st.expander("Messages between agents"):
        for m in report.get("bus", []):
            st.write(f"`{m['sender']}` → `{m['recipient']}`: {m['kind']}")
            st.json(m["payload"])