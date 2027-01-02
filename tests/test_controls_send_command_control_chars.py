import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest import mock


def _load_controls_route():
    sanic_mod = types.ModuleType('sanic')
    sanic_mod.Blueprint = lambda *a, **k: type('BP', (), {
        'get': lambda self, *a, **k: (lambda fn: fn),
        'post': lambda self, *a, **k: (lambda fn: fn),
    })()
    sanic_mod.Request = object
    sanic_mod.empty = lambda status=200: {'status': status}

    sanic_exc = types.ModuleType('sanic.exceptions')

    class SanicException(Exception):
        def __init__(self, msg, status_code=500):
            super().__init__(msg)
            self.status_code = status_code

    sanic_exc.SanicException = SanicException

    sanic_ext = types.ModuleType('sanic_ext')
    sanic_ext.validate = lambda *a, **k: (lambda fn: fn)
    sanic_ext.openapi = type('O', (), {'definition': lambda *a, **k: (lambda fn: fn)})()

    openapi_defs = types.ModuleType('sanic_ext.extensions.openapi.definitions')
    openapi_defs.RequestBody = lambda *a, **k: None
    openapi_defs.Response = lambda *a, **k: None

    geode_mod = types.ModuleType('src.geode')
    geode_mod.Geode = object

    ctrl_models = types.ModuleType('src.models.controls')
    ctrl_models.Command = object

    stubs = {
        'sanic': sanic_mod,
        'sanic.exceptions': sanic_exc,
        'sanic_ext': sanic_ext,
        'sanic_ext.extensions.openapi.definitions': openapi_defs,
        'src.geode': geode_mod,
        'src.models.controls': ctrl_models,
    }
    route_path = Path(__file__).resolve().parent.parent / 'src' / 'routes' / 'controls.py'
    with mock.patch.dict(sys.modules, stubs):
        spec = importlib.util.spec_from_file_location('controls_route_under_test', route_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    return mod, SanicException


class TestControlsSendCommandControlChars(unittest.TestCase):
    def test_rejects_control_characters(self):
        mod, SanicException = _load_controls_route()
        sent = []

        async def fake_send(cmd):
            sent.append(cmd)

        geode = types.SimpleNamespace(server=types.SimpleNamespace(send_command=fake_send))
        for bad in ('say \x1b[31mhi', 'say \x07bell', 'say \x7fdel', 'say hi\nlist', 'say \rhi', 'say \x00hi'):
            with self.assertRaises(SanicException) as ctx:
                asyncio.run(mod.send_command(None, geode, types.SimpleNamespace(command=bad)))
            self.assertEqual(ctx.exception.status_code, 400)
        self.assertEqual(sent, [])

    def test_accepts_valid_command(self):
        mod, _ = _load_controls_route()
        sent = []

        async def fake_send(cmd):
            sent.append(cmd)

        geode = types.SimpleNamespace(server=types.SimpleNamespace(send_command=fake_send))
        res = asyncio.run(mod.send_command(None, geode, types.SimpleNamespace(command='  say hello  ')))
        self.assertEqual(res['status'], 201)
        self.assertEqual(sent, ['say hello'])


if __name__ == '__main__':
    unittest.main()
