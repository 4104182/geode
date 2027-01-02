import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch


def _load_backups_route_module():
    stubs = {}

    def ensure(name, **attrs):
        mod = types.ModuleType(name)
        for k, v in attrs.items():
            setattr(mod, k, v)
        stubs[name] = mod
        return mod

    class _SanicException(Exception):
        def __init__(self, message, status_code=500):
            super().__init__(message)
            self.status_code = status_code

    class _DummyBlueprint:
        def __init__(self, *args, **kwargs):
            pass

        def get(self, *args, **kwargs):
            return lambda fn: fn

        def post(self, *args, **kwargs):
            return lambda fn: fn

    ensure(
        'sanic',
        Blueprint=_DummyBlueprint,
        json=lambda data, **k: {'status': 200, 'body': data},
        empty=lambda status=200: {'status': status},
    )
    ensure('sanic.exceptions', SanicException=_SanicException)
    ensure(
        'sanic_ext',
        validate=lambda **k: (lambda fn: fn),
        openapi=types.SimpleNamespace(definition=lambda **k: (lambda fn: fn)),
    )
    ensure('sanic_ext.extensions')
    ensure('sanic_ext.extensions.openapi')
    ensure(
        'sanic_ext.extensions.openapi.definitions',
        RequestBody=lambda *a, **k: None,
        Response=lambda *a, **k: None,
    )
    ensure('src.cloud_services.base', get_cloud_service=lambda: None)
    ensure('src.geode', Geode=object)
    ensure('src.handlers.config', ConfigHandler=object)
    ensure(
        'src.models.backups',
        BackupsList=types.SimpleNamespace(doc_schema=lambda: {}),
        RestoreBackup=object,
    )

    saved = {k: sys.modules.get(k) for k in stubs}
    try:
        sys.modules.update(stubs)
        path = Path(__file__).resolve().parent.parent / 'src' / 'routes' / 'backups.py'
        spec = importlib.util.spec_from_file_location('backups_route_nul_bucket_test', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod, _SanicException
    finally:
        for k, prev in saved.items():
            if prev is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = prev


class BackupsRouteNulBucketTest(unittest.TestCase):
    def setUp(self):
        self.mod, self.SanicException = _load_backups_route_module()

    def test_list_backups_rejects_nul_byte_in_bucket_name(self):
        cfg = types.SimpleNamespace(get=lambda key: {'bucket_name': 'backups\x00dir'})
        cloud = types.SimpleNamespace(list_backups=lambda name: (_ for _ in ()).throw(AssertionError('should not be called')))
        with patch.object(self.mod, 'ConfigHandler', return_value=cfg), \
             patch.object(self.mod, 'get_cloud_service', return_value=cloud):
            with self.assertRaises(self.SanicException) as ctx:
                asyncio.run(self.mod.list_backups(None, None))
        self.assertEqual(ctx.exception.status_code, 503)


if __name__ == '__main__':
    unittest.main()
