import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_settings_module():
    if 'pydantic' in sys.modules:
        import src.models.settings as mod
        return mod

    try:
        import pydantic  # noqa: F401
        import src.models.settings as mod
        return mod
    except ModuleNotFoundError:
        stub = types.ModuleType('pydantic')

        class _BaseModel:
            pass

        def _config_dict(**kwargs):
            return dict(kwargs)

        def _decorator(*args, **kwargs):
            def wrap(fn):
                return fn
            return wrap

        stub.BaseModel = _BaseModel
        stub.ConfigDict = _config_dict
        stub.field_validator = _decorator
        stub.model_validator = _decorator
        sys.modules['pydantic'] = stub
        try:
            path = Path(__file__).resolve().parents[1] / 'src' / 'models' / 'settings.py'
            spec = importlib.util.spec_from_file_location('_geode_settings_test', path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod
        finally:
            sys.modules.pop('pydantic', None)


_settings = _load_settings_module()


class GithubSourceCheckRepoTest(unittest.TestCase):
    def test_accepts_valid_owner_and_repo(self):
        for valid in ('owner/repo', 'my-org/my_repo.v2', 'a.b/c-d'):
            self.assertEqual(_settings.GithubSource.check_repo(valid), valid)

    def test_rejects_dot_and_dotdot_segments(self):
        for invalid in ('../repo', 'owner/..', './repo', 'owner/.', '../..', './.'):
            with self.subTest(value=invalid):
                with self.assertRaises(ValueError):
                    _settings.GithubSource.check_repo(invalid)

    def test_rejects_malformed_repo_strings(self):
        for invalid in ('not a repo', 'owner', 'owner/repo/extra', '/repo', 'owner/'):
            with self.subTest(value=invalid):
                with self.assertRaises(ValueError):
                    _settings.GithubSource.check_repo(invalid)


if __name__ == '__main__':
    unittest.main()
