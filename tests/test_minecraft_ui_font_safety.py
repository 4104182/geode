"""Regression tests for safe placeholder font creation in src/routes/minecraft_ui.py."""
from __future__ import annotations

import asyncio
import importlib.util
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parent.parent
MODULE_PATH = ROOT / "src" / "routes" / "minecraft_ui.py"


def _load_minecraft_ui():
    """Load src.routes.minecraft_ui even when optional sanic dependency is absent."""
    if "sanic" in sys.modules:
        spec = importlib.util.spec_from_file_location("minecraft_ui_under_test", MODULE_PATH)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    fake_sanic = types.ModuleType("sanic")
    fake_exceptions = types.ModuleType("sanic.exceptions")

    class _Blueprint:
        def __init__(self, *args, **kwargs):
            pass

        def route(self, *args, **kwargs):
            def decorator(fn):
                return fn
            return decorator

    class _Response:
        @staticmethod
        def json(data):
            return data

        @staticmethod
        async def file(path):
            return path

    class _NotFound(Exception):
        pass

    fake_sanic.Blueprint = _Blueprint
    fake_sanic.response = _Response
    fake_exceptions.NotFound = _NotFound

    with patch.dict(sys.modules, {"sanic": fake_sanic, "sanic.exceptions": fake_exceptions}):
        spec = importlib.util.spec_from_file_location("minecraft_ui_under_test", MODULE_PATH)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module


class MinecraftUiFontSafetyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = _load_minecraft_ui()

    def test_source_uses_safe_open_flags_and_fstat_regular_check(self):
        source = MODULE_PATH.read_text(encoding="utf-8")
        self.assertIn("os.O_NOFOLLOW", source)
        self.assertIn("os.O_NONBLOCK", source)
        self.assertIn("os.O_CREAT", source)
        self.assertIn("stat.S_ISREG", source)
        self.assertNotIn(".touch()", source)

    def test_creates_placeholders_when_missing_and_preserves_existing(self):
        with tempfile.TemporaryDirectory() as tmp:
            ui_dir = Path(tmp)
            font_dir = ui_dir / "fonts"
            font_dir.mkdir()
            existing = font_dir / "minecraft-ten.woff2"
            existing.write_bytes(b"real-font-bytes")

            with patch.object(self.mod, "MINECRAFT_UI_DIR", str(ui_dir)):
                asyncio.run(self.mod.check_fonts(None))

            self.assertEqual(existing.read_bytes(), b"real-font-bytes")
            seven = font_dir / "minecraft-seven.woff2"
            self.assertTrue(seven.is_file())
            self.assertEqual(seven.read_text(encoding="utf-8"), "# Placeholder for Minecraft Seven font.\n")

    def test_refuses_dangling_symlink_without_creating_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            ui_dir = Path(tmp) / "ui"
            font_dir = ui_dir / "fonts"
            font_dir.mkdir(parents=True)
            outside = Path(tmp) / "outside-target"
            (font_dir / "minecraft-ten.woff2").symlink_to(outside)

            with patch.object(self.mod, "MINECRAFT_UI_DIR", str(ui_dir)):
                asyncio.run(self.mod.check_fonts(None))

            self.assertFalse(outside.exists())
            self.assertTrue((font_dir / "minecraft-ten.woff2").is_symlink())

    def test_does_not_block_on_fifo(self):
        with tempfile.TemporaryDirectory() as tmp:
            ui_dir = Path(tmp)
            font_dir = ui_dir / "fonts"
            font_dir.mkdir()
            fifo = font_dir / "minecraft-ten.woff2"
            os.mkfifo(fifo)

            with patch.object(self.mod, "MINECRAFT_UI_DIR", str(ui_dir)):
                asyncio.run(self.mod.check_fonts(None))

            self.assertTrue(fifo.exists())


if __name__ == "__main__":
    unittest.main()
