import io
import tempfile
import unittest
import zipfile
from pathlib import Path

from src.utils.safety import safe_extract_zip


class TestSafeExtractZipControlChars(unittest.TestCase):
    def test_rejects_archive_member_with_control_chars(self):
        for bad_name in ("evil\n.txt", "evil\r.txt", "evil\x1b.txt", "evil\x7f.txt"):
            with self.subTest(bad_name=bad_name):
                buf = io.BytesIO()
                with zipfile.ZipFile(buf, "w") as zf:
                    zf.writestr(bad_name, b"payload")
                buf.seek(0)
                with tempfile.TemporaryDirectory() as tmp:
                    dest = Path(tmp) / "out"
                    with zipfile.ZipFile(buf, "r") as zf:
                        with self.assertRaises(ValueError):
                            safe_extract_zip(zf, dest)
                    self.assertFalse(dest.exists())

    def test_extracts_clean_member(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("ok/hello.txt", b"hello")
        buf.seek(0)
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "out"
            with zipfile.ZipFile(buf, "r") as zf:
                safe_extract_zip(zf, dest)
            self.assertEqual((dest / "ok" / "hello.txt").read_bytes(), b"hello")


if __name__ == "__main__":
    unittest.main()
