import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest import mock


def _load_extensions_route():
    sanic_mod = types.ModuleType('sanic')
    sanic_mod.Blueprint = lambda *a, **k: type(
        'BP', (), {'get': lambda self, *a, **k: (lambda fn: fn)}
    )()
    sanic_mod.json = lambda data, **k: data

    sanic_ext_mod = types.ModuleType('sanic_ext')
    sanic_ext_mod.openapi = type(
        'O', (), {'definition': lambda *a, **k: (lambda fn: fn)}
    )()

    openapi_defs = types.ModuleType('sanic_ext.extensions.openapi.definitions')
    openapi_defs.Response = lambda *a, **k: None

    geode_mod = types.ModuleType('src.geode')
    geode_mod.Geode = object

    ext_models = types.ModuleType('src.models.extensions')

    class FakeList:
        def __init__(self, **kw):
            self._kw = kw

        def model_dump(self):
            return self._kw

        @classmethod
        def doc_schema(cls):
            return {}

    ext_models.ExtensionList = FakeList

    stubs = {
        'sanic': sanic_mod,
        'sanic_ext': sanic_ext_mod,
        'sanic_ext.extensions.openapi.definitions': openapi_defs,
        'src.geode': geode_mod,
        'src.models.extensions': ext_models,
    }
    route_path = Path(__file__).resolve().parent.parent / 'src' / 'routes' / 'extensions.py'
    with mock.patch.dict(sys.modules, stubs):
        spec = importlib.util.spec_from_file_location('extensions_route_under_test', route_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    return mod


class TestExtensionsRouteMissingName(unittest.TestCase):
    def test_missing_and_non_string_name_do_not_crash(self):
        mod = _load_extensions_route()

        class FakeExt:
            async def describe(self):
                return {
                    'managed': [
                        {'state': 'installed'},
                        {'name': ['unhashable'], 'state': 'missing'},
                        {'name': 'foo', 'state': 'installed'},
                    ],
                    'unmanaged': [],
                }

            async def load_problems(self, log):
                return {'foo': ['boom']}

        geode = types.SimpleNamespace(
            server=types.SimpleNamespace(
                running=True,
                startup_log='log',
                startup_log_complete=lambda: True,
                extensions=FakeExt(),
            )
        )

        result = asyncio.run(mod.list_extensions(None, geode))
        self.assertEqual(result['managed'][0]['load_problems'], None)
        self.assertEqual(result['managed'][1]['load_problems'], None)
        self.assertEqual(result['managed'][2]['load_problems'], ['boom'])


if __name__ == '__main__':
    unittest.main()
