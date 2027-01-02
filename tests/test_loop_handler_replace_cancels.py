import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_loop_module():
    stubs = {}

    def ensure(name, **attrs):
        mod = types.ModuleType(name)
        for k, v in attrs.items():
            setattr(mod, k, v)
        stubs[name] = mod
        return mod

    class _Loop:
        def __init__(self, name, callback):
            self.name = name
            self.callback = callback
            self.task = None

    ensure('sanic')
    ensure(
        'sanic.log',
        logger=types.SimpleNamespace(
            info=lambda *a, **k: None,
            error=lambda *a, **k: None,
        ),
        Colors=types.SimpleNamespace(BOLD='', END='', GREY=''),
    )
    ensure('src.models', Loop=_Loop)

    saved = {k: sys.modules.get(k) for k in stubs}
    try:
        sys.modules.update(stubs)
        path = Path(__file__).resolve().parent.parent / 'src' / 'handlers' / 'loop.py'
        spec = importlib.util.spec_from_file_location('loop_replace_cancel_test', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        for k, prev in saved.items():
            if prev is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = prev


class LoopHandlerReplaceCancelsTest(unittest.IsolatedAsyncioTestCase):
    async def test_replacing_running_loop_cancels_previous_task(self):
        loop_mod = _load_loop_module()
        handler = loop_mod.LoopHandler()

        started = asyncio.Event()

        async def slow_cb(_geode):
            started.set()
            await asyncio.sleep(60)

        async def fast_cb(_geode):
            await asyncio.sleep(60)

        await handler.start_looper(geode=object())
        handler.add_loop(slow_cb, 'dup', interval=10)
        old_task = handler._LoopHandler__loops['dup'].task
        await started.wait()

        handler.add_loop(fast_cb, 'dup', interval=10)
        new_task = handler._LoopHandler__loops['dup'].task
        await asyncio.sleep(0)

        self.assertTrue(old_task.cancelled())
        new_task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await new_task


if __name__ == '__main__':
    unittest.main()
