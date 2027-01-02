import asyncio
import importlib.util
import sys
import types
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from typing import Literal
from unittest.mock import AsyncMock


def _load_geode_module():
    stubs = {}

    def ensure(name, **attrs):
        mod = types.ModuleType(name)
        for k, v in attrs.items():
            setattr(mod, k, v)
        stubs[name] = mod
        return mod

    ensure('typing_extensions', Literal=Literal)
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
        spec = importlib.util.spec_from_file_location('geode_clock_rollback_test', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        for k, prev in saved.items():
            if prev is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = prev


class GeodeEmptySinceClockRollbackTest(unittest.TestCase):
    def setUp(self):
        self.mod = _load_geode_module()
        self.geode = object.__new__(self.mod.Geode)
        self.geode.server = types.SimpleNamespace(
            status='started',
            online_players=AsyncMock(return_value=[]),
        )
        self.geode.updates = types.SimpleNamespace(
            in_progress=False,
            available_update=AsyncMock(return_value=None),
            apply=AsyncMock(),
        )

    def test_resets_empty_since_when_clock_moves_backwards(self):
        future = datetime.now() + timedelta(hours=2)
        self.geode.empty_since = future
        asyncio.run(self.geode.update_if_empty_loop())
        self.assertLess(self.geode.empty_since, future)


if __name__ == '__main__':
    unittest.main()
