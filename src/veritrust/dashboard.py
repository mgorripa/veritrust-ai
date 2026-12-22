"""Evidence-oriented local review board: streamlit run src/veritrust/dashboard.py"""
from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

from veritrust.fixtures import all_cases
from veritrust.runner import Runner
from veritrust.workspace import ReviewError, Workspace

st.set_page_config(page_title="VeriTrust AI", page_icon="🔍", layout="wide")
ws = Workspace()

st.title("VeriTrust AI")
st.caption("Simulator-grounded RTL repair qualification. Agent output is a proposal; evidence decides.")

with st.sidebar:
    st.subheader("Run a verification case")
    case = st.selectbox("RTL fixture", [c.id for c in all_cases()], index=1)
    agent = st.selectbox("Repair backend", ["rules", "ollama", "none"])
    model = st.text_input("Local Ollama model (optional)", "qwen2.5-coder:3b", disabled=agent != "ollama")
    if st.button("Run verification", use_container_width=True):
        with st.spinner("Running independent scoreboard..."):
            report = Runner(ws, model).run(case, agent=agent)
            st.session_state["run_id"] = report["run_id"]
    st.divider()
    st.subheader("Oversight health")
    governance = ws.approval_stats()
    st.metric("Reviews completed", governance["decisions"])
    st.metric("Approval rate", "—" if governance["approval_rate"] is None else f"{governance['approval_rate']:.0%}")
    if governance["attention"]:
        st.warning(governance["attention"])

runs = ws.list_runs()
if not runs:
    st.info("No runs yet. Start a verification case from the left sidebar. Hardware simulation requires Icarus Verilog.")
    st.stop()

ids = [r["run_id"] for r in runs]
selected = st.session_state.get("run_id")
index = ids.index(selected) if selected in ids else 0
run_id = st.selectbox("Review an execution", ids, index=index,
                      format_func=lambda rid: f"{rid} · {next(r['case'] for r in runs if r['run_id']==rid)}")
report = ws.get(run_id)
cols = st.columns(4)
cols[0].metric("Status", report["status"].replace("_", " "))
cols[1].metric("Agent", report["agent"])
cols[2].metric("Expected fault", "yes" if report["expected_defective"] else "no")
cols[3].metric("Review", report["review"]["decision"])

tabs = st.tabs(["Evidence", "Patch & approval", "Memory & tools", "Artifacts"])
with tabs[0]:
    base = report.get("baseline")
    if base:
        st.subheader("Independent simulator evidence")
        st.write("Baseline passed" if base["passed"] else "Baseline failed")
        st.code(base["failure"] or "No assertion failed")
        st.caption(f"{base['total_steps']} deterministic oracle vectors · failure cycle {base['failure_step']}")
        st.write("Programmatic log compaction (bytes, not token billing)")
        st.json(base["log"])
    if report.get("candidate"):
        st.subheader("Candidate verification")
        st.json(report["candidate"])
with tabs[1]:
    if report.get("diff"):
        st.subheader("Precise proposed change")
        st.code(report["diff"], language="diff")
        st.write(report["proposal"]["explanation"])
        st.caption("Approval permits export of the verified candidate only; it does not modify source fixtures.")
    if report["review"]["decision"] == "pending":
        with st.form("review_form"):
            decision = st.radio("Decision", ["reject", "approve"], horizontal=True)
            reason = st.text_area("Evidence-based rationale (required)",
                                  placeholder="Reviewed scoreboard, source diff, and boundary-case behavior")
            submitted = st.form_submit_button("Record decision")
            if submitted:
                try:
                    ws.review(run_id, decision, reason)
                    st.success("Decision recorded with rationale")
                    st.rerun()
                except ReviewError as exc:
                    st.error(str(exc))
    elif report["review"]["decision"] == "approved":
        st.info("Reviewed and approved. Export remains an explicit separate action.")
        if st.button("Export verified patch"):
            try:
                st.success(f"Exported: {ws.export(run_id)}")
            except ReviewError as exc:
                st.error(str(exc))
    elif report["review"]["decision"] == "rejected":
        st.warning(f"Rejected: {report['review']['reason']}")
with tabs[2]:
    st.subheader("Task-scoped tools")
    st.json(report["selected_tools"])
    st.subheader("Verified memory on recall")
    st.json(report["memory"])
    st.subheader("Cited specification sentences")
    st.json(report["evidence"]["specification"])
with tabs[3]:
    folder = ws.run_dir(run_id)
    st.write("All raw simulator traces are retained independently of the compact LLM context.")
    for file in sorted(folder.iterdir()):
        st.write(f"`{file.name}` · {file.stat().st_size} bytes")
    st.download_button("Download run report", json.dumps(report, indent=2),
                       file_name=f"{run_id}.json", mime="application/json")
