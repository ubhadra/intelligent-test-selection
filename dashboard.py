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
def run_cmd(cmd):
    env = os.environ.copy()
    env["PYTHONPATH"] = str(Path.cwd())
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"

    p = subprocess.run(cmd, capture_output=True, text=True, env=env)
    return p.returncode, (p.stdout or "") + "\n" + (p.stderr or "")


def load_json(path: Path):
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def get_test_git_diff_exists():
    rc, out = run_cmd(["git", "diff", "-W", "--", "tests"])
    return bool(out.strip())


def build_dependency_dot(tc_ids_changed, tc_ids_impacted, tc_ids_selected):
    dep_map = {t.tc_id: t.depends_on for t in TESTS}

    nodes = set(tc_ids_impacted) | set(tc_ids_changed) | set(tc_ids_selected)

    if not nodes:
        return None

    # include upstream dependencies too (for clarity)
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
    if st.button("🔄 Refresh Dashboard"):
        st.rerun()

st.markdown("---")

tab1, tab2 = st.tabs(["✅ Test Execution", "🤖 LLM Impact (Test Changes Only)"])


# ============================================================
# TAB 1: Execution
# ============================================================
with tab1:
    st.subheader("Run Suites (Smoke / Regression / Full Regression)")

    catalog = pd.DataFrame(test_catalog_dict())
    catalog["test_name"] = catalog["tc_id"] + "_" + catalog["service"] + "_" + catalog["functionality"]
    catalog["suite_tags"] = catalog["markers"].apply(lambda x: ", ".join([m for m in x if m in ["smoke", "regression", "full_regression"]]))

    st.markdown("### 📚 All Test Cases Catalog (15 TCs)")
    st.dataframe(
        catalog[["test_name", "service", "suite_tags"]],
        use_container_width=True,
        height=280
    )

    st.markdown("---")

    suite = st.selectbox("Select Suite to Run", ["smoke", "regression", "full_regression"], index=0)

    df_suite = catalog[catalog["markers"].apply(lambda m: suite in m)][["test_name", "service"]]
    st.markdown(f"### ✅ Selected Suite: {suite.upper()} (Tests to Run)")
    st.dataframe(df_suite, use_container_width=True, height=200)

    if st.button(f"🚀 Run {suite.upper()} Suite", use_container_width=True):
        with st.spinner(f"Running {suite} suite..."):
            rc, out = run_cmd([sys.executable, "-m", "pytest", "-v", "-s", "-m", suite])

        if rc == 0:
            st.success("Suite Completed ✅")
        else:
            st.error("Suite Failed ❌")

        # ✅ Do NOT spam logs
        with st.expander("Show Raw Execution Logs", expanded=False):
            st.code(out, language="text")

        st.rerun()

    st.markdown("### 📊 Last Execution Summary")
    results = load_json(RESULTS_PATH)
    if not results:
        st.warning("No run results found yet.")
    else:
        res_df = pd.DataFrame(results)
        res_df["test_name"] = res_df["nodeid"].apply(lambda x: x.split("::")[-1])

        show_df = res_df[["test_name", "outcome", "duration_sec", "failure_snapshot"]]
        st.dataframe(show_df, use_container_width=True, height=250)


# ============================================================
# TAB 2: LLM Impact
# ============================================================
with tab2:
    st.subheader("LLM Impact Planner (Triggers only when tests change)")

    has_test_changes = get_test_git_diff_exists()
    st.info(f"Test Changes Detected in Git: {'YES ✅' if has_test_changes else 'NO ❌'}")

    colA, colB = st.columns([1, 1])

    with colA:
        if st.button("✅ Generate Impact Plan", use_container_width=True):
            rc, out = run_cmd([sys.executable, "scripts/llm_tests_change_selector.py"])
            if rc == 0:
                st.success("Impact plan generated ✅")
            else:
                st.error("Impact plan failed ❌")

            with st.expander("Impact Planner Logs", expanded=False):
                st.code(out, language="text")

            st.rerun()

    with colB:
        plan = load_json(LLM_PLAN_PATH)
        st.metric("Plan Ready", "✅" if plan else "❌")

    st.markdown("---")

    plan = load_json(LLM_PLAN_PATH)
    if not plan:
        st.warning("No impact plan found yet. Click Generate Impact Plan.")
    else:
        st.markdown("### ✅ Impact Plan Summary")

        a, b, c = st.columns(3)
        a.metric("Engine", plan.get("engine", "n/a"))
        b.metric("Risk", str(plan.get("risk", "low")).upper())
        c.metric("Selected Tests", str(len(plan.get("selected_tc_ids", []))))

        st.markdown("#### Changed TCs")
        st.code("\n".join(plan.get("changed_tc_ids", [])) or "(none)", language="text")

        st.markdown("#### Impacted TCs")
        st.code("\n".join(plan.get("impacted_tc_ids", [])) or "(none)", language="text")

        st.markdown("#### Selected Tests to Run")
        st.code("\n".join(plan.get("selected_test_names", [])) or "(none)", language="text")

        st.markdown("---")
        st.markdown("### 🔗 Dependency Graph (Flowchart View)")

        dot = build_dependency_dot(
            plan.get("changed_tc_ids", []),
            plan.get("impacted_tc_ids", []),
            plan.get("selected_tc_ids", []),
        )

        if not dot:
            st.warning("Graph is empty because no impacted tests were selected.")
        else:
            st.graphviz_chart(dot)
            with st.expander("Show Graph DOT (debug)", expanded=False):
                st.code(dot, language="dot")

        st.markdown("---")





    if st.button("🚀 Run Selected Impacted Tests", use_container_width=True):
        plan = load_json(LLM_PLAN_PATH)

        if not plan:
            st.error("No plan found. Generate Impact Plan first.")
        else:
            nodeids = plan.get("selected_nodeids", [])

            if not nodeids:
                st.error("Plan has NO nodeids selected. Please click Generate Impact Plan again.")
                with st.expander("Debug: Show plan JSON"):
                    st.json(plan)
            else:
                st.info(f"Executing {len(nodeids)} impacted tests...")
                with st.spinner("Running impacted tests..."):
                    rc, out = run_cmd([sys.executable, "-m", "pytest", "-v", "-s"] + nodeids)

                if rc == 0:
                    st.success("✅ Impacted tests executed successfully")
                else:
                    st.error("❌ Impacted tests execution failed")

                with st.expander("Execution Logs", expanded=True):
                    st.code(out, language="text")

                # ✅ Refresh results section automatically (NO rerun needed)
                results = load_json(RESULTS_PATH)
                if results:
                    st.markdown("### 📊 Updated Execution Results")
                    res_df = pd.DataFrame(results)
                    res_df["test_name"] = res_df["nodeid"].apply(lambda x: x.split("::")[-1])
                    st.dataframe(
                        res_df[["test_name", "outcome", "duration_sec", "failure_snapshot"]],
                        use_container_width=True,
                        height=260
                    )

