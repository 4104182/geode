import io
import tempfile
import unittest
import zipfile
from pathlib import Path

from src.utils.safety import safe_extract_zip


def _make_zip():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("hello.txt", "world")
    buf.seek(0)
    return zipfile.ZipFile(buf, "r")


class TestSafeExtractZipDestDir(unittest.TestCase):
    def test_accepts_str_dest_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            with _make_zip() as zf:
                safe_extract_zip(zf, tmp)
            self.assertEqual((Path(tmp) / "hello.txt").read_text(encoding="utf-8"), "world")

    def test_rejects_invalid_dest_dir(self):
        for bad_dest in (None, 123, "", "   ", "/tmp\x00bad"):
            with self.subTest(dest_dir=bad_dest):
                with _make_zip() as zf:
                    with self.assertRaises(ValueError):
                        safe_extract_zip(zf, bad_dest)


if __name__ == "__main__":
    unittest.main()
