import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_geode_module():
    path = Path(__file__).resolve().parents[1] / 'src' / 'geode.py'
    saved = {}
    calls = []

    def install(name, module):
        saved[name] = sys.modules.get(name)
        sys.modules[name] = module

    class _FakeServer:
        def __init__(self):
            calls.append(self)

    class _FakeLooper:
        async def start_looper(self, geode):
            return None

        def add_loop(self, *args, **kwargs):
            return None

        def loop(self, *args, **kwargs):
            return lambda fn: fn

    class _FakeConfig(dict):
        pass

    loop_mod = types.ModuleType('src.handlers.loop')
    loop_mod.LoopHandler = _FakeLooper

    restoration_mod = types.ModuleType('src.handlers.restoration')
    restoration_mod.RestorationHandler = object

    messages_mod = types.ModuleType('src.models.messages')
    messages_mod.DiscordMessage = object
    messages_mod.Message = object

    server_mod = types.ModuleType('src.server')
    server_mod.BedrockServer = _FakeServer

    updates_mod = types.ModuleType('src.updates')
    updates_mod.UpdateManager = lambda geode: None

    config_mod = types.ModuleType('src.handlers.config')
    config_mod.ConfigHandler = _FakeConfig

    sanic_exc = types.ModuleType('sanic.exceptions')
    sanic_exc.SanicException = Exception

    sanic_log = types.ModuleType('sanic.log')
    sanic_log.logger = types.SimpleNamespace(info=lambda *a, **kw: None, error=lambda *a, **kw: None)
    sanic_log.Colors = types.SimpleNamespace(PURPLE='', END='', YELLOW='')

    install('src.handlers.loop', loop_mod)
    install('src.handlers.restoration', restoration_mod)
    install('src.models.messages', messages_mod)
    install('src.server', server_mod)
    install('src.updates', updates_mod)
    install('src.handlers.config', config_mod)
    install('sanic.exceptions', sanic_exc)
    install('sanic.log', sanic_log)

    try:
        spec = importlib.util.spec_from_file_location('_geode_init_test', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod, calls
    finally:
        for name, prev in saved.items():
            if prev is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = prev


class GeodeInitServerDefaultTest(unittest.IsolatedAsyncioTestCase):
    async def test_bedrock_server_not_instantiated_at_import_and_not_shared(self):
        mod, calls = _load_geode_module()
        self.assertEqual(len(calls), 0, 'BedrockServer must not be instantiated at import time')
        g1 = mod.Geode()
        g2 = mod.Geode()
        await asyncio.sleep(0)
        self.assertEqual(len(calls), 2)
        self.assertIsNot(g1.server, g2.server)

    async def test_uses_explicit_server_when_provided(self):
        mod, calls = _load_geode_module()
        custom = object()
        g = mod.Geode(server=custom)
        await asyncio.sleep(0)
        self.assertEqual(len(calls), 0)
        self.assertIs(g.server, custom)


if __name__ == '__main__':
    unittest.main()
