import os
import tempfile
import unittest
from pathlib import Path

from src.handlers.config import ConfigHandler


class ConfigHandlerValidationTest(unittest.TestCase):
    def _load_in_temp(self, content: str, filename: str = 'config.yml'):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / filename).write_text(content, encoding='utf-8')
            prev = os.getcwd()
            os.chdir(tmp)
            try:
                return ConfigHandler()
            finally:
                os.chdir(prev)

    def test_loads_valid_mapping(self):
        cfg = self._load_in_temp('server:\n  runtime: bds\n')
        self.assertEqual(cfg['server']['runtime'], 'bds')

    def test_empty_file_loads_empty_dict(self):
        cfg = self._load_in_temp('')
        self.assertEqual(dict(cfg), {})

    def test_rejects_non_mapping_yaml(self):
        for bad in ['- item1\n- item2\n', 'just-a-string\n', '42\n']:
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    self._load_in_temp(bad)


if __name__ == '__main__':
    unittest.main()
