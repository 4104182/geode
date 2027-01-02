import asyncio
import importlib.util
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path


def _load_controls_module():
    """Load src/routes/controls.py directly with lightweight stubs for optional runtime deps."""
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

        def post(self, *args, **kwargs):
            return lambda fn: fn

        def get(self, *args, **kwargs):
            return lambda fn: fn

    ensure('sanic', Request=object, Blueprint=_DummyBlueprint, empty=lambda status=200: status)
    ensure('sanic.exceptions', SanicException=Exception)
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
    ensure('src.models')
    ensure('src.models.controls', Command=object)

    saved = {k: sys.modules.get(k) for k in stubs}
    try:
        sys.modules.update(stubs)
        path = Path(__file__).resolve().parent.parent / 'src' / 'routes' / 'controls.py'
        spec = importlib.util.spec_from_file_location('controls_under_test', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        for k, prev in saved.items():
            if prev is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = prev


class ControlsLogTailSafetyTest(unittest.TestCase):
    def setUp(self):
        self.controls = _load_controls_module()

    def _run_log_tail_in_dir(self, cwd: Path):
        sent = []

        class _FakeResponse:
            async def send(self, data):
                sent.append(data)

        class _FakeRequest:
            transport = None
            app = types.SimpleNamespace(ctx=types.SimpleNamespace(preemption=True))

            async def respond(self, **_kwargs):
                return _FakeResponse()

        prev = os.getcwd()
        os.chdir(cwd)
        try:
            asyncio.run(self.controls.log_tail(_FakeRequest(), geode=None))
        finally:
            os.chdir(prev)
        return sent

    def test_streams_regular_log_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            log_path = Path(tmp) / 'geode.log'
            log_path.write_text('hello\nworld\n', encoding='utf-8')
            sent = self._run_log_tail_in_dir(Path(tmp))
            self.assertEqual(sent, ['data: hello\n\n', 'data: world\n\n'])

    def test_refuses_symlink_log_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            secret = Path(tmp) / 'secret.txt'
            secret.write_text('TOP_SECRET\n', encoding='utf-8')
            log_link = Path(tmp) / 'geode.log'
            log_link.symlink_to(secret)
            sent = self._run_log_tail_in_dir(Path(tmp))
            self.assertEqual(sent, [])

    def test_refuses_fifo_without_blocking(self):
        with tempfile.TemporaryDirectory() as tmp:
            fifo_path = Path(tmp) / 'geode.log'
            os.mkfifo(fifo_path)
            sent = self._run_log_tail_in_dir(Path(tmp))
            self.assertEqual(sent, [])


if __name__ == '__main__':
    unittest.main()
