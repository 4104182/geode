import unittest

from tests.test_github_source_validation import _load_settings_module


class TestExtensionNameNonStr(unittest.TestCase):
    def test_rejects_non_string_extension_name_with_value_error(self):
        mod = _load_settings_module()
        for bad in (None, 123, ["ext"]):
            with self.subTest(value=bad):
                with self.assertRaises(ValueError):
                    mod.ExtensionSettings.check_name(bad)

    def test_allows_valid_extension_name(self):
        mod = _load_settings_module()
        self.assertEqual(mod.ExtensionSettings.check_name("amethyst_1-beta"), "amethyst_1-beta")


if __name__ == "__main__":
    unittest.main()
