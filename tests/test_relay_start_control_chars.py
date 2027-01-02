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


class TestRelayStartControlChars(unittest.TestCase):
    def test_rejects_multiline_and_nul_version(self):
        calls = []
        RelayHandler = _load_relay_handler(calls)
        for bad_version in ("1.21.0\nfake", "1.21.0\rfake", "1.21.0\x00bad"):
            with self.subTest(version=bad_version):
                with self.assertRaises(ValueError):
                    asyncio.run(RelayHandler.relay_start(object(), bad_version))
        self.assertEqual(calls, [])

    def test_allows_single_line_version(self):
        calls = []
        RelayHandler = _load_relay_handler(calls)
        asyncio.run(RelayHandler.relay_start(object(), " 1.21.50 "))
        self.assertEqual(len(calls), 1)
        self.assertIn("**1.21.50**", calls[0][1].embed_content)


if __name__ == "__main__":
    unittest.main()
