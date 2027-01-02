import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from typing import Literal


def _load_geode_module(updates_cfg):
    repo_root = Path(__file__).resolve().parent.parent

    class _FakeLooper:
        def __init__(self):
            self.added = []

        def loop(self, *a, **k):
            return lambda fn: fn

        def add_loop(self, *a, **k):
            self.added.append((a, k))

        async def start_looper(self, geode):
            return None

    class _FakeConfig:
        def get(self, key):
            return updates_cfg if key == 'updates' else None

    class _FakeServer:
        running = True
        status = 'started'

        async def start(self):
            return None

    class _FakeUpdates:
        in_progress = False

        def __init__(self, geode):
            pass

        async def available_update(self):
            return None

        async def apply(self):
            return None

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
            'geode_nondict_updates_test',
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


class GeodeNonDictUpdatesConfigTest(unittest.TestCase):
    def test_handles_non_dict_updates_config_in_init_and_start_server(self):
        async def _run():
            for bad_cfg in ('yes', ['a'], 123, True):
                with self.subTest(updates_cfg=bad_cfg):
                    mod = _load_geode_module(bad_cfg)
                    g = mod.Geode()
                    await g.start_server()
                    await g._looper_task

        asyncio.run(_run())


if __name__ == '__main__':
    unittest.main()
