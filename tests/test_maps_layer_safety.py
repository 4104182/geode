import asyncio
import importlib.util
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path


def _load_maps_module():
    """Load src/routes/maps.py directly with lightweight stubs for optional runtime deps."""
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

        def static(self, *args, **kwargs):
            pass

        def get(self, *args, **kwargs):
            return lambda fn: fn

        def post(self, *args, **kwargs):
            return lambda fn: fn

    async def _fake_file(path, mime_type=None):
        return {'status': 200, 'path': path, 'mime_type': mime_type}

    ensure(
        'sanic',
        Blueprint=_DummyBlueprint,
        Request=object,
        empty=lambda status=200: {'status': status},
        text=lambda body: {'status': 200, 'body': body},
        file=_fake_file,
    )
    ensure(
        'sanic_ext',
        openapi=types.SimpleNamespace(definition=lambda **k: (lambda fn: fn)),
    )
    ensure('sanic_ext.extensions')
    ensure('sanic_ext.extensions.openapi')
    ensure(
        'sanic_ext.extensions.openapi.definitions',
        Response=lambda *a, **k: None,
    )
    ensure('src.geode', Geode=object)

    saved = {k: sys.modules.get(k) for k in stubs}
    try:
        sys.modules.update(stubs)
        path = Path(__file__).resolve().parent.parent / 'src' / 'routes' / 'maps.py'
        spec = importlib.util.spec_from_file_location('maps_under_test', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        for k, prev in saved.items():
            if prev is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = prev


class MapsLayerSafetyTest(unittest.TestCase):
    def setUp(self):
        self.maps = _load_maps_module()

    def _call_get_map(self, workdir: Path, layer: str, zoomlevel: int = 6, x: int = 0, z: int = 0):
        prev = os.getcwd()
        os.chdir(workdir)
        try:
            return asyncio.run(self.maps.get_map(None, layer, zoomlevel, x, z))
        finally:
            os.chdir(prev)

    def test_serves_valid_tile(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            workdir = base / 'geode'
            tile = base / 'unmined' / 'overworld' / 'tiles' / 'zoom.0' / '0' / '0' / 'tile.0.0.png'
            tile.parent.mkdir(parents=True)
            tile.write_bytes(b'PNG')
            workdir.mkdir()

            resp = self._call_get_map(workdir, 'overworld')
            self.assertEqual(resp['status'], 200)
            self.assertEqual(resp['mime_type'], 'image/png')

    def test_rejects_layer_with_path_separators_or_dot_segments(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            workdir = base / 'geode'
            tile = base / 'unmined' / 'nether' / 'tiles' / 'zoom.0' / '0' / '0' / 'tile.0.0.png'
            tile.parent.mkdir(parents=True)
            tile.write_bytes(b'PNG')
            workdir.mkdir()

            for bad_layer in ['overworld/../nether', 'a/b', 'a\\b', '.', '..', '']:
                with self.subTest(layer=bad_layer):
                    resp = self._call_get_map(workdir, bad_layer)
                    self.assertEqual(resp['status'], 404)


if __name__ == '__main__':
    unittest.main()
