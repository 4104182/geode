import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_loop_handler():
    names = ('sanic', 'sanic.log', 'src.models')
    saved = {n: sys.modules.get(n) for n in names}
    sys.modules['sanic'] = types.ModuleType('sanic')
    log_mod = types.ModuleType('sanic.log')
    log_mod.logger = types.SimpleNamespace(info=lambda *a, **kw: None, error=lambda *a, **kw: None)
    log_mod.Colors = types.SimpleNamespace(BOLD='', END='', GREY='')
    sys.modules['sanic.log'] = log_mod

    models_mod = types.ModuleType('src.models')
    models_mod.Loop = lambda name, cb: types.SimpleNamespace(name=name, callback=cb, task=None)
    sys.modules['src.models'] = models_mod

    try:
        path = Path(__file__).resolve().parent.parent / 'src' / 'handlers' / 'loop.py'
        spec = importlib.util.spec_from_file_location('loop_non_numeric_test', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.LoopHandler()
    finally:
        for n, prev in saved.items():
            if prev is None:
                sys.modules.pop(n, None)
            else:
                sys.modules[n] = prev


class TestLoopHandlerNonNumericBounds(unittest.TestCase):
    def test_rejects_non_numeric_interval_with_value_error(self):
        lh = _load_loop_handler()

        async def noop(_g):
            pass

        for bad in ('10', None, [], {}):
            with self.subTest(interval=bad):
                with self.assertRaises(ValueError):
                    lh.add_loop(noop, 'test', interval=bad)

    def test_rejects_non_numeric_delay_with_value_error(self):
        lh = _load_loop_handler()

        async def noop(_g):
            pass

        for bad in ('2', None, [], {}):
            with self.subTest(delay=bad):
                with self.assertRaises(ValueError):
                    lh.add_loop(noop, 'test', interval=5, delay=bad)

    def test_accepts_valid_int_and_float_bounds(self):
        lh = _load_loop_handler()

        async def noop(_g):
            pass

        lh.add_loop(noop, 'int-loop', interval=5, delay=0)
        lh.add_loop(noop, 'float-loop', interval=2.5, delay=0.5)


if __name__ == '__main__':
    unittest.main()
