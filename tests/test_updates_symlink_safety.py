import importlib
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch


def _load_updates():
    """Import src.updates with lightweight stubs for optional runtime deps."""
    jprops = types.ModuleType("jproperties")
    jprops.Properties = type("Properties", (), {})

    sanic = types.ModuleType("sanic")
    sanic_log = types.ModuleType("sanic.log")
    class _Logger:
        def info(self, *a, **kw): pass
        def warning(self, *a, **kw): pass
        def error(self, *a, **kw): pass
    sanic_log.logger = _Logger()
    sanic_log.Colors = types.SimpleNamespace(GREEN="", RED="", YELLOW="", BLUE="", END="")

    backup_mod = types.ModuleType("src.handlers.backup")
    backup_mod.BackupHandler = type("BackupHandler", (), {})
    restore_mod = types.ModuleType("src.handlers.restoration")
    restore_mod.RestorationHandler = type("RestorationHandler", (), {})

    fake_modules = {
        "jproperties": jprops,
        "sanic": sanic,
        "sanic.log": sanic_log,
        "src.handlers.backup": backup_mod,
        "src.handlers.restoration": restore_mod,
    }
    with patch.dict(sys.modules, fake_modules):
        sys.modules.pop("src.updates", None)
        return importlib.import_module("src.updates")


class TestUpdatesSymlinkSafety(unittest.TestCase):
    def setUp(self):
        self.updates = _load_updates()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.server_dir = self.root / "server"
        self.snapshot_dir = self.root / "snapshot"
        self.server_dir.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def _make_manager(self, rollback_files):
        runtime = types.SimpleNamespace(
            server_dir=self.server_dir,
            rollback_files=rollback_files,
        )
        mgr = object.__new__(self.updates.UpdateManager)
        mgr.geode = types.SimpleNamespace(server=types.SimpleNamespace(runtime=runtime))
        mgr.snapshot_dir = self.snapshot_dir
        return mgr

    def test_copy_tree_replaces_existing_symlink(self):
        src = self.root / "src"
        dst = self.root / "dst"
        src.mkdir()
        dst.mkdir()
        (src / "link").symlink_to("new_target")
        (dst / "link").symlink_to("old_target")

        count = self.updates.copy_tree(src, dst)
        self.assertEqual(count, 1)
        self.assertTrue((dst / "link").is_symlink())
        self.assertEqual((dst / "link").readlink(), Path("new_target"))

    def test_restore_snapshot_does_not_wipe_symlink_target_dir(self):
        outside = self.root / "outside"
        outside.mkdir()
        sentinel = outside / "keep.txt"
        sentinel.write_text("important", encoding="utf-8")

        self.snapshot_dir.mkdir()
        (self.snapshot_dir / "pack").mkdir()
        (self.snapshot_dir / "pack" / "data.txt").write_text("restored", encoding="utf-8")

        (self.server_dir / "pack").symlink_to(outside, target_is_directory=True)

        mgr = self._make_manager(["pack"])
        mgr._restore_snapshot()

        self.assertTrue(sentinel.exists())
        self.assertEqual(sentinel.read_text(encoding="utf-8"), "important")
        self.assertFalse((self.server_dir / "pack").is_symlink())
        self.assertEqual((self.server_dir / "pack" / "data.txt").read_text(encoding="utf-8"), "restored")

    def test_restore_snapshot_replaces_dangling_symlink(self):
        self.snapshot_dir.mkdir()
        (self.snapshot_dir / "cfg.json").write_text("{}", encoding="utf-8")
        (self.server_dir / "cfg.json").symlink_to(self.root / "does-not-exist")

        mgr = self._make_manager(["cfg.json"])
        mgr._restore_snapshot()

        self.assertFalse((self.server_dir / "cfg.json").is_symlink())
        self.assertEqual((self.server_dir / "cfg.json").read_text(encoding="utf-8"), "{}")

    def test_snapshot_unlinks_symlinked_snapshot_dir_and_skips_symlink_sources(self):
        outside = self.root / "outside_snap"
        outside.mkdir()
        sentinel = outside / "stay.txt"
        sentinel.write_text("safe", encoding="utf-8")
        self.snapshot_dir.symlink_to(outside, target_is_directory=True)

        (self.server_dir / "link_entry").symlink_to(outside)
        (self.server_dir / "real.txt").write_text("ok", encoding="utf-8")

        mgr = self._make_manager(["link_entry", "real.txt"])
        mgr._snapshot()

        self.assertTrue(sentinel.exists())
        self.assertFalse(self.snapshot_dir.is_symlink())
        self.assertFalse((self.snapshot_dir / "link_entry").exists())
        self.assertEqual((self.snapshot_dir / "real.txt").read_text(encoding="utf-8"), "ok")


if __name__ == "__main__":
    unittest.main()
