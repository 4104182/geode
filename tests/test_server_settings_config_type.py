import sys
import types
import unittest

if "pydantic" not in sys.modules:
    pyd = types.ModuleType("pydantic")

    class _BaseModel:
        def __init__(self, **kw):
            for k, v in kw.items():
                setattr(self, k, v)

        @classmethod
        def model_validate(cls, data):
            if not isinstance(data, dict):
                raise ValueError(f"Expected dict, got {type(data).__name__}")
            return cls(**data)

    pyd.BaseModel = _BaseModel
    pyd.ConfigDict = lambda **kw: kw
    pyd.field_validator = lambda *a, **kw: (lambda fn: fn)
    pyd.model_validator = lambda *a, **kw: (lambda fn: fn)
    sys.modules["pydantic"] = pyd

from src.models.settings import server_settings


class TestServerSettingsConfigType(unittest.TestCase):
    def test_none_config_returns_defaults(self):
        result = server_settings(None)
        self.assertIsNotNone(result)

    def test_non_dict_config_raises_value_error(self):
        for bad in ("text", [1, 2], 42):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    server_settings(bad)

    def test_dict_config_uses_server_section(self):
        result = server_settings({"server": {"runtime": "endstone"}})
        self.assertEqual(result.runtime, "endstone")


if __name__ == "__main__":
    unittest.main()
