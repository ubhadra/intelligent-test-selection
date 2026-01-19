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

# Windows-safe stdout
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ART = Path("artifacts")
ART.mkdir(exist_ok=True)
OUT_PATH = ART / "selected_tests_plan.json"


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True).stdout.strip()


def is_git_repo():
    out = run(["git", "rev-parse", "--is-inside-work-tree"])
    return out.strip().lower() == "true"


def get_changed_test_patch():
    """
    Reads BOTH unstaged + staged changes.
    Uses -W to include function context so TCxx appears.
    """
    unstaged = run(["git", "diff", "-W", "--", "tests"])
    staged = run(["git", "diff", "--cached", "-W", "--", "tests"])
    return (unstaged + "\n" + staged).strip()


def extract_changed_tc_ids_from_patch(patch_text: str):
    """
    Detect TCxx from patch text.
    """
    return sorted(set(re.findall(r"TC\d{2}", patch_text)))


def expand_impacted_tests(changed_tc_ids):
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


def main():
    if not is_git_repo():
        payload = {
            "engine": "n/a",
            "risk": "low",
            "reason": "Not a Git repository. No change detection possible.",
            "changed_tc_ids": [],
            "impacted_tc_ids": [],
            "selected_tc_ids": [],
            "selected_test_names": [],
            "selected_nodeids": [],
        }
        OUT_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print("Not a git repo")
        return 0

    patch = get_changed_test_patch()

    if not patch.strip():
        payload = {
            "engine": "n/a",
            "risk": "low",
            "reason": "No test-case changes detected inside tests/ folder.",
            "changed_tc_ids": [],
            "impacted_tc_ids": [],
            "selected_tc_ids": [],
            "selected_test_names": [],
            "selected_nodeids": [],
        }
        OUT_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print("No test changes detected")
        return 0

    changed = extract_changed_tc_ids_from_patch(patch)

    if not changed:
        payload = {
            "engine": "rule_based",
            "risk": "low",
            "reason": "Tests changed, but TCxx not detected in diff. Use -W based detection. Try changing inside a test function again.",
            "changed_tc_ids": [],
            "impacted_tc_ids": [],
            "selected_tc_ids": [],
            "selected_test_names": [],
            "selected_nodeids": [],
        }
        OUT_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print("Tests changed but no TC IDs detected")
        return 0

    impacted = expand_impacted_tests(changed)

    # POC logic: select all impacted
    selected = impacted

    payload = {
        "engine": "rule_based",
        "risk": "medium" if len(selected) > 1 else "low",
        "reason": "Selected impacted tests based on dependency fanout (test-change-only rule).",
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
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
