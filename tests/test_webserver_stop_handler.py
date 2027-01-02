import importlib.util
import logging.config
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch


def _load_webserver_module():
    path = Path(__file__).resolve().parents[1] / 'src' / 'webserver.py'
    saved = {}

    def install(name, module):
        saved[name] = sys.modules.get(name)
        sys.modules[name] = module

    class _FakeSanic:
        def __init__(self, name):
            self.name = name
            self.config = types.SimpleNamespace()
            self.ctx = types.SimpleNamespace(preemption=False)
            self.ext = types.SimpleNamespace(dependency=lambda obj: None)

        def before_server_start(self, fn):
            return fn

        def before_server_stop(self, fn):
            return fn

        def blueprint(self, bp):
            return None

        def run(self, *args, **kwargs):
            return None

    sanic_mod = types.ModuleType('sanic')
    sanic_mod.Sanic = _FakeSanic

    geode_mod = types.ModuleType('src.geode')
    geode_mod.Geode = object

    routes_mod = types.ModuleType('src.routes')
    routes_mod.blueprint_group = object()

    install('sanic', sanic_mod)
    install('src.geode', geode_mod)
    install('src.routes', routes_mod)

    try:
        with patch.object(logging.config, 'dictConfig', return_value=None):
            spec = importlib.util.spec_from_file_location('_geode_webserver_test', path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod
    finally:
        for name, prev in saved.items():
            if prev is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = prev


class WebserverStopHandlerTest(unittest.IsolatedAsyncioTestCase):
    async def test_stop_handler_returns_cleanly_when_handler_uninitialized(self):
        mod = _load_webserver_module()
        app = types.SimpleNamespace(ctx=types.SimpleNamespace(preemption=False))
        await mod.stop_handler(app)
        self.assertTrue(app.ctx.preemption)

    async def test_stop_handler_emits_preemption_when_handler_initialized(self):
        mod = _load_webserver_module()
        events = []
        fake_server = types.SimpleNamespace(
            status='stopped',
            emit=lambda name: events.append(name),
        )
        mod.handler = types.SimpleNamespace(server=fake_server)
        app = types.SimpleNamespace(ctx=types.SimpleNamespace(preemption=False))
        await mod.stop_handler(app)
        self.assertTrue(app.ctx.preemption)
        self.assertEqual(events, ['preemption'])


if __name__ == '__main__':
    unittest.main()
