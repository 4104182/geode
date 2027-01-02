import unittest

from tests.test_github_source_validation import _load_settings_module


class TestGithubSourceRepoNonStr(unittest.TestCase):
    def test_rejects_non_string_github_repo_with_value_error(self):
        mod = _load_settings_module()
        for bad in (None, 123, ["owner/repo"]):
            with self.subTest(value=bad):
                with self.assertRaises(ValueError):
                    mod.GithubSource.check_repo(bad)

    def test_allows_valid_github_repo(self):
        mod = _load_settings_module()
        self.assertEqual(mod.GithubSource.check_repo("4104182/geode"), "4104182/geode")


if __name__ == "__main__":
    unittest.main()
