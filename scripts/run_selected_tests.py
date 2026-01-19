import json
import subprocess
import sys
from pathlib import Path

# Windows-safe stdout
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

PLAN = Path("artifacts/selected_tests_plan.json")


def main():
    if not PLAN.exists():
        print("Plan not found. Generate Impact Plan first.")
        return 1

    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    nodeids = plan.get("selected_nodeids", [])

    if not nodeids:
        print("No nodeids selected. Impact plan might be empty.")
        print("Tip: Make sure Git diff detects TCxx. Then click Generate Impact Plan again.")
        return 1

    cmd = [sys.executable, "-m", "pytest", "-v", "-s"] + nodeids

    print("\nRunning selected nodeids:")
    for n in nodeids:
        print(" -", n)

    return subprocess.run(cmd).returncode


if __name__ == "__main__":
    raise SystemExit(main())
