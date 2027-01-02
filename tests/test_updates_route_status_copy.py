import asyncio
import importlib.util
import sys
import types
import unittest
from dataclasses import dataclass
from pathlib import Path


def _load_updates_route():
    def _ensure(name, **attrs):
        mod = types.ModuleType(name)
        for k, v in attrs.items():
            setattr(mod, k, v)
        return mod

    class _FakeBlueprint:
        def __init__(self, *a, **kw):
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

    class _FakeUpdateStatus:
        def __init__(self, **kwargs):
            self._data = kwargs

        def model_dump(self):
            return self._data

        @classmethod
        def doc_schema(cls):
            return {}

    sanic_mod = _ensure(
        "sanic",
        Blueprint=_FakeBlueprint,
        json=lambda data, default=None: data,
        empty=lambda status=200: {"status": status},
    )
    sanic_exc = _ensure("sanic.exceptions", SanicException=Exception)
    sanic_ext_mod = _ensure("sanic_ext", openapi=_FakeOpenAPI())
    sanic_ext_ext = _ensure("sanic_ext.extensions")
    sanic_ext_oa = _ensure("sanic_ext.extensions.openapi")
    sanic_ext_defs = _ensure("sanic_ext.extensions.openapi.definitions", Response=_FakeResponse)
    geode_mod = _ensure("src.geode", Geode=object)
    models_mod = _ensure("src.models.updates", UpdateStatus=_FakeUpdateStatus)

    overrides = {
        "sanic": sanic_mod,
        "sanic.exceptions": sanic_exc,
        "sanic_ext": sanic_ext_mod,
        "sanic_ext.extensions": sanic_ext_ext,
        "sanic_ext.extensions.openapi": sanic_ext_oa,
        "sanic_ext.extensions.openapi.definitions": sanic_ext_defs,
        "src.geode": geode_mod,
        "src.models.updates": models_mod,
    }
    saved = {k: sys.modules.get(k) for k in overrides}
    sys.modules.update(overrides)
    try:
        spec = importlib.util.spec_from_file_location("updates_route_copy_test", Path("src/routes/updates.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        for k, old in saved.items():
            if old is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = old


@dataclass
class _FakeResult:
    ok: bool


class _FakeUpdates:
    def __init__(self, payload):
        self.payload = payload

    async def status(self):
        return self.payload


class TestUpdatesRouteStatusCopy(unittest.TestCase):
    def test_does_not_mutate_status_dict_returned_by_updates(self):
        mod = _load_updates_route()
        result_obj = _FakeResult(ok=True)
        shared_status = {"last_result": result_obj}
        geode = types.SimpleNamespace(updates=_FakeUpdates(shared_status))

        resp = asyncio.run(mod.update_status(None, geode))
        self.assertEqual(resp["last_result"], {"ok": True})
        self.assertIs(shared_status["last_result"], result_obj)

    def test_handles_missing_last_result_key(self):
        mod = _load_updates_route()
        geode = types.SimpleNamespace(updates=_FakeUpdates({"installed": "1.21.50"}))

        resp = asyncio.run(mod.update_status(None, geode))
        self.assertEqual(resp, {"installed": "1.21.50"})


if __name__ == "__main__":
    unittest.main()
