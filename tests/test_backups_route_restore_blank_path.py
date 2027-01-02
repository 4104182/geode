import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from types import SimpleNamespace


def _load_backups_route():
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
    src_cs_base.get_cloud_service = lambda: None

    src_geode = types.ModuleType('src.geode')
    src_geode.Geode = object

    src_cfg = types.ModuleType('src.handlers.config')
    src_cfg.ConfigHandler = lambda: {}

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
            'backups_route_restore_blank_path_test',
            repo_root / 'src' / 'routes' / 'backups.py',
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod, _SanicException
    finally:
        for k, prev in saved.items():
            if prev is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = prev


class BackupsRouteRestoreBlankPathTest(unittest.TestCase):
    def test_rejects_blank_or_nul_restore_path_with_400_before_restoring(self):
        mod, sanic_exc = _load_backups_route()
        called = []

        class _FakeGeode:
            def ensure_not_updating(self):
                pass

            async def restore_backup(self, full_path):
                called.append(full_path)

        for bad_path in ('', '   ', '\t\n', 'hourly/a\x00b.zip', None):
            with self.subTest(full_path=bad_path):
                with self.assertRaises(sanic_exc) as ctx:
                    asyncio.run(mod.restore_backup(None, _FakeGeode(), SimpleNamespace(full_path=bad_path)))
                self.assertEqual(ctx.exception.status_code, 400)
        self.assertEqual(called, [])

    def test_strips_and_forwards_valid_restore_path(self):
        mod, _ = _load_backups_route()
        called = []

        class _FakeGeode:
            def ensure_not_updating(self):
                pass

            async def restore_backup(self, full_path):
                called.append(full_path)

        res = asyncio.run(mod.restore_backup(None, _FakeGeode(), SimpleNamespace(full_path='  hourly/world.zip  ')))
        self.assertEqual(res, {'status': 201})
        self.assertEqual(called, ['hourly/world.zip'])


if __name__ == '__main__':
    unittest.main()
