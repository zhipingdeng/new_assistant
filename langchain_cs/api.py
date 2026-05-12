"""
FastAPI：MySQL 订单 + Neo4j 商品图谱 + FAISS/BM25 向量检索 的智能客服 RAG 网关。
运行（在项目根 `rasa_ecs_0319`）： uvicorn langchain_cs.api:app --host 0.0.0.0 --port 8000
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, AsyncIterator

import anyio

# 使根目录可导入 actions（OR MySQL ORM）
_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage

from langchain_cs import config as cfg
from langchain_cs.agent import create_cs_agent, get_shared_graph, get_shared_rag, last_ai_text
from langchain_cs.mysql_client import list_recent_orders_text
from langchain_cs.schemas import ChatRequest, ChatResponse, HealthResponse

# 单例：按 (user_id) 复用已编译 Agent，避免每轮重建工具
_agent_cache: dict[str, Any] = {}
_MAX_AGENTS = 64


def _agent_key(user_id: str | None) -> str:
    return f"u:{user_id or ''}"


def get_cs_agent(*, user_id: str | None):
    k = _agent_key(user_id)
    if k in _agent_cache:
        return _agent_cache[k]
    if len(_agent_cache) >= _MAX_AGENTS:
        _agent_cache.clear()
    g = get_shared_graph()
    # None 表示已尝试连接失败，勿再传 None 触发 create_cs_agent 内重复 build
    agent = create_cs_agent(
        user_id=user_id,
        rag=get_shared_rag(),
        graph=False if g is None else g,
    )
    _agent_cache[k] = agent
    return agent


def _history_to_messages(
    history: list[Any],
) -> list[BaseMessage]:
    out: list[BaseMessage] = []
    for m in history or []:
        c = m.content or ""
        if m.role == "user":
            out.append(HumanMessage(content=c))
        else:
            out.append(AIMessage(content=c))
    return out


def _optional_bearer(request: Request) -> None:
    if not cfg.API_BEARER_TOKEN:
        return
    auth = request.headers.get("Authorization") or ""
    if auth != f"Bearer {cfg.API_BEARER_TOKEN}":
        raise HTTPException(status_code=401, detail="无效或过期的 token")


def create_app() -> FastAPI:
    app = FastAPI(
        title="智能客服 RAG",
        version="1.0.0",
        description="MySQL 订单 + Neo4j 图谱 + FAISS 向量/混合检索（LangChain Agent）",
    )
    if cfg.CORS_ORIGINS:
        origins = cfg.CORS_ORIGINS
    else:
        origins = [
            "http://127.0.0.1:8000",
            "http://localhost:8000",
            "http://127.0.0.1:5173",
            "http://localhost:5173",
        ]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    return app


app = create_app()
_web = Path(__file__).resolve().parent / "web"
if _web.is_dir():
    app.mount("/static", StaticFiles(directory=str(_web)), name="static")


@app.get("/api/health", response_model=HealthResponse, tags=["meta"])
def health() -> HealthResponse:
    g = get_shared_graph()
    return HealthResponse(
        status="ok",
        faiss_dir=str(cfg.FAISS_DIR),
        mysql_configured=bool(cfg.MYSQL_URL or cfg.MYSQL_HOST),
        neo4j_available=g is not None,
        llm_configured=bool(cfg.LLM_API_KEY),
    )


@app.get("/api/v1/health", response_model=HealthResponse, tags=["meta"])
def health_v1() -> HealthResponse:
    return health()


@app.get("/api/v1/debug/orders", tags=["debug"])
def debug_orders(user_id: str, _: None = Depends(_optional_bearer)) -> dict[str, str]:
    return {"user_id": user_id, "text": list_recent_orders_text(user_id)}


@app.post("/api/v1/chat", response_model=ChatResponse, tags=["chat"])
def chat(
    body: ChatRequest,
    request: Request,
    _: None = Depends(_optional_bearer),
) -> ChatResponse:
    if not body.message or not str(body.message).strip():
        raise HTTPException(400, "message 不能为空")
    if not cfg.LLM_API_KEY:
        raise HTTPException(
            503,
            "未配置大模型：请设置环境变量 Api_Key 或 API_KEY",
        )
    try:
        agent = get_cs_agent(user_id=body.user_id)
    except Exception as e:
        raise HTTPException(500, f"Agent 初始化失败: {e}") from e
    messages = _history_to_messages(body.history)
    messages.append(HumanMessage(content=body.message.strip()))
    try:
        state = agent.invoke({"messages": messages})
    except Exception as e:
        raise HTTPException(500, f"对话失败: {e}") from e
    out_msgs = state.get("messages", messages)
    reply = last_ai_text(out_msgs)
    return ChatResponse(reply=reply or "（无回复）")


async def _chat_stream(
    body: ChatRequest, agent: Any
) -> AsyncIterator[bytes]:
    """SSE：使用 astream_events 实现真正的 token-by-token 流式输出。"""
    messages = _history_to_messages(body.history)
    messages.append(HumanMessage(content=body.message.strip()))

    full_reply = ""
    try:
        async for event in agent.astream_events(
            {"messages": messages},
            version="v2",
        ):
            kind = event.get("event", "")
            # LLM 生成的 token
            if kind == "on_chat_model_stream":
                chunk = event.get("data", {}).get("chunk")
                if chunk and hasattr(chunk, "content"):
                    token = chunk.content
                    if token:
                        full_reply += token
                        ev = json.dumps(
                            {"type": "token", "text": token},
                            ensure_ascii=False,
                        )
                        yield f"data: {ev}\n\n".encode("utf-8")
            # 工具调用开始
            elif kind == "on_tool_start":
                tool_name = event.get("name", "")
                ev = json.dumps(
                    {"type": "tool_start", "tool": tool_name},
                    ensure_ascii=False,
                )
                yield f"data: {ev}\n\n".encode("utf-8")
            # 工具调用结束
            elif kind == "on_tool_end":
                ev = json.dumps(
                    {"type": "tool_end"},
                    ensure_ascii=False,
                )
                yield f"data: {ev}\n\n".encode("utf-8")
    except Exception as e:
        # 流式处理出错，回退到完整回复
        error_msg = f"流式输出异常: {e}"
        ev = json.dumps({"type": "error", "text": error_msg}, ensure_ascii=False)
        yield f"data: {ev}\n\n".encode("utf-8")

    # 发送结束事件
    end = json.dumps(
        {"type": "end", "reply": full_reply or "（无回复）"},
        ensure_ascii=False,
    )
    yield f"data: {end}\n\n".encode("utf-8")


@app.post("/api/v1/chat/stream", tags=["chat"])
async def chat_stream(
    body: ChatRequest,
    request: Request,
    _: None = Depends(_optional_bearer),
):
    if not body.message or not str(body.message).strip():
        raise HTTPException(400, "message 不能为空")
    if not cfg.LLM_API_KEY:
        raise HTTPException(503, "未配置大模型：请设置环境变量 Api_Key 或 API_KEY")
    try:
        agent = get_cs_agent(user_id=body.user_id)
    except Exception as e:
        raise HTTPException(500, f"Agent 初始化失败: {e}") from e
    return StreamingResponse(
        _chat_stream(body, agent),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/", include_in_schema=False)
def index_page() -> FileResponse:
    index = _web / "index.html"
    if not index.is_file():
        from fastapi.responses import PlainTextResponse

        return PlainTextResponse(
            "未找到 web/index.html，请从项目根以模块方式运行：uvicorn langchain_cs.api:app",
            status_code=404,
        )
    return FileResponse(str(index))


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "langchain_cs.api:app",
        host=cfg.API_HOST,
        port=cfg.API_PORT,
        reload=True,
    )
