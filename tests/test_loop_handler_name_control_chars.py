import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_loop_handler():
    root = Path(__file__).resolve().parent.parent
    stub_names = ["sanic", "sanic.log", "src", "src.models"]
    saved = {name: sys.modules.get(name) for name in stub_names}
    try:
        for name in stub_names:
            sys.modules[name] = types.ModuleType(name)
        sys.modules["src"].__path__ = [str(root / "src")]
        sys.modules["src.models"].__path__ = [str(root / "src" / "models")]
        sys.modules["sanic.log"].logger = types.SimpleNamespace(info=lambda *a, **k: None, error=lambda *a, **k: None)
        sys.modules["sanic.log"].Colors = types.SimpleNamespace(BOLD="", END="", GREY="")

        class _Loop:
            def __init__(self, name, callback):
                self.name = name
                self.callback = callback
                self.task = None

        sys.modules["src.models"].Loop = _Loop

        spec = importlib.util.spec_from_file_location("loop_under_test", root / "src" / "handlers" / "loop.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.LoopHandler
    finally:
        for name, old in saved.items():
            if old is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = old


class TestLoopHandlerNameControlChars(unittest.TestCase):
    def setUp(self):
        self.handler = _load_loop_handler()()

    def test_rejects_control_chars_in_name(self):
        async def cb(geode):
            pass

        for bad in ["job\nforged", "job\rforged", "job\x00name"]:
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    self.handler.add_loop(cb, bad, interval=60)

    def test_accepts_valid_name(self):
        async def cb(geode):
            pass

        self.handler.add_loop(cb, "Backup Loop", interval=60)


if __name__ == "__main__":
    unittest.main()
