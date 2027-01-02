import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_messages_route():
    root = Path(__file__).resolve().parent.parent
    stub_names = [
        "sanic",
        "sanic.exceptions",
        "sanic_ext",
        "sanic_ext.extensions",
        "sanic_ext.extensions.openapi",
        "sanic_ext.extensions.openapi.definitions",
        "src",
        "src.geode",
        "src.models",
        "src.models.messages",
    ]
    saved = {name: sys.modules.get(name) for name in stub_names}
    try:
        for name in stub_names:
            sys.modules[name] = types.ModuleType(name)
        sys.modules["src"].__path__ = [str(root / "src")]
        sys.modules["src.models"].__path__ = [str(root / "src" / "models")]

        class _DummySanicException(Exception):
            def __init__(self, message="", status_code=500):
                super().__init__(message)
                self.status_code = status_code

        class _DummyBlueprint:
            def __init__(self, *args, **kwargs):
                pass

            def post(self, *args, **kwargs):
                return lambda fn: fn

        class _DummyOpenAPI:
            def definition(self, *args, **kwargs):
                return lambda fn: fn

        sys.modules["sanic"].Blueprint = _DummyBlueprint
        sys.modules["sanic"].empty = lambda status=200: types.SimpleNamespace(status=status)
        sys.modules["sanic.exceptions"].SanicException = _DummySanicException
        sys.modules["sanic_ext"].openapi = _DummyOpenAPI()
        sys.modules["sanic_ext"].validate = lambda *a, **kw: (lambda fn: fn)
        sys.modules["sanic_ext.extensions.openapi.definitions"].RequestBody = lambda *a, **kw: None
        sys.modules["sanic_ext.extensions.openapi.definitions"].Response = lambda *a, **kw: None
        sys.modules["src.geode"].Geode = object
        sys.modules["src.models.messages"].DiscordMessage = object
        sys.modules["src.models.messages"].Message = object

        spec = importlib.util.spec_from_file_location("messages_route_under_test", root / "src" / "routes" / "messages.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module, _DummySanicException
    finally:
        for name, old in saved.items():
            if old is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = old


class TestMessagesRouteInvalidType(unittest.TestCase):
    def setUp(self):
        self.mod, self.SanicException = _load_messages_route()

    def test_rejects_invalid_message_type_with_400(self):
        scheduled = []

        class _FakeGeode:
            async def schedule_message(inner_self, msg):
                scheduled.append(msg)

        for bad in ["broadcast", "", None]:
            with self.subTest(bad=bad):
                body = types.SimpleNamespace(content="hello", type=bad)
                with self.assertRaises(self.SanicException) as ctx:
                    asyncio.run(self.mod.schedule_message(None, _FakeGeode(), body))
                self.assertEqual(ctx.exception.status_code, 400)
                self.assertEqual(scheduled, [])


if __name__ == "__main__":
    unittest.main()
