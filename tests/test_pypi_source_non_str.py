import unittest

from tests.test_pypi_source_validation import _load_settings_module


class TestPypiSourceNonStr(unittest.TestCase):
    def test_rejects_non_string_pypi_name_with_value_error(self):
        mod = _load_settings_module()
        for bad in (None, 123, ["pkg"]):
            with self.subTest(value=bad):
                with self.assertRaises(ValueError):
                    mod.PypiSource.check_pypi(bad)

    def test_allows_valid_pypi_name(self):
        mod = _load_settings_module()
        self.assertEqual(mod.PypiSource.check_pypi("endstone-endweave"), "endstone-endweave")


if __name__ == "__main__":
    unittest.main()
