# Earlier experiments

Earlier versions of change detection and test selection, kept for reference. They are not used by the dashboard.

| Script | What it tried |
|---|---|
| `git_changes_collector.py`, `git_diff_collector.py` | Collecting changed files and diffs into JSON |
| `run_cycle_regression.py` | Picking a whole suite (smoke / regression / full) from changed file names |
| `select_tests_from_changes.py` | Mapping changed page objects to pytest markers |
| `run_selected_suite.py` | Running the suite chosen above |
| `llm_regression_selector.py` | An LLM picking a suite with a structured (Pydantic) response |

The current approach is in the parent folder: `llm_tests_change_selector.py` (deterministic, used by the dashboard) and `llm_test_selector.py` (LLM-assisted, with a rule-based fallback).
