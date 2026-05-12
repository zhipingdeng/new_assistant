"""对话模块 Pydantic 模型。"""

from __future__ import annotations

from pydantic import BaseModel, Field


class ChatMessageTurn(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    message: str
    history: list[ChatMessageTurn] = Field(default_factory=list)
    stream: bool = False


class ChatResponse(BaseModel):
    reply: str
    agent: str | None = None


class ChatHistoryResponse(BaseModel):
    messages: list[ChatMessageTurn]
