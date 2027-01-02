import datetime
import sys
import tempfile
import types
import unittest
import zipfile
from pathlib import Path


def _load_backup_handler():
    """Import BackupHandler without requiring optional runtime dependencies."""
    sanic_mod = types.ModuleType("sanic")
    sanic_log = types.ModuleType("sanic.log")
    sanic_log.logger = types.SimpleNamespace(
        info=lambda *a, **k: None,
        error=lambda *a, **k: None,
        debug=lambda *a, **k: None,
    )
    sanic_log.Colors = types.SimpleNamespace(GREEN="", END="", BOLD="", CYAN="", BLUE="", GREY="")

    cfg_mod = types.ModuleType("src.handlers.config")
    cfg_mod.ConfigHandler = lambda: {}

    cloud_mod = types.ModuleType("src.cloud_services.base")
    cloud_mod.get_cloud_service = lambda: types.SimpleNamespace(
        service="local", upload_backup=lambda *a, **k: None
    )

    injected = {
        "sanic": sanic_mod,
        "sanic.log": sanic_log,
        "src.handlers.config": cfg_mod,
        "src.cloud_services.base": cloud_mod,
    }
    saved = {k: sys.modules.get(k) for k in injected}
    try:
        sys.modules.update(injected)
        sys.modules.pop("src.handlers.backup", None)
        from src.handlers.backup import BackupHandler
        return BackupHandler
    finally:
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v


class BackupExtraFilesSymlinkTest(unittest.TestCase):
    def test_copy_extra_files_does_not_dereference_symlinks(self):
        BackupHandler = _load_backup_handler()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            secret = root / "secret.txt"
            secret.write_text("TOP_SECRET_DATA", encoding="utf-8")
            secret_dir = root / "secret_dir"
            secret_dir.mkdir()
            (secret_dir / "nested.txt").write_text("NESTED_SECRET", encoding="utf-8")

            server_dir = root / "server"
            world_dir = server_dir / "worlds"
            plugins_dir = server_dir / "plugins"
            plugins_dir.mkdir(parents=True)
            world_dir.mkdir(parents=True)

            (plugins_dir / "legit.txt").write_text("ok", encoding="utf-8")
            (plugins_dir / "leak.txt").symlink_to(secret)
            (plugins_dir / "linked_dir").symlink_to(secret_dir)
            (server_dir / "server.properties").symlink_to(secret)
            (world_dir / "world_behavior_packs.json").symlink_to(secret)

            dst = root / "backup_tmp"
            dst.mkdir()

            handler = object.__new__(BackupHandler)
            handler.server_path = server_dir
            handler.world_path = world_dir
            handler.level_name = "test"
            handler.backup_date = datetime.datetime(2027, 1, 1, 12, 0, 0)
            handler.config = {
                "backup": {
                    "include_addons": True,
                    "include_server_files": True,
                }
            }

            handler._BackupHandler__copy_extra_files(dst)
            zip_path = handler._BackupHandler__zip_files(dst)

            with zipfile.ZipFile(zip_path) as zf:
                names = set(zf.namelist())

            self.assertIn("plugins/legit.txt", names)
            self.assertNotIn("plugins/leak.txt", names)
            self.assertNotIn("plugins/linked_dir/nested.txt", names)
            self.assertNotIn("server.properties", names)
            self.assertNotIn("worlds/world_behavior_packs.json", names)


if __name__ == "__main__":
    unittest.main()
