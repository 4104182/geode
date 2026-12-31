import asyncio
from types import SimpleNamespace
from unittest import mock

from src.server import BedrockServer


def make_stub_server() -> tuple[BedrockServer, list[bytes]]:
    written: list[bytes] = []
    stdin = SimpleNamespace(
        write=written.append,
        drain=mock.AsyncMock(),
    )
    server = BedrockServer.__new__(BedrockServer)
    server._BedrockServer__process = SimpleNamespace(stdin=stdin)
    return server, written


def test_send_command_flattens_line_breaks():
    async def scenario():
        server, written = make_stub_server()
        await server.send_command('tellraw @a {"rawtext": [{"text": "hello\nworld"}]}')
        assert written == [b'tellraw @a {"rawtext": [{"text": "hello world"}]}\n']

    asyncio.run(scenario())


def test_send_command_handles_crlf_and_cr():
    async def scenario():
        server, written = make_stub_server()
        await server.send_command('say line1\r\nline2\rline3\n')
        assert written == [b'say line1 line2 line3\n']

    asyncio.run(scenario())


def test_send_command_preserves_single_line():
    async def scenario():
        server, written = make_stub_server()
        await server.send_command('save hold')
        assert written == [b'save hold\n']

    asyncio.run(scenario())
