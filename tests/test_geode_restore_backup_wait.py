import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from typing import Literal


def _load_geode():
    module_names = (
        'sanic',
        'sanic.exceptions',
        'sanic.log',
        'typing_extensions',
        'src.handlers.loop',
        'src.handlers.restoration',
        'src.models.messages',
        'src.server',
        'src.updates',
        'src.handlers.config',
    )
    saved = {name: sys.modules.get(name) for name in module_names}
    for name in module_names:
        sys.modules[name] = types.ModuleType(name)

    sys.modules['typing_extensions'].Literal = Literal
    sys.modules['sanic.exceptions'].SanicException = Exception
    sys.modules['sanic.log'].logger = types.SimpleNamespace(info=lambda *a, **kw: None, error=lambda *a, **kw: None)
    sys.modules['sanic.log'].Colors = types.SimpleNamespace(PURPLE='', END='', YELLOW='')

    class _FakeLoopHandler:
        def loop(self, *args, **kwargs):
            return lambda fn: fn

    class _FakeRestorationHandler:
        def __init__(self, backup_path):
            self.backup_path = backup_path

        async def restore_backup(self):
            pass

    sys.modules['src.handlers.loop'].LoopHandler = _FakeLoopHandler
    sys.modules['src.handlers.restoration'].RestorationHandler = _FakeRestorationHandler
    sys.modules['src.models.messages'].DiscordMessage = object
    sys.modules['src.models.messages'].Message = object
    sys.modules['src.server'].BedrockServer = object
    sys.modules['src.updates'].UpdateManager = lambda _g: None
    sys.modules['src.handlers.config'].ConfigHandler = lambda: {}

    try:
        geode_path = Path(__file__).resolve().parent.parent / 'src' / 'geode.py'
        spec = importlib.util.spec_from_file_location('geode_restore_wait_test', geode_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        for name, prev in saved.items():
            if prev is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = prev


class TestGeodeRestoreBackupWait(unittest.TestCase):
    def test_restore_backup_raises_if_server_stops_during_backup(self):
        mod = _load_geode()
        orig_sleep = asyncio.sleep

        async def fast_sleep(_s):
            await orig_sleep(0)

        mod.asyncio.sleep = fast_sleep
        try:
            g = object.__new__(mod.Geode)

            class FakeServer:
                status = 'started'

                async def send_command(self, _cmd):
                    self.status = 'stopped'

                async def stop(self):
                    pass

                async def start(self):
                    pass

            g.server = FakeServer()
            with self.assertRaises(RuntimeError) as ctx:
                asyncio.run(asyncio.wait_for(g.restore_backup('b1.zip'), timeout=0.5))
            self.assertIn('stopped', str(ctx.exception))
        finally:
            mod.asyncio.sleep = orig_sleep

    def test_restore_backup_proceeds_when_backup_finishes_normally(self):
        mod = _load_geode()
        orig_sleep = asyncio.sleep
        events = []

        async def fast_sleep(_s):
            await orig_sleep(0)

        mod.asyncio.sleep = fast_sleep
        try:
            g = object.__new__(mod.Geode)

            class FakeServer:
                status = 'started'

                async def send_command(self, cmd):
                    events.append(cmd)
                    self.status = 'started'

                async def stop(self):
                    events.append('stop')
                    self.status = 'stopped'

                async def start(self):
                    events.append('start')
                    self.status = 'started'

            g.server = FakeServer()
            asyncio.run(asyncio.wait_for(g.restore_backup('b1.zip'), timeout=0.5))
            self.assertEqual(events, ['save hold', 'stop', 'start'])
        finally:
            mod.asyncio.sleep = orig_sleep


if __name__ == '__main__':
    unittest.main()
