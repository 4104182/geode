import unittest

from src.parsing import default_parsers, parse_line


class TestParsingSkipNoneParserEntry(unittest.TestCase):
    def test_skips_none_parser_entries(self):
        result = parse_line([None, *default_parsers()], "[Server] Server started.")
        self.assertIsNotNone(result)
        self.assertEqual(result.name, "server.start")

    def test_all_none_entries_return_none(self):
        self.assertIsNone(parse_line([None, None], "[Server] Server started."))


if __name__ == "__main__":
    unittest.main()
