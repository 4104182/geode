import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_settings_module():
    pydantic_mod = types.ModuleType("pydantic")

    class _BaseModel:
        pass

    class _ConfigDict(dict):
        pass

    def _decorator(*args, **kwargs):
        def inner(fn):
            return fn
        return inner

    pydantic_mod.BaseModel = _BaseModel
    pydantic_mod.ConfigDict = _ConfigDict
    pydantic_mod.field_validator = _decorator
    pydantic_mod.model_validator = _decorator

    saved = sys.modules.get("pydantic")
    sys.modules["pydantic"] = pydantic_mod
    try:
        spec = importlib.util.spec_from_file_location(
            "src.models.settings",
            Path("src/models/settings.py"),
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        if saved is None:
            sys.modules.pop("pydantic", None)
        else:
            sys.modules["pydantic"] = saved


class TestLoadCheckInvalidTypeAndNul(unittest.TestCase):
    def test_rejects_non_string_and_nul_patterns(self):
        mod = _load_settings_module()
        for bad in (123, ["ok"], "loaded\x00bad"):
            with self.subTest(pattern=bad):
                with self.assertRaises(ValueError):
                    mod.LoadCheck.check_pattern(bad)

    def test_accepts_none_and_valid_regex(self):
        mod = _load_settings_module()
        self.assertIsNone(mod.LoadCheck.check_pattern(None))
        self.assertEqual(mod.LoadCheck.check_pattern(r"\[Loaded\]"), r"\[Loaded\]")


if __name__ == "__main__":
    unittest.main()
