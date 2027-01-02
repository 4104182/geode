import tempfile
import unittest
from pathlib import Path

from src.utils.safety import resolve_within


class TestSafetyResolveWithinTypes(unittest.TestCase):
    def test_rejects_non_string_non_path_inputs(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            for bad_input in (None, 123, ["a"], {"p": "a"}):
                with self.subTest(relative_path=bad_input):
                    with self.assertRaises(ValueError):
                        resolve_within(base, bad_input)

    def test_accepts_str_and_path_inputs(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            self.assertEqual(resolve_within(base, "sub/file.txt"), base.resolve() / "sub/file.txt")
            self.assertEqual(resolve_within(base, Path("sub/file.txt")), base.resolve() / "sub/file.txt")


if __name__ == "__main__":
    unittest.main()
