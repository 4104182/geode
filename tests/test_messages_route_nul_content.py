import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_messages_route_module():
    stubs = {}

    def ensure(name, **attrs):
        mod = types.ModuleType(name)
        for k, v in attrs.items():
            setattr(mod, k, v)
        stubs[name] = mod
        return mod

    class _SanicException(Exception):
        def __init__(self, message, status_code=500):
            super().__init__(message)
            self.status_code = status_code

    class _DummyBlueprint:
        def __init__(self, *args, **kwargs):
            pass

        def post(self, *args, **kwargs):
            return lambda fn: fn

    ensure('sanic', Blueprint=_DummyBlueprint, empty=lambda status=200: {'status': status})
    ensure('sanic.exceptions', SanicException=_SanicException)
    ensure(
        'sanic_ext',
        validate=lambda **k: (lambda fn: fn),
        openapi=types.SimpleNamespace(definition=lambda **k: (lambda fn: fn)),
    )
    ensure('sanic_ext.extensions')
    ensure('sanic_ext.extensions.openapi')
    ensure(
        'sanic_ext.extensions.openapi.definitions',
        RequestBody=lambda *a, **k: None,
        Response=lambda *a, **k: None,
    )
    ensure('src.geode', Geode=object)
    ensure('src.models.messages', DiscordMessage=object, Message=object)

    saved = {k: sys.modules.get(k) for k in stubs}
    try:
        sys.modules.update(stubs)
        path = Path(__file__).resolve().parent.parent / 'src' / 'routes' / 'messages.py'
        spec = importlib.util.spec_from_file_location('messages_route_nul_test', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod, _SanicException
    finally:
        for k, prev in saved.items():
            if prev is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = prev


class _FakeGeode:
    def __init__(self):
        self.scheduled = []
        self.relayed = []

    async def schedule_message(self, body):
        self.scheduled.append(body)

    async def relay_discord_message(self, body):
        self.relayed.append(body)


class MessagesRouteNulContentTest(unittest.TestCase):
    def setUp(self):
        self.route, self.SanicException = _load_messages_route_module()

    def test_schedule_message_rejects_nul_byte_in_content(self):
        geode = _FakeGeode()
        body = types.SimpleNamespace(content='hello\x00world')
        with self.assertRaises(self.SanicException) as ctx:
            asyncio.run(self.route.schedule_message(None, geode, body))
        self.assertEqual(ctx.exception.status_code, 400)
        self.assertEqual(geode.scheduled, [])

    def test_discord_message_rejects_nul_byte_in_content(self):
        geode = _FakeGeode()
        body = types.SimpleNamespace(content='hello\x00world', sender='Alice')
        with self.assertRaises(self.SanicException) as ctx:
            asyncio.run(self.route.discord_message(None, geode, body))
        self.assertEqual(ctx.exception.status_code, 400)
        self.assertEqual(geode.relayed, [])

    def test_accepts_valid_messages(self):
        geode = _FakeGeode()
        msg = types.SimpleNamespace(content='hello world')
        dmsg = types.SimpleNamespace(content='hello world', sender='Alice')
        self.assertEqual(asyncio.run(self.route.schedule_message(None, geode, msg))['status'], 201)
        self.assertEqual(asyncio.run(self.route.discord_message(None, geode, dmsg))['status'], 201)
        self.assertEqual(len(geode.scheduled), 1)
        self.assertEqual(len(geode.relayed), 1)


if __name__ == '__main__':
    unittest.main()
