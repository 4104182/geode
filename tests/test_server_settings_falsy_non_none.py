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

        @classmethod
        def model_validate(cls, value):
            if not isinstance(value, dict):
                raise ValueError(f'Input should be a valid dictionary, got {type(value).__name__}')
            return cls(**value)

    pydantic_stub = types.ModuleType('pydantic')
    pydantic_stub.BaseModel = _BaseModel
    pydantic_stub.ConfigDict = lambda **kw: kw
    pydantic_stub.field_validator = lambda *a, **kw: (lambda fn: fn)
    pydantic_stub.model_validator = lambda *a, **kw: (lambda fn: fn)

    saved = sys.modules.get('pydantic')
    try:
        sys.modules['pydantic'] = pydantic_stub
        path = Path(__file__).resolve().parent.parent / 'src' / 'models' / 'settings.py'
        spec = importlib.util.spec_from_file_location('settings_falsy_non_none_test', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        if saved is None:
            sys.modules.pop('pydantic', None)
        else:
            sys.modules['pydantic'] = saved


class ServerSettingsFalsyNonNoneTest(unittest.TestCase):
    def setUp(self):
        self.settings = _load_settings_module()

    def test_defaults_when_server_missing_or_none(self):
        self.assertIsInstance(self.settings.server_settings({}), self.settings.ServerSettings)
        self.assertIsInstance(self.settings.server_settings({'server': None}), self.settings.ServerSettings)

    def test_rejects_falsy_non_none_server_section(self):
        for bad in ([], False, 0, ''):
            with self.subTest(server=bad):
                with self.assertRaises(ValueError):
                    self.settings.server_settings({'server': bad})


if __name__ == '__main__':
    unittest.main()
