import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from types import SimpleNamespace


def _load_messages_route():
    repo_root = Path(__file__).resolve().parent.parent

    class _DummyBlueprint:
        def __init__(self, *a, **k):
            pass

        def post(self, *a, **k):
            return lambda fn: fn

    class _SanicException(Exception):
        def __init__(self, message, status_code=500):
            super().__init__(message)
            self.status_code = status_code

    sanic_mod = types.ModuleType('sanic')
    sanic_mod.Blueprint = _DummyBlueprint
    sanic_mod.empty = lambda status=200: {'status': status}

    sanic_exc = types.ModuleType('sanic.exceptions')
    sanic_exc.SanicException = _SanicException

    sanic_ext = types.ModuleType('sanic_ext')
    sanic_ext.validate = lambda **k: (lambda fn: fn)
    sanic_ext.openapi = types.SimpleNamespace(definition=lambda **k: (lambda fn: fn))
    sanic_ext_ext = types.ModuleType('sanic_ext.extensions')
    sanic_ext_openapi = types.ModuleType('sanic_ext.extensions.openapi')
    sanic_ext_defs = types.ModuleType('sanic_ext.extensions.openapi.definitions')
    sanic_ext_defs.RequestBody = lambda *a, **k: None
    sanic_ext_defs.Response = lambda *a, **k: None

    src_geode = types.ModuleType('src.geode')
    src_geode.Geode = object

    src_models_messages = types.ModuleType('src.models.messages')
    src_models_messages.DiscordMessage = object
    src_models_messages.Message = object

    stubs = {
        'sanic': sanic_mod,
        'sanic.exceptions': sanic_exc,
        'sanic_ext': sanic_ext,
        'sanic_ext.extensions': sanic_ext_ext,
        'sanic_ext.extensions.openapi': sanic_ext_openapi,
        'sanic_ext.extensions.openapi.definitions': sanic_ext_defs,
        'src.geode': src_geode,
        'src.models.messages': src_models_messages,
    }
    saved = {k: sys.modules.get(k) for k in stubs}
    try:
        sys.modules.update(stubs)
        spec = importlib.util.spec_from_file_location(
            'messages_route_discord_validation_test',
            repo_root / 'src' / 'routes' / 'messages.py',
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod, _SanicException
    finally:
        for k, prev in saved.items():
            if prev is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = prev


class MessagesRouteDiscordValidationTest(unittest.TestCase):
    def test_discord_message_rejects_blank_or_invalid_sender_and_content_with_400(self):
        mod, sanic_exc = _load_messages_route()
        relayed = []

        class _FakeGeode:
            async def relay_discord_message(self, body):
                relayed.append(body)

        bad_cases = [
            ('', 'Alice'),
            ('   ', 'Alice'),
            (None, 'Alice'),
            ('hi', ''),
            ('hi', '   '),
            ('hi', 'Alice\nBob'),
            ('hi', 'Alice\rBob'),
            ('hi', 'Alice\x00Bob'),
            ('hi', None),
        ]
        for content, sender in bad_cases:
            with self.subTest(content=content, sender=sender):
                with self.assertRaises(sanic_exc) as ctx:
                    asyncio.run(mod.discord_message(None, _FakeGeode(), SimpleNamespace(content=content, sender=sender)))
                self.assertEqual(ctx.exception.status_code, 400)
        self.assertEqual(relayed, [])

    def test_discord_message_forwards_valid_payload(self):
        mod, _ = _load_messages_route()
        relayed = []

        class _FakeGeode:
            async def relay_discord_message(self, body):
                relayed.append(body)

        body = SimpleNamespace(content='Hello from Discord', sender='Alice')
        res = asyncio.run(mod.discord_message(None, _FakeGeode(), body))
        self.assertEqual(res, {'status': 201})
        self.assertEqual(relayed, [body])


if __name__ == '__main__':
    unittest.main()
