import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_parsing():
    root = Path(__file__).resolve().parent.parent
    saved = {k: sys.modules.get(k) for k in ["src", "src.models"]}
    try:
        src = types.ModuleType("src")
        src.__path__ = [str(root / "src")]
        models = types.ModuleType("src.models")
        models.EventParser = object
        sys.modules["src"] = src
        sys.modules["src.models"] = models

        spec = importlib.util.spec_from_file_location("parsing_under_test", root / "src" / "parsing.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        for k, prev in saved.items():
            if prev is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = prev


class TestParsingNoneParsers(unittest.TestCase):
    def setUp(self):
        self.mod = _load_parsing()

    def test_returns_none_when_parsers_is_none(self):
        self.assertIsNone(self.mod.parse_line(None, "Server started."))


if __name__ == "__main__":
    unittest.main()
