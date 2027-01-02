import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_settings_module():
    class _BaseModel:
        def __init__(self, **kwargs):
            for k, v in kwargs.items():
                setattr(self, k, v)

    pydantic_stub = types.ModuleType('pydantic')
    pydantic_stub.BaseModel = _BaseModel
    pydantic_stub.ConfigDict = lambda **kw: kw
    pydantic_stub.field_validator = lambda *a, **kw: (lambda fn: fn)
    pydantic_stub.model_validator = lambda *a, **kw: (lambda fn: fn)

    saved = sys.modules.get('pydantic')
    try:
        sys.modules['pydantic'] = pydantic_stub
        path = Path(__file__).resolve().parent.parent / 'src' / 'models' / 'settings.py'
        spec = importlib.util.spec_from_file_location('settings_padded_dot_asset_test', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        if saved is None:
            sys.modules.pop('pydantic', None)
        else:
            sys.modules['pydantic'] = saved


class GithubSourcePaddedDotAssetTest(unittest.TestCase):
    def setUp(self):
        self.settings = _load_settings_module()

    def test_rejects_whitespace_padded_dot_assets(self):
        for bad_asset in (' . ', ' .. ', '\t.\t', ' ..', '.. '):
            with self.subTest(asset=bad_asset):
                with self.assertRaises(ValueError):
                    self.settings.GithubSource.check_asset(bad_asset)

    def test_allows_normal_asset_pattern(self):
        self.assertEqual(
            self.settings.GithubSource.check_asset('amethyst-v*.zip'),
            'amethyst-v*.zip',
        )


if __name__ == '__main__':
    unittest.main()
