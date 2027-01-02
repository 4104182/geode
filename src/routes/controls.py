import asyncio.tasks
import os
import stat
from pathlib import Path

import sanic
from sanic import Request, Blueprint

from sanic_ext import validate, openapi
from sanic_ext.extensions.openapi.definitions import RequestBody, Response

from src.geode import Geode
from src.models.controls import Command

controls_blueprint = Blueprint('controls', '/controls')

@controls_blueprint.post('/stop')
@openapi.definition(response=[
    Response(status=201, description="Server stopped"),
    Response(status=500, description="Unable to stop")
])
async def stop(request, geode: Geode):
    geode.ensure_not_updating()
    await geode.server.stop()

    return sanic.empty(status=201)

@controls_blueprint.post('/start')
@openapi.definition(response=[
    Response(status=201, description="Server started"),
    Response(status=500, description="Unable to start")
])
async def start(request, geode: Geode):
    geode.ensure_not_updating()
    await geode.server.start()

    return sanic.empty(status=201)

@controls_blueprint.post('/kill')
@openapi.definition(response=[
    Response(status=201, description="Server killed"),
    Response(status=500, description="Unable to kill server")
])
async def kill(request, geode: Geode):
    await geode.server.kill()

    return sanic.empty(status=201)

@controls_blueprint.post('/restart')
@openapi.definition(response=[
    Response(status=201, description="Server restarted"),
    Response(status=500, description="Unable to restart server")
])
async def restart(request, geode: Geode):
    geode.ensure_not_updating()
    await geode.restart_server()

    return sanic.empty(status=201)

@controls_blueprint.post('/command')
@openapi.definition(
    body=RequestBody(Command, required=True),
    response=Response(status=201, description="Command Sent"),
    summary="Send a command"
)
@validate(json=Command)
async def send_command(request, geode: Geode, body: Command):
    await geode.server.send_command(body.command)

    return sanic.empty(status=201)

LOG_INITIAL_MAX_BYTES = 256 * 1024
LOG_CHUNK_MAX_BYTES = 256 * 1024
LOG_POLL_INTERVAL_SECONDS = 0.25


def _open_regular_log_file(log_file: Path):
    flags = os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0)
    try:
        fd = os.open(log_file, flags)
    except OSError:
        return None
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            os.close(fd)
            return None
        return os.fdopen(fd, 'rb')
    except Exception:
        os.close(fd)
        return None


@controls_blueprint.get('/logs')
async def log_tail(request: Request, geode: Geode):
    response = await request.respond(content_type="text/event-stream")
    log_file = Path('./geode.log')
    last_size = 0

    try:
        file = _open_regular_log_file(log_file)
        if file is not None:
            with file:
                file_size = os.fstat(file.fileno()).st_size
                start_offset = max(0, file_size - LOG_INITIAL_MAX_BYTES)
                file.seek(start_offset)
                raw = file.read(LOG_INITIAL_MAX_BYTES)
                if raw and not raw.endswith(b'\n'):
                    last_nl = raw.rfind(b'\n')
                    if last_nl != -1:
                        raw = raw[:last_nl + 1]
                    elif file_size < LOG_INITIAL_MAX_BYTES:
                        raw = b''
                last_size = start_offset + len(raw)
            content = raw.decode('utf-8', errors='replace')
            if content:
                for line in content.splitlines():
                    await response.send(f"data: {line}\n\n")

        while (
            request.transport is not None
            and not request.transport.is_closing()
            and not request.app.ctx.preemption
        ):
            file = _open_regular_log_file(log_file)
            if file is not None:
                raw = b''
                with file:
                    current_size = os.fstat(file.fileno()).st_size

                    if current_size < last_size:
                        last_size = 0

                    if current_size > last_size:
                        file.seek(last_size)
                        raw = file.read(LOG_CHUNK_MAX_BYTES)
                        if raw and not raw.endswith(b'\n'):
                            last_nl = raw.rfind(b'\n')
                            if last_nl != -1:
                                raw = raw[:last_nl + 1]
                            elif len(raw) < LOG_CHUNK_MAX_BYTES:
                                raw = b''
                        last_size += len(raw)
                if raw:
                    new_content = raw.decode('utf-8', errors='replace')
                    if new_content:
                        for line in new_content.splitlines():
                            await response.send(f"data: {line}\n\n")

            await asyncio.sleep(LOG_POLL_INTERVAL_SECONDS)

    except Exception:
        pass
