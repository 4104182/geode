import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import AsyncMock


def _load_relay_module():
    post_mock = AsyncMock()
    stubs = {}

    def ensure(name, **attrs):
        mod = types.ModuleType(name)
        for k, v in attrs.items():
            setattr(mod, k, v)
        stubs[name] = mod
        return mod

    ensure('httpx')
    ensure('nexuscore', AuthenticatedClient=object)
    ensure('nexuscore.api')
    ensure(
        'nexuscore.api.webhook_relay',
        server_relay_v_1_relay_post=types.SimpleNamespace(asyncio=post_mock),
    )
    ensure(
        'nexuscore.models',
        RelayModel=lambda **kwargs: kwargs,
        RelayModelType=types.SimpleNamespace(START='START', STOP='STOP', CRASH='CRASH', OTHER='OTHER'),
    )

    saved = {k: sys.modules.get(k) for k in stubs}
    try:
        sys.modules.update(stubs)
        path = Path(__file__).resolve().parent.parent / 'src' / 'handlers' / 'relay.py'
        spec = importlib.util.spec_from_file_location('relay_none_client_test', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod, post_mock
    finally:
        for k, prev in saved.items():
            if prev is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = prev


class RelayHandlerNoneClientTest(unittest.TestCase):
    def setUp(self):
        self.mod, self.post_mock = _load_relay_module()

    def test_skips_post_when_client_is_none(self):
        asyncio.run(self.mod.RelayHandler.relay_message(None, 'hello'))
        self.post_mock.assert_not_awaited()

    def test_posts_when_client_is_present(self):
        asyncio.run(self.mod.RelayHandler.relay_message('fake-client', 'hello'))
        self.post_mock.assert_awaited_once()


if __name__ == '__main__':
    unittest.main()
