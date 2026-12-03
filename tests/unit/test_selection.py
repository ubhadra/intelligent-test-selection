"""Unit tests for the change-detection and test-selection logic."""
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


impact = _load("llm_tests_change_selector")
llm = _load("llm_test_selector")

ALL_TCS = [f"TC{i:02d}" for i in range(1, 16)]


# ---------- dependency fan-out ----------

def test_leaf_change_selects_only_itself():
    assert impact.expand_impacted_tests(["TC04"]) == ["TC04"]


def test_ledger_change_fans_out_to_dependents():
    assert impact.expand_impacted_tests(["TC11"]) == ["TC09", "TC11", "TC12", "TC13", "TC14"]


def test_root_change_selects_everything():
    # TC01 (auth token) is upstream of every other test
    assert impact.expand_impacted_tests(["TC01"]) == ALL_TCS


def test_nodeids_match_selected_tc_ids():
    nodeids = impact.build_nodeids_from_catalog(["TC04", "TC11"])
    assert nodeids == [
        "tests/services/test_bank_services.py::test_TC04_Shared_NotificationDispatch",
        "tests/services/test_bank_services.py::test_TC11_Ledger_LedgerPosting",
    ]


# ---------- diff parsing ----------

def test_diff_hunk_is_mapped_to_enclosing_test(tmp_path, monkeypatch):
    test_file = tmp_path / "tests" / "test_x.py"
    test_file.parent.mkdir()
    test_file.write_text(
        "def test_TC03_Shared_Fraud():\n"
        "    assert 1\n"
        "\n"
        "def test_TC07_Payments_Approval():\n"
        "    value = 2\n"
        "    assert value\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    diff = (
        "diff --git a/tests/test_x.py b/tests/test_x.py\n"
        "+++ b/tests/test_x.py\n"
        "@@ -5,1 +5,1 @@\n"
        "-    value = 1\n"
        "+    value = 2\n"
    )
    assert impact.extract_changed_tc_ids(diff) == ["TC07"]


def test_diff_outside_any_test_is_ignored(tmp_path, monkeypatch):
    (tmp_path / "helpers.py").write_text("X = 1\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    diff = "+++ b/helpers.py\n@@ -1,1 +1,1 @@\n"
    assert impact.extract_changed_tc_ids(diff) == []


# ---------- rule-based fallback (used when no LLM key or bad LLM output) ----------

CATALOG = [
    {"nodeid": "t::login", "markers": ["smoke", "login"]},
    {"nodeid": "t::cart", "markers": ["regression", "cart"]},
    {"nodeid": "t::checkout", "markers": ["regression", "checkout"]},
]


def test_config_change_runs_everything():
    plan = llm.rule_based_nodeid_plan(CATALOG, ["src/core/config.py"])
    assert plan["risk"] == "high"
    assert plan["selected_nodeids"] == ["t::login", "t::cart", "t::checkout"]


def test_cart_change_keeps_smoke_gate():
    plan = llm.rule_based_nodeid_plan(CATALOG, ["src/ui/pages/cart_page.py"])
    assert plan["selected_nodeids"] == ["t::cart", "t::login"]
    assert plan["risk"] == "medium"


def test_large_change_set_runs_everything():
    files = [f"src/file_{i}.py" for i in range(15)]
    plan = llm.rule_based_nodeid_plan(CATALOG, files)
    assert plan["risk"] == "high"
    assert len(plan["selected_nodeids"]) == len(CATALOG)


# ---------- parsing model output ----------

@pytest.mark.parametrize(
    "raw",
    [
        '{"selected_nodeids": ["a"], "risk": "low"}',
        '```json\n{"selected_nodeids": ["a"], "risk": "low"}\n```',
        'Here is the plan: {"selected_nodeids": ["a"], "risk": "low"} Thanks!',
    ],
)
def test_model_json_is_recovered(raw):
    assert llm.safe_json_load(raw)["selected_nodeids"] == ["a"]


def test_unparseable_model_output_returns_none():
    assert llm.safe_json_load("not json at all") is None
