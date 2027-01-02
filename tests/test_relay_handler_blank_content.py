import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_relay_handler(post_calls):
    httpx_mod = types.ModuleType("httpx")
    nexuscore_mod = types.ModuleType("nexuscore")
    nexuscore_mod.AuthenticatedClient = object
    api_mod = types.ModuleType("nexuscore.api")
    webhook_mod = types.ModuleType("nexuscore.api.webhook_relay")
    post_mod = types.ModuleType("nexuscore.api.webhook_relay.server_relay_v_1_relay_post")

    async def _fake_asyncio(client, body):
        post_calls.append(body)

    post_mod.asyncio = _fake_asyncio
    webhook_mod.server_relay_v_1_relay_post = post_mod

    models_mod = types.ModuleType("nexuscore.models")

    class _RelayModelType:
        START = "START"
        STOP = "STOP"
        CRASH = "CRASH"
        OTHER = "OTHER"

    class _RelayModel:
        def __init__(self, **kwargs):
            self.__dict__.update(kwargs)

    models_mod.RelayModelType = _RelayModelType
    models_mod.RelayModel = _RelayModel

    saved = {}
    overrides = {
        "httpx": httpx_mod,
        "nexuscore": nexuscore_mod,
        "nexuscore.api": api_mod,
        "nexuscore.api.webhook_relay": webhook_mod,
        "nexuscore.api.webhook_relay.server_relay_v_1_relay_post": post_mod,
        "nexuscore.models": models_mod,
    }
    for name, mod in overrides.items():
        saved[name] = sys.modules.get(name)
        sys.modules[name] = mod

    try:
        spec = importlib.util.spec_from_file_location(
            "relay_under_test",
            Path("src/handlers/relay.py"),
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.RelayHandler
    finally:
        for name, old in saved.items():
            if old is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = old


class TestRelayHandlerBlankContent(unittest.TestCase):
    def test_rejects_blank_and_non_string_message_and_announcement(self):
        post_calls = []
        handler = _load_relay_handler(post_calls)

        for method_name in ("relay_message", "relay_announcement"):
            method = getattr(handler, method_name)
            for bad_content in ("", "   ", "\n\t", None):
                with self.subTest(method=method_name, content=bad_content):
                    with self.assertRaises(ValueError):
                        asyncio.run(method(object(), bad_content))

        self.assertEqual(post_calls, [])


if __name__ == "__main__":
    unittest.main()
