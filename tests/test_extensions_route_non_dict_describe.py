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
        "sanic.exceptions",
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

        class _DummySanicException(Exception):
            def __init__(self, message="", status_code=500):
                super().__init__(message)
                self.status_code = status_code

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
        sys.modules["sanic.exceptions"].SanicException = _DummySanicException
        sys.modules["sanic_ext"].openapi = _DummyOpenAPI()
        sys.modules["sanic_ext.extensions.openapi.definitions"].Response = lambda *a, **kw: None
        sys.modules["src.geode"].Geode = object
        sys.modules["src.models.extensions"].ExtensionList = _DummyExtensionList

        spec = importlib.util.spec_from_file_location("extensions_route_under_test", root / "src" / "routes" / "extensions.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module, _DummySanicException
    finally:
        for name, old in saved.items():
            if old is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = old


class TestExtensionsRouteNonDictDescribe(unittest.TestCase):
    def setUp(self):
        self.mod, self.SanicException = _load_extensions_route()

    def test_raises_sanic_500_for_non_dict_describe(self):
        for bad in [None, [], "bad", 123]:
            with self.subTest(bad=bad):
                class _FakeExtensions:
                    async def describe(inner_self):
                        return bad

                geode = types.SimpleNamespace(
                    server=types.SimpleNamespace(
                        extensions=_FakeExtensions(),
                        running=False,
                        startup_log="",
                        startup_log_complete=lambda: False,
                    )
                )
                with self.assertRaises(self.SanicException) as ctx:
                    asyncio.run(self.mod.list_extensions(None, geode))
                self.assertEqual(ctx.exception.status_code, 500)


if __name__ == "__main__":
    unittest.main()
