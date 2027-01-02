import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest import mock


def _load_backups_route():
    sanic_mod = types.ModuleType('sanic')
    sanic_mod.Blueprint = lambda *a, **k: type('BP', (), {
        'get': lambda self, *a, **k: (lambda fn: fn),
        'post': lambda self, *a, **k: (lambda fn: fn),
    })()
    sanic_mod.json = lambda data, **k: data
    sanic_mod.empty = lambda status=200: {'status': status}

    sanic_exc = types.ModuleType('sanic.exceptions')

    class SanicException(Exception):
        def __init__(self, msg, status_code=500):
            super().__init__(msg)
            self.status_code = status_code

    sanic_exc.SanicException = SanicException

    sanic_ext = types.ModuleType('sanic_ext')
    sanic_ext.validate = lambda *a, **k: (lambda fn: fn)
    sanic_ext.openapi = type('O', (), {'definition': lambda *a, **k: (lambda fn: fn)})()

    openapi_defs = types.ModuleType('sanic_ext.extensions.openapi.definitions')
    openapi_defs.RequestBody = lambda *a, **k: None
    openapi_defs.Response = lambda *a, **k: None

    cs_base = types.ModuleType('src.cloud_services.base')
    cs_base.get_cloud_service = lambda: None

    geode_mod = types.ModuleType('src.geode')
    geode_mod.Geode = object

    cfg_mod = types.ModuleType('src.handlers.config')
    cfg_mod.ConfigHandler = lambda: types.SimpleNamespace(get=lambda k: {})

    backups_models = types.ModuleType('src.models.backups')
    backups_models.BackupsList = type('BL', (), {'doc_schema': classmethod(lambda cls: {})})
    backups_models.RestoreBackup = object

    stubs = {
        'sanic': sanic_mod,
        'sanic.exceptions': sanic_exc,
        'sanic_ext': sanic_ext,
        'sanic_ext.extensions.openapi.definitions': openapi_defs,
        'src.cloud_services.base': cs_base,
        'src.geode': geode_mod,
        'src.handlers.config': cfg_mod,
        'src.models.backups': backups_models,
    }
    route_path = Path(__file__).resolve().parent.parent / 'src' / 'routes' / 'backups.py'
    with mock.patch.dict(sys.modules, stubs):
        spec = importlib.util.spec_from_file_location('backups_route_under_test', route_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    return mod, SanicException


class TestBackupsRouteRestoreControlChars(unittest.TestCase):
    def test_rejects_control_characters(self):
        mod, SanicException = _load_backups_route()
        called = []

        class FakeGeode:
            def ensure_not_updating(self):
                pass

            async def restore_backup(self, p):
                called.append(p)

        for bad in ('daily/a\n.zip', 'daily/a\r.zip', 'daily/a\x00.zip', 'daily/a\x7f.zip'):
            with self.assertRaises(SanicException) as ctx:
                asyncio.run(mod.restore_backup(None, FakeGeode(), types.SimpleNamespace(full_path=bad)))
            self.assertEqual(ctx.exception.status_code, 400)
        self.assertEqual(called, [])

    def test_accepts_valid_path(self):
        mod, _ = _load_backups_route()
        called = []

        class FakeGeode:
            def ensure_not_updating(self):
                pass

            async def restore_backup(self, p):
                called.append(p)

        res = asyncio.run(mod.restore_backup(None, FakeGeode(), types.SimpleNamespace(full_path='  daily/a.zip  ')))
        self.assertEqual(res['status'], 201)
        self.assertEqual(called, ['daily/a.zip'])


if __name__ == '__main__':
    unittest.main()
