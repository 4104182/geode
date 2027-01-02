import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest import mock


def _load_messages_route():
    sanic_mod = types.ModuleType('sanic')
    sanic_mod.Blueprint = lambda *a, **k: type('BP', (), {
        'post': lambda self, *a, **k: (lambda fn: fn),
    })()
    sanic_mod.empty = lambda status=200: {'status': status}

    sanic_exc = types.ModuleType('sanic.exceptions')

    class SanicException(Exception):
        def __init__(self, msg, status_code=500):
            super().__init__(msg)
            self.status_code = status_code

    sanic_exc.SanicException = SanicException

    sanic_ext = types.ModuleType('sanic_ext')
    sanic_ext.validate = lambda *a, **k: (lambda fn: fn)
    sanic_ext.openapi = type('O', (), {'definition': lambda *a, **k: (lambda fn: fn)})()

    openapi_defs = types.ModuleType('sanic_ext.extensions.openapi.definitions')
    openapi_defs.RequestBody = lambda *a, **k: None
    openapi_defs.Response = lambda *a, **k: None

    geode_mod = types.ModuleType('src.geode')
    geode_mod.Geode = object

    msg_models = types.ModuleType('src.models.messages')
    msg_models.DiscordMessage = object
    msg_models.Message = object

    stubs = {
        'sanic': sanic_mod,
        'sanic.exceptions': sanic_exc,
        'sanic_ext': sanic_ext,
        'sanic_ext.extensions.openapi.definitions': openapi_defs,
        'src.geode': geode_mod,
        'src.models.messages': msg_models,
    }
    route_path = Path(__file__).resolve().parent.parent / 'src' / 'routes' / 'messages.py'
    with mock.patch.dict(sys.modules, stubs):
        spec = importlib.util.spec_from_file_location('messages_route_under_test', route_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    return mod, SanicException


class TestMessagesDiscordSenderControlChars(unittest.TestCase):
    def test_rejects_control_characters(self):
        mod, SanicException = _load_messages_route()
        relayed = []

        async def fake_relay(body):
            relayed.append(body.sender)

        geode = types.SimpleNamespace(relay_discord_message=fake_relay)
        for bad in ('bot\x1b[31m', 'bot\x07', 'bot\x7f', 'bot\nname', 'bot\rname', 'bot\x00name'):
            with self.assertRaises(SanicException) as ctx:
                asyncio.run(mod.discord_message(None, geode, types.SimpleNamespace(content='hi', sender=bad)))
            self.assertEqual(ctx.exception.status_code, 400)
        self.assertEqual(relayed, [])

    def test_accepts_valid_sender(self):
        mod, _ = _load_messages_route()
        relayed = []

        async def fake_relay(body):
            relayed.append(body.sender)

        geode = types.SimpleNamespace(relay_discord_message=fake_relay)
        res = asyncio.run(mod.discord_message(None, geode, types.SimpleNamespace(content='hi', sender='Alice')))
        self.assertEqual(res['status'], 201)
        self.assertEqual(relayed, ['Alice'])


if __name__ == '__main__':
    unittest.main()
