import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_messages_module():
    path = Path(__file__).resolve().parents[1] / 'src' / 'models' / 'messages.py'
    try:
        import pydantic  # noqa: F401
        import src.models.messages as mod
        return mod, False
    except ModuleNotFoundError:
        class _FieldSpec:
            def __init__(self, default=None, **constraints):
                self.default = default
                self.constraints = constraints

        class _BaseModel:
            def __init__(self, **kwargs):
                annotations = getattr(self.__class__, '__annotations__', {})
                for name in annotations:
                    attr = getattr(self.__class__, name, None)
                    if isinstance(attr, _FieldSpec):
                        value = kwargs.get(name, attr.default)
                        if 'gt' in attr.constraints and not (value > attr.constraints['gt']):
                            raise ValueError(f'{name} must be > {attr.constraints["gt"]}')
                        if 'ge' in attr.constraints and not (value >= attr.constraints['ge']):
                            raise ValueError(f'{name} must be >= {attr.constraints["ge"]}')
                    elif name in kwargs:
                        value = kwargs[name]
                    elif hasattr(self.__class__, name):
                        value = attr
                    else:
                        raise ValueError(f'Missing field: {name}')
                    setattr(self, name, value)

        pydantic_stub = types.ModuleType('pydantic')
        pydantic_stub.Field = lambda default=None, **kwargs: _FieldSpec(default, **kwargs)
        base_stub = types.ModuleType('src.utils.base')
        base_stub.BaseModel = _BaseModel

        prev_pydantic = sys.modules.get('pydantic')
        prev_base = sys.modules.get('src.utils.base')
        sys.modules['pydantic'] = pydantic_stub
        sys.modules['src.utils.base'] = base_stub
        try:
            spec = importlib.util.spec_from_file_location('_geode_messages_test', path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod, True
        finally:
            if prev_pydantic is None:
                sys.modules.pop('pydantic', None)
            else:
                sys.modules['pydantic'] = prev_pydantic
            if prev_base is None:
                sys.modules.pop('src.utils.base', None)
            else:
                sys.modules['src.utils.base'] = prev_base


_messages, _USING_STUB = _load_messages_module()


class MessageModelValidationTest(unittest.TestCase):
    def test_defaults_are_valid(self):
        msg = _messages.Message(content='hello', type='message')
        self.assertEqual(msg.repetitions, 1)
        self.assertEqual(msg.interval_seconds, 1)

    def test_allows_zero_repetitions_for_infinite_loop(self):
        msg = _messages.Message(content='hello', type='announcement', repetitions=0, interval_seconds=5)
        self.assertEqual(msg.repetitions, 0)
        self.assertEqual(msg.interval_seconds, 5)

    def test_rejects_non_positive_interval_seconds(self):
        for bad in (0, -1, -60):
            with self.subTest(interval_seconds=bad):
                with self.assertRaises(ValueError):
                    _messages.Message(content='hello', type='message', interval_seconds=bad)

    def test_rejects_negative_repetitions(self):
        for bad in (-1, -5):
            with self.subTest(repetitions=bad):
                with self.assertRaises(ValueError):
                    _messages.Message(content='hello', type='message', repetitions=bad)


if __name__ == '__main__':
    unittest.main()
