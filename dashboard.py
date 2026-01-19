import os
import json
import subprocess
import sys
from pathlib import Path
from datetime import datetime

import pandas as pd
import streamlit as st

from src.core.test_registry import test_catalog_dict, TESTS, tcid_to_name

ART = Path("artifacts")
ART.mkdir(exist_ok=True)

RESULTS_PATH = ART / "last_run_results.json"
LLM_PLAN_PATH = ART / "selected_tests_plan.json"

st.set_page_config(page_title="Banking QA Dashboard", page_icon="🏦", layout="wide")


# ---------------------------
# Helpers
# ---------------------------
def load_json(path: Path):
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def run_cmd(cmd):
    env = os.environ.copy()
    env["PYTHONPATH"] = str(Path.cwd())
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"

    p = subprocess.run(cmd, capture_output=True, text=True, env=env)
    return p.returncode, (p.stdout or "") + "\n" + (p.stderr or "")


def get_test_git_diff_exists():
    """
    Checks test changes (unstaged + staged)
    Using function-context diff mode.
    """
    rc1, out1 = run_cmd(["git", "diff", "--unified=0", "--function-context", "--", "tests"])
    rc2, out2 = run_cmd(["git", "diff", "--cached", "--unified=0", "--function-context", "--", "tests"])
    combined = (out1 or "") + "\n" + (out2 or "")
    return bool(combined.strip())


# ---------------------------
# Graphviz Dependency Graph
# ---------------------------
def build_dependency_dot(tc_ids_changed, tc_ids_impacted, tc_ids_selected):
    dep_map = {t.tc_id: t.depends_on for t in TESTS}

    nodes = set(tc_ids_changed) | set(tc_ids_impacted) | set(tc_ids_selected)
    if not nodes:
        return None

    # add upstream deps for better readability
    queue = list(nodes)
    while queue:
        tc = queue.pop(0)
        for dep in dep_map.get(tc, []):
            if dep not in nodes:
                nodes.add(dep)
                queue.append(dep)

    changed = set(tc_ids_changed)
    selected = set(tc_ids_selected)

    dot = ["digraph G {"]
    dot.append('rankdir="LR";')
    dot.append('node [shape=box, style="rounded,filled", fontname="Arial"];')

    for tc in sorted(nodes):
        label = tcid_to_name(tc).replace("_", "\\n")

        if tc in changed:
            color = "lightcoral"
        elif tc in selected:
            color = "palegreen"
        else:
            color = "khaki"

        dot.append(f'"{tc}" [label="{label}", fillcolor="{color}"];')

    for tc in sorted(nodes):
        for dep in dep_map.get(tc, []):
            if dep in nodes:
                dot.append(f'"{dep}" -> "{tc}";')

    dot.append("}")
    return "\n".join(dot)


# ---------------------------
# LIVE pytest runner
# ---------------------------
def run_pytest_live(cmd_list):
    """
    Streams output LIVE to UI (client-ready demo).
    """
    env = os.environ.copy()
    env["PYTHONPATH"] = str(Path.cwd())
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"

    process = subprocess.Popen(
        cmd_list,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        universal_newlines=True,
        env=env,
    )

    live_box = st.empty()
    logs = []

    while True:
        line = process.stdout.readline()
        if not line and process.poll() is not None:
            break

        if line:
            logs.append(line.rstrip())
            live_box.code("\n".join(logs[-40:]), language="text")

    rc = process.wait()
    return rc, "\n".join(logs)


# ---------------------------
# Header
# ---------------------------
st.title("🏦 Banking QA Automation Dashboard")
st.caption("POC | Developed by Upahar Bhadra")

c1, c2, c3 = st.columns([2, 1, 1])
with c1:
    st.info(f"Updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
with c2:
    st.metric("Python", Path(sys.executable).name)
with c3:
    if st.button("🔄 Refresh"):
        st.rerun()

st.markdown("---")

tab1, tab2 = st.tabs(["✅ Test Execution", "🤖 LLM Impact (Test Changes Only)"])


# ============================================================
# TAB 1 : Execute Smoke / Regression / Full Regression LIVE
# ============================================================
with tab1:
    st.subheader("✅ Execute Suites LIVE (Client Demo Mode)")

    catalog = pd.DataFrame(test_catalog_dict())
    catalog["test_name"] = catalog["tc_id"] + "_" + catalog["service"] + "_" + catalog["functionality"]
    catalog["suite_tags"] = catalog["markers"].apply(
        lambda x: ", ".join([m for m in x if m in ["smoke", "regression", "full_regression"]])
    )

    st.markdown("### 📚 All Test Cases (15 Total)")
    st.dataframe(
        catalog[["test_name", "service", "suite_tags"]],
        use_container_width=True,
        height=260,
    )

    st.markdown("---")

    suite = st.selectbox("Select Suite", ["smoke", "regression", "full_regression"], index=0)

    suite_tests = catalog[catalog["markers"].apply(lambda m: suite in m)][["test_name", "service"]]

    st.markdown(f"### 🎯 Tests that will run in **{suite.upper()}**")
    st.dataframe(suite_tests, use_container_width=True, height=220)

    if st.button(f"🚀 Run {suite.upper()} LIVE", use_container_width=True):
        st.info("Executing suite LIVE... (output will stream below)")
        cmd = [sys.executable, "-m", "pytest", "-v", "-s", "-m", suite]

        rc, logs = run_pytest_live(cmd)

        if rc == 0:
            st.success("Suite Completed Successfully")
        else:
            st.error("Suite Failed")

        with st.expander("Full Logs", expanded=False):
            st.code(logs, language="text")

    st.markdown("---")
    st.markdown("### 📊 Last Execution Summary (Optional)")

    results = load_json(RESULTS_PATH)
    if results:
        df = pd.DataFrame(results)
        df["test_name"] = df["nodeid"].apply(lambda x: x.split("::")[-1])
        st.dataframe(
            df[["test_name", "outcome", "duration_sec", "failure_snapshot"]],
            use_container_width=True,
            height=260,
        )
    else:
        st.info("No summary file found yet (this is optional for demo).")


# ============================================================
# TAB 2 : Impact Planner + Run Impacted tests LIVE
# ============================================================
with tab2:
    st.subheader("🤖 Impact Planner (Only triggers when TEST changes happen)")

    has_test_changes = get_test_git_diff_exists()
    st.info(f"Test Changes Detected in Git: {'YES' if has_test_changes else 'NO'}")

    colA, colB, colC = st.columns([1, 1, 1])

    with colA:
        if st.button("✅ Generate Impact Plan", use_container_width=True):
            rc, out = run_cmd([sys.executable, "scripts/llm_tests_change_selector.py"])

            if rc == 0:
                st.success("Impact Plan Generated")
            else:
                st.error("Impact plan failed")

            with st.expander("Impact Planner Logs", expanded=False):
                st.code(out, language="text")

            st.rerun()

    with colB:
        if st.button("🧹 Clear Plan", use_container_width=True):
            if LLM_PLAN_PATH.exists():
                LLM_PLAN_PATH.unlink()
            st.success("Plan cleared")
            st.rerun()

    with colC:
        st.metric("Plan Ready", "YES" if LLM_PLAN_PATH.exists() else "NO")

    st.markdown("---")

    # If no changes -> do not show stale old plan
    if not has_test_changes:
        st.warning("No test changes detected. Make a change in any TC and save, then generate plan.")
        st.stop()

    plan = load_json(LLM_PLAN_PATH)
    if not plan:
        st.warning("No plan found. Click Generate Impact Plan.")
        st.stop()

    st.markdown("### ✅ Impact Plan Summary")

    m1, m2, m3 = st.columns(3)
    m1.metric("Engine", plan.get("engine", "n/a"))
    m2.metric("Risk", str(plan.get("risk", "low")).upper())
    m3.metric("Selected Tests", str(len(plan.get("selected_tc_ids", []))))

    st.markdown("#### Changed Test Cases")
    st.code("\n".join(plan.get("changed_tc_ids", [])) or "(none)", language="text")

    st.markdown("#### Impacted Test Cases")
    st.code("\n".join(plan.get("impacted_tc_ids", [])) or "(none)", language="text")

    st.markdown("#### Selected Tests to Run")
    st.code("\n".join(plan.get("selected_test_names", [])) or "(none)", language="text")

    st.markdown("---")
    st.markdown("### 🔗 Dependency Graph")

    dot = build_dependency_dot(
        plan.get("changed_tc_ids", []),
        plan.get("impacted_tc_ids", []),
        plan.get("selected_tc_ids", []),
    )

    if dot:
        st.graphviz_chart(dot)
    else:
        st.warning("Graph is empty. No impacted tests selected.")

    with st.expander("Show DOT Debug", expanded=False):
        st.code(dot or "(empty)", language="dot")

    st.markdown("---")

    if st.button("🚀 Run Selected Impacted Tests LIVE", use_container_width=True):
        nodeids = plan.get("selected_nodeids", [])

        if not nodeids:
            st.error("No nodeids selected. Generate plan again.")
            st.json(plan)
        else:
            st.info("Executing selected impacted tests LIVE...")

            cmd = [sys.executable, "-m", "pytest", "-v", "-s"] + nodeids
            rc, logs = run_pytest_live(cmd)

            if rc == 0:
                st.success("Impacted tests executed successfully")
            else:
                st.error("Impacted test execution failed")

            with st.expander("Full Execution Logs", expanded=False):
                st.code(logs, language="text")
