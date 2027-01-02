import ast
import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_config_module():
    path = ROOT / "src" / "handlers" / "config.py"
    spec = importlib.util.spec_from_file_location("_geode_config_under_test", path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


class ConfigAndPropertiesSafetyTest(unittest.TestCase):
    def test_config_open_refuses_symlink(self):
        mod = _load_config_module()
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "secret.yml"
            target.write_text("key: value\n", encoding="utf-8")
            link = Path(d) / "config.yml"
            os.symlink(target, link)
            with self.assertRaises(OSError):
                mod._open_regular_text(link)

    def test_config_open_refuses_fifo_without_blocking(self):
        mod = _load_config_module()
        with tempfile.TemporaryDirectory() as d:
            fifo = Path(d) / "config.yml"
            os.mkfifo(fifo)
            with self.assertRaises(OSError):
                mod._open_regular_text(fifo)

    def test_config_open_reads_regular_file(self):
        mod = _load_config_module()
        with tempfile.TemporaryDirectory() as d:
            cfg = Path(d) / "config.yml"
            cfg.write_text("port: 8080\n", encoding="utf-8")
            with mod._open_regular_text(cfg) as f:
                self.assertEqual(f.read(), "port: 8080\n")

    def test_server_properties_uses_nofollow_helper(self):
        src = (ROOT / "src" / "server.py").read_text(encoding="utf-8")
        self.assertIn("def _open_regular_binary(", src)
        self.assertIn("O_NOFOLLOW", src)
        self.assertIn("O_NONBLOCK", src)
        self.assertIn("stat.S_ISREG", src)
        self.assertIn("_open_regular_binary(self.runtime.server_dir / 'server.properties')", src)
        ast.parse(src)


if __name__ == "__main__":
    unittest.main()
