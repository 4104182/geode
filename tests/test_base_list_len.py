import importlib.util
import sys
import types
import unittest
from pathlib import Path
from typing import Generic, TypeVar


def _load_base_module():
    try:
        import pydantic  # noqa: F401
        import src.utils.base as mod
        return mod
    except ModuleNotFoundError:
        T = TypeVar('T')
        pydantic_stub = types.ModuleType('pydantic')

        class _BaseModel:
            pass

        class _RootModel(Generic[T]):
            def __init__(self, root):
                self.root = root

        pydantic_stub.BaseModel = _BaseModel
        pydantic_stub.RootModel = _RootModel
        pydantic_stub.create_model = lambda name, **kw: type(name, (_BaseModel,), kw)

        prev = sys.modules.get('pydantic')
        sys.modules['pydantic'] = pydantic_stub
        try:
            path = Path(__file__).resolve().parents[1] / 'src' / 'utils' / 'base.py'
            spec = importlib.util.spec_from_file_location('_geode_base_test', path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod
        finally:
            if prev is None:
                sys.modules.pop('pydantic', None)
            else:
                sys.modules['pydantic'] = prev


_base = _load_base_module()


class BaseListLenTest(unittest.TestCase):
    def test_len_matches_root(self):
        empty = _base.BaseList([])
        self.assertEqual(len(empty), 0)
        items = _base.BaseList(['a', 'b', 'c'])
        self.assertEqual(len(items), 3)
        self.assertEqual(list(items), ['a', 'b', 'c'])
        self.assertEqual(items[1], 'b')


if __name__ == '__main__':
    unittest.main()
