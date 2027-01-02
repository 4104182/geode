import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock


def _load_messages_module():
    if "sanic" not in sys.modules:
        sanic_mod = types.ModuleType("sanic")

        class _Blueprint:
            def __init__(self, *args, **kwargs):
                pass

            def post(self, *args, **kwargs):
                return lambda fn: fn

        sanic_mod.Blueprint = _Blueprint
        sanic_mod.empty = lambda status=200: types.SimpleNamespace(status=status)

        exc_mod = types.ModuleType("sanic.exceptions")

        class _SanicException(Exception):
            def __init__(self, message, status_code=500):
                super().__init__(message)
                self.status_code = status_code

        exc_mod.SanicException = _SanicException
        sanic_mod.exceptions = exc_mod
        sys.modules["sanic"] = sanic_mod
        sys.modules["sanic.exceptions"] = exc_mod

    if "sanic_ext" not in sys.modules:
        sanic_ext_mod = types.ModuleType("sanic_ext")

        class _OpenAPI:
            @staticmethod
            def definition(*args, **kwargs):
                return lambda fn: fn

        sanic_ext_mod.openapi = _OpenAPI
        sanic_ext_mod.validate = lambda *args, **kwargs: (lambda fn: fn)

        ext_mod = types.ModuleType("sanic_ext.extensions")
        openapi_mod = types.ModuleType("sanic_ext.extensions.openapi")
        defs_mod = types.ModuleType("sanic_ext.extensions.openapi.definitions")
        defs_mod.RequestBody = lambda *args, **kwargs: None
        defs_mod.Response = lambda *args, **kwargs: None
        sys.modules["sanic_ext"] = sanic_ext_mod
        sys.modules["sanic_ext.extensions"] = ext_mod
        sys.modules["sanic_ext.extensions.openapi"] = openapi_mod
        sys.modules["sanic_ext.extensions.openapi.definitions"] = defs_mod

    if "src.geode" not in sys.modules:
        geode_mod = types.ModuleType("src.geode")
        geode_mod.Geode = object
        sys.modules["src.geode"] = geode_mod

    if "src.models.messages" not in sys.modules:
        models_msg = types.ModuleType("src.models.messages")
        models_msg.Message = object
        models_msg.DiscordMessage = object
        sys.modules["src.models.messages"] = models_msg

    module_path = Path(__file__).resolve().parent.parent / "src" / "routes" / "messages.py"
    spec = importlib.util.spec_from_file_location("messages_route_discord_under_test", module_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module, sys.modules["sanic.exceptions"].SanicException


class TestDiscordMessageContentControlChars(unittest.TestCase):
    def test_rejects_non_whitespace_control_chars(self):
        mod, SanicException = _load_messages_module()
        for bad_content in ("hello\x00world", "hello\x07world", "hello\x1b[31mworld", "hello\x7fworld"):
            with self.subTest(bad_content=bad_content):
                geode = MagicMock()
                geode.relay_discord_message = AsyncMock()
                body = types.SimpleNamespace(content=bad_content, sender="Alice")
                with self.assertRaises(SanicException) as ctx:
                    asyncio.run(mod.discord_message(None, geode, body))
                self.assertEqual(ctx.exception.status_code, 400)
                geode.relay_discord_message.assert_not_awaited()

    def test_allows_normal_and_multiline_content(self):
        mod, _ = _load_messages_module()
        geode = MagicMock()
        geode.relay_discord_message = AsyncMock()
        body = types.SimpleNamespace(content="Line 1\nLine 2\tOK", sender="Alice")
        resp = asyncio.run(mod.discord_message(None, geode, body))
        self.assertEqual(resp.status, 201)
        geode.relay_discord_message.assert_awaited_once_with(body)


if __name__ == "__main__":
    unittest.main()
