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
        spec = importlib.util.spec_from_file_location('settings_load_check_blank_test', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        if saved is None:
            sys.modules.pop('pydantic', None)
        else:
            sys.modules['pydantic'] = saved


class LoadCheckBlankPatternTest(unittest.TestCase):
    def setUp(self):
        self.settings = _load_settings_module()

    def test_rejects_empty_or_whitespace_only_patterns(self):
        for bad in ('', ' ', '   ', '\t', '\n'):
            with self.subTest(pattern=bad):
                with self.assertRaises(ValueError):
                    self.settings.LoadCheck.check_pattern(bad)

    def test_allows_none_and_valid_regex(self):
        self.assertIsNone(self.settings.LoadCheck.check_pattern(None))
        self.assertEqual(
            self.settings.LoadCheck.check_pattern(r'\[Amethyst\] Loaded'),
            r'\[Amethyst\] Loaded',
        )


if __name__ == '__main__':
    unittest.main()
