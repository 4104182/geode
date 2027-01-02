import asyncio
import importlib
import sys
import types
import unittest
from typing import Literal
from unittest.mock import AsyncMock, patch


def _load_server_module():
    """Import src.server with lightweight stubs for optional runtime deps."""
    stubs = {}

    def ensure(name, **attrs):
        mod = types.ModuleType(name)
        for k, v in attrs.items():
            setattr(mod, k, v)
        stubs[name] = mod
        return mod

    class _DummyEventLinker:
        @staticmethod
        def on(_event):
            def decorator(func):
                return func
            return decorator

    class _DummyConfigHandler(dict):
        def __init__(self, *args, **kwargs):
            super().__init__()

    ensure('demoji', replace_with_desc=lambda s: s)
    ensure('httpx', TimeoutException=TimeoutError)
    ensure('jproperties', Properties=type('Properties', (), {}))
    sanic_mod = ensure('sanic', InternalServerError=RuntimeError)
    sanic_log = ensure(
        'sanic.log',
        logger=types.SimpleNamespace(
            debug=lambda *a, **k: None,
            info=lambda *a, **k: None,
            warning=lambda *a, **k: None,
            error=lambda *a, **k: None,
        ),
        Colors=types.SimpleNamespace(GREY='', BLUE='', END='', YELLOW=''),
    )
    sanic_mod.log = sanic_log
    ensure('typing_extensions', Literal=Literal)
    ensure('pyventus')
    ensure('pyventus.events', EventLinker=_DummyEventLinker, AsyncIOEventEmitter=lambda: None)
    ensure('nexuscore')
    ensure('nexuscore.api')
    ensure(
        'nexuscore.api.guilds',
        get_online_members_v1_guilds_me_online_get=types.SimpleNamespace(asyncio=AsyncMock()),
        create_connection_v1_guilds_me_connection_post=types.SimpleNamespace(asyncio=AsyncMock()),
    )
    ensure(
        'nexuscore.models',
        ConnectionIn=dict,
        ConnectionInType=types.SimpleNamespace(DISCONNECT='disconnect'),
        OnlineMember=object,
    )
    ensure('src.api_client', ManagedAPIClient=type('ManagedAPIClient', (), {}))
    ensure('src.installation')
    ensure('src.extensions', ExtensionManager=type('ExtensionManager', (), {}))
    ensure('src.models')
    ensure('src.models.settings', server_settings=lambda _cfg: None)
    ensure('src.runtimes', ServerRuntime=object, get_runtime=lambda _cfg: None)
    ensure('src.handlers')
    ensure('src.handlers.backup', BackupHandler=type('BackupHandler', (), {}))
    ensure('src.handlers.relay', RelayHandler=type('RelayHandler', (), {'relay_preemption': AsyncMock()}))
    ensure('src.handlers.config', ConfigHandler=_DummyConfigHandler)
    ensure('src.parsing', default_parsers=lambda: [], parse_line=lambda *a, **k: None)

    saved = {k: sys.modules.get(k) for k in stubs}
    saved['src.server'] = sys.modules.get('src.server')
    try:
        sys.modules.update(stubs)
        sys.modules.pop('src.server', None)
        return importlib.import_module('src.server')
    finally:
        for k, prev in saved.items():
            if prev is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = prev


class PreemptionKickSafetyTest(unittest.TestCase):
    def setUp(self):
        self.server_mod = _load_server_module()
        self.server = self.server_mod.BedrockServer.__new__(self.server_mod.BedrockServer)
        self.server.api = types.SimpleNamespace(get=AsyncMock(return_value=object()))
        self.server.stop = AsyncMock()
        self.server.send_command = AsyncMock()

    def test_skips_unsafe_player_names_and_kicks_remaining_players(self):
        players = [
            types.SimpleNamespace(whitelist='Alice" extra'),
            types.SimpleNamespace(whitelist='Bob\nstop'),
            types.SimpleNamespace(whitelist='Charlie\\bad'),
            types.SimpleNamespace(whitelist='   '),
            types.SimpleNamespace(whitelist='Valid Player'),
        ]
        self.server.online_players = AsyncMock(return_value=players)

        with patch.object(self.server_mod.RelayHandler, 'relay_preemption', new=AsyncMock()):
            asyncio.run(self.server.on_preemption())

        sent = [call.args[0] for call in self.server.send_command.await_args_list]
        self.assertEqual(
            sent,
            ['kick "Valid Player" by §l§uGeode§r due to server preemption'],
        )
        self.server.stop.assert_awaited_once()

    def test_continues_kicking_after_single_send_command_error(self):
        players = [
            types.SimpleNamespace(whitelist='FirstPlayer'),
            types.SimpleNamespace(whitelist='SecondPlayer'),
        ]
        self.server.online_players = AsyncMock(return_value=players)
        self.server.send_command = AsyncMock(side_effect=[RuntimeError('boom'), None])

        with patch.object(self.server_mod.RelayHandler, 'relay_preemption', new=AsyncMock()):
            asyncio.run(self.server.on_preemption())

        sent = [call.args[0] for call in self.server.send_command.await_args_list]
        self.assertEqual(
            sent,
            [
                'kick "FirstPlayer" by §l§uGeode§r due to server preemption',
                'kick "SecondPlayer" by §l§uGeode§r due to server preemption',
            ],
        )
        self.server.stop.assert_awaited_once()


if __name__ == '__main__':
    unittest.main()
