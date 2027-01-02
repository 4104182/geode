import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_updates_route():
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

    class _SanicException(Exception):
        def __init__(self, message, status_code=500):
            super().__init__(message)
            self.status_code = status_code

    ensure('sanic', Blueprint=_DummyBlueprint, empty=lambda status=200: {'status': status}, json=lambda data, **k: data)
    ensure('sanic.exceptions', SanicException=_SanicException)
    ensure('sanic_ext', openapi=types.SimpleNamespace(definition=lambda **k: (lambda fn: fn)))
    ensure('sanic_ext.extensions')
    ensure('sanic_ext.extensions.openapi')
    ensure('sanic_ext.extensions.openapi.definitions', Response=lambda *a, **k: None)
    ensure('src.geode', Geode=object)
    ensure('src.models')
    ensure('src.models.updates', UpdateStatus=types.SimpleNamespace(doc_schema=lambda: {}))

    saved = {k: sys.modules.get(k) for k in stubs}
    try:
        sys.modules.update(stubs)
        path = Path(__file__).resolve().parent.parent / 'src' / 'routes' / 'updates.py'
        spec = importlib.util.spec_from_file_location('updates_route_under_test', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod, _SanicException
    finally:
        for k, prev in saved.items():
            if prev is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = prev


class UpdatesApplyConcurrencyTest(unittest.TestCase):
    def test_back_to_back_apply_returns_409_before_first_task_starts(self):
        mod, sanic_exc = _load_updates_route()
        started = 0

        async def slow_apply():
            nonlocal started
            started += 1
            await asyncio.sleep(0.05)

        geode = types.SimpleNamespace(
            updates=types.SimpleNamespace(in_progress=False, apply=slow_apply)
        )

        async def scenario():
            first = await mod.apply_update(None, geode)
            self.assertEqual(first['status'], 202)
            with self.assertRaises(sanic_exc) as ctx:
                await mod.apply_update(None, geode)
            self.assertEqual(ctx.exception.status_code, 409)
            await asyncio.sleep(0.08)

        asyncio.run(scenario())
        self.assertEqual(started, 1)


if __name__ == '__main__':
    unittest.main()
