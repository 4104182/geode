import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_extensions_route():
    repo_root = Path(__file__).resolve().parents[1]
    module_path = repo_root / 'src' / 'routes' / 'extensions.py'

    sanic_mod = types.ModuleType('sanic')
    sanic_mod.json = lambda data, **kwargs: data

    class _Blueprint:
        def __init__(self, *args, **kwargs):
            pass

        def get(self, *args, **kwargs):
            def _dec(fn):
                return fn
            return _dec

    sanic_mod.Blueprint = _Blueprint

    sanic_ext_mod = types.ModuleType('sanic_ext')
    openapi = types.SimpleNamespace(definition=lambda **kwargs: (lambda fn: fn))
    sanic_ext_mod.openapi = openapi

    defs_mod = types.ModuleType('sanic_ext.extensions.openapi.definitions')
    defs_mod.Response = lambda *args, **kwargs: None

    geode_mod = types.ModuleType('src.geode')
    geode_mod.Geode = object

    class _ExtensionList:
        def __init__(self, **kwargs):
            self._data = kwargs

        @classmethod
        def doc_schema(cls):
            return {}

        def model_dump(self):
            return self._data

    models_ext_mod = types.ModuleType('src.models.extensions')
    models_ext_mod.ExtensionList = _ExtensionList

    injected = {
        'sanic': sanic_mod,
        'sanic_ext': sanic_ext_mod,
        'sanic_ext.extensions': types.ModuleType('sanic_ext.extensions'),
        'sanic_ext.extensions.openapi': types.ModuleType('sanic_ext.extensions.openapi'),
        'sanic_ext.extensions.openapi.definitions': defs_mod,
        'src.geode': geode_mod,
        'src.models.extensions': models_ext_mod,
    }
    saved = {k: sys.modules.get(k) for k in injected}
    try:
        sys.modules.update(injected)
        spec = importlib.util.spec_from_file_location('test_extensions_route_mod', module_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v


class TestExtensionsRouteNoMutate(unittest.TestCase):
    def test_does_not_mutate_shared_describe_dict(self):
        mod = _load_extensions_route()
        original_item = {'name': 'foo', 'state': 'installed'}
        original_managed = [original_item]
        shared = {'managed': original_managed, 'unmanaged': []}

        class _Extensions:
            async def describe(self):
                return shared

            async def load_problems(self, startup_log):
                return {'foo': ['boom']}

        class _Server:
            running = True
            startup_log = 'log'
            extensions = _Extensions()

            def startup_log_complete(self):
                return True

        geode = types.SimpleNamespace(server=_Server())
        result = asyncio.run(mod.list_extensions(None, geode))

        self.assertEqual(result['managed'][0]['load_problems'], ['boom'])
        self.assertNotIn('load_problems', original_item)
        self.assertIsNot(result['managed'], original_managed)

    def test_handles_missing_managed_key(self):
        mod = _load_extensions_route()

        class _Extensions:
            async def describe(self):
                return {'unmanaged': []}

        class _Server:
            running = False
            extensions = _Extensions()

        geode = types.SimpleNamespace(server=_Server())
        result = asyncio.run(mod.list_extensions(None, geode))

        self.assertEqual(result['managed'], [])
        self.assertEqual(result['unmanaged'], [])


if __name__ == '__main__':
    unittest.main()
