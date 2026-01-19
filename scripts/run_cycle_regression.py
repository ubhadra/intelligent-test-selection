import subprocess
import json
from pathlib import Path

GIT_PATH = Path("artifacts/git_changes.json")

def run(cmd):
    print("\n▶ Running:", " ".join(cmd))
    p = subprocess.run(cmd)
    return p.returncode

def decide_suite(changed_files):
    """
    Enterprise decision logic (simple but client-ready):
    - If core framework changed -> full_regression
    - If checkout/cart changed -> regression
    - Otherwise -> smoke
    """
    changed = " ".join(changed_files).lower()

    if "conftest.py" in changed or "config.py" in changed:
        return "full_regression"

    if "checkout" in changed or "cart" in changed or "inventory_page.py" in changed:
        return "regression"

    if "login" in changed:
        return "smoke"

    # safe fallback
    return "smoke"

def main():
    if not GIT_PATH.exists():
        print("❌ git_changes.json not found. Run python scripts/git_changes_collector.py first.")
        return

    data = json.loads(GIT_PATH.read_text(encoding="utf-8"))
    changed_files = data.get("changed_files", [])

    if not changed_files:
        print("✅ No code changes. Running SMOKE as safety gate.")
        suite = "smoke"
    else:
        suite = decide_suite(changed_files)

    print("\n✅ Selected Suite:", suite)

    # Run selected suite
    rc = run(["python", "-m", "pytest", "-v", "-s", "-m", suite])
    exit(rc)

if __name__ == "__main__":
    main()
