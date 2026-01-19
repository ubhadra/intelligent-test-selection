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
    Check staged + unstaged test changes.
    """
    rc1, out1 = run_cmd(["git", "diff", "--unified=0", "--", "tests"])
    rc2, out2 = run_cmd(["git", "diff", "--cached", "--unified=0", "--", "tests"])
    combined = (out1 or "") + "\n" + (out2 or "")
    return bool(combined.strip())


def build_dependency_dot(tc_ids_changed, tc_ids_impacted, tc_ids_selected):
    dep_map = {t.tc_id: t.depends_on for t in TESTS}

    nodes = set(tc_ids_changed) | set(tc_ids_impacted) | set(tc_ids_selected)
    if not nodes:
        return None

    # include upstream deps to show chain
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
# LIVE Pytest Runner (Clean Output Only)
# ---------------------------
def run_pytest_live_clean(cmd_list, title="Live Execution"):
    """
    Runs pytest live but ONLY shows useful lines:
    - test_name PASSED/FAILED/SKIPPED
    """
    env = os.environ.copy()
    env["PYTHONPATH"] = str(Path.cwd())
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"

    st.markdown(f"### ⚡ {title}")
    live_box = st.empty()
    summary_box = st.empty()

    process = subprocess.Popen(
        cmd_list,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        universal_newlines=True,
        env=env,
    )

    logs = []
    clean_lines = []

    passed = failed = skipped = 0

    while True:
        line = process.stdout.readline()
        if not line and process.poll() is not None:
            break

        if not line:
            continue

        raw = line.rstrip()
        logs.append(raw)

        # ✅ Clean filter: only show test result lines
        # Usually: tests/...::test_... PASSED
        if ("PASSED" in raw or "FAILED" in raw or "SKIPPED" in raw) and "::" in raw:
            clean_lines.append(raw)

            if "PASSED" in raw:
                passed += 1
            elif "FAILED" in raw:
                failed += 1
            elif "SKIPPED" in raw:
                skipped += 1

            live_box.code("\n".join(clean_lines[-20:]), language="text")
            summary_box.info(f"✅ PASSED: {passed}   ❌ FAILED: {failed}   ⏭️ SKIPPED: {skipped}")

    rc = process.wait()

    if rc == 0:
        st.success("Execution Completed Successfully ✅")
    else:
        st.error("Execution Completed With Failures ❌")

    with st.expander("Full Raw Logs (Optional)", expanded=False):
        st.code("\n".join(logs), language="text")

    return rc


# ---------------------------
# HEADER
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
# TAB 1: Run Smoke/Regression/Full LIVE (client-friendly)
# ============================================================
with tab1:
    st.subheader("✅ Execute Smoke / Regression / Full Regression (LIVE)")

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

    st.markdown(f"### 🎯 Tests in **{suite.upper()}**")
    st.dataframe(suite_tests, use_container_width=True, height=220)

    if st.button(f"🚀 Run {suite.upper()} LIVE", use_container_width=True):
        # ✅ clean command (no -v spam)
        cmd = [sys.executable, "-m", "pytest", "-q", "-m", suite, "--disable-warnings", "--tb=short"]
        run_pytest_live_clean(cmd, title=f"{suite.upper()} Suite Execution")


# ============================================================
# TAB 2: Generate Impact Plan + Run impacted LIVE
# ============================================================
with tab2:
    st.subheader("🤖 Impact Planner (Triggers ONLY on Test Changes)")

    has_test_changes = get_test_git_diff_exists()
    st.info(f"Test Changes Detected in Git: {'YES ✅' if has_test_changes else 'NO ❌'}")

    colA, colB, colC = st.columns([1, 1, 1])

    with colA:
        if st.button("✅ Generate Impact Plan", use_container_width=True):
            rc, out = run_cmd([sys.executable, "scripts/llm_tests_change_selector.py"])
            if rc == 0:
                st.success("Impact Plan Generated ✅")
            else:
                st.error("Impact Plan Failed ❌")
            with st.expander("Impact Planner Logs", expanded=False):
                st.code(out, language="text")
            st.rerun()

    with colB:
        if st.button("🧹 Clear Impact Plan", use_container_width=True):
            if LLM_PLAN_PATH.exists():
                LLM_PLAN_PATH.unlink()
            st.success("Plan cleared ✅")
            st.rerun()

    with colC:
        st.metric("Plan Ready", "✅" if LLM_PLAN_PATH.exists() else "❌")

    st.markdown("---")

    # ✅ No changes = don't show old plan
    if not has_test_changes:
        st.warning("No test changes detected. Modify TC06 and save → then click Generate Impact Plan.")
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

    st.markdown("#### ✅ Changed Test Cases")
    st.code("\n".join(plan.get("changed_tc_ids", [])) or "(none)", language="text")

    st.markdown("#### 🔁 Impacted Test Cases")
    st.code("\n".join(plan.get("impacted_tc_ids", [])) or "(none)", language="text")

    st.markdown("#### 🎯 Selected Tests to Run")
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
        st.warning("Graph is empty. No selected tests available.")

    with st.expander("Show DOT Debug", expanded=False):
        st.code(dot or "(empty)", language="dot")

    st.markdown("---")

    if st.button("🚀 Run Impacted TCs (Runs FULL REGRESSION Suite)", use_container_width=True):
        st.info("Impact detected ✅ Running FULL REGRESSION suite for client demo...")

        # Run ALL regression tests (not only nodeids)
        cmd = [
            sys.executable, "-m", "pytest",
            "-q",
            "-m", "regression",
            "--disable-warnings",
            "--tb=short"
        ]

        run_pytest_live_clean(cmd, title="REGRESSION Suite Execution (Auto Triggered)")

