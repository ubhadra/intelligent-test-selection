# Intelligent Test Selection

[![tests](https://github.com/ubhadra/intelligent-test-selection/actions/workflows/tests.yml/badge.svg)](https://github.com/ubhadra/intelligent-test-selection/actions/workflows/tests.yml)

**Run only the regression tests a change can actually break, and prove why.**

A proof of concept for change-based test selection. It reads a Git diff, works out which test cases changed, follows a dependency graph to find every test that could be affected, and runs just those, with a smoke gate that always runs. An optional LLM selector can plan the run from the diff instead, with a deterministic fallback whenever its output can't be trusted.

> Built on a fictional banking backend and the public [SauceDemo](https://www.saucedemo.com) site. No real systems or data are involved.

---

## Why

Large regression suites take hours, so teams either run everything on every change (slow) or guess what to skip (risky). This POC explores a middle path:

1. **Detect** exactly which tests changed, from the diff itself.
2. **Expand** to every test that depends on them.
3. **Gate** with a smoke set that always runs.
4. **Explain** the decision: changed tests, impacted tests, risk level and reason are written to a JSON plan and shown in a dashboard.

## How it works

```mermaid
flowchart LR
    A[git diff<br/>staged + unstaged] --> B[Map each hunk to<br/>its enclosing test_TCxx]
    B --> C[Expand through<br/>dependency graph]
    C --> D[Selected tests<br/>+ smoke gate]
    D --> E[pytest run]
    D --> F[(selected_tests_plan.json)]
    F --> G[Streamlit dashboard<br/>plan, graph, live results]
```

### Two selection engines

| Engine | Script | How it decides | When to use |
|---|---|---|---|
| **Dependency impact** (default, used by the dashboard) | `scripts/llm_tests_change_selector.py` | Parses `@@` hunk headers with `--unified=0`, maps each changed line to the enclosing `test_TCxx` function, then walks a reverse-dependency graph | When tests are the thing that changed; fully deterministic |
| **LLM-assisted** | `scripts/llm_test_selector.py` | Sends changed files, diff stats and the test catalog to an LLM, which returns a JSON plan | When application code changed and the mapping to tests is fuzzy |

**Guardrails on the LLM path:**
- No API key → the rule-based plan is used.
- Model output isn't valid JSON, or is missing fields → the rule-based plan is used.
- The smoke gate is always added back, whatever the model returns.
- Config or framework changes, or 15+ changed files → run everything.
- The raw model output is saved next to the plan, for audit.

### The dependency graph

15 service tests across three groups (Shared, Payments, Ledger), each declaring what it depends on in `src/core/test_registry.py`. For example:

| Change in | Tests selected |
|---|---|
| `TC04` Notification dispatch (a leaf) | 1 test |
| `TC11` Ledger posting | 5 tests: TC09, TC11, TC12, TC13, TC14 |
| `TC01` Auth token (the root) | all 15 |

These cases are covered by unit tests in `tests/unit/test_selection.py`.

## Project layout

```
src/core/            fake banking backend, test registry + dependency graph, config
src/ui/pages/        Playwright page objects (SauceDemo)
tests/services/      15 service tests against the fake backend
tests/ui/            Playwright UI tests
tests/unit/          tests for diff parsing, fan-out, fallback rules, model-output parsing
scripts/             catalog generator, the two selectors, the runner
scripts/experiments/ earlier approaches, kept for reference
dashboard.py         Streamlit dashboard
```

## Run it

```bash
pip install -r requirements.txt
playwright install chromium            # only needed for the UI tests

python -m pytest tests/unit tests/services   # fast, no browser or API key
streamlit run dashboard.py                    # the dashboard
```

To see impact selection:

1. Edit any `test_TCxx_*` function in `tests/services/test_bank_services.py`.
2. In the dashboard, click **Generate Impact Plan**, then **Run Impacted TCs**.

Or from the command line:

```bash
python scripts/llm_tests_change_selector.py   # writes artifacts/selected_tests_plan.json
python scripts/run_selected_tests.py          # runs the selected tests
```

For the LLM selector, put `OPENAI_API_KEY` (and optionally `OPENAI_MODEL`) in a `.env` file, then run:

```bash
python scripts/generate_test_catalog.py
python scripts/llm_test_selector.py --base-ref main --target-ref my-branch
```

## Limitations

This is a proof of concept, not a product:

- **Dependencies are declared by hand** in the registry. A real system would derive them from code coverage or call graphs.
- **Impact detection maps changes inside test functions.** Changes to application code use file-name rules or the LLM path, which are coarser.
- **The LLM selector hasn't been measured.** There's no labelled set yet comparing its picks with the tests that actually failed.
- **The backend is fake**, an in-memory stand-in for real services.

## What I'd build next

1. Derive the dependency graph from coverage data instead of declaring it.
2. Build a labelled set of (change → tests that should run) and measure precision and recall for both engines.
3. Feed historical failure data into the risk score.
4. Run selection as a CI step on pull requests, and post the plan as a PR comment.

---

MIT licensed · Upahar Bhaddra · [GitHub](https://github.com/ubhadra)
