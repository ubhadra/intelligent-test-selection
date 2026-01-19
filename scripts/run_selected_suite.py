import json
import subprocess
from pathlib import Path

PLAN_PATH = Path("artifacts/selected_plan.json")

def main():
    if not PLAN_PATH.exists():
        raise FileNotFoundError("Run python scripts/llm_regression_selector.py first")

    data = json.loads(PLAN_PATH.read_text(encoding="utf-8"))
    markers = data.get("recommended_markers", ["smoke"])

    # pick best suite
    suite = "smoke"
    if "full_regression" in markers:
        suite = "full_regression"
    elif "regression" in markers:
        suite = "regression"
    elif "smoke" in markers:
        suite = "smoke"

    cmd = ["python", "-m", "pytest", "-v", "-s", "-m", suite]
    print("\n✅ Running Selected Suite:", suite)
    print("▶", " ".join(cmd), "\n")

    raise SystemExit(subprocess.run(cmd).returncode)

if __name__ == "__main__":
    main()
