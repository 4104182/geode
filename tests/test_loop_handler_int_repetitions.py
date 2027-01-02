import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_loop_handler():
    repo_root = Path(__file__).resolve().parent.parent

    sanic_mod = types.ModuleType('sanic')
    sanic_log = types.ModuleType('sanic.log')
    sanic_log.logger = types.SimpleNamespace(
        info=lambda *a, **k: None,
        error=lambda *a, **k: None,
    )
    sanic_log.Colors = types.SimpleNamespace(BOLD='', END='', GREY='')
    sanic_mod.log = sanic_log

    src_pkg = types.ModuleType('src')
    src_pkg.__path__ = [str(repo_root / 'src')]
    models_mod = types.ModuleType('src.models')

    class _Loop:
        def __init__(self, name, callback):
            self.name = name
            self.callback = callback
            self.task = None

    models_mod.Loop = _Loop

    stubs = {
        'sanic': sanic_mod,
        'sanic.log': sanic_log,
        'src': src_pkg,
        'src.models': models_mod,
    }
    saved = {k: sys.modules.get(k) for k in stubs}
    try:
        sys.modules.update(stubs)
        spec = importlib.util.spec_from_file_location(
            'loop_int_reps_test',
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


class LoopHandlerIntRepetitionsTest(unittest.TestCase):
    def setUp(self):
        self.LoopHandler = _load_loop_handler()

    def test_rejects_non_integer_repetitions(self):
        handler = self.LoopHandler()

        async def _cb(geode):
            return None

        for bad_reps in (0.5, 1.5, 2.0):
            with self.subTest(repetitions=bad_reps):
                with self.assertRaises(ValueError):
                    handler.add_loop(_cb, 'test', interval=1, repetitions=bad_reps)

    def test_allows_integer_repetitions(self):
        handler = self.LoopHandler()

        async def _cb(geode):
            return None

        for good_reps in (0, 1, 3):
            with self.subTest(repetitions=good_reps):
                handler.add_loop(_cb, f'test-{good_reps}', interval=1, repetitions=good_reps)


if __name__ == '__main__':
    unittest.main()
