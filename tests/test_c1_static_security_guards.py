"""Permanent AST static security guards from C1 audit."""
import ast
import pathlib
import tempfile
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
IGNORED_DIRS = {".git", "__pycache__", ".venv", "venv", "archive", "tests", "node_modules", "build", "dist", ".pytest_cache"}


def _iter_active_py_files(root: pathlib.Path = REPO_ROOT):
    for path in sorted(root.rglob("*.py")):
        rel = path.relative_to(root)
        if any(part in IGNORED_DIRS for part in rel.parts):
            continue
        if rel.name.startswith("test_"):
            continue
        yield path, rel


def _dotted_name(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        prefix = _dotted_name(node.value)
        return f"{prefix}.{node.attr}" if prefix else node.attr
    return ""


def _collect_import_aliases(tree):
    aliases = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                aliases[alias.asname or alias.name] = alias.name
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            for alias in node.names:
                if alias.name == "*":
                    continue
                aliases[alias.asname or alias.name] = f"{node.module}.{alias.name}"
    return aliases


def _resolve_name(node, aliases):
    raw = _dotted_name(node)
    if not raw:
        return ""
    head, sep, rest = raw.partition(".")
    if head in aliases:
        return f"{aliases[head]}{sep}{rest}"
    return raw


def _has_non_none_kw(call, name):
    kw = next((k for k in call.keywords if k.arg == name), None)
    if kw is None:
        return False
    return not (isinstance(kw.value, ast.Constant) and kw.value.value is None)


def _kw_is_true(call, name):
    return any(
        kw.arg == name and isinstance(kw.value, ast.Constant) and kw.value.value is True
        for kw in call.keywords
    )


def _scan_active_py_files(root: pathlib.Path = REPO_ROOT):
    active = list(_iter_active_py_files(root))
    json_missing = []
    subp_missing = []
    http_missing = []
    unsafe_hits = []

    for path, rel in active:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(rel))
        aliases = _collect_import_aliases(tree)
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            name = _resolve_name(node.func, aliases)

            if name in {"json.loads", "json.load"} and not _has_non_none_kw(node, "parse_constant"):
                json_missing.append(f"{rel}:{node.lineno} {name}")

            if name in {"subprocess.run", "subprocess.check_output", "subprocess.check_call", "subprocess.call"}:
                if not _has_non_none_kw(node, "timeout"):
                    subp_missing.append(f"{rel}:{node.lineno} {name}")

            if name in {"urllib.request.urlopen", "urlopen"} or (
                name.startswith("requests.")
                and name.split(".")[-1] in {"get", "post", "put", "delete", "patch", "head", "request"}
            ):
                if not _has_non_none_kw(node, "timeout"):
                    http_missing.append(f"{rel}:{node.lineno} {name}")

            if name in {"eval", "exec", "pickle.load", "pickle.loads", "marshal.load", "marshal.loads", "yaml.unsafe_load", "os.system"}:
                unsafe_hits.append(f"{rel}:{node.lineno} {name}")
            elif name == "yaml.load":
                loader_kw = next((kw for kw in node.keywords if kw.arg == "Loader"), None)
                loader_name = _resolve_name(loader_kw.value, aliases) if loader_kw else ""
                if "SafeLoader" not in loader_name:
                    unsafe_hits.append(f"{rel}:{node.lineno} {name}")
            elif name.startswith("subprocess.") and _kw_is_true(node, "shell"):
                unsafe_hits.append(f"{rel}:{node.lineno} {name}(shell=True)")

    return active, json_missing, subp_missing, http_missing, unsafe_hits


class TestC1StaticSecurityGuards(unittest.TestCase):
    def test_active_non_test_py_files_pass_ast_guards(self):
        active, json_missing, subp_missing, http_missing, unsafe_hits = _scan_active_py_files(REPO_ROOT)
        self.assertGreater(len(active), 0)
        self.assertEqual(json_missing, [], f"json load(s) without parse_constant: {json_missing}")
        self.assertEqual(subp_missing, [], f"subprocess calls without timeout=: {subp_missing}")
        self.assertEqual(http_missing, [], f"HTTP calls without timeout=: {http_missing}")
        self.assertEqual(unsafe_hits, [], f"unsafe calls detected: {unsafe_hits}")

    def test_resolves_aliases_and_rejects_none_kwargs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "app.py").write_text(
                "import json\n"
                "from json import loads as jl\n"
                "import subprocess as sp\n"
                "from urllib.request import urlopen\n"
                "json.loads('{}', parse_constant=None)\n"
                "jl('{}')\n"
                "sp.run(['echo', 'hi'], timeout=None)\n"
                "urlopen('https://example.com', timeout=None)\n",
                encoding="utf-8",
            )
            _, json_missing, subp_missing, http_missing, unsafe_hits = _scan_active_py_files(root)
            self.assertEqual(json_missing, ["app.py:5 json.loads", "app.py:6 json.loads"])
            self.assertEqual(subp_missing, ["app.py:7 subprocess.run"])
            self.assertEqual(http_missing, ["app.py:8 urllib.request.urlopen"])
            self.assertEqual(unsafe_hits, [])


if __name__ == "__main__":
    unittest.main()
