import asyncio
import functools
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
        spec = importlib.util.spec_from_file_location('loop_callable_name_test', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        for k, prev in saved.items():
            if prev is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = prev


class LoopHandlerCallableNameTest(unittest.TestCase):
    def setUp(self):
        self.loop_mod = _load_loop_module()
        self.handler = self.loop_mod.LoopHandler()

    def test_supports_partial_callback_without_dunder_name(self):
        seen = []

        async def _cb(tag, _geode):
            seen.append(tag)

        cb = functools.partial(_cb, 'ok')

        async def scenario():
            self.handler.add_loop(cb, 'partial_loop', interval=1, repetitions=1)
            await self.handler.start_looper(geode=object())
            tasks = [entry.task for entry in list(self.handler._LoopHandler__loops.values()) if entry.task]
            await asyncio.gather(*tasks)

        asyncio.run(scenario())
        self.assertEqual(seen, ['ok'])


if __name__ == '__main__':
    unittest.main()
