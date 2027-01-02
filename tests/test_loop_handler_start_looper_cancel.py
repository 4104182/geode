import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock


def _load_loop_module():
    stubs = {}

    def ensure(name, **attrs):
        mod = types.ModuleType(name)
        for k, v in attrs.items():
            setattr(mod, k, v)
        stubs[name] = mod
        return mod

    ensure(
        'sanic.log',
        logger=types.SimpleNamespace(info=lambda *a, **k: None, error=lambda *a, **k: None),
        Colors=types.SimpleNamespace(BOLD='', GREY='', END=''),
    )
    ensure(
        'src.models',
        Loop=lambda name, callback, task=None: types.SimpleNamespace(name=name, callback=callback, task=task),
    )

    saved = {k: sys.modules.get(k) for k in stubs}
    try:
        sys.modules.update(stubs)
        path = Path(__file__).resolve().parent.parent / 'src' / 'handlers' / 'loop.py'
        spec = importlib.util.spec_from_file_location('loop_start_cancel_test', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        for k, prev in saved.items():
            if prev is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = prev


class LoopHandlerStartLooperCancelTest(unittest.TestCase):
    def setUp(self):
        self.mod = _load_loop_module()
        self.handler = self.mod.LoopHandler()

    def test_cancels_existing_unfinished_task_on_start_looper(self):
        old_task = MagicMock()
        old_task.done.return_value = False

        async def _noop(_geode):
            return None

        self.handler._LoopHandler__loops['demo'] = types.SimpleNamespace(
            name='demo',
            callback=_noop,
            task=old_task,
        )

        async def _run():
            await self.handler.start_looper(object())
            await asyncio.sleep(0)

        asyncio.run(_run())
        old_task.cancel.assert_called_once()


if __name__ == '__main__':
    unittest.main()
