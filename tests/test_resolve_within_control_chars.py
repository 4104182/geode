import tempfile
import unittest
from pathlib import Path

from src.utils.safety import resolve_within


class TestResolveWithinControlChars(unittest.TestCase):
    def test_rejects_control_characters(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            for bad in ('a\nb.txt', 'a\rb.txt', 'a\x00b.txt', 'a\x1bb.txt', 'a\x7f.txt'):
                with self.assertRaises(ValueError):
                    resolve_within(base, bad)

    def test_accepts_valid_relative_path(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            resolved = resolve_within(base, 'sub/file.txt')
            self.assertEqual(resolved, base.resolve() / 'sub' / 'file.txt')


if __name__ == '__main__':
    unittest.main()
