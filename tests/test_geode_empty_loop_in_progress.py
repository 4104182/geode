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
        spec = importlib.util.spec_from_file_location('geode_empty_loop_test', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        for k, prev in saved.items():
            if prev is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = prev


class GeodeEmptyLoopInProgressTest(unittest.TestCase):
    def setUp(self):
        self.mod = _load_geode_module()
        self.geode = object.__new__(self.mod.Geode)
        self.geode.server = types.SimpleNamespace(
            status='started',
            online_players=AsyncMock(return_value=[]),
        )
        self.geode.empty_since = datetime.now() - timedelta(minutes=30)

    def test_skips_available_update_check_when_update_in_progress(self):
        available_mock = AsyncMock(return_value='1.21.1')
        apply_mock = AsyncMock()
        self.geode.updates = types.SimpleNamespace(
            in_progress=True,
            available_update=available_mock,
            apply=apply_mock,
        )
        asyncio.run(self.geode.update_if_empty_loop())
        available_mock.assert_not_awaited()
        apply_mock.assert_not_awaited()


if __name__ == '__main__':
    unittest.main()
