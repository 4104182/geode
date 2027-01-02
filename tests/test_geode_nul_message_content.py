import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_geode_module():
    stubs = {}

    def ensure(name, **attrs):
        mod = types.ModuleType(name)
        for k, v in attrs.items():
            setattr(mod, k, v)
        stubs[name] = mod
        return mod

    from typing import Literal as _Literal
    ensure('typing_extensions', Literal=_Literal)
    ensure('src.handlers.loop', LoopHandler=lambda: types.SimpleNamespace(
        loop=lambda *a, **k: (lambda fn: fn),
        add_loop=lambda *a, **k: None,
        start_looper=lambda *a, **k: None,
    ))
    ensure('src.handlers.restoration', RestorationHandler=object)
    ensure('src.models.messages', DiscordMessage=object, Message=object)
    ensure('src.server', BedrockServer=object)
    ensure('src.updates', UpdateManager=object)
    ensure('src.handlers.config', ConfigHandler=lambda: types.SimpleNamespace(get=lambda *a, **k: None))
    ensure('sanic')
    ensure('sanic.exceptions', SanicException=Exception)
    ensure(
        'sanic.log',
        logger=types.SimpleNamespace(info=lambda *a, **k: None, error=lambda *a, **k: None),
        Colors=types.SimpleNamespace(PURPLE='', YELLOW='', END=''),
    )

    saved = {k: sys.modules.get(k) for k in stubs}
    try:
        sys.modules.update(stubs)
        path = Path(__file__).resolve().parent.parent / 'src' / 'geode.py'
        spec = importlib.util.spec_from_file_location('geode_nul_content_test', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        for k, prev in saved.items():
            if prev is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = prev


class GeodeNulMessageContentTest(unittest.TestCase):
    def setUp(self):
        self.mod = _load_geode_module()
        self.geode = object.__new__(self.mod.Geode)
        self.loops = []
        self.emitted = []
        self.geode.looper = types.SimpleNamespace(add_loop=lambda *a, **k: self.loops.append((a, k)))
        self.geode.server = types.SimpleNamespace(
            running=True,
            emit=lambda *a, **k: self.emitted.append((a, k)),
        )

    def test_schedule_message_rejects_nul_byte(self):
        msg = types.SimpleNamespace(content='hi\x00there', type='message', interval_seconds=10, repetitions=1)
        with self.assertRaises(ValueError):
            asyncio.run(self.geode.schedule_message(msg))
        self.assertEqual(self.loops, [])

    def test_relay_discord_message_rejects_nul_byte(self):
        msg = types.SimpleNamespace(content='hi\x00there', sender='Alice')
        with self.assertRaises(ValueError):
            asyncio.run(self.geode.relay_discord_message(msg))
        self.assertEqual(self.emitted, [])

    def test_valid_messages_still_work(self):
        msg = types.SimpleNamespace(content='hello', type='message', interval_seconds=10, repetitions=1)
        dmsg = types.SimpleNamespace(content='hello', sender='Alice')
        asyncio.run(self.geode.schedule_message(msg))
        asyncio.run(self.geode.relay_discord_message(dmsg))
        self.assertEqual(len(self.loops), 1)
        self.assertEqual(len(self.emitted), 1)


if __name__ == '__main__':
    unittest.main()
