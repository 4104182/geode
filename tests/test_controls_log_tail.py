import asyncio
import importlib.util
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path


def _load_controls_route():
    saved = {
        k: sys.modules.get(k)
        for k in (
            'sanic',
            'sanic_ext',
            'sanic_ext.extensions',
            'sanic_ext.extensions.openapi',
            'sanic_ext.extensions.openapi.definitions',
            'src.geode',
            'src.models.controls',
        )
    }

    sanic_mod = types.ModuleType('sanic')

    class Blueprint:
        def __init__(self, *args, **kwargs):
            pass

        def get(self, *args, **kwargs):
            return lambda f: f

        def post(self, *args, **kwargs):
            return lambda f: f

    sanic_mod.Blueprint = Blueprint
    sanic_mod.Request = object
    sanic_mod.empty = lambda status=200: status
    sys.modules['sanic'] = sanic_mod

    se_mod = types.ModuleType('sanic_ext')
    se_mod.validate = lambda **kwargs: (lambda f: f)
    se_mod.openapi = types.SimpleNamespace(definition=lambda **kwargs: (lambda f: f))
    sys.modules['sanic_ext'] = se_mod

    defs_mod = types.ModuleType('sanic_ext.extensions.openapi.definitions')
    defs_mod.RequestBody = lambda *args, **kwargs: None
    defs_mod.Response = lambda *args, **kwargs: None
    sys.modules['sanic_ext.extensions'] = types.ModuleType('sanic_ext.extensions')
    sys.modules['sanic_ext.extensions.openapi'] = types.ModuleType('sanic_ext.extensions.openapi')
    sys.modules['sanic_ext.extensions.openapi.definitions'] = defs_mod

    geode_mod = types.ModuleType('src.geode')
    geode_mod.Geode = object
    sys.modules['src.geode'] = geode_mod

    models_mod = types.ModuleType('src.models.controls')
    models_mod.Command = object
    sys.modules['src.models.controls'] = models_mod

    try:
        route_path = Path(__file__).resolve().parent.parent / 'src' / 'routes' / 'controls.py'
        spec = importlib.util.spec_from_file_location('controls_route_under_test', route_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v


class TestControlsLogTail(unittest.TestCase):
    def _run_tail(self, data: bytes, initial_max_bytes: int) -> list[str]:
        mod = _load_controls_route()
        mod.LOG_INITIAL_MAX_BYTES = initial_max_bytes
        sent = []

        class FakeResponse:
            async def send(self, chunk):
                sent.append(chunk)

        class FakeTransport:
            def is_closing(self):
                return True

        class FakeRequest:
            transport = FakeTransport()
            app = types.SimpleNamespace(ctx=types.SimpleNamespace(preemption=True))

            async def respond(self, **kwargs):
                return FakeResponse()

        with tempfile.TemporaryDirectory() as td:
            old_cwd = os.getcwd()
            os.chdir(td)
            try:
                Path('geode.log').write_bytes(data)
                asyncio.run(mod.log_tail(FakeRequest(), None))
            finally:
                os.chdir(old_cwd)
        return sent

    def test_initial_tail_drops_partial_utf8_first_line_when_truncated(self):
        data = b'prefix-\xd0\x9f\xd1\x80\xd0\xb8\xd0\xb2\xd0\xb5\xd1\x82\nsecond line\n'
        sent = self._run_tail(data, initial_max_bytes=16)
        self.assertEqual(sent, ['data: second line\n\n'])

    def test_initial_tail_keeps_first_line_when_starting_at_zero(self):
        data = b'first line\nsecond line\n'
        sent = self._run_tail(data, initial_max_bytes=1024)
        self.assertEqual(sent, ['data: first line\n\n', 'data: second line\n\n'])

    def test_initial_tail_keeps_single_oversized_line_without_newline(self):
        data = b'abcdefghijklmnopqrstuvwxyz'
        sent = self._run_tail(data, initial_max_bytes=10)
        self.assertEqual(sent, ['data: qrstuvwxyz\n\n'])


if __name__ == '__main__':
    unittest.main()
