import io
import tempfile
import unittest
import zipfile
from pathlib import Path

from src.utils.safety import safe_extract_zip


class TestSafeExtractZipBackslash(unittest.TestCase):
    def test_rejects_backslash_in_entry_name(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("sub\\file.txt", b"data")
        buf.seek(0)

        with tempfile.TemporaryDirectory() as td:
            with zipfile.ZipFile(buf, "r") as zf:
                with self.assertRaises(ValueError):
                    safe_extract_zip(zf, Path(td))

    def test_allows_normal_posix_entry_name(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("sub/file.txt", b"ok")
        buf.seek(0)

        with tempfile.TemporaryDirectory() as td:
            dest = Path(td)
            with zipfile.ZipFile(buf, "r") as zf:
                safe_extract_zip(zf, dest)
            self.assertEqual((dest / "sub" / "file.txt").read_bytes(), b"ok")


if __name__ == "__main__":
    unittest.main()
