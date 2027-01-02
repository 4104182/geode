import io
import tempfile
import unittest
import zipfile
from pathlib import Path

from src.utils.safety import safe_extract_zip


class SafeExtractZipNoEmptyDestTest(unittest.TestCase):
    def test_rejected_archive_does_not_create_dest_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / 'nested' / 'out'
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, 'w') as zf:
                zf.writestr('../escape.txt', b'boom')
            buf.seek(0)
            with zipfile.ZipFile(buf, 'r') as zf:
                with self.assertRaises(ValueError):
                    safe_extract_zip(zf, dest)
            self.assertFalse(dest.exists())


if __name__ == '__main__':
    unittest.main()
