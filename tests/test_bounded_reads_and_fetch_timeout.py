import ast
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY_TARGETS = [
    "src/extensions/addons.py",
    "src/extensions/manager.py",
    "src/runtimes/bds.py",
    "src/runtimes/endstone.py",
    "src/updates.py",
]
JS_TARGET = ROOT / "public/minecraft-ui/js/minecraft-ui.js"
JS_FETCH_FUNCTIONS = [
    "fetchWithRetry",
    "sendControlCommand",
    "sendCommand",
    "createBackup",
    "restoreBackup",
]


def _extract_js_function(src: str, name: str) -> str:
    match = re.search(rf"async\s+function\s+{re.escape(name)}\s*\([^)]*\)\s*\{{", src)
    if not match:
        raise AssertionError(f"Function {name} not found in {JS_TARGET}")
    start = match.start()
    brace_start = match.end() - 1
    depth = 0
    for idx in range(brace_start, len(src)):
        ch = src[idx]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return src[start : idx + 1]
    raise AssertionError(f"Unclosed brace for function {name}")


class BoundedReadsAndFetchTimeoutTest(unittest.TestCase):
    def test_target_python_files_have_no_unbounded_read_text_or_bytes(self):
        hits = []
        for rel in PY_TARGETS:
            p = ROOT / rel
            src = p.read_text(encoding="utf-8")
            tree = ast.parse(src, filename=rel)
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                    if node.func.attr in ("read_text", "read_bytes"):
                        hits.append(f"{rel}:{node.lineno}:{node.func.attr}")
        self.assertEqual(hits, [], f"Unbounded read_text/read_bytes found: {hits}")

    def test_minecraft_ui_fetch_has_abort_controller_timeout(self):
        src = JS_TARGET.read_text(encoding="utf-8")
        fetch_count = len(re.findall(r"\bfetch\s*\(", src))
        self.assertEqual(fetch_count, len(JS_FETCH_FUNCTIONS))
        for fn in JS_FETCH_FUNCTIONS:
            body = _extract_js_function(src, fn)
            with self.subTest(function=fn):
                self.assertIn("new AbortController()", body)
                self.assertIn("30000", body)
                self.assertIn("signal: controller.signal", body)
                self.assertIn("finally", body)
                self.assertIn("clearTimeout(timer)", body)
                self.assertTrue(
                    "await response.json()" in body or "await response.text()" in body,
                    f"{fn} does not consume response body inside timeout scope",
                )


if __name__ == "__main__":
    unittest.main()
