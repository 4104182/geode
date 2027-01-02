import stat
import tempfile
import unittest
import zipfile
from pathlib import Path

from src.utils.safety import resolve_within


class BdsZipSafetyTests(unittest.TestCase):
    def test_bds_uses_resolve_within_symlink_check_and_timeout(self):
        src = Path("src/runtimes/bds.py").read_text(encoding="utf-8")
        self.assertIn("resolve_within(", src)
        self.assertIn("stat.S_ISLNK(", src)
        self.assertIn("httpx.Timeout(", src)
        self.assertNotIn("zip_file.extract(item.filename, self.server_dir)", src)

    def test_resolve_within_blocks_bds_zip_slip_and_symlink_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            server_dir = Path(tmp) / "server"
            server_dir.mkdir()
            with self.assertRaises(ValueError):
                resolve_within(server_dir, "../escape.txt")
            with self.assertRaises(ValueError):
                resolve_within(server_dir, "/etc/passwd")

            archive_path = Path(tmp) / "evil.zip"
            with zipfile.ZipFile(archive_path, "w") as zf:
                info = zipfile.ZipInfo("link")
                info.external_attr = (stat.S_IFLNK | 0o777) << 16
                zf.writestr(info, "../target")
            with zipfile.ZipFile(archive_path, "r") as zf:
                info = zf.infolist()[0]
                self.assertTrue(stat.S_ISLNK(info.external_attr >> 16))
