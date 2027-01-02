import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_backups_route():
    sanic = types.ModuleType("sanic")

    class Blueprint:
        def __init__(self, *a, **kw):
            pass

        def get(self, *a, **kw):
            return lambda fn: fn

        def post(self, *a, **kw):
            return lambda fn: fn

    sanic.Blueprint = Blueprint
    sanic.json = lambda data, **kw: data
    sanic.empty = lambda status=200: {"status": status}
    sys.modules["sanic"] = sanic

    sanic_exc = types.ModuleType("sanic.exceptions")

    class SanicException(Exception):
        def __init__(self, message="", status_code=500):
            super().__init__(message)
            self.status_code = status_code

    sanic_exc.SanicException = SanicException
    sys.modules["sanic.exceptions"] = sanic_exc

    se = types.ModuleType("sanic_ext")
    se.validate = lambda *a, **kw: (lambda fn: fn)

    class _OA:
        def definition(self, *a, **kw):
            return lambda fn: fn

    se.openapi = _OA()
    sys.modules["sanic_ext"] = se
    seo = types.ModuleType("sanic_ext.extensions.openapi")
    seod = types.ModuleType("sanic_ext.extensions.openapi.definitions")

    class RequestBody:
        def __init__(self, *a, **kw):
            pass

    class Response:
        def __init__(self, *a, **kw):
            pass

    seod.RequestBody = RequestBody
    seod.Response = Response
    sys.modules["sanic_ext.extensions"] = types.ModuleType("sanic_ext.extensions")
    sys.modules["sanic_ext.extensions.openapi"] = seo
    sys.modules["sanic_ext.extensions.openapi.definitions"] = seod

    cb = types.ModuleType("src.cloud_services.base")
    cb.get_cloud_service = lambda: None
    sys.modules["src.cloud_services.base"] = cb

    geode_mod = types.ModuleType("src.geode")

    class Geode:
        pass

    geode_mod.Geode = Geode
    sys.modules["src.geode"] = geode_mod

    cfg = types.ModuleType("src.handlers.config")

    class ConfigHandler:
        def get(self, k):
            return {}

    cfg.ConfigHandler = ConfigHandler
    sys.modules["src.handlers.config"] = cfg

    mb = types.ModuleType("src.models.backups")

    class BackupsList:
        @classmethod
        def doc_schema(cls):
            return {}

    class RestoreBackup:
        pass

    mb.BackupsList = BackupsList
    mb.RestoreBackup = RestoreBackup
    sys.modules["src.models.backups"] = mb

    target = Path(__file__).resolve().parents[1] / "src" / "routes" / "backups.py"
    spec = importlib.util.spec_from_file_location("backups_route_under_test", target)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod, SanicException


class TestBackupsRouteRestoreMissingBody(unittest.TestCase):
    def test_missing_body_or_full_path_raises_400(self):
        mod, SanicException = _load_backups_route()

        class FakeGeode:
            def ensure_not_updating(self):
                pass

            async def restore_backup(self, p):
                raise AssertionError("should not be called")

        for bad_body in (None, types.SimpleNamespace(), types.SimpleNamespace(full_path="   ")):
            with self.subTest(bad_body=bad_body):
                with self.assertRaises(SanicException) as ctx:
                    asyncio.run(mod.restore_backup(None, FakeGeode(), bad_body))
                self.assertEqual(ctx.exception.status_code, 400)

    def test_valid_full_path_is_stripped_and_passed(self):
        mod, _ = _load_backups_route()
        restored = []

        class FakeGeode:
            def ensure_not_updating(self):
                pass

            async def restore_backup(self, p):
                restored.append(p)

        res = asyncio.run(mod.restore_backup(None, FakeGeode(), types.SimpleNamespace(full_path="  hourly/world.zip  ")))
        self.assertEqual(res["status"], 201)
        self.assertEqual(restored, ["hourly/world.zip"])


if __name__ == "__main__":
    unittest.main()
