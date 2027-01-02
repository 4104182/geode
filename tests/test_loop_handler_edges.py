import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch


def _load_loop_module():
    """Load src/handlers/loop.py with lightweight stubs for optional runtime deps."""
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
        spec = importlib.util.spec_from_file_location('loop_under_test', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        for k, prev in saved.items():
            if prev is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = prev


class LoopHandlerEdgesTest(unittest.TestCase):
    def setUp(self):
        self.loop_mod = _load_loop_module()
        self.handler = self.loop_mod.LoopHandler()

    def test_finite_loop_does_not_sleep_after_final_repetition(self):
        calls = []

        async def callback(_geode):
            calls.append(1)

        sleep_mock = AsyncMock()

        async def scenario():
            with patch.object(self.loop_mod.asyncio, 'sleep', new=sleep_mock):
                self.handler.add_loop(callback, 'oneshot', interval=3600, repetitions=2)
                await self.handler.start_looper(geode=object())
                tasks = [entry.task for entry in list(self.handler._LoopHandler__loops.values()) if entry.task]
                await asyncio.gather(*tasks)

        asyncio.run(scenario())
        self.assertEqual(len(calls), 2)
        self.assertEqual(sleep_mock.await_count, 1)

    def test_add_loop_rejects_non_positive_interval_and_negative_bounds(self):
        async def callback(_geode):
            pass

        with self.assertRaises(ValueError):
            self.handler.add_loop(callback, 'zero_interval', interval=0)
        with self.assertRaises(ValueError):
            self.handler.add_loop(callback, 'neg_interval', interval=-5)
        with self.assertRaises(ValueError):
            self.handler.add_loop(callback, 'neg_delay', interval=10, delay=-1)
        with self.assertRaises(ValueError):
            self.handler.add_loop(callback, 'neg_reps', interval=10, repetitions=-1)


if __name__ == '__main__':
    unittest.main()
