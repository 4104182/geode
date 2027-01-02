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
            for name in dir(self):
                if name.startswith('_'):
                    continue
                fn = getattr(self, name)
                if getattr(fn, '_is_model_validator', False):
                    fn()

    pydantic_stub = types.ModuleType('pydantic')
    pydantic_stub.BaseModel = _BaseModel
    pydantic_stub.ConfigDict = lambda **kw: kw
    pydantic_stub.field_validator = lambda *a, **kw: (lambda fn: fn)

    def _model_validator(*a, **kw):
        def deco(fn):
            fn._is_model_validator = True
            return fn
        return deco

    pydantic_stub.model_validator = _model_validator

    saved = sys.modules.get('pydantic')
    try:
        sys.modules['pydantic'] = pydantic_stub
        path = Path(__file__).resolve().parent.parent / 'src' / 'models' / 'settings.py'
        spec = importlib.util.spec_from_file_location('settings_bare_whl_test', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        if saved is None:
            sys.modules.pop('pydantic', None)
        else:
            sys.modules['pydantic'] = saved


class ExtensionSettingsBareWhlTest(unittest.TestCase):
    def setUp(self):
        self.settings = _load_settings_module()

    def test_rejects_bare_whl_asset_for_github_plugin(self):
        src = self.settings.GithubSource(github='owner/repo', asset='.whl')
        with self.assertRaises(ValueError):
            self.settings.ExtensionSettings(name='my-plugin', kind='plugin', source=src)

    def test_allows_named_and_wildcard_whl_asset_for_github_plugin(self):
        for asset in ('*.whl', '*manylinux*.whl', 'plugin-1.0.0.whl'):
            with self.subTest(asset=asset):
                src = self.settings.GithubSource(github='owner/repo', asset=asset)
                ext = self.settings.ExtensionSettings(name='my-plugin', kind='plugin', source=src)
                self.assertEqual(ext.source.asset, asset)


if __name__ == '__main__':
    unittest.main()
