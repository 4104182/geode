import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from typing import Literal


def _load_geode():
    def _ensure(name, **attrs):
        mod = types.ModuleType(name)
        for k, v in attrs.items():
            setattr(mod, k, v)
        return mod

    typing_ext = _ensure("typing_extensions", Literal=Literal)
    loop_mod = _ensure("src.handlers.loop", LoopHandler=type("LoopHandler", (), {
        "loop": lambda self, *a, **kw: (lambda f: f),
        "add_loop": lambda self, *a, **kw: None,
    }))
    rest_mod = _ensure("src.handlers.restoration", RestorationHandler=object)
    msg_mod = _ensure("src.models.messages", DiscordMessage=object, Message=object)
    server_mod = _ensure("src.server", BedrockServer=object)
    updates_mod = _ensure("src.updates", UpdateManager=object)
    cfg_mod = _ensure("src.handlers.config", ConfigHandler=type("ConfigHandler", (), {"get": lambda self, *a, **kw: None}))
    sanic_mod = _ensure("sanic")
    sanic_exc = _ensure("sanic.exceptions", SanicException=Exception)

    class _Colors:
        PURPLE = ""
        YELLOW = ""
        END = ""

    class _Logger:
        def info(self, *a, **kw):
            pass

        def error(self, *a, **kw):
            pass

    sanic_log = _ensure("sanic.log", logger=_Logger(), Colors=_Colors)

    overrides = {
        "typing_extensions": typing_ext,
        "src.handlers.loop": loop_mod,
        "src.handlers.restoration": rest_mod,
        "src.models.messages": msg_mod,
        "src.server": server_mod,
        "src.updates": updates_mod,
        "src.handlers.config": cfg_mod,
        "sanic": sanic_mod,
        "sanic.exceptions": sanic_exc,
        "sanic.log": sanic_log,
    }
    saved = {k: sys.modules.get(k) for k in overrides}
    sys.modules.update(overrides)
    try:
        spec = importlib.util.spec_from_file_location("geode_sched_type_test", Path("src/geode.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.Geode
    finally:
        for k, old in saved.items():
            if old is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = old


class _FakeLooper:
    def __init__(self):
        self.calls = []

    def add_loop(self, callback, name, interval, delay=0, repetitions=0):
        self.calls.append((name, interval, repetitions))


class TestGeodeScheduleMessageType(unittest.TestCase):
    def test_rejects_invalid_message_type_without_adding_loop(self):
        Geode = _load_geode()
        g = object.__new__(Geode)
        g.looper = _FakeLooper()

        for bad_type in ("", "invalid", "discord", None):
            msg = types.SimpleNamespace(
                content="Hello players",
                type=bad_type,
                interval_seconds=60,
                repetitions=1,
            )
            with self.subTest(message_type=bad_type):
                with self.assertRaises(ValueError):
                    asyncio.run(g.schedule_message(msg))

        self.assertEqual(g.looper.calls, [])

    def test_accepts_valid_message_types(self):
        Geode = _load_geode()
        g = object.__new__(Geode)
        g.looper = _FakeLooper()

        for good_type in ("message", "announcement"):
            msg = types.SimpleNamespace(
                content="Hello players",
                type=good_type,
                interval_seconds=60,
                repetitions=1,
            )
            asyncio.run(g.schedule_message(msg))

        self.assertEqual(len(g.looper.calls), 2)


if __name__ == "__main__":
    unittest.main()
