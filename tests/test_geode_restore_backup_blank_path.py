import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from typing import Literal


def _load_geode_module(restoration_calls):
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
            self.events = []

        async def stop(self):
            self.events.append('stop')
            self.status = 'stopped'

        async def start(self):
            self.events.append('start')
            self.status = 'started'

    class _FakeUpdates:
        in_progress = False

        def __init__(self, geode):
            pass

    class _FakeRestorationHandler:
        def __init__(self, backup_path):
            self.backup_path = backup_path

        async def restore_backup(self):
            restoration_calls.append(self.backup_path)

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
    ensure('src.handlers.restoration', RestorationHandler=_FakeRestorationHandler)
    ensure('src.models.messages', DiscordMessage=object, Message=object)
    ensure('src.server', BedrockServer=_FakeServer)
    ensure('src.updates', UpdateManager=_FakeUpdates)
    ensure('src.handlers.config', ConfigHandler=_FakeConfig)

    saved = {k: sys.modules.get(k) for k in stubs}
    try:
        sys.modules.update(stubs)
        spec = importlib.util.spec_from_file_location(
            'geode_restore_blank_path_test',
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


class GeodeRestoreBackupBlankPathTest(unittest.TestCase):
    def test_rejects_blank_or_nul_backup_path_before_saving_or_stopping(self):
        async def _run():
            restoration_calls = []
            mod = _load_geode_module(restoration_calls)
            g = mod.Geode()
            saved = []

            async def _fake_save(save_type):
                saved.append(save_type)

            g.initiate_save = _fake_save

            for bad in ('', '   ', '\t\n', 'hourly/a\x00b.zip', None):
                with self.subTest(backup_path=bad):
                    with self.assertRaises(ValueError):
                        await g.restore_backup(bad)

            self.assertEqual(saved, [])
            self.assertEqual(g.server.events, [])
            self.assertEqual(restoration_calls, [])
            await g._looper_task

        asyncio.run(_run())

    def test_strips_valid_backup_path_before_restoring(self):
        async def _run():
            restoration_calls = []
            mod = _load_geode_module(restoration_calls)
            g = mod.Geode()

            async def _fake_save(save_type):
                return None

            g.initiate_save = _fake_save
            await g.restore_backup('  hourly/world.zip  ')
            self.assertEqual(restoration_calls, ['hourly/world.zip'])
            await g._looper_task

        asyncio.run(_run())


if __name__ == '__main__':
    unittest.main()
