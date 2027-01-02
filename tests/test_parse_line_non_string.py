import re
import types
import unittest

from src.parsing import parse_line


class ParseLineNonStringTest(unittest.TestCase):
    def setUp(self):
        self.parsers = [
            types.SimpleNamespace(
                name='server.start',
                regex=re.compile(r'Server started'),
                check_type='search',
                print_type='full',
                statuses=None,
            )
        ]

    def test_returns_none_for_non_string_and_empty_line(self):
        for bad_line in (None, b'Server started', 123, ''):
            with self.subTest(line=bad_line):
                self.assertIsNone(parse_line(self.parsers, bad_line))

    def test_matches_valid_string_line(self):
        result = parse_line(self.parsers, 'Server started.')
        self.assertIsNotNone(result)
        self.assertEqual(result.name, 'server.start')


if __name__ == '__main__':
    unittest.main()
