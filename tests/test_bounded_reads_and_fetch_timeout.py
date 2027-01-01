import ast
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
        self.assertIn("AbortController", src)
        self.assertIn("clearTimeout", src)
        self.assertIn("signal: controller.signal", src)
        self.assertIn("finally", src)


if __name__ == "__main__":
    unittest.main()
