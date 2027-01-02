import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from typing import Literal


def _load_geode_module():
    repo_root = Path(__file__).resolve().parent.parent

    class _FakeLooper:
        def loop(self, *a, **k):
            return lambda fn: fn

        def add_loop(self, *a, **k):
            pass

        async def start_looper(self, geode):
            return None

    class _FakeConfig:
        def get(self, key):
            return None

    class _FakeServer:
        running = True
        status = 'started'

        def __init__(self):
            self.commands = []

        async def send_command(self, cmd):
            self.commands.append(cmd)

    class _FakeUpdates:
        in_progress = False

        def __init__(self, geode):
            pass

    stubs = {}

    def ensure(name, **attrs):
        m = types.ModuleType(name)
        for k, v in attrs.items():
            setattr(m, k, v)
        stubs[name] = m
        return m

    ensure('typing_extensions', Literal=Literal)
    ensure('sanic')
    ensure('sanic.exceptions', SanicException=Exception)
    ensure('sanic.log', logger=types.SimpleNamespace(info=lambda *a, **k: None, error=lambda *a, **k: None), Colors=types.SimpleNamespace(PURPLE='', YELLOW='', END=''))
    ensure('src.handlers.loop', LoopHandler=_FakeLooper)
    ensure('src.handlers.restoration', RestorationHandler=object)
    ensure('src.models.messages', DiscordMessage=object, Message=object)
    ensure('src.server', BedrockServer=_FakeServer)
    ensure('src.updates', UpdateManager=_FakeUpdates)
    ensure('src.handlers.config', ConfigHandler=_FakeConfig)

    saved = {k: sys.modules.get(k) for k in stubs}
    try:
        sys.modules.update(stubs)
        spec = importlib.util.spec_from_file_location(
            'geode_initiate_save_type_test',
            repo_root / 'src' / 'geode.py',
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        for k, prev in saved.items():
            if prev is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = prev


class GeodeInitiateSaveTypeTest(unittest.TestCase):
    def test_rejects_invalid_save_type_without_changing_status_or_sending_command(self):
        async def _run():
            mod = _load_geode_module()
            g = mod.Geode()
            for bad in ('', 'restore', 'backup ', None):
                with self.subTest(save_type=bad):
                    with self.assertRaises(ValueError):
                        await g.initiate_save(bad)
            self.assertEqual(g.server.status, 'started')
            self.assertEqual(g.server.commands, [])
            await g._looper_task

        asyncio.run(_run())

    def test_allows_backup_and_map_update(self):
        async def _run():
            mod = _load_geode_module()
            for valid in ('backup', 'map_update'):
                with self.subTest(save_type=valid):
                    g = mod.Geode()
                    await g.initiate_save(valid)
                    self.assertEqual(g.server.status, valid)
                    self.assertEqual(g.server.commands, ['save hold'])
                    await g._looper_task

        asyncio.run(_run())


if __name__ == '__main__':
    unittest.main()
