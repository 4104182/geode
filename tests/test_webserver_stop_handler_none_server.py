import types
import unittest

from tests.test_webserver_stop_handler import _load_webserver_module


class WebserverStopHandlerNoneServerTest(unittest.IsolatedAsyncioTestCase):
    async def test_stop_handler_returns_cleanly_when_server_is_none(self):
        mod = _load_webserver_module()
        mod.handler = types.SimpleNamespace(server=None)
        app = types.SimpleNamespace(ctx=types.SimpleNamespace(preemption=False))
        await mod.stop_handler(app)
        self.assertTrue(app.ctx.preemption)


if __name__ == "__main__":
    unittest.main()
