from typing import Literal

from pydantic import Field

from src.utils.base import BaseModel


class Message(BaseModel):
    content: str
    type: Literal['message', 'announcement']
    repetitions: int = Field(default=1, ge=0)
    interval_seconds: int = Field(default=1, gt=0)

class DiscordMessage(BaseModel):
    content: str
    sender: str
