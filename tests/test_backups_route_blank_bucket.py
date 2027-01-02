import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path


class _FakeSanicException(Exception):
    def __init__(self, message, status_code=500):
        super().__init__(message)
        self.status_code = status_code


def _load_backups_module(config_data):
    stubs = {}

    def ensure(name, **attrs):
        mod = types.ModuleType(name)
        for k, v in attrs.items():
            setattr(mod, k, v)
        stubs[name] = mod
        return mod

    class _DummyBlueprint:
        def __init__(self, *args, **kwargs):
            pass

        def get(self, *args, **kwargs):
            return lambda fn: fn

        def post(self, *args, **kwargs):
            return lambda fn: fn

    class _FakeConfig(dict):
        def __init__(self):
            super().__init__(config_data)

    class _FakeService:
        def list_backups(self, bucket_name):
            return types.SimpleNamespace(model_dump=lambda: {'bucket': bucket_name})

    ensure('sanic', Blueprint=_DummyBlueprint, json=lambda data, default=None: data, empty=lambda status=200: {'status': status})
    ensure('sanic.exceptions', SanicException=_FakeSanicException)
    ensure(
        'sanic_ext',
        validate=lambda **kw: (lambda fn: fn),
        openapi=types.SimpleNamespace(definition=lambda **kw: (lambda fn: fn)),
    )
    ensure('sanic_ext.extensions')
    ensure('sanic_ext.extensions.openapi')
    ensure('sanic_ext.extensions.openapi.definitions', RequestBody=lambda *a, **kw: None, Response=lambda *a, **kw: None)
    ensure('src.cloud_services.base', get_cloud_service=lambda: _FakeService())
    ensure('src.geode', Geode=object)
    ensure('src.handlers.config', ConfigHandler=_FakeConfig)
    ensure('src.models.backups', BackupsList=types.SimpleNamespace(doc_schema=lambda: {}), RestoreBackup=object)

    saved = {k: sys.modules.get(k) for k in stubs}
    try:
        sys.modules.update(stubs)
        path = Path(__file__).resolve().parent.parent / 'src' / 'routes' / 'backups.py'
        spec = importlib.util.spec_from_file_location('backups_blank_bucket_test', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        for k, prev in saved.items():
            if prev is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = prev


class BackupsRouteBlankBucketTest(unittest.TestCase):
    def test_rejects_whitespace_and_nonstring_bucket_name(self):
        for bad_bucket in ('   ', '\t\n', 123, True):
            with self.subTest(bucket_name=bad_bucket):
                mod = _load_backups_module({'backup': {'bucket_name': bad_bucket}})
                with self.assertRaises(_FakeSanicException) as ctx:
                    asyncio.run(mod.list_backups(None, None))
                self.assertEqual(ctx.exception.status_code, 503)


if __name__ == '__main__':
    unittest.main()
