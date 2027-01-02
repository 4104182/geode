import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_geode_module():
    path = Path(__file__).resolve().parents[1] / 'src' / 'geode.py'
    saved = {}

    def install(name, module):
        saved[name] = sys.modules.get(name)
        sys.modules[name] = module

    class _FakeServer:
        pass

    class _FakeLooper:
        async def start_looper(self, geode):
            await asyncio.sleep(0)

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
    updates_mod.UpdateManager = lambda geode: object()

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
        spec = importlib.util.spec_from_file_location('_geode_looper_ref_test', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        for name, prev in saved.items():
            if prev is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = prev


class GeodeLooperTaskRefTest(unittest.IsolatedAsyncioTestCase):
    async def test_geode_retains_strong_reference_to_looper_task(self):
        mod = _load_geode_module()
        g = mod.Geode()
        self.assertIsInstance(g._looper_task, asyncio.Task)
        self.assertEqual(g._looper_task.get_name(), 'Looper')
        await g._looper_task


if __name__ == '__main__':
    unittest.main()
