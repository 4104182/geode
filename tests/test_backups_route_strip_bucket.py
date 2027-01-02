import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_backups_route(bucket_value, captured):
    repo_root = Path(__file__).resolve().parent.parent

    class _DummyBlueprint:
        def __init__(self, *a, **k):
            pass

        def get(self, *a, **k):
            return lambda fn: fn

        def post(self, *a, **k):
            return lambda fn: fn

    class _SanicException(Exception):
        def __init__(self, message, status_code=500):
            super().__init__(message)
            self.status_code = status_code

    class _FakeBackups:
        def model_dump(self):
            return []

    class _FakeService:
        def list_backups(self, bucket_name):
            captured.append(bucket_name)
            return _FakeBackups()

    sanic_mod = types.ModuleType('sanic')
    sanic_mod.Blueprint = _DummyBlueprint
    sanic_mod.json = lambda data, default=None: {'data': data}
    sanic_mod.empty = lambda status=200: {'status': status}

    sanic_exc = types.ModuleType('sanic.exceptions')
    sanic_exc.SanicException = _SanicException

    sanic_ext = types.ModuleType('sanic_ext')
    sanic_ext.validate = lambda **k: (lambda fn: fn)
    sanic_ext.openapi = types.SimpleNamespace(definition=lambda **k: (lambda fn: fn))
    sanic_ext_ext = types.ModuleType('sanic_ext.extensions')
    sanic_ext_openapi = types.ModuleType('sanic_ext.extensions.openapi')
    sanic_ext_defs = types.ModuleType('sanic_ext.extensions.openapi.definitions')
    sanic_ext_defs.RequestBody = lambda *a, **k: None
    sanic_ext_defs.Response = lambda *a, **k: None

    src_cs_base = types.ModuleType('src.cloud_services.base')
    src_cs_base.get_cloud_service = lambda: _FakeService()

    src_geode = types.ModuleType('src.geode')
    src_geode.Geode = object

    src_cfg = types.ModuleType('src.handlers.config')

    class _ConfigHandler:
        def get(self, key):
            return {'bucket_name': bucket_value} if key == 'backup' else None

    src_cfg.ConfigHandler = _ConfigHandler

    src_models_backups = types.ModuleType('src.models.backups')
    src_models_backups.BackupsList = types.SimpleNamespace(doc_schema=lambda: {})
    src_models_backups.RestoreBackup = object

    stubs = {
        'sanic': sanic_mod,
        'sanic.exceptions': sanic_exc,
        'sanic_ext': sanic_ext,
        'sanic_ext.extensions': sanic_ext_ext,
        'sanic_ext.extensions.openapi': sanic_ext_openapi,
        'sanic_ext.extensions.openapi.definitions': sanic_ext_defs,
        'src.cloud_services.base': src_cs_base,
        'src.geode': src_geode,
        'src.handlers.config': src_cfg,
        'src.models.backups': src_models_backups,
    }
    saved = {k: sys.modules.get(k) for k in stubs}
    try:
        sys.modules.update(stubs)
        spec = importlib.util.spec_from_file_location(
            'backups_route_strip_bucket_test',
            repo_root / 'src' / 'routes' / 'backups.py',
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        for k, prev in saved.items():
            if prev is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = prev


class BackupsRouteStripBucketTest(unittest.TestCase):
    def test_strips_surrounding_whitespace_from_bucket_name(self):
        captured = []
        mod = _load_backups_route('  my-bucket \t', captured)
        asyncio.run(mod.list_backups(None, None))
        self.assertEqual(captured, ['my-bucket'])


if __name__ == '__main__':
    unittest.main()
