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
        spec = importlib.util.spec_from_file_location('loop_decorator_return_test', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        for k, prev in saved.items():
            if prev is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = prev


class LoopDecoratorReturnFuncTest(unittest.TestCase):
    def test_loop_decorator_returns_original_function(self):
        loop_mod = _load_loop_module()
        handler = loop_mod.LoopHandler()

        async def my_loop(_geode):
            return 'ok'

        decorated = handler.loop('my_loop', 10)(my_loop)
        self.assertIs(decorated, my_loop)


if __name__ == '__main__':
    unittest.main()
