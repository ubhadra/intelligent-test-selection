import subprocess
import json
from pathlib import Path

OUT_PATH = Path("artifacts/git_changes.json")
OUT_PATH.parent.mkdir(exist_ok=True)

def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True).stdout.strip()

def get_working_tree_changes():
    """
    Returns changed files in working directory (not committed)
    - M = modified
    - A = added
    - D = deleted
    - R = renamed
    """
    out = run(["git", "status", "--porcelain"])
    changes = []

    for line in out.splitlines():
        if not line.strip():
            continue
        status = line[:2].strip()
        path = line[3:].strip()
        changes.append({"status": status, "path": path})

    return changes

def get_changed_files_only(changes):
    return sorted(list({c["path"] for c in changes}))

def main():
    changes = get_working_tree_changes()
    changed_files = get_changed_files_only(changes)

    payload = {
        "changed_files": changed_files,
        "detailed": changes
    }

    OUT_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    print("✅ Real-time Git Changes Captured")
    if not changes:
        print("No changes detected ✅ (clean working tree)")
        return

    for c in changes:
        print(f"{c['status']:>2}  {c['path']}")

if __name__ == "__main__":
    main()
