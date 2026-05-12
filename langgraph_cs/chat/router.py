"""对话路由：聊天、流式、历史管理。"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from langgraph_cs.auth.dependencies import get_current_user
from langgraph_cs.auth.models import AuthUser
from langgraph_cs.chat.schemas import (
    ChatHistoryResponse,
    ChatMessageTurn,
    ChatRequest,
    ChatResponse,
)
from langgraph_cs.chat.service import chat, chat_stream
from langgraph_cs.database.redis_client import clear_session, get_session_history

router = APIRouter(prefix="/api/v1/chat", tags=["对话"])


@router.post("", response_model=ChatResponse)
async def chat_endpoint(
    req: ChatRequest,
    current_user: AuthUser = Depends(get_current_user),
):
    """同步对话接口。"""
    reply = await chat(req.message, current_user.user_id)
    return ChatResponse(reply=reply)


@router.post("/stream")
async def chat_stream_endpoint(
    req: ChatRequest,
    current_user: AuthUser = Depends(get_current_user),
):
    """SSE 流式对话接口。"""
    return StreamingResponse(
        chat_stream(req.message, current_user.user_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/history", response_model=ChatHistoryResponse)
async def get_history(
    current_user: AuthUser = Depends(get_current_user),
):
    """获取对话历史。"""
    history = await get_session_history(current_user.user_id)
    messages = [ChatMessageTurn(role=h["role"], content=h["content"]) for h in history]
    return ChatHistoryResponse(messages=messages)


@router.delete("/history")
async def delete_history(
    current_user: AuthUser = Depends(get_current_user),
):
    """清空对话历史。"""
    await clear_session(current_user.user_id)
    return {"message": "对话历史已清空"}
