import asyncio
import importlib.util
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch


def _load_controls_module():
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

    ensure('sanic', Blueprint=_DummyBlueprint, Request=object, empty=lambda status=200: {'status': status})
    ensure('sanic.exceptions', SanicException=type('SanicException', (Exception,), {}))
    ensure(
        'sanic_ext',
        validate=lambda **k: (lambda fn: fn),
        openapi=types.SimpleNamespace(definition=lambda **k: (lambda fn: fn)),
    )
    ensure('sanic_ext.extensions')
    ensure('sanic_ext.extensions.openapi')
    ensure(
        'sanic_ext.extensions.openapi.definitions',
        RequestBody=lambda *a, **k: None,
        Response=lambda *a, **k: None,
    )
    ensure('src.geode', Geode=object)
    ensure('src.models.controls', Command=object)

    saved = {k: sys.modules.get(k) for k in stubs}
    try:
        sys.modules.update(stubs)
        path = Path(__file__).resolve().parent.parent / 'src' / 'routes' / 'controls.py'
        spec = importlib.util.spec_from_file_location('controls_preemption_test', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        for k, prev in saved.items():
            if prev is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = prev


class ControlsLogTailPreemptionTest(unittest.TestCase):
    def setUp(self):
        self.controls = _load_controls_module()

    def test_polls_when_app_ctx_lacks_preemption_attribute(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            log_path = Path(tmpdir) / 'geode.log'
            log_path.write_text('initial\n', encoding='utf-8')
            sent = []
            closed = False

            class _Resp:
                async def send(self, data):
                    sent.append(data)

            class _Transport:
                def is_closing(self):
                    return closed

            class _Req:
                transport = _Transport()
                app = types.SimpleNamespace(ctx=types.SimpleNamespace())

                async def respond(self, content_type=None):
                    return _Resp()

            poll_calls = 0

            async def _fake_sleep(_delay):
                nonlocal poll_calls, closed
                poll_calls += 1
                closed = True

            cwd = os.getcwd()
            try:
                os.chdir(tmpdir)
                with patch.object(self.controls.asyncio, 'sleep', side_effect=_fake_sleep):
                    asyncio.run(self.controls.log_tail(_Req(), None))
            finally:
                os.chdir(cwd)

            self.assertEqual(sent, ['data: initial\n\n'])
            self.assertEqual(poll_calls, 1)


if __name__ == '__main__':
    unittest.main()
