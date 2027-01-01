import ast
import io
from pathlib import Path
import stat
import tempfile
import unittest
import zipfile

from src.utils.safety import resolve_within, safe_extract_zip


ROOT = Path(__file__).resolve().parent.parent


class SafetyHelpersTest(unittest.TestCase):
    def test_resolve_within_accepts_nested_relative_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "base"
            base.mkdir()
            target = resolve_within(base, "sub/file.txt")
            self.assertEqual(target, (base / "sub" / "file.txt").resolve())

    def test_resolve_within_rejects_traversal_and_absolute(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "base"
            base.mkdir()
            for bad in ["../secret", "a/../../secret", "/etc/passwd", "C:\\Windows\\system32", "a\x00b", ""]:
                with self.subTest(bad=bad):
                    with self.assertRaises(ValueError):
                        resolve_within(base, bad)

    def test_safe_extract_zip_allows_valid_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "out"
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as zf:
                zf.writestr("world/level.dat", b"ok")
            buf.seek(0)
            with zipfile.ZipFile(buf, "r") as zf:
                safe_extract_zip(zf, dest)
            self.assertEqual((dest / "world" / "level.dat").read_bytes(), b"ok")

    def test_safe_extract_zip_rejects_zip_slip_and_symlinks(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "out"
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as zf:
                zf.writestr("../escape.txt", b"boom")
            buf.seek(0)
            with zipfile.ZipFile(buf, "r") as zf:
                with self.assertRaises(ValueError):
                    safe_extract_zip(zf, dest)
            self.assertFalse((Path(tmp) / "escape.txt").exists())

            sym_buf = io.BytesIO()
            with zipfile.ZipFile(sym_buf, "w") as zf:
                info = zipfile.ZipInfo("link")
                info.external_attr = (stat.S_IFLNK | 0o777) << 16
                zf.writestr(info, "/etc/passwd")
            sym_buf.seek(0)
            with zipfile.ZipFile(sym_buf, "r") as zf:
                with self.assertRaises(ValueError):
                    safe_extract_zip(zf, dest)


class StaticAuditRegressionTest(unittest.TestCase):
    def test_no_raw_zip_extractall_in_src(self):
        for path in (ROOT / "src").rglob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                    if node.func.attr == "extractall":
                        # Only tarfile.extractall(..., filter='data') is allowed.
                        has_data_filter = any(
                            kw.arg == "filter"
                            and isinstance(kw.value, ast.Constant)
                            and kw.value.value == "data"
                            for kw in node.keywords
                        )
                        self.assertTrue(
                            has_data_filter,
                            f"Unvalidated extractall in {path.relative_to(ROOT)}:{node.lineno}",
                        )

    def test_no_create_subprocess_shell_in_src(self):
        for path in (ROOT / "src").rglob("*.py"):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn(
                "create_subprocess_shell",
                text,
                f"create_subprocess_shell found in {path.relative_to(ROOT)}",
            )

    def test_controls_log_tail_bounded_and_not_busy_wait(self):
        src = (ROOT / "src/routes/controls.py").read_text(encoding="utf-8")
        self.assertIn("LOG_INITIAL_MAX_BYTES", src)
        self.assertIn("LOG_CHUNK_MAX_BYTES", src)
        self.assertNotIn("await asyncio.sleep(0)", src)
        self.assertIn("request.transport is not None", src)

    def test_loop_propagates_cancelled_error(self):
        src = (ROOT / "src/handlers/loop.py").read_text(encoding="utf-8")
        self.assertIn("except asyncio.CancelledError:", src)
        self.assertIn("raise", src)
        self.assertNotIn("self.__loops[name].task.cancel()", src)

    def test_server_tellraw_uses_json_dumps_and_rejects_newlines(self):
        src = (ROOT / "src/server.py").read_text(encoding="utf-8")
        self.assertIn("json.dumps(", src)
        self.assertIn("allow_nan=False", src)
        self.assertIn("Command must not contain newline characters", src)

    def test_geode_initiate_save_reverts_status_on_error(self):
        src = (ROOT / "src/geode.py").read_text(encoding="utf-8")
        self.assertIn("previous_status = self.server.status", src)
        self.assertIn("self.server.status = previous_status", src)

    def test_routes_use_resolve_within(self):
        for rel in ("src/routes/minecraft_ui.py", "src/routes/maps.py", "src/handlers/backup.py"):
            src = (ROOT / rel).read_text(encoding="utf-8")
            self.assertIn("resolve_within(", src, f"Missing resolve_within in {rel}")

    def test_minecraft_ui_js_cleans_up_stream_and_timers(self):
        js = (ROOT / "public/minecraft-ui/js/minecraft-ui.js").read_text(encoding="utf-8")
        self.assertIn("let logReconnectTimer = null;", js)
        self.assertIn("function cleanupResources()", js)
        self.assertIn("beforeunload", js)
        self.assertIn("typeof data !== 'object'", js)


if __name__ == "__main__":
    unittest.main()
