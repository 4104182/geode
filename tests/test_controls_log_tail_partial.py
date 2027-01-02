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
        spec = importlib.util.spec_from_file_location('controls_route_partial_test', route_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v


class TestControlsLogTailPartialLine(unittest.TestCase):
    def test_waits_for_trailing_newline_before_emitting_line(self):
        mod = _load_controls_route()
        sent = []
        polls = 0

        class FakeResponse:
            async def send(self, chunk):
                sent.append(chunk)

        class FakeTransport:
            def is_closing(self):
                return polls >= 2

        class FakeRequest:
            transport = FakeTransport()
            app = types.SimpleNamespace(ctx=types.SimpleNamespace(preemption=False))

            async def respond(self, **kwargs):
                return FakeResponse()

        async def fake_sleep(_s):
            nonlocal polls
            polls += 1
            if polls == 1:
                with open('geode.log', 'ab') as f:
                    f.write(b'world\n')

        orig_sleep = mod.asyncio.sleep
        mod.asyncio.sleep = fake_sleep
        try:
            with tempfile.TemporaryDirectory() as td:
                old_cwd = os.getcwd()
                os.chdir(td)
                try:
                    Path('geode.log').write_bytes(b'hello ')
                    asyncio.run(mod.log_tail(FakeRequest(), None))
                finally:
                    os.chdir(old_cwd)
        finally:
            mod.asyncio.sleep = orig_sleep

        self.assertEqual(sent, ['data: hello world\n\n'])

    def test_emits_oversized_line_without_newline_immediately(self):
        mod = _load_controls_route()
        mod.LOG_CHUNK_MAX_BYTES = 5
        sent = []
        polls = 0

        class FakeResponse:
            async def send(self, chunk):
                sent.append(chunk)

        class FakeTransport:
            def is_closing(self):
                return polls >= 1

        class FakeRequest:
            transport = FakeTransport()
            app = types.SimpleNamespace(ctx=types.SimpleNamespace(preemption=False))

            async def respond(self, **kwargs):
                return FakeResponse()

        async def fake_sleep(_s):
            nonlocal polls
            polls += 1

        orig_sleep = mod.asyncio.sleep
        mod.asyncio.sleep = fake_sleep
        try:
            with tempfile.TemporaryDirectory() as td:
                old_cwd = os.getcwd()
                os.chdir(td)
                try:
                    Path('geode.log').write_bytes(b'line1\n')
                    with open('geode.log', 'ab') as f:
                        f.write(b'12345')
                    asyncio.run(mod.log_tail(FakeRequest(), None))
                finally:
                    os.chdir(old_cwd)
        finally:
            mod.asyncio.sleep = orig_sleep

        self.assertEqual(sent, ['data: line1\n\n', 'data: 12345\n\n'])


if __name__ == '__main__':
    unittest.main()
