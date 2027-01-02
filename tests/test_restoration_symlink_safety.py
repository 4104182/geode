import shutil
import sys
import tempfile
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Stub optional runtime deps (sanic, boto3/cloud_services, config) so restoration.py loads offline.
sanic_mod = types.ModuleType("sanic")
sanic_log_mod = types.ModuleType("sanic.log")
sanic_log_mod.logger = types.SimpleNamespace(
    debug=lambda *a, **kw: None,
    warning=lambda *a, **kw: None,
    info=lambda *a, **kw: None,
    error=lambda *a, **kw: None,
)
sys.modules.setdefault("sanic", sanic_mod)
sys.modules.setdefault("sanic.log", sanic_log_mod)

cloud_base_mod = types.ModuleType("src.cloud_services.base")
cloud_base_mod.get_cloud_service = lambda: None
sys.modules.setdefault("src.cloud_services", types.ModuleType("src.cloud_services"))
sys.modules.setdefault("src.cloud_services.base", cloud_base_mod)

config_mod = types.ModuleType("src.handlers.config")
config_mod.ConfigHandler = lambda: {"backup": {"bucket_name": "test"}}
sys.modules.setdefault("src.handlers.config", config_mod)

from src.handlers.restoration import RestorationHandler


class RestorationSymlinkSafetyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="geode-restore-test-"))
        self.server_dir = self.tmp / "server"
        self.server_dir.mkdir()
        self.outside_dir = self.tmp / "outside"
        self.outside_dir.mkdir()
        self.outside_secret = self.outside_dir / "secret.txt"
        self.outside_secret.write_text("KEEP_ME", encoding="utf-8")

        self.src_dir = self.tmp / "src"
        self.restoration_dir = self.src_dir / "restoration"
        self.restoration_dir.mkdir(parents=True)

        self.handler = RestorationHandler.__new__(RestorationHandler)
        self.handler.server_path = self.server_dir

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_skips_top_level_and_nested_symlinks(self):
        (self.restoration_dir / "top_link").symlink_to(self.outside_secret)
        (self.restoration_dir / "good.txt").write_text("hello", encoding="utf-8")
        world_dir = self.restoration_dir / "worlds"
        world_dir.mkdir()
        (world_dir / "level.dat").write_text("data", encoding="utf-8")
        (world_dir / "nested_link").symlink_to(self.outside_secret)

        self.handler._RestorationHandler__copy_files(self.src_dir)

        self.assertFalse((self.server_dir / "top_link").exists())
        self.assertFalse((self.server_dir / "top_link").is_symlink())
        self.assertEqual((self.server_dir / "good.txt").read_text(encoding="utf-8"), "hello")
        self.assertEqual((self.server_dir / "worlds" / "level.dat").read_text(encoding="utf-8"), "data")
        self.assertFalse((self.server_dir / "worlds" / "nested_link").exists())
        self.assertFalse((self.server_dir / "worlds" / "nested_link").is_symlink())

    def test_replaces_existing_destination_symlink_without_touching_target(self):
        dest_link = self.server_dir / "worlds"
        dest_link.symlink_to(self.outside_dir)

        world_dir = self.restoration_dir / "worlds"
        world_dir.mkdir()
        (world_dir / "ok.txt").write_text("restored", encoding="utf-8")

        self.handler._RestorationHandler__copy_files(self.src_dir)

        self.assertFalse(dest_link.is_symlink())
        self.assertTrue(dest_link.is_dir())
        self.assertEqual((dest_link / "ok.txt").read_text(encoding="utf-8"), "restored")
        self.assertEqual(self.outside_secret.read_text(encoding="utf-8"), "KEEP_ME")

    def test_replaces_dangling_symlink_and_directory_with_file(self):
        dangling = self.server_dir / "dangling_dir"
        dangling.symlink_to(self.tmp / "does-not-exist")
        (self.restoration_dir / "dangling_dir").mkdir()
        (self.restoration_dir / "dangling_dir" / "a.txt").write_text("ok", encoding="utf-8")

        existing_dir = self.server_dir / "replaced_by_file"
        existing_dir.mkdir()
        (existing_dir / "old.txt").write_text("old", encoding="utf-8")
        (self.restoration_dir / "replaced_by_file").write_text("new", encoding="utf-8")

        self.handler._RestorationHandler__copy_files(self.src_dir)

        self.assertTrue((self.server_dir / "dangling_dir" / "a.txt").is_file())
        self.assertTrue((self.server_dir / "replaced_by_file").is_file())
        self.assertEqual((self.server_dir / "replaced_by_file").read_text(encoding="utf-8"), "new")


if __name__ == "__main__":
    unittest.main()
