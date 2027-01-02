import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_messages_route():
    sanic = types.ModuleType("sanic")

    class Blueprint:
        def __init__(self, *a, **kw):
            pass

        def post(self, *a, **kw):
            return lambda fn: fn

    sanic.Blueprint = Blueprint
    sanic.empty = lambda status=200: {"status": status}
    sys.modules["sanic"] = sanic

    sanic_exc = types.ModuleType("sanic.exceptions")

    class SanicException(Exception):
        def __init__(self, message="", status_code=500):
            super().__init__(message)
            self.status_code = status_code

    sanic_exc.SanicException = SanicException
    sys.modules["sanic.exceptions"] = sanic_exc

    se = types.ModuleType("sanic_ext")
    se.validate = lambda *a, **kw: (lambda fn: fn)

    class _OA:
        def definition(self, *a, **kw):
            return lambda fn: fn

    se.openapi = _OA()
    sys.modules["sanic_ext"] = se
    seo = types.ModuleType("sanic_ext.extensions.openapi")
    seod = types.ModuleType("sanic_ext.extensions.openapi.definitions")

    class RequestBody:
        def __init__(self, *a, **kw):
            pass

    class Response:
        def __init__(self, *a, **kw):
            pass

    seod.RequestBody = RequestBody
    seod.Response = Response
    sys.modules["sanic_ext.extensions"] = types.ModuleType("sanic_ext.extensions")
    sys.modules["sanic_ext.extensions.openapi"] = seo
    sys.modules["sanic_ext.extensions.openapi.definitions"] = seod

    geode_mod = types.ModuleType("src.geode")

    class Geode:
        pass

    geode_mod.Geode = Geode
    sys.modules["src.geode"] = geode_mod

    mm = types.ModuleType("src.models.messages")

    class Message:
        pass

    class DiscordMessage:
        pass

    mm.Message = Message
    mm.DiscordMessage = DiscordMessage
    sys.modules["src.models.messages"] = mm

    target = Path(__file__).resolve().parents[1] / "src" / "routes" / "messages.py"
    spec = importlib.util.spec_from_file_location("messages_route_discord_under_test", target)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod, SanicException


class TestMessagesRouteDiscordMissingBody(unittest.TestCase):
    def test_missing_body_or_attrs_raises_400(self):
        mod, SanicException = _load_messages_route()

        class FakeGeode:
            async def relay_discord_message(self, body):
                raise AssertionError("should not be called")

        for bad_body in (
            None,
            types.SimpleNamespace(),
            types.SimpleNamespace(content="hello"),
            types.SimpleNamespace(content="hello", sender="a\nb"),
        ):
            with self.subTest(bad_body=bad_body):
                with self.assertRaises(SanicException) as ctx:
                    asyncio.run(mod.discord_message(None, FakeGeode(), bad_body))
                self.assertEqual(ctx.exception.status_code, 400)

    def test_valid_discord_message_is_relayed(self):
        mod, _ = _load_messages_route()
        relayed = []

        class FakeGeode:
            async def relay_discord_message(self, body):
                relayed.append((body.sender, body.content))

        res = asyncio.run(
            mod.discord_message(None, FakeGeode(), types.SimpleNamespace(sender="alice", content="hello"))
        )
        self.assertEqual(res["status"], 201)
        self.assertEqual(relayed, [("alice", "hello")])


if __name__ == "__main__":
    unittest.main()
