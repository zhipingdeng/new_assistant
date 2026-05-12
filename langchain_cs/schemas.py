"""HTTP 请求/响应模型。"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ChatMessageTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = ""


class ChatRequest(BaseModel):
    """智能客服对话请求。"""

    message: str = Field(..., description="当前用户输入")
    user_id: str | None = Field(None, description="业务用户 ID，用于订单查询与图谱过滤")
    history: list[ChatMessageTurn] = Field(default_factory=list, description="多轮对话历史")
    stream: bool = Field(False, description="若 true，建议使用 /chat/stream 接口")


class ChatResponse(BaseModel):
    reply: str
    model_config = {"json_schema_extra": {"example": {"reply": "您好，有什么可以帮您？"}}}


class HealthResponse(BaseModel):
    status: str = "ok"
    faiss_dir: str
    mysql_configured: bool
    neo4j_available: bool
    llm_configured: bool
