import re
import json
import sys
import subprocess
from pathlib import Path

from src.core.test_registry import (
    build_reverse_dependency_map,
    tcid_to_name,
    test_catalog_dict,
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


def get_tests_diff_unified0():
    """
    BEST FOR DEMO (accurate TC detection):
    - unified=0 ensures only real changes appear (no extra context)
    - We parse changed line numbers and map them back to the nearest test function
    - Includes both staged + unstaged changes
    """
    unstaged = run(["git", "diff", "--unified=0", "--", "tests"])
    staged = run(["git", "diff", "--cached", "--unified=0", "--", "tests"])
    return (unstaged + "\n" + staged).strip()


def find_tc_for_line(file_path: str, line_no: int):
    """
    Given a file + line number, detect which TC function contains the change.
    We scan upward to find nearest:
      def test_TC06_...
    """
    try:
        p = Path(file_path)
        if not p.exists():
            return None

        lines = p.read_text(encoding="utf-8", errors="ignore").splitlines()
        # clamp line_no
        line_no = max(1, min(line_no, len(lines)))

        # scan upwards
        pattern = re.compile(r"def\s+test_(TC\d{2})_")
        for i in range(line_no - 1, -1, -1):
            m = pattern.search(lines[i])
            if m:
                return m.group(1)
        return None
    except Exception:
        return None


def extract_changed_tc_ids(diff_text: str):
    """
    ACCURATE METHOD:
    - Parse @@ hunk headers
    - Use NEW line range start (+x,y) to locate which function changed
    - Map to TC via file scan
    """
    changed = set()
    current_file = None

    # Example hunk:
    # @@ -120,1 +120,1 @@
    hunk_re = re.compile(r"@@\s+\-(\d+)(?:,(\d+))?\s+\+(\d+)(?:,(\d+))?\s+@@")

    for line in diff_text.splitlines():
        line = line.rstrip()

        if line.startswith("+++ b/"):
            # new file path
            current_file = line.replace("+++ b/", "").strip()
            continue

        if line.startswith("diff --git"):
            current_file = None
            continue

        if line.startswith("@@") and current_file:
            m = hunk_re.search(line)
            if not m:
                continue

            new_start = int(m.group(3))
            new_len = int(m.group(4) or "1")

            # if deletion-only hunk, new_len can be 0, use line just above
            line_to_check = new_start if new_len > 0 else max(new_start - 1, 1)

            tc = find_tc_for_line(current_file, line_to_check)
            if tc:
                changed.add(tc)

    return sorted(changed)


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


def build_nodeids_from_catalog(tc_ids):
    """
    Build nodeids from test_catalog_dict(), guaranteed mapping.
    """
    catalog = test_catalog_dict()
    mapping = {t["tc_id"]: t["nodeid"] for t in catalog if t.get("tc_id") and t.get("nodeid")}
    return [mapping[tc] for tc in tc_ids if tc in mapping]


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

    diff_text = get_tests_diff_unified0()

    if not diff_text.strip():
        write_empty_plan("No changes detected inside tests/ folder.")
        print("No test changes detected")
        return 0

    changed = extract_changed_tc_ids(diff_text)

    if not changed:
        write_empty_plan(
            "Tests changed but TCxx was not detected. Make change inside a test_TCxx function and save."
        )
        print("Tests changed but no TC IDs detected")
        return 0

    impacted = expand_impacted_tests(changed)

    # POC selection: all impacted (safe)
    selected = impacted

    payload = {
        "engine": "rule_based_line_mapping",
        "risk": "medium" if len(selected) > 1 else "low",
        "reason": "Selected impacted tests based on dependency fanout from changed test functions.",
        "changed_tc_ids": changed,
        "impacted_tc_ids": impacted,
        "selected_tc_ids": selected,
        "selected_test_names": [tcid_to_name(t) for t in selected],
        "selected_nodeids": build_nodeids_from_catalog(selected),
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
