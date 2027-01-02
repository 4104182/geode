import sanic
from sanic import Blueprint
from sanic.exceptions import SanicException
from sanic_ext import openapi, validate
from sanic_ext.extensions.openapi.definitions import RequestBody, Response

from src.geode import Geode
from src.models.messages import DiscordMessage, Message

messages_blueprint = Blueprint('messages', '/messages')

@messages_blueprint.post('/schedule')
@openapi.definition(
    body=RequestBody(Message, required=True),
    response=Response(status=201, description="Message Scheduled"),
    summary="Schedule a message"
)
@validate(json=Message)
async def schedule_message(request, geode: Geode, body: Message):
    if not isinstance(body.content, str) or not body.content.strip():
        raise SanicException('Message content must be a non-empty string.', status_code=400)
    await geode.schedule_message(body)

    return sanic.empty(status=201)

@messages_blueprint.post('/discord')
@openapi.definition(
    body=RequestBody(DiscordMessage, required=True),
    response=Response(status=201, description="Message Sent"),
    summary="Send a message from Discord to the Server"
)
@validate(json=DiscordMessage)
async def discord_message(request, geode: Geode, body: DiscordMessage):
    if (
        not isinstance(body.content, str)
        or not body.content.strip()
        or any((ord(ch) < 32 and ch not in ('\n', '\r', '\t')) or ord(ch) == 127 for ch in body.content)
    ):
        raise SanicException('Message content must be a non-empty string without control characters.', status_code=400)
    if (
        not isinstance(body.sender, str)
        or not body.sender.strip()
        or '\n' in body.sender
        or '\r' in body.sender
        or '\x00' in body.sender
    ):
        raise SanicException('Message sender must be a non-empty single-line string.', status_code=400)
    await geode.relay_discord_message(body)

    return sanic.empty(status=201)
