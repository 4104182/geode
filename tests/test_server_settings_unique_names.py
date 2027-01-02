import sys
import types
import unittest

if "pydantic" not in sys.modules:
    pyd = types.ModuleType("pydantic")

    class _BaseModel:
        pass

    pyd.BaseModel = _BaseModel
    pyd.ConfigDict = lambda **kw: kw
    pyd.field_validator = lambda *a, **kw: (lambda fn: fn)
    pyd.model_validator = lambda *a, **kw: (lambda fn: fn)
    sys.modules["pydantic"] = pyd

from src.models.settings import ServerSettings


class TestServerSettingsUniqueNames(unittest.TestCase):
    def test_rejects_non_list_value(self):
        for bad in (None, "ext", 123, {}):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    ServerSettings.unique_names(bad)

    def test_rejects_entry_without_string_name(self):
        for bad_entry in (None, {}, types.SimpleNamespace(name=123)):
            with self.subTest(bad_entry=bad_entry):
                with self.assertRaises(ValueError):
                    ServerSettings.unique_names([bad_entry])

    def test_rejects_duplicate_names(self):
        items = [types.SimpleNamespace(name="amethyst"), types.SimpleNamespace(name="amethyst")]
        with self.assertRaises(ValueError):
            ServerSettings.unique_names(items)

    def test_accepts_unique_extension_names(self):
        items = [types.SimpleNamespace(name="alpha"), types.SimpleNamespace(name="beta")]
        self.assertEqual(ServerSettings.unique_names(items), items)


if __name__ == "__main__":
    unittest.main()
