import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch


def _load_info_module():
    path = Path(__file__).resolve().parents[1] / 'src' / 'routes' / 'info.py'
    saved = {}

    def install(name, module):
        saved[name] = sys.modules.get(name)
        sys.modules[name] = module

    sanic = types.ModuleType('sanic')
    sanic.json = lambda data, default=None: {'data': data}

    class _Blueprint:
        def __init__(self, *args, **kwargs):
            pass

        def get(self, *args, **kwargs):
            return lambda fn: fn

    sanic.Blueprint = _Blueprint

    sanic_ext = types.ModuleType('sanic_ext')
    openapi = types.SimpleNamespace(definition=lambda *a, **kw: (lambda fn: fn))
    sanic_ext.openapi = openapi

    oa_defs = types.ModuleType('sanic_ext.extensions.openapi.definitions')
    oa_defs.Response = lambda *a, **kw: None

    geode_mod = types.ModuleType('src.geode')
    geode_mod.Geode = object

    models_info = types.ModuleType('src.models.info')

    class _SimpleModel:
        def __init__(self, **kwargs):
            self._data = kwargs

        def model_dump(self):
            return self._data

        @classmethod
        def doc_schema(cls):
            return {}

    for cls_name in ('Info', 'Status', 'Task', 'TasksList', 'Uptime', 'Version'):
        setattr(models_info, cls_name, _SimpleModel)

    install('sanic', sanic)
    install('sanic_ext', sanic_ext)
    install('sanic_ext.extensions.openapi.definitions', oa_defs)
    install('src.geode', geode_mod)
    install('src.models.info', models_info)
    try:
        spec = importlib.util.spec_from_file_location('_geode_info_test', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        for name, prev in saved.items():
            if prev is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = prev


class _FakeTask:
    def __init__(self, name, coro):
        self._name = name
        self._coro = coro

    def get_name(self):
        return self._name

    def get_coro(self):
        return self._coro


class _CoroWithoutQualname:
    pass


_info = _load_info_module()


class InfoRoutesTasksTest(unittest.IsolatedAsyncioTestCase):
    async def test_tasks_endpoint_handles_coro_without_qualname(self):
        fake_tasks = [_FakeTask('t1', _CoroWithoutQualname()), _FakeTask('t2', None)]
        with patch.object(asyncio.tasks, 'all_tasks', return_value=fake_tasks):
            resp = await _info.tasks(None, None)
        root = resp['data']['root']
        self.assertEqual(len(root), 2)
        self.assertEqual(root[0]._data['name'], 't1')
        self.assertEqual(root[0]._data['coro'], '_CoroWithoutQualname')
        self.assertEqual(root[1]._data['name'], 't2')
        self.assertEqual(root[1]._data['coro'], 'NoneType')

    async def test_info_endpoint_handles_coro_without_qualname(self):
        fake_tasks = [_FakeTask('t1', _CoroWithoutQualname())]
        geode = types.SimpleNamespace(
            server=types.SimpleNamespace(status='started', start_time='s', version='1.0'),
            start_time='g',
            version='v1.0',
        )
        with patch.object(asyncio.tasks, 'all_tasks', return_value=fake_tasks):
            resp = await _info.info(None, geode)
        self.assertEqual(resp['data']['tasks']._data['root'][0]._data['coro'], '_CoroWithoutQualname')


if __name__ == '__main__':
    unittest.main()
