import os
import json
import argparse
import subprocess
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

ART = Path("artifacts")
ART.mkdir(exist_ok=True)

CATALOG_PATH = ART / "test_catalog.json"
OUT_PATH = ART / "selected_tests_plan.json"


# -------------------------
# Helpers
# -------------------------
def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True).stdout.strip()


def truncate(text: str, max_chars: int = 4500) -> str:
    if not text:
        return ""
    return text if len(text) <= max_chars else text[:max_chars] + "\n...\n(TRUNCATED)"


def safe_json_load(text: str):
    """
    Handles model output even if it wraps JSON in markdown.
    """
    if not text:
        return None

    text = text.strip()
    try:
        return json.loads(text)
    except Exception:
        pass

    if "```" in text:
        cleaned = text.replace("```json", "").replace("```", "").strip()
        try:
            return json.loads(cleaned)
        except Exception:
            pass

    try:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1:
            return json.loads(text[start : end + 1])
    except Exception:
        pass

    return None


# -------------------------
# Git Diff Collectors
# -------------------------
def get_local_diff_data():
    changed_files = run(["git", "diff", "--name-only"]).splitlines()
    stat = run(["git", "diff", "--stat"])
    patch = run(["git", "diff", "--unified=1"])
    return {
        "mode": "local",
        "compare": "Working Tree",
        "changed_files": [x for x in changed_files if x.strip()],
        "diff_stat": stat,
        "diff_patch_snippet": truncate(patch),
    }


def get_branch_compare_data(base_ref: str, target_ref: str):
    compare_range = f"{base_ref}..{target_ref}"
    changed_files = run(["git", "diff", "--name-only", compare_range]).splitlines()
    stat = run(["git", "diff", "--stat", compare_range])
    patch = run(["git", "diff", "--unified=1", compare_range])
    return {
        "mode": "branch_compare",
        "compare": compare_range,
        "changed_files": [x for x in changed_files if x.strip()],
        "diff_stat": stat,
        "diff_patch_snippet": truncate(patch),
    }


# -------------------------
# Mapping logic (Enterprise Safe)
# -------------------------
def impacted_markers_from_changes(changed_files):
    """
    Converts changed files into impacted areas.
    We ALWAYS include smoke as safety gate.
    """
    joined = " ".join(changed_files).lower()
    impacted = {"smoke"}

    # Framework/config => full regression
    if any(x in joined for x in ["conftest.py", "config.py", "pytest.ini", "requirements", "requirement.txt"]):
        impacted.add("full_regression")

    # Core flows
    if "login" in joined or "login_page.py" in joined:
        impacted.add("login")

    if "inventory_page.py" in joined or "inventory" in joined:
        impacted.update(["cart", "sorting"])

    if "cart_page.py" in joined or "cart" in joined:
        impacted.add("cart")

    if "checkout_page.py" in joined or "checkout" in joined:
        impacted.add("checkout")

    return sorted(list(impacted))


def filter_tests_by_markers(catalog, markers):
    mset = set(markers)
    selected = []
    for t in catalog:
        t_markers = set(t.get("markers", []))
        if t_markers.intersection(mset):
            selected.append(t["nodeid"])
    return selected


def rule_based_nodeid_plan(catalog, changed_files, diff_stat_text=""):
    """
    Safe fallback selection (without LLM).
    """
    impacted = impacted_markers_from_changes(changed_files)

    # If full regression impacted => run all tests
    if "full_regression" in impacted:
        all_nodeids = [t["nodeid"] for t in catalog]
        return {
            "selected_nodeids": all_nodeids,
            "risk": "high",
            "reason": "Framework/config change detected → running ALL tests."
        }

    # If core flow markers impacted => pick matching tests
    selected = filter_tests_by_markers(catalog, impacted)

    # If nothing selected, fallback to smoke
    if not selected:
        selected = filter_tests_by_markers(catalog, ["smoke"])

    # Determine risk
    risk = "low"
    if any(x in impacted for x in ["checkout", "cart", "sorting"]):
        risk = "medium"

    # Large change set => increase safety
    if len(changed_files) >= 15 or diff_stat_text.count("\n") >= 15:
        risk = "high"
        selected = [t["nodeid"] for t in catalog]

    return {
        "selected_nodeids": sorted(list(set(selected))),
        "risk": risk,
        "reason": f"Selected tests by impacted markers: {impacted}"
    }


# -------------------------
# Main
# -------------------------
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-ref", type=str, default="")
    parser.add_argument("--target-ref", type=str, default="")
    args = parser.parse_args()

    if not CATALOG_PATH.exists():
        raise FileNotFoundError("Missing artifacts/test_catalog.json. Run generate_test_catalog.py first.")

    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))

    # Collect git diff data
    if args.base_ref and args.target_ref:
        diff_data = get_branch_compare_data(args.base_ref, args.target_ref)
    else:
        diff_data = get_local_diff_data()

    changed_files = diff_data["changed_files"]
    diff_stat = diff_data["diff_stat"]
    diff_patch = diff_data["diff_patch_snippet"]

    # If no changes → smoke only
    if not changed_files:
        smoke_tests = filter_tests_by_markers(catalog, ["smoke"])
        payload = {
            "engine": "rule_based",
            "mode": diff_data["mode"],
            "compare": diff_data["compare"],
            "changed_files": changed_files,
            "selected_nodeids": smoke_tests,
            "risk": "low",
            "reason": "No changes detected → smoke gate only."
        }
        OUT_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print("✅ No changes → Smoke selected")
        return

    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()

    # If no API key → rule-based plan
    if not api_key:
        rb = rule_based_nodeid_plan(catalog, changed_files, diff_stat)
        payload = {
            "engine": "rule_based",
            "mode": diff_data["mode"],
            "compare": diff_data["compare"],
            "changed_files": changed_files,
            "selected_nodeids": rb["selected_nodeids"],
            "risk": rb["risk"],
            "reason": rb["reason"],
        }
        OUT_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print("✅ NodeID plan generated (rule-based)")
        return

    # LLM NodeID Selection
    from openai import OpenAI
    client = OpenAI(api_key=api_key)

    # Compact catalog for LLM
    compact_catalog = [
        {
            "nodeid": t["nodeid"],
            "markers": t.get("markers", [])
        }
        for t in catalog
    ]

    prompt = f"""
You are a Release Regression Impact Analyzer for a Banking Payments UI.

You must return ONLY valid JSON in this schema:
{{
  "selected_nodeids": ["<pytest nodeid>", "..."],
  "risk": "low|medium|high",
  "reason": "short and clear"
}}

Rules:
- ALWAYS include smoke tests as gate (nodeids with marker "smoke")
- If checkout/cart/inventory/sorting changes → include related tests
- If framework/config change → include ALL tests
- If too many files changed (>=15) → include ALL tests
- Choose minimal set but safe for banking release

Changed files:
{changed_files}

Diff stat:
{diff_stat}

Diff snippet:
{diff_patch}

Available tests catalog (nodeid + markers):
{json.dumps(compact_catalog, indent=2)}
"""

    completion = client.chat.completions.create(
        model=model,
        temperature=0,
        messages=[
            {"role": "system", "content": "Return ONLY JSON. No markdown. No extra text."},
            {"role": "user", "content": prompt},
        ],
    )

    raw = completion.choices[0].message.content
    parsed = safe_json_load(raw)

    # fallback if model output invalid
    if not parsed or "selected_nodeids" not in parsed:
        rb = rule_based_nodeid_plan(catalog, changed_files, diff_stat)
        parsed = {
            "selected_nodeids": rb["selected_nodeids"],
            "risk": rb["risk"],
            "reason": "Fallback to rule-based due to invalid model output."
        }

    # Ensure smoke gate always included
    smoke_tests = set(filter_tests_by_markers(catalog, ["smoke"]))
    final_tests = sorted(list(set(parsed["selected_nodeids"]) | smoke_tests))

    payload = {
        "engine": "llm_nodeid_selector",
        "model": model,
        "mode": diff_data["mode"],
        "compare": diff_data["compare"],
        "changed_files": changed_files,
        "selected_nodeids": final_tests,
        "risk": parsed.get("risk", "low"),
        "reason": parsed.get("reason", ""),
        "raw_model_output": raw
    }

    OUT_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    print("✅ NodeID plan generated (LLM)")
    print("Selected Tests:", len(final_tests))


if __name__ == "__main__":
    main()
