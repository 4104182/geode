import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_parsing():
    models_mod = types.ModuleType("src.models")

    class _EventParser:
        def __init__(self, name, regex, check_type="search", print_type="full", statuses=None):
            self.name = name
            self.regex = regex
            self.check_type = check_type
            self.print_type = print_type
            self.statuses = statuses

    models_mod.EventParser = _EventParser
    saved = sys.modules.get("src.models")
    sys.modules["src.models"] = models_mod
    try:
        spec = importlib.util.spec_from_file_location("parsing_non_str_test", Path("src/parsing.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        if saved is None:
            sys.modules.pop("src.models", None)
        else:
            sys.modules["src.models"] = saved


class TestParsingNonStringLine(unittest.TestCase):
    def test_returns_none_for_non_string_line(self):
        mod = _load_parsing()
        parsers = mod.default_parsers()
        for bad_line in (None, 123, b"Server started"):
            with self.subTest(line=bad_line):
                self.assertIsNone(mod.parse_line(parsers, bad_line, status="starting"))

    def test_still_matches_valid_string_line(self):
        mod = _load_parsing()
        parsers = mod.default_parsers()
        parsed = mod.parse_line(parsers, "Server started.", status="starting")
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed.name, "server.start")


if __name__ == "__main__":
    unittest.main()
