import io
import stat
import tempfile
import unittest
import zipfile
from pathlib import Path

from src.utils.safety import safe_extract_zip


class SafeExtractZipSpecialFilesTest(unittest.TestCase):
    def test_rejects_fifo_and_device_entries(self):
        for label, file_type in (
            ('fifo', stat.S_IFIFO),
            ('char', stat.S_IFCHR),
            ('block', stat.S_IFBLK),
            ('sock', stat.S_IFSOCK),
        ):
            with self.subTest(entry_type=label):
                with tempfile.TemporaryDirectory() as tmp:
                    dest = Path(tmp) / 'out'
                    buf = io.BytesIO()
                    with zipfile.ZipFile(buf, 'w') as zf:
                        zf.writestr('good.txt', b'ok')
                        info = zipfile.ZipInfo(f'special-{label}')
                        info.external_attr = (file_type | 0o644) << 16
                        zf.writestr(info, b'')
                    buf.seek(0)
                    with zipfile.ZipFile(buf, 'r') as zf:
                        with self.assertRaises(ValueError):
                            safe_extract_zip(zf, dest)
                    self.assertFalse(dest.exists())


if __name__ == '__main__':
    unittest.main()
