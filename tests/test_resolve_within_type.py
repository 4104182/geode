import tempfile
import unittest
from pathlib import Path

from src.utils.safety import resolve_within


class TestResolveWithinType(unittest.TestCase):
    def test_rejects_non_str_or_path_inputs(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            for bad in (None, 123, b'world/b.zip', ['world/b.zip'], {'a': 1}):
                with self.subTest(relative_path=bad):
                    with self.assertRaises(ValueError):
                        resolve_within(base, bad)

    def test_accepts_valid_str_and_path_inputs(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td).resolve()
            self.assertEqual(resolve_within(base, 'world/b.zip'), base / 'world' / 'b.zip')
            self.assertEqual(resolve_within(base, Path('world/b.zip')), base / 'world' / 'b.zip')


if __name__ == '__main__':
    unittest.main()
