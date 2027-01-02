import asyncio
import math
from collections.abc import Callable

from sanic.log import logger, Colors

from src.models import Loop


class LoopHandler:
    def __init__(self):
        self.__loops: dict[str, Loop] = {}
        self.running = False
        self._geode = None

    def loop(self, name: str, interval: int, delay: int = 0):
        """
        Decorator function to add a callback function to the loop handler

        :param name: The name of the loop
        :param interval: The interval in seconds between each loop
        :param delay: (Optional) The delay in seconds before starting the loop for the first time
        """
        def decorator(func):
            self.add_loop(func, name, interval, delay)
            return func

        return decorator

    def add_loop(self, callback: Callable, name: str, interval: int, delay: int = 0, repetitions: int = 0):
        """
        Adds a callback function to the loop handler

        :param callback: The callback function to add to the loop handler
        :param name: The name of the loop
        :param interval: The interval in seconds between each loop
        :param delay: (Optional) The delay in seconds before starting the loop for the first time
        :param repetitions: (Optional) How many times should the loop be repeated. Set to 0 for infinite
        """
        if not callable(callback):
            raise TypeError(f"callback must be callable, got {type(callback).__name__}")
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"name must be a non-empty string, got {name!r}")
        if isinstance(interval, bool) or not isinstance(interval, (int, float)) or not math.isfinite(interval) or interval <= 0:
            raise ValueError(f"interval must be > 0, got {interval}")
        if isinstance(delay, bool) or not isinstance(delay, (int, float)) or not math.isfinite(delay) or delay < 0:
            raise ValueError(f"delay must be >= 0, got {delay}")
        if isinstance(repetitions, bool) or not isinstance(repetitions, int) or repetitions < 0:
            raise ValueError(f"repetitions must be >= 0, got {repetitions}")

        callback_name = getattr(callback, '__name__', None) or type(callback).__name__

        async def task_function(geode):
            bold_name = f'{Colors.BOLD}{name}{Colors.END}'

            logger.info(f"[Loops] Loading {bold_name} ({callback_name}) to loop every {interval} seconds. "
                        f"Repetitions: {repetitions if repetitions > 0 else 'Infinite'}")

            try:
                if delay:
                    logger.info(f"[Loops] {bold_name} ({callback_name}) initial delay of {delay} seconds")
                    await asyncio.sleep(delay)

                loop_i = 0

                while repetitions == 0 or loop_i < repetitions:
                    try:
                        logger.info(f"[Loops] Running {bold_name} ({loop_i})...")
                        await callback(geode)
                        loop_i += 1
                        if repetitions == 0 or loop_i < repetitions:
                            await asyncio.sleep(interval)

                    except asyncio.CancelledError:
                        logger.info(f"[Loops] {bold_name} has been canceled")
                        raise

                    except Exception as e:
                        if e.args:
                            logger.error(f"[Loops] {e}. {Colors.GREY}Trying again in 30 seconds.{Colors.END}")
                        else:
                            logger.error(f"[Loops] There was an error executing {bold_name}. {Colors.GREY}Trying again in 30 seconds.{Colors.END}")
                        await asyncio.sleep(30)

                logger.info(f"[Loops] Finished Running {bold_name}. Maximum Repetitions: {repetitions}, Current Repetitions: {loop_i}")
            finally:
                current = asyncio.current_task()
                entry = self.__loops.get(name)
                if entry is not None and entry.task is current:
                    del self.__loops[name]

        prev = self.__loops.get(name)
        if prev is not None and prev.task is not None and not prev.task.done():
            prev.task.cancel()

        self.__loops[name] = Loop(name, task_function)

        if self.running:
            self.__loops[name].task = asyncio.create_task(task_function(self._geode), name=name)

    async def start_looper(self, geode):
        if not self.running:
            self._geode = geode
            logger.info(f"[Loops] Starting loops...")

            for loop in self.__loops.values():
                loop.task = asyncio.create_task(loop.callback(geode), name=loop.name)

            self.running = True