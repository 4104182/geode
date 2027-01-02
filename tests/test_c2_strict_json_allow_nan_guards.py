import ast
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
IGNORED_DIRS = {".git", "__pycache__", ".venv", "venv", "node_modules", "build", "dist", ".pytest_cache"}


def _iter_prod_files(root: Path = REPO_ROOT):
    for path in sorted(root.rglob("*.py")):
        rel_parts = path.relative_to(root).parts
        if any(part in IGNORED_DIRS for part in rel_parts):
            continue
        if "tests" in rel_parts or "test" in rel_parts or path.name.startswith("test_"):
            continue
        yield path


def _collect_json_dump_targets(tree: ast.AST) -> tuple[set[str], set[str]]:
    json_modules = {"json"}
    dump_funcs: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "json":
                    json_modules.add(alias.asname or alias.name)
        elif isinstance(node, ast.ImportFrom) and node.module == "json" and node.level == 0:
            for alias in node.names:
                if alias.name in ("dump", "dumps"):
                    dump_funcs.add(alias.asname or alias.name)
    return json_modules, dump_funcs


def _call_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parts = [node.attr]
        cur = node.value
        while isinstance(cur, ast.Attribute):
            parts.append(cur.attr)
            cur = cur.value
        if isinstance(cur, ast.Name):
            parts.append(cur.id)
        return ".".join(reversed(parts))
    return ""


def _find_violations(root: Path = REPO_ROOT) -> tuple[list[Path], list[str]]:
    files = list(_iter_prod_files(root))
    violations: list[str] = []
    for path in files:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        json_modules, dump_funcs = _collect_json_dump_targets(tree)
        targets = dump_funcs | {f"{mod}.{fn}" for mod in json_modules for fn in ("dump", "dumps")}
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            name = _call_name(node.func)
            if name not in targets:
                continue
            kws = {k.arg: k.value for k in node.keywords if k.arg is not None}
            val = kws.get("allow_nan")
            if not (isinstance(val, ast.Constant) and val.value is False):
                rel = path.relative_to(root)
                violations.append(f"{rel}:{node.lineno}: {name}")
    return files, violations


class StrictJsonAllowNanTests(unittest.TestCase):
    def test_all_prod_files_disallow_nan(self):
        files, violations = _find_violations(REPO_ROOT)
        self.assertGreater(len(files), 0)
        self.assertEqual(violations, [], f"Missing allow_nan=False: {violations}")

    def test_detects_aliases_and_skips_ignored_dirs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app.py").write_text(
                "import json as j\n"
                "from json import dump, dumps as jd\n"
                "j.dumps({'a': 1})\n"
                "jd({'b': 2})\n"
                "dump({'c': 3}, None)\n"
                "j.dumps({'ok': True}, allow_nan=False)\n"
                "jd({'ok': True}, allow_nan=False)\n",
                encoding="utf-8",
            )
            venv_file = root / ".venv" / "pkg" / "third_party.py"
            venv_file.parent.mkdir(parents=True)
            venv_file.write_text("import json\njson.dumps({'x': 1})\n", encoding="utf-8")

            _, violations = _find_violations(root)
            self.assertEqual(
                violations,
                [
                    "app.py:3: j.dumps",
                    "app.py:4: jd",
                    "app.py:5: dump",
                ],
            )


if __name__ == "__main__":
    unittest.main()
