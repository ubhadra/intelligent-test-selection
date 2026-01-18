import json
import argparse
from pathlib import Path

CATALOG_PATH = Path("artifacts/test_catalog.json")
OUT_PATH = Path("artifacts/selected_tests.json")

# ✅ Map changed files → impacted areas
def map_changes_to_markers(changed_files):
    impacted = set()

    for f in changed_files:
        lf = f.lower()

        if "login_page.py" in lf:
            impacted.add("login")

        if "inventory_page.py" in lf:
            impacted.add("cart")
            impacted.add("sorting")

        if "cart_page.py" in lf:
            impacted.add("cart")

        if "checkout_page.py" in lf:
            impacted.add("checkout")

        # If framework changed, run regression
        if "conftest.py" in lf or "config.py" in lf:
            impacted.add("regression")

    return sorted(list(impacted)) or ["regression"]

def select_tests(impacted_markers):
    """
    For demo purpose:
    - always include smoke
    - include impacted marker suite
    """
    selected_markers = set(impacted_markers)

    # Always include smoke for safety
    selected_markers.add("smoke")

    # If regression impacted, run full regression
    if "regression" in selected_markers:
        selected_markers.add("regression")

    return sorted(list(selected_markers))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--changed-files", nargs="*", default=[])
    args = parser.parse_args()

    if not CATALOG_PATH.exists():
        raise FileNotFoundError("Run python scripts/generate_test_catalog.py first")

    changed_files = args.changed_files or ["src/ui/pages/inventory_page.py"]

    impacted = map_changes_to_markers(changed_files)
    marker_plan = select_tests(impacted)

    OUT_PATH.write_text(json.dumps({
        "changed_files": changed_files,
        "impacted_areas": impacted,
        "recommended_pytest_markers": marker_plan
    }, indent=2), encoding="utf-8")

    print("✅ Selection written:", OUT_PATH)
    print("Recommended markers:", marker_plan)

if __name__ == "__main__":
    main()
