import asyncio.tasks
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


@controls_blueprint.get('/logs')
async def log_tail(request: Request, geode: Geode):
    response = await request.respond(content_type="text/event-stream")
    log_file = Path('./geode.log')
    last_size = 0

    try:
        if log_file.is_file():
            with log_file.open('rb') as file:
                file.seek(0, 2)
                file_size = file.tell()
                start_offset = max(0, file_size - LOG_INITIAL_MAX_BYTES)
                file.seek(start_offset)
                raw = file.read(LOG_INITIAL_MAX_BYTES)
                last_size = file.tell()
            content = raw.decode('utf-8', errors='replace')
            if content:
                for line in content.splitlines():
                    await response.send(f"data: {line}\n\n")

        while (
            request.transport is not None
            and not request.transport.is_closing()
            and not request.app.ctx.preemption
        ):
            if log_file.is_file():
                current_size = log_file.stat().st_size

                if current_size < last_size:
                    last_size = 0

                if current_size > last_size:
                    with log_file.open('rb') as file:
                        file.seek(last_size)
                        raw = file.read(LOG_CHUNK_MAX_BYTES)
                        last_size = file.tell()
                    new_content = raw.decode('utf-8', errors='replace')
                    if new_content:
                        for line in new_content.splitlines():
                            await response.send(f"data: {line}\n\n")

            await asyncio.sleep(LOG_POLL_INTERVAL_SECONDS)

    except Exception:
        pass
