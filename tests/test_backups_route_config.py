import importlib.util
import sys
import types
import unittest
from pathlib import Path


class _FakeSanicException(Exception):
    def __init__(self, message, status_code=500):
        super().__init__(message)
        self.status_code = status_code


def _load_backups_route(config_data):
    path = Path(__file__).resolve().parents[1] / 'src' / 'routes' / 'backups.py'
    saved = {}
    listed_buckets = []

    def install(name, module):
        saved[name] = sys.modules.get(name)
        sys.modules[name] = module

    sanic_mod = types.ModuleType('sanic')
    sanic_mod.json = lambda data, default=None: {'data': data}
    sanic_mod.empty = lambda status=200: {'status': status}

    class _Blueprint:
        def __init__(self, *args, **kwargs):
            pass

        def get(self, *args, **kwargs):
            return lambda fn: fn

        def post(self, *args, **kwargs):
            return lambda fn: fn

    sanic_mod.Blueprint = _Blueprint

    sanic_exc = types.ModuleType('sanic.exceptions')
    sanic_exc.SanicException = _FakeSanicException

    sanic_ext = types.ModuleType('sanic_ext')
    sanic_ext.validate = lambda *a, **kw: (lambda fn: fn)
    sanic_ext.openapi = types.SimpleNamespace(definition=lambda *a, **kw: (lambda fn: fn))

    oa_defs = types.ModuleType('sanic_ext.extensions.openapi.definitions')
    oa_defs.RequestBody = lambda *a, **kw: None
    oa_defs.Response = lambda *a, **kw: None

    cloud_base = types.ModuleType('src.cloud_services.base')

    class _FakeService:
        def list_backups(self, bucket):
            listed_buckets.append(bucket)
            return types.SimpleNamespace(model_dump=lambda: [{'name': 'b1'}])

    cloud_base.get_cloud_service = lambda: _FakeService()

    geode_mod = types.ModuleType('src.geode')
    geode_mod.Geode = object

    config_mod = types.ModuleType('src.handlers.config')
    config_mod.ConfigHandler = lambda: config_data

    models_backups = types.ModuleType('src.models.backups')

    class _FakeBackupsList:
        @classmethod
        def doc_schema(cls):
            return {}

    models_backups.BackupsList = _FakeBackupsList
    models_backups.RestoreBackup = object

    install('sanic', sanic_mod)
    install('sanic.exceptions', sanic_exc)
    install('sanic_ext', sanic_ext)
    install('sanic_ext.extensions.openapi.definitions', oa_defs)
    install('src.cloud_services.base', cloud_base)
    install('src.geode', geode_mod)
    install('src.handlers.config', config_mod)
    install('src.models.backups', models_backups)

    try:
        spec = importlib.util.spec_from_file_location('_geode_backups_route_test', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod, listed_buckets
    finally:
        for name, prev in saved.items():
            if prev is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = prev


class BackupsRouteConfigTest(unittest.IsolatedAsyncioTestCase):
    async def test_list_backups_raises_503_when_bucket_missing_or_empty(self):
        for cfg in ({}, {'backup': None}, {'backup': {}}, {'backup': {'bucket_name': ''}}):
            with self.subTest(cfg=cfg):
                mod, listed = _load_backups_route(cfg)
                with self.assertRaises(_FakeSanicException) as ctx:
                    await mod.list_backups(None, None)
                self.assertEqual(ctx.exception.status_code, 503)
                self.assertEqual(listed, [])

    async def test_list_backups_uses_configured_bucket(self):
        mod, listed = _load_backups_route({'backup': {'bucket_name': 'my-bucket'}})
        resp = await mod.list_backups(None, None)
        self.assertEqual(listed, ['my-bucket'])
        self.assertEqual(resp, {'data': [{'name': 'b1'}]})


if __name__ == '__main__':
    unittest.main()
