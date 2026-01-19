import ast
import json
from pathlib import Path

TEST_ROOT = Path("tests")
OUT_PATH = Path("artifacts/test_catalog.json")

def extract_marker_name(dec):
    """
    Handles:
      @pytest.mark.smoke
      @pytest.mark.smoke()
    """
    # @pytest.mark.smoke
    if isinstance(dec, ast.Attribute):
        if isinstance(dec.value, ast.Attribute) and isinstance(dec.value.value, ast.Name):
            if dec.value.value.id == "pytest" and dec.value.attr == "mark":
                return dec.attr

    # @pytest.mark.smoke()
    if isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute):
        return extract_marker_name(dec.func)

    return None

def extract_module_level_markers(tree):
    """
    Reads: pytestmark = [pytest.mark.regression, pytest.mark.full_regression]
    """
    markers = []
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "pytestmark":
                    if isinstance(node.value, (ast.List, ast.Tuple)):
                        for elt in node.value.elts:
                            m = extract_marker_name(elt)
                            if m:
                                markers.append(m)
    return markers

def parse_tests(py_file: Path):
    src = py_file.read_text(encoding="utf-8")
    tree = ast.parse(src)

    module_markers = extract_module_level_markers(tree)

    items = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
            fn_markers = []
            for dec in node.decorator_list:
                m = extract_marker_name(dec)
                if m:
                    fn_markers.append(m)

            all_markers = sorted(list(set(module_markers + fn_markers)))
            nodeid = f"{str(py_file).replace('\\', '/')}::{node.name}"

            items.append({
                "nodeid": nodeid,
                "file": str(py_file).replace("\\", "/"),
                "test_name": node.name,
                "markers": all_markers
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
