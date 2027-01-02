import asyncio
import gc
import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_updates_route():
    saved = {
        k: sys.modules.get(k)
        for k in (
            'sanic',
            'sanic.exceptions',
            'sanic.log',
            'sanic_ext',
            'sanic_ext.extensions',
            'sanic_ext.extensions.openapi',
            'sanic_ext.extensions.openapi.definitions',
            'src.geode',
            'src.models.updates',
        )
    }

    sanic_mod = types.ModuleType('sanic')

    class Blueprint:
        def __init__(self, *args, **kwargs):
            pass

        def get(self, *args, **kwargs):
            return lambda f: f

        def post(self, *args, **kwargs):
            return lambda f: f

    sanic_mod.Blueprint = Blueprint
    sanic_mod.json = lambda data, **kwargs: data
    sanic_mod.empty = lambda status=200: status
    sys.modules['sanic'] = sanic_mod

    exc_mod = types.ModuleType('sanic.exceptions')

    class SanicException(Exception):
        def __init__(self, msg, status_code=500):
            super().__init__(msg)
            self.status_code = status_code

    exc_mod.SanicException = SanicException
    sys.modules['sanic.exceptions'] = exc_mod

    log_mod = types.ModuleType('sanic.log')

    class _Logger:
        def __init__(self):
            self.errors = []

        def error(self, msg, exc_info=None):
            self.errors.append((msg, exc_info))

    log_mod.logger = _Logger()
    sys.modules['sanic.log'] = log_mod

    se_mod = types.ModuleType('sanic_ext')
    se_mod.openapi = types.SimpleNamespace(definition=lambda **kwargs: (lambda f: f))
    sys.modules['sanic_ext'] = se_mod

    defs_mod = types.ModuleType('sanic_ext.extensions.openapi.definitions')
    defs_mod.Response = lambda *args, **kwargs: None
    sys.modules['sanic_ext.extensions'] = types.ModuleType('sanic_ext.extensions')
    sys.modules['sanic_ext.extensions.openapi'] = types.ModuleType('sanic_ext.extensions.openapi')
    sys.modules['sanic_ext.extensions.openapi.definitions'] = defs_mod

    geode_mod = types.ModuleType('src.geode')
    geode_mod.Geode = object
    sys.modules['src.geode'] = geode_mod

    models_mod = types.ModuleType('src.models.updates')
    models_mod.UpdateStatus = type('UpdateStatus', (), {'doc_schema': staticmethod(lambda: {})})
    sys.modules['src.models.updates'] = models_mod

    try:
        route_path = Path(__file__).resolve().parent.parent / 'src' / 'routes' / 'updates.py'
        spec = importlib.util.spec_from_file_location('updates_route_under_test', route_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod, log_mod.logger
    finally:
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v


class TestUpdatesRoute(unittest.TestCase):
    def test_failed_update_task_exception_is_retrieved_and_logged(self):
        mod, logger = _load_updates_route()

        async def run():
            loop = asyncio.get_running_loop()
            unretrieved = []
            prev_handler = loop.get_exception_handler()
            loop.set_exception_handler(lambda _l, ctx: unretrieved.append(ctx.get('message', '')))
            try:
                class FakeUpdates:
                    in_progress = False

                    async def apply(self):
                        raise RuntimeError('update boom')

                await mod.apply_update(None, types.SimpleNamespace(updates=FakeUpdates()))
                await asyncio.sleep(0.05)
                gc.collect()
                await asyncio.sleep(0.05)
                return unretrieved
            finally:
                loop.set_exception_handler(prev_handler)

        unretrieved = asyncio.run(run())
        self.assertEqual(unretrieved, [])
        self.assertIsNone(mod._active_update_task)
        self.assertEqual(len(logger.errors), 1)
        self.assertIn('update boom', logger.errors[0][0])
        self.assertIsInstance(logger.errors[0][1], RuntimeError)

    def test_cancelled_update_task_clears_without_error_log(self):
        mod, logger = _load_updates_route()

        async def run():
            started = asyncio.Event()

            class FakeUpdates:
                in_progress = False

                async def apply(self):
                    started.set()
                    await asyncio.sleep(10)

            await mod.apply_update(None, types.SimpleNamespace(updates=FakeUpdates()))
            await started.wait()
            task = mod._active_update_task
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
            await asyncio.sleep(0.01)

        asyncio.run(run())
        self.assertIsNone(mod._active_update_task)
        self.assertEqual(logger.errors, [])


if __name__ == '__main__':
    unittest.main()
