import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_extensions_route():
    root = Path(__file__).resolve().parent.parent
    stub_names = [
        "sanic",
        "sanic_ext",
        "sanic_ext.extensions",
        "sanic_ext.extensions.openapi",
        "sanic_ext.extensions.openapi.definitions",
        "src",
        "src.geode",
        "src.models",
        "src.models.extensions",
    ]
    saved = {name: sys.modules.get(name) for name in stub_names}
    try:
        for name in stub_names:
            sys.modules[name] = types.ModuleType(name)

        sys.modules["src"].__path__ = [str(root / "src")]
        sys.modules["src.models"].__path__ = [str(root / "src" / "models")]

        class _DummyBlueprint:
            def __init__(self, *args, **kwargs):
                pass

            def get(self, *args, **kwargs):
                return lambda fn: fn

        class _DummyOpenAPI:
            def definition(self, *args, **kwargs):
                return lambda fn: fn

        class _DummyExtensionList:
            @classmethod
            def doc_schema(cls):
                return {}

            def __init__(self, **kwargs):
                self._data = kwargs

            def model_dump(self):
                return self._data

        sys.modules["sanic"].Blueprint = _DummyBlueprint
        sys.modules["sanic"].json = lambda data: data
        sys.modules["sanic_ext"].openapi = _DummyOpenAPI()
        sys.modules["sanic_ext.extensions.openapi.definitions"].Response = lambda *a, **kw: None
        sys.modules["src.geode"].Geode = object
        sys.modules["src.models.extensions"].ExtensionList = _DummyExtensionList

        spec = importlib.util.spec_from_file_location("extensions_route_under_test", root / "src" / "routes" / "extensions.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        for name, old in saved.items():
            if old is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = old


class TestExtensionsRouteNoneManaged(unittest.TestCase):
    def setUp(self):
        self.mod = _load_extensions_route()

    def test_handles_none_managed_and_missing_name(self):
        class _FakeExtensions:
            async def describe(self):
                return {"level": "world", "managed": None, "unmanaged": []}

            async def load_problems(self, startup_log):
                return {}

        geode = types.SimpleNamespace(
            server=types.SimpleNamespace(
                extensions=_FakeExtensions(),
                running=False,
                startup_log="",
                startup_log_complete=lambda: False,
            )
        )
        result = asyncio.run(self.mod.list_extensions(None, geode))
        self.assertEqual(result["managed"], [])

    def test_handles_active_extension_missing_name(self):
        class _FakeExtensions:
            async def describe(self):
                return {
                    "level": "world",
                    "managed": [{"state": "installed"}],
                    "unmanaged": [],
                }

            async def load_problems(self, startup_log):
                return {"foo": ["err"]}

        geode = types.SimpleNamespace(
            server=types.SimpleNamespace(
                extensions=_FakeExtensions(),
                running=True,
                startup_log="log",
                startup_log_complete=lambda: True,
            )
        )
        result = asyncio.run(self.mod.list_extensions(None, geode))
        self.assertEqual(result["managed"], [{"state": "installed", "load_problems": []}])


if __name__ == "__main__":
    unittest.main()
