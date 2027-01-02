import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_maps_route(resolve_hook):
    sanic = types.ModuleType("sanic")

    class Blueprint:
        def __init__(self, *a, **kw):
            pass

        def static(self, *a, **kw):
            pass

        def get(self, *a, **kw):
            return lambda fn: fn

        def post(self, *a, **kw):
            return lambda fn: fn

    sanic.Blueprint = Blueprint
    sanic.Request = object
    sanic.empty = lambda status=200: {"status": status}
    sanic.text = lambda body: {"text": body}
    sanic.file = lambda *a, **kw: {"file": a[0]}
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

    safety_mod = types.ModuleType("src.utils.safety")
    safety_mod.resolve_within = resolve_hook
    sys.modules["src.utils.safety"] = safety_mod

    target = Path(__file__).resolve().parents[1] / "src" / "routes" / "maps.py"
    spec = importlib.util.spec_from_file_location("maps_route_under_test", target)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestMapsRouteLayerControlChars(unittest.TestCase):
    def test_rejects_control_chars_before_resolve(self):
        called = []

        def hook(base, rel):
            called.append(rel)
            raise ValueError("should not be reached")

        mod = _load_maps_route(hook)
        for bad_layer in ("overworld\nline2", "overworld\rfoo", "over\tworld", "overworld\x00", "overworld\x7f"):
            with self.subTest(bad_layer=bad_layer):
                res = asyncio.run(mod.get_map(None, bad_layer, 6, 0, 0))
                self.assertEqual(res["status"], 404)
        self.assertEqual(called, [])

    def test_valid_layer_calls_resolve(self):
        called = []

        def hook(base, rel):
            called.append(rel)
            return Path("/nonexistent/tile.png")

        mod = _load_maps_route(hook)
        res = asyncio.run(mod.get_map(None, "overworld", 6, 0, 0))
        self.assertEqual(res["status"], 404)
        self.assertEqual(called, ["overworld/tiles/zoom.0/0/0/tile.0.0.png"])


if __name__ == "__main__":
    unittest.main()
