import asyncio
import sys
import types
import unittest
from unittest.mock import AsyncMock, patch


def _load_relay_handler():
    if "httpx" not in sys.modules:
        sys.modules["httpx"] = types.ModuleType("httpx")
    if "nexuscore" not in sys.modules:
        nc = types.ModuleType("nexuscore")
        nc.AuthenticatedClient = object
        api = types.ModuleType("nexuscore.api")
        wr = types.ModuleType("nexuscore.api.webhook_relay")
        post_mod = types.ModuleType("nexuscore.api.webhook_relay.server_relay_v_1_relay_post")
        post_mod.asyncio = AsyncMock()
        wr.server_relay_v_1_relay_post = post_mod
        models = types.ModuleType("nexuscore.models")
        models.RelayModel = lambda **kwargs: types.SimpleNamespace(**kwargs)
        models.RelayModelType = types.SimpleNamespace(
            START="start", STOP="stop", CRASH="crash", OTHER="other"
        )
        sys.modules["nexuscore"] = nc
        sys.modules["nexuscore.api"] = api
        sys.modules["nexuscore.api.webhook_relay"] = wr
        sys.modules["nexuscore.api.webhook_relay.server_relay_v_1_relay_post"] = post_mod
        sys.modules["nexuscore.models"] = models

    from src.handlers.relay import RelayHandler

    return RelayHandler


class TestRelayMessageControlChars(unittest.TestCase):
    def test_rejects_non_whitespace_control_chars(self):
        RelayHandler = _load_relay_handler()
        for bad in ("hi\x00there", "hi\x07there", "hi\x1b[31mthere", "hi\x7fthere"):
            with self.subTest(bad=bad):
                with patch.object(RelayHandler, "_relay", new_callable=AsyncMock) as mock_relay:
                    with self.assertRaises(ValueError):
                        asyncio.run(RelayHandler.relay_message(object(), bad))
                    mock_relay.assert_not_awaited()

    def test_allows_multiline_and_normal_content(self):
        RelayHandler = _load_relay_handler()
        with patch.object(RelayHandler, "_relay", new_callable=AsyncMock) as mock_relay:
            asyncio.run(RelayHandler.relay_message(object(), "Line 1\nLine 2\tOK"))
            mock_relay.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
