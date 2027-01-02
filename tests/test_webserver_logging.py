import ast
import logging
import logging.config
import os
import tempfile
import unittest
from pathlib import Path


def _load_dict_config() -> dict:
    src = (Path(__file__).resolve().parent.parent / 'src' / 'webserver.py').read_text(encoding='utf-8')
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == 'dictConfig'
            and node.args
        ):
            return ast.literal_eval(node.args[0])
    raise AssertionError('logging.config.dictConfig call not found in src/webserver.py')


class TestWebserverLoggingConfig(unittest.TestCase):
    def test_file_handler_uses_explicit_utf8_encoding(self):
        cfg = _load_dict_config()
        file_handler = cfg['handlers']['file']
        self.assertEqual(file_handler.get('encoding'), 'utf-8')

    def test_file_handler_writes_unicode_log_records_as_utf8(self):
        cfg = _load_dict_config()
        file_handler_cfg = dict(cfg['handlers']['file'])
        with tempfile.TemporaryDirectory() as td:
            log_path = Path(td) / 'geode.log'
            file_handler_cfg['filename'] = str(log_path)
            handler = logging.handlers.RotatingFileHandler(
                filename=file_handler_cfg['filename'],
                maxBytes=file_handler_cfg['maxBytes'],
                backupCount=file_handler_cfg['backupCount'],
                encoding=file_handler_cfg['encoding'],
            )
            try:
                record = logging.LogRecord(
                    name='geode.test',
                    level=logging.INFO,
                    pathname=__file__,
                    lineno=1,
                    msg='Player joined: Привет 🌍',
                    args=(),
                    exc_info=None,
                )
                handler.emit(record)
                handler.flush()
            finally:
                handler.close()
            self.assertIn('Привет 🌍', log_path.read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
