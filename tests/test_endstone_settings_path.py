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

    def _field_validator(*args, **kwargs):
        def decorator(fn):
            return fn
        return decorator

    def _model_validator(*args, **kwargs):
        def decorator(fn):
            return fn
        return decorator

    pydantic_mod.BaseModel = _BaseModel
    pydantic_mod.ConfigDict = _ConfigDict
    pydantic_mod.field_validator = _field_validator
    pydantic_mod.model_validator = _model_validator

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


class TestEndstoneSettingsPath(unittest.TestCase):
    def test_rejects_invalid_endstone_paths(self):
        mod = _load_settings_module()
        check_path = getattr(mod.EndstoneSettings, "check_path", None)
        self.assertIsNotNone(check_path, "EndstoneSettings.check_path validator is missing")
        for bad_path in (None, 123, "", "   ", "/endstone\x00bad"):
            with self.subTest(path=bad_path):
                with self.assertRaises(ValueError):
                    check_path(bad_path)

    def test_accepts_valid_endstone_path(self):
        mod = _load_settings_module()
        self.assertEqual(mod.EndstoneSettings.check_path("/endstone"), "/endstone")
        self.assertEqual(mod.EndstoneSettings.check_path("/opt/my-endstone"), "/opt/my-endstone")


if __name__ == "__main__":
    unittest.main()
