import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_extensions_route_module():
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

    class _DummyExtensionList:
        def __init__(self, **kwargs):
            self._data = kwargs

        @classmethod
        def doc_schema(cls):
            return {}

        def model_dump(self):
            return self._data

    ensure(
        'sanic',
        Blueprint=_DummyBlueprint,
        json=lambda data, **kwargs: {'status': 200, 'body': data},
    )
    ensure(
        'sanic_ext',
        openapi=types.SimpleNamespace(definition=lambda **k: (lambda fn: fn)),
    )
    ensure('sanic_ext.extensions')
    ensure('sanic_ext.extensions.openapi')
    ensure(
        'sanic_ext.extensions.openapi.definitions',
        Response=lambda *a, **k: None,
    )
    ensure('src.geode', Geode=object)
    ensure('src.models.extensions', ExtensionList=_DummyExtensionList)

    saved = {k: sys.modules.get(k) for k in stubs}
    try:
        sys.modules.update(stubs)
        path = Path(__file__).resolve().parent.parent / 'src' / 'routes' / 'extensions.py'
        spec = importlib.util.spec_from_file_location('extensions_route_test', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        for k, prev in saved.items():
            if prev is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = prev


class _FakeExtensionsManager:
    def __init__(self, described, problems):
        self._described = described
        self._problems = problems

    async def describe(self):
        return self._described

    async def load_problems(self, startup_log):
        return self._problems


class _FakeGeode:
    def __init__(self, described, problems):
        self.server = types.SimpleNamespace(
            running=True,
            startup_log='done',
            startup_log_complete=lambda: True,
            extensions=_FakeExtensionsManager(described, problems),
        )


class ExtensionsRouteNonDictProblemsTest(unittest.TestCase):
    def setUp(self):
        self.route = _load_extensions_route_module()

    def test_handles_non_dict_load_problems_without_crashing(self):
        for bad_problems in ([], 'unexpected', 123):
            with self.subTest(problems=bad_problems):
                described = {
                    'level': 'world',
                    'managed': [
                        {'name': 'ext-a', 'state': 'installed'},
                        {'name': 'ext-b', 'state': 'disabled'},
                    ],
                    'unmanaged': [],
                }
                geode = _FakeGeode(described, bad_problems)
                resp = asyncio.run(self.route.list_extensions(None, geode))
                self.assertEqual(resp['status'], 200)
                self.assertEqual(
                    [ext['load_problems'] for ext in resp['body']['managed']],
                    [None, None],
                )

    def test_preserves_dict_load_problems_for_active_extensions(self):
        described = {
            'level': 'world',
            'managed': [
                {'name': 'ext-a', 'state': 'installed'},
                {'name': 'ext-b', 'state': 'missing'},
                {'name': 'ext-c', 'state': 'disabled'},
            ],
            'unmanaged': [],
        }
        geode = _FakeGeode(described, {'ext-a': ['failed to import']})
        resp = asyncio.run(self.route.list_extensions(None, geode))
        self.assertEqual(
            [ext['load_problems'] for ext in resp['body']['managed']],
            [['failed to import'], [], None],
        )


if __name__ == '__main__':
    unittest.main()
