import io
import stat
import tempfile
import unittest
import zipfile
from pathlib import Path

from src.utils.safety import safe_extract_zip


class SafeExtractZipPreflightTest(unittest.TestCase):
    def test_rejected_zip_slip_leaves_no_partial_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / 'out'
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, 'w') as zf:
                zf.writestr('good.txt', b'partial')
                zf.writestr('../escape.txt', b'boom')
            buf.seek(0)
            with zipfile.ZipFile(buf, 'r') as zf:
                with self.assertRaises(ValueError):
                    safe_extract_zip(zf, dest)
            self.assertFalse((dest / 'good.txt').exists())
            self.assertFalse((Path(tmp) / 'escape.txt').exists())

    def test_rejected_symlink_entry_leaves_no_partial_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / 'out'
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, 'w') as zf:
                zf.writestr('good.txt', b'partial')
                info = zipfile.ZipInfo('link')
                info.external_attr = (stat.S_IFLNK | 0o777) << 16
                zf.writestr(info, '/etc/passwd')
            buf.seek(0)
            with zipfile.ZipFile(buf, 'r') as zf:
                with self.assertRaises(ValueError):
                    safe_extract_zip(zf, dest)
            self.assertFalse((dest / 'good.txt').exists())
            self.assertFalse((dest / 'link').exists())


if __name__ == '__main__':
    unittest.main()
