import io
import tempfile
import unittest
import zipfile
from pathlib import Path

from src.utils.safety import resolve_within, safe_extract_zip


class ResolveWithinBackslashTraversalTest(unittest.TestCase):
    def test_rejects_backslash_traversal_segments(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / 'base'
            base.mkdir()
            for bad in (r'..\escape.txt', r'sub\..\..\escape.txt', r'a/..\../escape.txt', r'..'):
                with self.subTest(bad=bad):
                    with self.assertRaises(ValueError):
                        resolve_within(base, bad)

    def test_safe_extract_zip_rejects_backslash_zip_slip(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / 'out'
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, 'w') as zf:
                zf.writestr('good.txt', b'ok')
                zf.writestr(r'..\escape.txt', b'boom')
            buf.seek(0)
            with zipfile.ZipFile(buf, 'r') as zf:
                with self.assertRaises(ValueError):
                    safe_extract_zip(zf, dest)
            self.assertFalse((dest / 'good.txt').exists())
            self.assertFalse((dest / r'..\escape.txt').exists())

    def test_allows_safe_nested_relative_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / 'base'
            base.mkdir()
            self.assertEqual(resolve_within(base, 'sub/file.txt'), (base / 'sub' / 'file.txt').resolve())
            self.assertEqual(resolve_within(base, 'a..b/file.txt'), (base / 'a..b' / 'file.txt').resolve())


if __name__ == '__main__':
    unittest.main()
