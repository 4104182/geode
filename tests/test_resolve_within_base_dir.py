import tempfile
import unittest
from pathlib import Path

from src.utils.safety import resolve_within


class TestResolveWithinBaseDir(unittest.TestCase):
    def test_accepts_str_base_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            expected = (Path(tmp) / "sub" / "file.txt").resolve()
            self.assertEqual(resolve_within(tmp, "sub/file.txt"), expected)

    def test_rejects_invalid_base_dir_types_and_blank(self):
        for bad_base in (None, 123, "", "   ", "/tmp\x00bad"):
            with self.subTest(base_dir=bad_base):
                with self.assertRaises(ValueError):
                    resolve_within(bad_base, "file.txt")


if __name__ == "__main__":
    unittest.main()
