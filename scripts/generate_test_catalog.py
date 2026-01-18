import ast
import json
from pathlib import Path

TEST_ROOT = Path("tests")
OUT_PATH = Path("artifacts/test_catalog.json")

def infer_features(file_path: str):
    f = file_path.lower()
    feats = []
    if "test_saucedemo_ui.py" in f:
        feats.append("payment-ui")
    return feats or ["unknown"]

def parse_tests(py_file: Path):
    src = py_file.read_text(encoding="utf-8")
    tree = ast.parse(src)

    items = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
            nodeid = f"{str(py_file).replace('\\', '/')}::{node.name}"
            items.append({
                "nodeid": nodeid,
                "file": str(py_file).replace("\\", "/"),
                "test_name": node.name,
                "features": infer_features(str(py_file))
            })
    return items

def main():
    all_items = []
    for f in TEST_ROOT.rglob("test_*.py"):
        all_items.extend(parse_tests(f))

    OUT_PATH.parent.mkdir(exist_ok=True)
    OUT_PATH.write_text(json.dumps(all_items, indent=2), encoding="utf-8")
    print(f"✅ Test catalog generated: {OUT_PATH}")
    print(f"✅ Total tests: {len(all_items)}")

if __name__ == "__main__":
    main()
