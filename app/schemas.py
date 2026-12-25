"""Pydantic models: the shapes of JSON requests and responses of the API."""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class AskRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=20_000, examples=["Explain how AI works in a few words"])
    conversation_id: int | None = Field(default=None, description="Set to continue an existing chat")


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)  # build from ORM objects

    id: int
    conversation_id: int
    prompt: str
    answer: str
    model: str
    attachments: list[str]
    created_at: datetime


class AskResponse(BaseModel):
    conversation_id: int
    message: MessageOut


class ConversationSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    updated_at: datetime
    message_count: int


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    created_at: datetime
    updated_at: datetime
    messages: list[MessageOut]


class ErrorOut(BaseModel):
    detail: str
