import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_relay_handler(calls):
    httpx_mod = types.ModuleType("httpx")
    nexus_mod = types.ModuleType("nexuscore")
    nexus_mod.AuthenticatedClient = object

    api_mod = types.ModuleType("nexuscore.api")
    relay_api_mod = types.ModuleType("nexuscore.api.webhook_relay")
    post_mod = types.ModuleType("nexuscore.api.webhook_relay.server_relay_v_1_relay_post")

    async def _asyncio(client, body):
        calls.append((client, body))

    post_mod.asyncio = _asyncio
    relay_api_mod.server_relay_v_1_relay_post = post_mod
    api_mod.webhook_relay = relay_api_mod

    models_mod = types.ModuleType("nexuscore.models")

    class _RelayModel:
        def __init__(self, **kwargs):
            self.__dict__.update(kwargs)

    class _RelayModelType:
        START = "start"
        STOP = "stop"
        CRASH = "crash"
        OTHER = "other"

    models_mod.RelayModel = _RelayModel
    models_mod.RelayModelType = _RelayModelType

    overrides = {
        "httpx": httpx_mod,
        "nexuscore": nexus_mod,
        "nexuscore.api": api_mod,
        "nexuscore.api.webhook_relay": relay_api_mod,
        "nexuscore.api.webhook_relay.server_relay_v_1_relay_post": post_mod,
        "nexuscore.models": models_mod,
    }
    saved = {k: sys.modules.get(k) for k in overrides}
    sys.modules.update(overrides)
    try:
        spec = importlib.util.spec_from_file_location(
            "src.handlers.relay",
            Path("src/handlers/relay.py"),
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.RelayHandler
    finally:
        for k, old in saved.items():
            if old is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = old


class TestRelayContentNul(unittest.TestCase):
    def test_relay_message_and_announcement_reject_nul_bytes(self):
        calls = []
        RelayHandler = _load_relay_handler(calls)
        with self.assertRaises(ValueError):
            asyncio.run(RelayHandler.relay_message(object(), "hello\x00world"))
        with self.assertRaises(ValueError):
            asyncio.run(RelayHandler.relay_announcement(object(), "notice\x00now"))
        self.assertEqual(calls, [])

    def test_relay_message_and_announcement_allow_valid_content(self):
        calls = []
        RelayHandler = _load_relay_handler(calls)
        asyncio.run(RelayHandler.relay_message(object(), "hello world"))
        asyncio.run(RelayHandler.relay_announcement(object(), "notice now"))
        self.assertEqual(len(calls), 2)


if __name__ == "__main__":
    unittest.main()
