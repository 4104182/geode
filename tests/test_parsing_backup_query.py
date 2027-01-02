import unittest
from pathlib import Path

from src.parsing import default_parsers, parse_line

FIXTURES = Path(__file__).parent / "fixtures"


class BackupQueryParsingTests(unittest.TestCase):
    def test_does_not_swallow_preceding_comma_separated_token(self):
        parsed = parse_line(default_parsers(), "foo, Everthorn/level.dat:3000", "backup")
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed.name, "backup.query")
        self.assertEqual(parsed.args, (("Everthorn/level.dat", "3000"),))
        self.assertFalse(parsed.propagate)

    def test_fixture_entries_still_match_cleanly(self):
        parsers = default_parsers()
        bds_lines = (FIXTURES / "bds.log").read_text(encoding="utf-8").splitlines()
        bds_matches = [p.args for line in bds_lines if (p := parse_line(parsers, line, "backup")) and p.name == "backup.query"]
        self.assertEqual(len(bds_matches), 1)
        self.assertEqual(len(bds_matches[0]), 5)


if __name__ == "__main__":
    unittest.main()
