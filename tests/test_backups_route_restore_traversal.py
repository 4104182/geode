import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_backups_route():
    root = Path(__file__).resolve().parent.parent
    stub_names = [
        "sanic",
        "sanic.exceptions",
        "sanic_ext",
        "sanic_ext.extensions",
        "sanic_ext.extensions.openapi",
        "sanic_ext.extensions.openapi.definitions",
        "src",
        "src.cloud_services",
        "src.cloud_services.base",
        "src.geode",
        "src.handlers",
        "src.handlers.config",
        "src.models",
        "src.models.backups",
    ]
    saved = {name: sys.modules.get(name) for name in stub_names}
    try:
        for name in stub_names:
            sys.modules[name] = types.ModuleType(name)

        sys.modules["src"].__path__ = [str(root / "src")]
        sys.modules["src.cloud_services"].__path__ = [str(root / "src" / "cloud_services")]
        sys.modules["src.handlers"].__path__ = [str(root / "src" / "handlers")]
        sys.modules["src.models"].__path__ = [str(root / "src" / "models")]

        class _DummySanicException(Exception):
            def __init__(self, message="", status_code=500):
                super().__init__(message)
                self.status_code = status_code

        class _DummyBlueprint:
            def __init__(self, *args, **kwargs):
                pass

            def get(self, *args, **kwargs):
                return lambda fn: fn

            def post(self, *args, **kwargs):
                return lambda fn: fn

        class _DummyOpenAPI:
            def definition(self, *args, **kwargs):
                return lambda fn: fn

        class _DummyBackupsList:
            @classmethod
            def doc_schema(cls):
                return {}

        sys.modules["sanic"].Blueprint = _DummyBlueprint
        sys.modules["sanic"].json = lambda *args, **kwargs: {"json": args}
        sys.modules["sanic"].empty = lambda status=200: types.SimpleNamespace(status=status)
        sys.modules["sanic.exceptions"].SanicException = _DummySanicException
        sys.modules["sanic_ext"].validate = lambda *args, **kwargs: (lambda fn: fn)
        sys.modules["sanic_ext"].openapi = _DummyOpenAPI()
        sys.modules["sanic_ext.extensions.openapi.definitions"].RequestBody = lambda *a, **kw: None
        sys.modules["sanic_ext.extensions.openapi.definitions"].Response = lambda *a, **kw: None
        sys.modules["src.cloud_services.base"].get_cloud_service = lambda: None
        sys.modules["src.geode"].Geode = object
        sys.modules["src.handlers.config"].ConfigHandler = object
        sys.modules["src.models.backups"].BackupsList = _DummyBackupsList
        sys.modules["src.models.backups"].RestoreBackup = object

        spec = importlib.util.spec_from_file_location("backups_route_under_test", root / "src" / "routes" / "backups.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module, _DummySanicException
    finally:
        for name, old in saved.items():
            if old is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = old


class TestBackupsRouteRestoreTraversal(unittest.TestCase):
    def setUp(self):
        self.mod, self.SanicException = _load_backups_route()
        self.restored = []

        class _DummyGeode:
            def ensure_not_updating(inner_self):
                pass

            async def restore_backup(inner_self, path):
                self.restored.append(path)

        self.geode = _DummyGeode()

    def test_rejects_absolute_and_traversal_full_path_with_400(self):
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
                self.restored.clear()
                body = types.SimpleNamespace(full_path=bad)
                with self.assertRaises(self.SanicException) as ctx:
                    asyncio.run(self.mod.restore_backup(None, self.geode, body))
                self.assertEqual(ctx.exception.status_code, 400)
                self.assertEqual(self.restored, [])


if __name__ == "__main__":
    unittest.main()
