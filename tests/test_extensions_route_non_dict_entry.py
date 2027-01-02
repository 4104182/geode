import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_extensions_route():
    sanic = types.ModuleType("sanic")

    class Blueprint:
        def __init__(self, *a, **kw):
            pass

        def get(self, *a, **kw):
            return lambda fn: fn

    sanic.Blueprint = Blueprint
    sanic.json = lambda data: data
    sys.modules["sanic"] = sanic

    se = types.ModuleType("sanic_ext")

    class _OA:
        def definition(self, *a, **kw):
            return lambda fn: fn

    se.openapi = _OA()
    sys.modules["sanic_ext"] = se
    seo = types.ModuleType("sanic_ext.extensions.openapi")
    seod = types.ModuleType("sanic_ext.extensions.openapi.definitions")

    class Response:
        def __init__(self, *a, **kw):
            pass

    seod.Response = Response
    sys.modules["sanic_ext.extensions"] = types.ModuleType("sanic_ext.extensions")
    sys.modules["sanic_ext.extensions.openapi"] = seo
    sys.modules["sanic_ext.extensions.openapi.definitions"] = seod

    geode_mod = types.ModuleType("src.geode")

    class Geode:
        pass

    geode_mod.Geode = Geode
    sys.modules["src.geode"] = geode_mod

    models_ext = types.ModuleType("src.models.extensions")

    class ExtensionList:
        def __init__(self, **kw):
            self.data = kw

        def model_dump(self):
            return self.data

        @classmethod
        def doc_schema(cls):
            return {}

    models_ext.ExtensionList = ExtensionList
    sys.modules["src.models.extensions"] = models_ext

    target = Path(__file__).resolve().parents[1] / "src" / "routes" / "extensions.py"
    spec = importlib.util.spec_from_file_location("ext_route_under_test", target)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestExtensionsRouteNonDictEntry(unittest.TestCase):
    def test_skips_non_dict_and_handles_missing_name(self):
        mod = _load_extensions_route()

        class FakeExt:
            async def describe(self):
                return {
                    "managed": [
                        None,
                        "invalid",
                        123,
                        {"state": "installed"},
                        {"name": "ok", "state": "installed"},
                    ],
                    "unmanaged": [],
                }

            async def load_problems(self, log):
                return {"ok": ["warn"]}

        class FakeServer:
            running = True
            startup_log = []
            extensions = FakeExt()

            def startup_log_complete(self):
                return True

        class FakeGeode:
            server = FakeServer()

        result = asyncio.run(mod.list_extensions(None, FakeGeode()))
        self.assertEqual(
            result["managed"],
            [
                {"state": "installed", "load_problems": None},
                {"name": "ok", "state": "installed", "load_problems": ["warn"]},
            ],
        )


if __name__ == "__main__":
    unittest.main()
