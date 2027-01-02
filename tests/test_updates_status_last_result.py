import asyncio
import importlib.util
import sys
import types
import unittest
from dataclasses import dataclass
from pathlib import Path


def _load_updates_route_module():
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

    class _DummyUpdateStatus:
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
        empty=lambda status=200: {'status': status},
    )
    ensure(
        'sanic.exceptions',
        SanicException=type('SanicException', (Exception,), {}),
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
    ensure('src.models.updates', UpdateStatus=_DummyUpdateStatus)

    saved = {k: sys.modules.get(k) for k in stubs}
    try:
        sys.modules.update(stubs)
        path = Path(__file__).resolve().parent.parent / 'src' / 'routes' / 'updates.py'
        spec = importlib.util.spec_from_file_location('updates_route_status_test', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        for k, prev in saved.items():
            if prev is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = prev


@dataclass
class _FakeResult:
    outcome: str


class _FakeUpdates:
    def __init__(self, payload):
        self._payload = payload

    async def status(self):
        return dict(self._payload)


class _FakeGeode:
    def __init__(self, payload):
        self.updates = _FakeUpdates(payload)


class UpdatesStatusLastResultTest(unittest.TestCase):
    def setUp(self):
        self.route = _load_updates_route_module()

    def test_accepts_dict_last_result_without_asdict_typeerror(self):
        geode = _FakeGeode({'last_result': {'outcome': 'updated'}})
        resp = asyncio.run(self.route.update_status(None, geode))
        self.assertEqual(resp['status'], 200)
        self.assertEqual(resp['body']['last_result'], {'outcome': 'updated'})

    def test_converts_dataclass_last_result_to_dict(self):
        geode = _FakeGeode({'last_result': _FakeResult(outcome='up_to_date')})
        resp = asyncio.run(self.route.update_status(None, geode))
        self.assertEqual(resp['status'], 200)
        self.assertEqual(resp['body']['last_result'], {'outcome': 'up_to_date'})


if __name__ == '__main__':
    unittest.main()
