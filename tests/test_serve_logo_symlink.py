import asyncio
import importlib.util
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch


def _load_minecraft_ui_module():
    stubs = {}

    def ensure(name, **attrs):
        mod = types.ModuleType(name)
        for k, v in attrs.items():
            setattr(mod, k, v)
        stubs[name] = mod
        return mod

    class _DummyBlueprint:
        def __init__(self, *args, **kwargs):
            pass

        def route(self, *args, **kwargs):
            return lambda fn: fn

    class _NotFound(Exception):
        pass

    async def _fake_file(path):
        return {'status': 200, 'path': path}

    ensure(
        'sanic',
        Blueprint=_DummyBlueprint,
        response=types.SimpleNamespace(file=_fake_file, json=lambda d: d),
    )
    ensure('sanic.exceptions', NotFound=_NotFound)

    saved = {k: sys.modules.get(k) for k in stubs}
    try:
        sys.modules.update(stubs)
        path = Path(__file__).resolve().parent.parent / 'src' / 'routes' / 'minecraft_ui.py'
        spec = importlib.util.spec_from_file_location('minecraft_ui_logo_test', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod, _NotFound
    finally:
        for k, prev in saved.items():
            if prev is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = prev


class ServeLogoSymlinkTest(unittest.TestCase):
    def setUp(self):
        self.mod, self.NotFound = _load_minecraft_ui_module()

    def test_rejects_symlink_logo(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            public_dir = Path(tmpdir) / 'public'
            public_dir.mkdir()
            secret = Path(tmpdir) / 'secret.txt'
            secret.write_text('secret', encoding='utf-8')
            os.symlink(secret, public_dir / 'geode_logo.png')

            with patch.object(self.mod, 'PUBLIC_DIR', str(public_dir)):
                with self.assertRaises(self.NotFound):
                    asyncio.run(self.mod.serve_logo(None))

    def test_serves_regular_logo_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            public_dir = Path(tmpdir) / 'public'
            public_dir.mkdir()
            logo = public_dir / 'geode_logo.png'
            logo.write_bytes(b'png-bytes')

            with patch.object(self.mod, 'PUBLIC_DIR', str(public_dir)):
                resp = asyncio.run(self.mod.serve_logo(None))
            self.assertEqual(resp, {'status': 200, 'path': str(logo)})


if __name__ == '__main__':
    unittest.main()
