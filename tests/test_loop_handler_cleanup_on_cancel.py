import asyncio
import unittest

from tests.test_loop_handler_replace_cancels import _load_loop_module


class LoopHandlerCleanupOnCancelTest(unittest.IsolatedAsyncioTestCase):
    async def test_cancelled_task_removes_its_entry_from_loops(self):
        loop_mod = _load_loop_module()
        handler = loop_mod.LoopHandler()
        started = asyncio.Event()

        async def cb(_geode):
            started.set()
            await asyncio.sleep(60)

        await handler.start_looper(geode=object())
        handler.add_loop(cb, 'temp', interval=10)
        task = handler._LoopHandler__loops['temp'].task
        await started.wait()

        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task

        self.assertNotIn('temp', handler._LoopHandler__loops)

    async def test_cancelled_replaced_task_does_not_remove_new_entry(self):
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
        with self.assertRaises(asyncio.CancelledError):
            await old_task

        self.assertIs(handler._LoopHandler__loops['dup'].task, new_task)
        new_task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await new_task
        self.assertNotIn('dup', handler._LoopHandler__loops)


if __name__ == '__main__':
    unittest.main()
