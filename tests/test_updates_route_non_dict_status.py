import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_updates_route():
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
        "src.models.updates",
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

            def post(self, *args, **kwargs):
                return lambda fn: fn

        class _DummyOpenAPI:
            def definition(self, *args, **kwargs):
                return lambda fn: fn

        class _DummyUpdateStatus:
            @classmethod
            def doc_schema(cls):
                return {}

            def __init__(self, **kwargs):
                self._data = kwargs

            def model_dump(self):
                return self._data

        sys.modules["sanic"].Blueprint = _DummyBlueprint
        sys.modules["sanic"].json = lambda data, default=None: data
        sys.modules["sanic"].empty = lambda status=200: types.SimpleNamespace(status=status)
        sys.modules["sanic.exceptions"].SanicException = _DummySanicException
        sys.modules["sanic_ext"].openapi = _DummyOpenAPI()
        sys.modules["sanic_ext.extensions.openapi.definitions"].Response = lambda *a, **kw: None
        sys.modules["src.geode"].Geode = object
        sys.modules["src.models.updates"].UpdateStatus = _DummyUpdateStatus

        spec = importlib.util.spec_from_file_location("updates_route_under_test", root / "src" / "routes" / "updates.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module, _DummySanicException
    finally:
        for name, old in saved.items():
            if old is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = old


class TestUpdatesRouteNonDictStatus(unittest.TestCase):
    def setUp(self):
        self.mod, self.SanicException = _load_updates_route()

    def test_raises_sanic_500_for_non_dict_status(self):
        for bad in [None, [], "bad", 123]:
            with self.subTest(bad=bad):
                class _FakeUpdates:
                    async def status(inner_self):
                        return bad

                geode = types.SimpleNamespace(updates=_FakeUpdates())
                with self.assertRaises(self.SanicException) as ctx:
                    asyncio.run(self.mod.update_status(None, geode))
                self.assertEqual(ctx.exception.status_code, 500)


if __name__ == "__main__":
    unittest.main()
