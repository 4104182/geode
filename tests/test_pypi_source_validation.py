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
            spec = importlib.util.spec_from_file_location('_geode_settings_pypi_test', path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod
        finally:
            if prev is None:
                sys.modules.pop('pydantic', None)
            else:
                sys.modules['pydantic'] = prev


_settings = _load_settings_module()


class PypiSourceValidationTest(unittest.TestCase):
    def test_accepts_valid_pypi_names(self):
        for valid in ('endstone-endweave', 'requests', 'zope.interface', 'My_Pkg-2', 'a'):
            with self.subTest(value=valid):
                self.assertEqual(_settings.PypiSource.check_pypi(valid), valid)

    def test_rejects_flags_traversal_and_invalid_names(self):
        for invalid in ('', '--index-url=https://evil.example', '-e', '../pkg', 'pkg name', 'pkg/sub', 'pkg;id', 'pkg.'):
            with self.subTest(value=invalid):
                with self.assertRaises(ValueError):
                    _settings.PypiSource.check_pypi(invalid)


if __name__ == '__main__':
    unittest.main()
