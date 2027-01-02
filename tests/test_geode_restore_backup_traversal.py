import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_geode_module():
    root = Path(__file__).resolve().parent.parent
    stub_names = [
        "src",
        "src.handlers",
        "src.handlers.loop",
        "src.handlers.restoration",
        "src.handlers.config",
        "src.models",
        "src.models.messages",
        "src.server",
        "src.updates",
        "sanic",
        "sanic.exceptions",
        "sanic.log",
        "typing_extensions",
    ]
    saved = {name: sys.modules.get(name) for name in stub_names}
    try:
        for name in stub_names:
            mod = types.ModuleType(name)
            sys.modules[name] = mod

        sys.modules["src"].__path__ = [str(root / "src")]
        sys.modules["src.handlers"].__path__ = [str(root / "src" / "handlers")]
        sys.modules["src.models"].__path__ = [str(root / "src" / "models")]

        class _DummyLoopHandler:
            def loop(self, *args, **kwargs):
                def decorator(fn):
                    return fn
                return decorator

        class _DummyRestorationHandler:
            def __init__(self, backup_path):
                self.backup_path = backup_path

            async def restore_backup(self):
                pass

        class _DummyConfigHandler:
            pass

        class _DummyServer:
            status = "started"

            async def send_command(self, cmd):
                pass

            async def stop(self):
                self.status = "stopped"

            async def start(self):
                self.status = "started"

        class _DummySanicException(Exception):
            def __init__(self, message="", status_code=500):
                super().__init__(message)
                self.status_code = status_code

        class _DummyLogger:
            def info(self, *args, **kwargs):
                pass

            def warning(self, *args, **kwargs):
                pass

            def error(self, *args, **kwargs):
                pass

        class _DummyColors:
            YELLOW = ""
            PURPLE = ""
            END = ""

        sys.modules["src.handlers.loop"].LoopHandler = _DummyLoopHandler
        sys.modules["src.handlers.restoration"].RestorationHandler = _DummyRestorationHandler
        sys.modules["src.handlers.config"].ConfigHandler = _DummyConfigHandler
        sys.modules["src.models.messages"].DiscordMessage = object
        sys.modules["src.models.messages"].Message = object
        sys.modules["src.server"].BedrockServer = _DummyServer
        sys.modules["src.updates"].UpdateManager = lambda geode: None
        sys.modules["sanic.exceptions"].SanicException = _DummySanicException
        sys.modules["sanic.log"].logger = _DummyLogger()
        sys.modules["sanic.log"].Colors = _DummyColors
        import typing
        sys.modules["typing_extensions"].Literal = typing.Literal

        spec = importlib.util.spec_from_file_location("geode_under_test", root / "src" / "geode.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        for name, old in saved.items():
            if old is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = old


class TestRestoreBackupTraversal(unittest.TestCase):
    def setUp(self):
        self.geode_mod = _load_geode_module()
        self.geode = self.geode_mod.Geode.__new__(self.geode_mod.Geode)
        self.geode.server = types.SimpleNamespace(status="started")
        self.initiate_called = False

        async def _fake_initiate_save(save_type):
            self.initiate_called = True
            self.geode.server.status = "started"

        self.geode.initiate_save = _fake_initiate_save

    def test_rejects_absolute_and_traversal_paths(self):
        invalid_paths = [
            "/etc/passwd",
            "/backups/world.zip",
            "C:\\backups\\world.zip",
            "C:backups\\world.zip",
            "\\\\server\\share\\world.zip",
            "../escape.zip",
            "..\\escape.zip",
            "hourly/../escape.zip",
            "hourly\\..\\escape.zip",
            "..",
        ]
        for bad in invalid_paths:
            with self.subTest(bad=bad):
                self.initiate_called = False
                with self.assertRaises(ValueError):
                    asyncio.run(self.geode.restore_backup(bad))
                self.assertFalse(self.initiate_called)


if __name__ == "__main__":
    unittest.main()
