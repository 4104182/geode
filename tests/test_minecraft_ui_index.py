import asyncio
import importlib.util
import sys
import tempfile
import types
import unittest
from pathlib import Path


def _load_minecraft_ui():
    class _NotFound(Exception):
        pass

    class _Blueprint:
        def __init__(self, *args, **kwargs):
            pass

        def route(self, *args, **kwargs):
            def decorator(fn):
                return fn
            return decorator

    served = []

    class _Response:
        @staticmethod
        async def file(path):
            if not Path(path).exists():
                raise FileNotFoundError(path)
            served.append(path)
            return path

        @staticmethod
        def json(data):
            return data

    sanic_mod = types.ModuleType("sanic")
    sanic_mod.Blueprint = _Blueprint
    sanic_mod.response = _Response

    exc_mod = types.ModuleType("sanic.exceptions")
    exc_mod.NotFound = _NotFound

    pkg_src = types.ModuleType("src")
    pkg_src.__path__ = [str(Path("src").resolve())]
    pkg_utils = types.ModuleType("src.utils")
    pkg_utils.__path__ = [str(Path("src/utils").resolve())]
    safety_spec = importlib.util.spec_from_file_location("src.utils.safety", Path("src/utils/safety.py"))
    safety_mod = importlib.util.module_from_spec(safety_spec)
    safety_spec.loader.exec_module(safety_mod)

    overrides = {
        "sanic": sanic_mod,
        "sanic.exceptions": exc_mod,
        "src": pkg_src,
        "src.utils": pkg_utils,
        "src.utils.safety": safety_mod,
    }
    saved = {k: sys.modules.get(k) for k in overrides}
    sys.modules.update(overrides)
    try:
        spec = importlib.util.spec_from_file_location(
            "src.routes.minecraft_ui",
            Path("src/routes/minecraft_ui.py"),
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod, _NotFound, served
    finally:
        for k, old in saved.items():
            if old is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = old


class TestMinecraftUiIndex(unittest.TestCase):
    def test_missing_index_raises_not_found(self):
        mod, NotFound, _ = _load_minecraft_ui()
        with tempfile.TemporaryDirectory() as tmp:
            mod.MINECRAFT_UI_DIR = tmp
            with self.assertRaises(NotFound):
                asyncio.run(mod.minecraft_ui(None))

    def test_symlink_index_escaping_dir_raises_not_found(self):
        mod, NotFound, served = _load_minecraft_ui()
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            ui_dir = base / "ui"
            ui_dir.mkdir()
            secret = base / "secret.html"
            secret.write_text("secret", encoding="utf-8")
            (ui_dir / "index.html").symlink_to(secret)
            mod.MINECRAFT_UI_DIR = str(ui_dir)
            with self.assertRaises(NotFound):
                asyncio.run(mod.minecraft_ui(None))
            self.assertEqual(served, [])

    def test_valid_index_is_served(self):
        mod, _, served = _load_minecraft_ui()
        with tempfile.TemporaryDirectory() as tmp:
            index = Path(tmp) / "index.html"
            index.write_text("<html></html>", encoding="utf-8")
            mod.MINECRAFT_UI_DIR = tmp
            result = asyncio.run(mod.minecraft_ui(None))
            self.assertEqual(result, str(index.resolve()))
            self.assertEqual(served, [str(index.resolve())])


if __name__ == "__main__":
    unittest.main()
