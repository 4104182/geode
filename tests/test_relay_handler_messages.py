import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_relay_module():
    path = Path(__file__).resolve().parents[1] / 'src' / 'handlers' / 'relay.py'
    saved = {}
    recorded = []

    def install(name, module):
        saved[name] = sys.modules.get(name)
        sys.modules[name] = module

    httpx = types.ModuleType('httpx')
    nexuscore = types.ModuleType('nexuscore')
    nexuscore.AuthenticatedClient = object

    webhook_relay = types.ModuleType('nexuscore.api.webhook_relay')

    async def _fake_post(client, body):
        recorded.append((client, body))

    webhook_relay.server_relay_v_1_relay_post = types.SimpleNamespace(asyncio=_fake_post)

    models = types.ModuleType('nexuscore.models')

    class _RelayModelType:
        START = 'start'
        STOP = 'stop'
        CRASH = 'crash'
        OTHER = 'other'

    class _RelayModel:
        def __init__(self, **kwargs):
            self.__dict__.update(kwargs)

    models.RelayModel = _RelayModel
    models.RelayModelType = _RelayModelType

    install('httpx', httpx)
    install('nexuscore', nexuscore)
    install('nexuscore.api.webhook_relay', webhook_relay)
    install('nexuscore.models', models)
    try:
        spec = importlib.util.spec_from_file_location('_geode_relay_test', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod, recorded
    finally:
        for name, prev in saved.items():
            if prev is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = prev


_relay, _recorded = _load_relay_module()


class RelayHandlerMessagesTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        _recorded.clear()

    async def test_relay_crash_message_has_proper_spacing(self):
        await _relay.RelayHandler.relay_crash(client='fake-client')
        self.assertEqual(len(_recorded), 1)
        client, body = _recorded[0]
        self.assertEqual(client, 'fake-client')
        self.assertEqual(body.type_, 'crash')
        self.assertEqual(body.embed_title, 'The Server Crashed')
        self.assertNotIn('checkthat', body.embed_content)
        self.assertIn('check that the server is okay', body.embed_content)


if __name__ == '__main__':
    unittest.main()
