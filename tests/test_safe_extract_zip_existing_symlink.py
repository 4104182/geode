import io
import tempfile
import unittest
import zipfile
from pathlib import Path

from src.utils.safety import safe_extract_zip


class TestSafeExtractZipExistingSymlink(unittest.TestCase):
    def test_rejects_extraction_through_existing_file_symlink_inside_dest(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "dest"
            dest.mkdir()
            real = dest / "real.txt"
            real.write_text("original", encoding="utf-8")
            link = dest / "link.txt"
            link.symlink_to(real)

            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as zf:
                zf.writestr("link.txt", "overwritten")
            buf.seek(0)

            with zipfile.ZipFile(buf, "r") as zf:
                with self.assertRaises(ValueError):
                    safe_extract_zip(zf, dest)

            self.assertEqual(real.read_text(encoding="utf-8"), "original")

    def test_rejects_extraction_through_existing_parent_dir_symlink_inside_dest(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "dest"
            dest.mkdir()
            real_dir = dest / "real_dir"
            real_dir.mkdir()
            (dest / "link_dir").symlink_to(real_dir)

            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as zf:
                zf.writestr("link_dir/file.txt", "payload")
            buf.seek(0)

            with zipfile.ZipFile(buf, "r") as zf:
                with self.assertRaises(ValueError):
                    safe_extract_zip(zf, dest)

            self.assertFalse((real_dir / "file.txt").exists())


if __name__ == "__main__":
    unittest.main()
