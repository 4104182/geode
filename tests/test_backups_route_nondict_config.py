import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_backups_route(backup_cfg):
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

    class _ConfigHandler:
        def get(self, key):
            return backup_cfg if key == 'backup' else None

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
            'backups_route_nondict_config_test',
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


class BackupsRouteNonDictConfigTest(unittest.TestCase):
    def test_raises_503_when_backup_config_is_not_a_dict(self):
        for bad_cfg in ('invalid', ['bucket'], 123, True):
            with self.subTest(backup_cfg=bad_cfg):
                mod, sanic_exc = _load_backups_route(bad_cfg)
                with self.assertRaises(sanic_exc) as ctx:
                    asyncio.run(mod.list_backups(None, None))
                self.assertEqual(ctx.exception.status_code, 503)


if __name__ == '__main__':
    unittest.main()
