import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_maps_module(resolve_calls):
    def _ensure(name, **attrs):
        mod = types.ModuleType(name)
        for k, v in attrs.items():
            setattr(mod, k, v)
        return mod

    class _FakeBlueprint:
        def __init__(self, *a, **kw):
            pass

        def static(self, *a, **kw):
            pass

        def get(self, *a, **kw):
            return lambda f: f

        def post(self, *a, **kw):
            return lambda f: f

    class _FakeOpenAPI:
        def definition(self, *a, **kw):
            return lambda f: f

    class _FakeResponse:
        def __init__(self, *a, **kw):
            pass

    sanic_mod = _ensure(
        "sanic",
        Blueprint=_FakeBlueprint,
        Request=object,
        empty=lambda status=200: {"status": status},
        text=lambda body, status=200: {"text": body, "status": status},
        file=lambda path, mime_type=None: {"file": path, "mime_type": mime_type},
    )
    sanic_ext_mod = _ensure("sanic_ext", openapi=_FakeOpenAPI())
    sanic_ext_ext = _ensure("sanic_ext.extensions")
    sanic_ext_oa = _ensure("sanic_ext.extensions.openapi")
    sanic_ext_defs = _ensure("sanic_ext.extensions.openapi.definitions", Response=_FakeResponse)
    geode_mod = _ensure("src.geode", Geode=object)

    def _fake_resolve_within(base_dir, rel_path):
        resolve_calls.append(rel_path)
        return Path(base_dir) / rel_path

    safety_mod = _ensure("src.utils.safety", resolve_within=_fake_resolve_within)

    overrides = {
        "sanic": sanic_mod,
        "sanic_ext": sanic_ext_mod,
        "sanic_ext.extensions": sanic_ext_ext,
        "sanic_ext.extensions.openapi": sanic_ext_oa,
        "sanic_ext.extensions.openapi.definitions": sanic_ext_defs,
        "src.geode": geode_mod,
        "src.utils.safety": safety_mod,
    }
    saved = {k: sys.modules.get(k) for k in overrides}
    sys.modules.update(overrides)
    try:
        spec = importlib.util.spec_from_file_location("maps_layer_ws_test", Path("src/routes/maps.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        for k, old in saved.items():
            if old is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = old


class TestMapsLayerWhitespace(unittest.TestCase):
    def test_rejects_layer_with_outer_whitespace_before_resolve(self):
        resolve_calls = []
        mod = _load_maps_module(resolve_calls)

        for bad_layer in (" overworld", "overworld ", " overworld "):
            with self.subTest(layer=bad_layer):
                resp = asyncio.run(mod.get_map(None, bad_layer, 6, 0, 0))
                self.assertEqual(resp, {"status": 404})

        self.assertEqual(resolve_calls, [])


if __name__ == "__main__":
    unittest.main()
