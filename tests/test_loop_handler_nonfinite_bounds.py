import importlib.util
import math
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
        spec = importlib.util.spec_from_file_location('loop_nonfinite_bounds_test', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        for k, prev in saved.items():
            if prev is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = prev


class LoopHandlerNonFiniteBoundsTest(unittest.TestCase):
    def setUp(self):
        self.loop_mod = _load_loop_module()
        self.handler = self.loop_mod.LoopHandler()

    def test_add_loop_rejects_nan_and_inf_bounds(self):
        async def callback(_geode):
            pass

        for bad_val in (math.nan, math.inf, -math.inf):
            with self.subTest(field='interval', value=bad_val):
                with self.assertRaises(ValueError):
                    self.handler.add_loop(callback, 'bad_interval', interval=bad_val)
            with self.subTest(field='delay', value=bad_val):
                with self.assertRaises(ValueError):
                    self.handler.add_loop(callback, 'bad_delay', interval=1, delay=bad_val)
            with self.subTest(field='repetitions', value=bad_val):
                with self.assertRaises(ValueError):
                    self.handler.add_loop(callback, 'bad_reps', interval=1, repetitions=bad_val)


if __name__ == '__main__':
    unittest.main()
