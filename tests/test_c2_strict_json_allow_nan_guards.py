import ast
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def _iter_prod_files():
    for path in sorted(REPO_ROOT.rglob("*.py")):
        rel_parts = path.relative_to(REPO_ROOT).parts
        if ".git" in rel_parts or "__pycache__" in rel_parts:
            continue
        if "tests" in rel_parts or "test" in rel_parts or path.name.startswith("test_"):
            continue
        yield path


class StrictJsonAllowNanTests(unittest.TestCase):
    def test_all_prod_files_disallow_nan(self):
        violations = []
        files = list(_iter_prod_files())
        self.assertGreater(len(files), 0)
        for path in files:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if (
                    isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and isinstance(node.func.value, ast.Name)
                    and node.func.value.id == "json"
                    and node.func.attr in ("dump", "dumps")
                ):
                    kws = {k.arg: k.value for k in node.keywords if k.arg is not None}
                    if "allow_nan" not in kws or not (
                        isinstance(kws["allow_nan"], ast.Constant) and kws["allow_nan"].value is False
                    ):
                        rel = path.relative_to(REPO_ROOT)
                        violations.append(f"{rel}:{node.lineno}: json.{node.func.attr}")
        self.assertEqual(violations, [], f"Missing allow_nan=False: {violations}")


if __name__ == "__main__":
    unittest.main()
