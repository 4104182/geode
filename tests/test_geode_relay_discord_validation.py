import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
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
            self.emitted = []

        def emit(self, event, *args, **kwargs):
            self.emitted.append((event, args, kwargs))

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
            'geode_relay_discord_validation_test',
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


class GeodeRelayDiscordValidationTest(unittest.TestCase):
    def test_rejects_invalid_content_or_sender_without_emitting(self):
        async def _run():
            mod = _load_geode_module()
            g = mod.Geode()
            bad_cases = [
                ('', 'Alice'),
                ('   ', 'Alice'),
                (None, 'Alice'),
                ('hi', ''),
                ('hi', '   '),
                ('hi', 'Alice\nBob'),
                ('hi', 'Alice\rBob'),
                ('hi', 'Alice\x00Bob'),
                ('hi', None),
            ]
            for content, sender in bad_cases:
                with self.subTest(content=content, sender=sender):
                    msg = SimpleNamespace(content=content, sender=sender)
                    with self.assertRaises(ValueError):
                        await g.relay_discord_message(msg)
            self.assertEqual(g.server.emitted, [])
            await g._looper_task

        asyncio.run(_run())

    def test_emits_valid_discord_message_when_running(self):
        async def _run():
            mod = _load_geode_module()
            g = mod.Geode()
            msg = SimpleNamespace(content='Hello from Discord', sender='Alice')
            await g.relay_discord_message(msg)
            self.assertEqual(
                g.server.emitted,
                [('broadcast.discord', (), {'sender': 'Alice', 'content': 'Hello from Discord'})],
            )
            await g._looper_task

        asyncio.run(_run())


if __name__ == '__main__':
    unittest.main()
