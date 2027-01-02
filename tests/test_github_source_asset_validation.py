import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_settings_module():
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
        prev = sys.modules.get('pydantic')
        sys.modules['pydantic'] = stub
        try:
            path = Path(__file__).resolve().parents[1] / 'src' / 'models' / 'settings.py'
            spec = importlib.util.spec_from_file_location('_geode_settings_asset_test', path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod
        finally:
            if prev is None:
                sys.modules.pop('pydantic', None)
            else:
                sys.modules['pydantic'] = prev


_settings = _load_settings_module()


class GithubSourceAssetValidationTest(unittest.TestCase):
    def test_accepts_valid_asset_patterns(self):
        for valid in ('*manylinux*.whl', 'amethyst-v*.zip', '*.zip', 'plugin-1.0.0.whl'):
            with self.subTest(value=valid):
                self.assertEqual(_settings.GithubSource.check_asset(valid), valid)

    def test_rejects_empty_traversal_and_separator_asset_patterns(self):
        for invalid in ('', '   ', '.', '..', '../evil.whl', 'dir/asset.whl', r'dir\asset.whl', 'bad\x00.whl'):
            with self.subTest(value=invalid):
                with self.assertRaises(ValueError):
                    _settings.GithubSource.check_asset(invalid)


if __name__ == '__main__':
    unittest.main()
