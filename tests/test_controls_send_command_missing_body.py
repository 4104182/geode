import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_controls_route():
    sanic = types.ModuleType("sanic")

    class Blueprint:
        def __init__(self, *a, **kw):
            pass

        def post(self, *a, **kw):
            return lambda fn: fn

        def get(self, *a, **kw):
            return lambda fn: fn

    sanic.Blueprint = Blueprint
    sanic.Request = object
    sanic.empty = lambda status=200: {"status": status}
    sys.modules["sanic"] = sanic

    sanic_exc = types.ModuleType("sanic.exceptions")

    class SanicException(Exception):
        def __init__(self, message="", status_code=500):
            super().__init__(message)
            self.status_code = status_code

    sanic_exc.SanicException = SanicException
    sys.modules["sanic.exceptions"] = sanic_exc

    se = types.ModuleType("sanic_ext")
    se.validate = lambda *a, **kw: (lambda fn: fn)

    class _OA:
        def definition(self, *a, **kw):
            return lambda fn: fn

    se.openapi = _OA()
    sys.modules["sanic_ext"] = se
    seo = types.ModuleType("sanic_ext.extensions.openapi")
    seod = types.ModuleType("sanic_ext.extensions.openapi.definitions")

    class RequestBody:
        def __init__(self, *a, **kw):
            pass

    class Response:
        def __init__(self, *a, **kw):
            pass

    seod.RequestBody = RequestBody
    seod.Response = Response
    sys.modules["sanic_ext.extensions"] = types.ModuleType("sanic_ext.extensions")
    sys.modules["sanic_ext.extensions.openapi"] = seo
    sys.modules["sanic_ext.extensions.openapi.definitions"] = seod

    geode_mod = types.ModuleType("src.geode")

    class Geode:
        pass

    geode_mod.Geode = Geode
    sys.modules["src.geode"] = geode_mod

    models_ctrl = types.ModuleType("src.models.controls")

    class Command:
        pass

    models_ctrl.Command = Command
    sys.modules["src.models.controls"] = models_ctrl

    target = Path(__file__).resolve().parents[1] / "src" / "routes" / "controls.py"
    spec = importlib.util.spec_from_file_location("controls_route_under_test", target)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod, SanicException


class TestControlsSendCommandMissingBody(unittest.TestCase):
    def test_missing_or_malformed_body_raises_400(self):
        mod, SanicException = _load_controls_route()

        class FakeServer:
            async def send_command(self, cmd):
                raise AssertionError("should not be called")

        class FakeGeode:
            server = FakeServer()

        for bad_body in (None, types.SimpleNamespace(), types.SimpleNamespace(command="a\nb")):
            with self.subTest(bad_body=bad_body):
                with self.assertRaises(SanicException) as ctx:
                    asyncio.run(mod.send_command(None, FakeGeode(), bad_body))
                self.assertEqual(ctx.exception.status_code, 400)

    def test_valid_command_is_stripped_and_sent(self):
        mod, _ = _load_controls_route()
        sent = []

        class FakeServer:
            async def send_command(self, cmd):
                sent.append(cmd)

        class FakeGeode:
            server = FakeServer()

        res = asyncio.run(mod.send_command(None, FakeGeode(), types.SimpleNamespace(command="  list  ")))
        self.assertEqual(res["status"], 201)
        self.assertEqual(sent, ["list"])


if __name__ == "__main__":
    unittest.main()
