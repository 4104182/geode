import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from types import SimpleNamespace


def _load_controls_route():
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
    sanic_mod.Request = object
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

    src_geode = types.ModuleType('src.geode')
    src_geode.Geode = object

    src_models_controls = types.ModuleType('src.models.controls')
    src_models_controls.Command = object

    stubs = {
        'sanic': sanic_mod,
        'sanic.exceptions': sanic_exc,
        'sanic_ext': sanic_ext,
        'sanic_ext.extensions': sanic_ext_ext,
        'sanic_ext.extensions.openapi': sanic_ext_openapi,
        'sanic_ext.extensions.openapi.definitions': sanic_ext_defs,
        'src.geode': src_geode,
        'src.models.controls': src_models_controls,
    }
    saved = {k: sys.modules.get(k) for k in stubs}
    try:
        sys.modules.update(stubs)
        spec = importlib.util.spec_from_file_location(
            'controls_send_command_validation_test',
            repo_root / 'src' / 'routes' / 'controls.py',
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


class ControlsSendCommandValidationTest(unittest.TestCase):
    def test_rejects_blank_multiline_nul_and_non_string_commands_with_400(self):
        mod, sanic_exc = _load_controls_route()
        sent = []

        class _FakeServer:
            async def send_command(self, cmd):
                sent.append(cmd)

        geode = SimpleNamespace(server=_FakeServer())
        for bad in ('', '   ', '\t', 'say hi\nstop', 'say hi\rstop', 'say\x00hi', None):
            with self.subTest(command=bad):
                with self.assertRaises(sanic_exc) as ctx:
                    asyncio.run(mod.send_command(None, geode, SimpleNamespace(command=bad)))
                self.assertEqual(ctx.exception.status_code, 400)
        self.assertEqual(sent, [])

    def test_strips_and_forwards_valid_single_line_command(self):
        mod, _ = _load_controls_route()
        sent = []

        class _FakeServer:
            async def send_command(self, cmd):
                sent.append(cmd)

        geode = SimpleNamespace(server=_FakeServer())
        res = asyncio.run(mod.send_command(None, geode, SimpleNamespace(command='  list  ')))
        self.assertEqual(res, {'status': 201})
        self.assertEqual(sent, ['list'])


if __name__ == '__main__':
    unittest.main()
