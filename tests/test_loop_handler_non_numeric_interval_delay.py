import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_loop_handler():
    repo_root = Path(__file__).resolve().parent.parent

    sanic_mod = types.ModuleType('sanic')
    sanic_log = types.ModuleType('sanic.log')

    class _Logger:
        def info(self, *a, **kw):
            pass

        def error(self, *a, **kw):
            pass

    class _Colors:
        BOLD = ''
        END = ''
        GREY = ''

    sanic_log.logger = _Logger()
    sanic_log.Colors = _Colors
    sanic_mod.log = sanic_log

    src_pkg = types.ModuleType('src')
    src_pkg.__path__ = [str(repo_root / 'src')]
    models_pkg = types.ModuleType('src.models')

    class _Loop:
        def __init__(self, name, callback):
            self.name = name
            self.callback = callback
            self.task = None

    models_pkg.Loop = _Loop

    stubs = {
        'sanic': sanic_mod,
        'sanic.log': sanic_log,
        'src': src_pkg,
        'src.models': models_pkg,
    }
    saved = {k: sys.modules.get(k) for k in stubs}
    try:
        sys.modules.update(stubs)
        spec = importlib.util.spec_from_file_location(
            'loop_handler_non_numeric_test',
            repo_root / 'src' / 'handlers' / 'loop.py',
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.LoopHandler
    finally:
        for k, prev in saved.items():
            if prev is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = prev


class LoopHandlerNonNumericIntervalDelayTest(unittest.TestCase):
    def setUp(self):
        self.handler = _load_loop_handler()()

    def test_rejects_non_numeric_interval_with_value_error(self):
        async def cb(_geode):
            pass

        for bad in ('5', None, 1 + 2j, []):
            with self.subTest(interval=bad):
                with self.assertRaises(ValueError):
                    self.handler.add_loop(cb, 'test', bad)

    def test_rejects_non_numeric_delay_with_value_error(self):
        async def cb(_geode):
            pass

        for bad in ('2', None, 1 + 2j, []):
            with self.subTest(delay=bad):
                with self.assertRaises(ValueError):
                    self.handler.add_loop(cb, 'test', 5, delay=bad)


if __name__ == '__main__':
    unittest.main()
