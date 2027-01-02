import unittest

from tests.test_github_source_validation import _load_settings_module


class TestGithubSourceAssetNonStr(unittest.TestCase):
    def test_rejects_non_string_github_asset_with_value_error(self):
        mod = _load_settings_module()
        for bad in (123, ["a.whl"], {"asset": "a.whl"}):
            with self.subTest(value=bad):
                with self.assertRaises(ValueError):
                    mod.GithubSource.check_asset(bad)

    def test_allows_valid_github_asset(self):
        mod = _load_settings_module()
        self.assertEqual(mod.GithubSource.check_asset("plugin-*.whl"), "plugin-*.whl")


if __name__ == "__main__":
    unittest.main()
