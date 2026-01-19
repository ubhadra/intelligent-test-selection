import re
import json
import sys
import subprocess
from pathlib import Path

from src.core.test_registry import (
    build_reverse_dependency_map,
    tcid_to_nodeid,
    tcid_to_name,
)

# -----------------------------
# Windows-safe stdout encoding
# -----------------------------
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ART = Path("artifacts")
ART.mkdir(exist_ok=True)

OUT_PATH = ART / "selected_tests_plan.json"


# -----------------------------
# Helpers
# -----------------------------
def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    return (p.stdout or "") + "\n" + (p.stderr or "")


def is_git_repo():
    out = run(["git", "rev-parse", "--is-inside-work-tree"])
    return "true" in out.strip().lower()


def get_tests_diff_function_context():
    """
    IMPORTANT FIX:
    - DO NOT use -W (it brings full file + causes TC05 false match)
    - Use --function-context so each changed hunk tells which function changed
    - Use --unified=0 so only real changed hunks are present
    - Check both unstaged + staged
    """
    unstaged = run(["git", "diff", "--unified=0", "--function-context", "--", "tests"])
    staged = run(["git", "diff", "--cached", "--unified=0", "--function-context", "--", "tests"])
    return (unstaged + "\n" + staged).strip()


def extract_changed_tc_ids_from_function_hunks(diff_text: str):
    """
    Detect ONLY the TC IDs that actually changed.
    We parse '@@ ... @@ <function signature>' lines.

    This avoids false positives like TC05 appearing just because it's present
    in the same file.
    """
    changed = set()

    for line in diff_text.splitlines():
        # Example hunk header:
        # @@ -12,0 +13,2 @@ def test_TC06_Payments_CreatePaymentInitiation(backend, token):
        if line.startswith("@@"):
            # Everything after the second @@ is function context
            parts = line.split("@@")
            if len(parts) >= 3:
                ctx = parts[-1].strip()

                # Try to find TCxx from function name
                m = re.search(r"(TC\d{2})", ctx)
                if m:
                    changed.add(m.group(1))

    return sorted(changed)


def expand_impacted_tests(changed_tc_ids):
    """
    Dependency fanout using reverse dependency map.
    If TC06 changes -> include all tests that depend on TC06.
    """
    dependents = build_reverse_dependency_map()
    impacted = set(changed_tc_ids)
    queue = list(changed_tc_ids)

    while queue:
        tc = queue.pop(0)
        for child in dependents.get(tc, []):
            if child not in impacted:
                impacted.add(child)
                queue.append(child)

    return sorted(impacted)


def build_nodeids(tc_ids):
    nodeids = []
    for tc in tc_ids:
        nid = tcid_to_nodeid(tc)
        if nid:
            nodeids.append(nid)
    return nodeids


def write_empty_plan(reason: str):
    payload = {
        "engine": "n/a",
        "risk": "low",
        "reason": reason,
        "changed_tc_ids": [],
        "impacted_tc_ids": [],
        "selected_tc_ids": [],
        "selected_test_names": [],
        "selected_nodeids": [],
    }
    OUT_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def main():
    if not is_git_repo():
        write_empty_plan("Not a Git repository. No change detection possible.")
        print("Not a git repo")
        return 0

    diff_text = get_tests_diff_function_context()

    if not diff_text.strip():
        write_empty_plan("No changes detected inside tests/ folder.")
        print("No test changes detected")
        return 0

    changed = extract_changed_tc_ids_from_function_hunks(diff_text)

    # If diff exists but function context didn't detect TCxx
    if not changed:
        write_empty_plan(
            "Tests changed but no TCxx detected in function-context hunks. "
            "Make a change inside a test_TCxx function and save."
        )
        print("Tests changed but no TC IDs detected")
        return 0

    impacted = expand_impacted_tests(changed)

    # POC: run all impacted (safe enterprise)
    selected = impacted

    payload = {
        "engine": "rule_based_function_context",
        "risk": "medium" if len(selected) > 1 else "low",
        "reason": "Selected impacted tests based on dependency fanout from changed TC functions.",
        "changed_tc_ids": changed,
        "impacted_tc_ids": impacted,
        "selected_tc_ids": selected,
        "selected_test_names": [tcid_to_name(t) for t in selected],
        "selected_nodeids": build_nodeids(selected),
    }

    OUT_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    print("Impact plan created")
    print("Changed:", changed)
    print("Impacted:", impacted)
    print("Selected:", selected)
    print("Saved plan:", OUT_PATH.as_posix())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
