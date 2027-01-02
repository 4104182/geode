import tempfile
import unittest
from pathlib import Path

from src.utils.safety import resolve_within


class ResolveWithinBlankPathTest(unittest.TestCase):
    def test_rejects_whitespace_only_relative_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / 'base'
            base.mkdir()
            for bad in (' ', '   ', '\t', '\n', ' \t\n '):
                with self.subTest(bad=bad):
                    with self.assertRaises(ValueError):
                        resolve_within(base, bad)

    def test_allows_filename_containing_spaces(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / 'base'
            base.mkdir()
            self.assertEqual(
                resolve_within(base, 'sub dir/my file.txt'),
                (base / 'sub dir' / 'my file.txt').resolve(),
            )


if __name__ == '__main__':
    unittest.main()
