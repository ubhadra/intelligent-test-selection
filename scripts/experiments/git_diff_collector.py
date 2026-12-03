import subprocess
import json
from pathlib import Path

OUT_PATH = Path("artifacts/git_diff.json")
OUT_PATH.parent.mkdir(parents=True, exist_ok=True)

def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True).stdout.strip()

def git_porcelain():
    # shows M/A/D/?? etc
    return run(["git", "status", "--porcelain"])

def git_diff_name_only():
    return run(["git", "diff", "--name-only"])

def git_diff_stat():
    return run(["git", "diff", "--stat"])

def git_diff_patch(max_chars=4000):
    # unified=1 gives compact patch, good for LLM prompt
    patch = run(["git", "diff", "--unified=1"])
    if len(patch) > max_chars:
        patch = patch[:max_chars] + "\n...\n(TRUNCATED)"
    return patch

def parse_porcelain(porcelain_text):
    changes = []
    for line in porcelain_text.splitlines():
        if not line.strip():
            continue
        status = line[:2].strip()
        path = line[3:].strip()
        changes.append({"status": status, "path": path})
    return changes

def main():
    porcelain = git_porcelain()
    changes = parse_porcelain(porcelain)

    changed_files = sorted(list({c["path"] for c in changes}))
    diff_name_only = git_diff_name_only().splitlines() if changed_files else []
    diff_stat = git_diff_stat()
    diff_patch = git_diff_patch()

    payload = {
        "changed_files": changed_files,
        "detailed_status": changes,
        "diff_name_only": diff_name_only,
        "diff_stat": diff_stat,
        "diff_patch_snippet": diff_patch
    }

    OUT_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    print("✅ REAL-TIME GIT CHANGE SNAPSHOT")
    print("-" * 70)

    if not changes:
        print("Working tree clean ✅ (no changes)")
        return

    print("Changed files:")
    for c in changes:
        print(f"{c['status']:>2}  {c['path']}")

    print("\nDiff Stat:")
    print(diff_stat if diff_stat else "(No diff stat)")

if __name__ == "__main__":
    main()
