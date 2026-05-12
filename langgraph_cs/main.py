"""FastAPI 应用工厂与入口。"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from langgraph_cs.auth.router import router as auth_router
from langgraph_cs.chat.router import router as chat_router
from langgraph_cs.config import CORS_ORIGINS
from langgraph_cs.database.redis_client import close_redis, get_redis
from langgraph_cs.middleware.rate_limit import RateLimitMiddleware
from langgraph_cs.region.router import router as region_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理。"""
    # 启动：自动建表（auth_user 等）
    from db.db_table_class import Base
    from langgraph_cs.auth.models import AuthUser  # noqa: F401 — 注册到 Base.metadata
    from langgraph_cs.database.engine import engine

    Base.metadata.create_all(bind=engine, tables=[AuthUser.__table__])

    # 初始化 Redis
    await get_redis()
    yield
    # 关闭：释放 Redis
    await close_redis()


def create_app() -> FastAPI:
    app = FastAPI(
        title="电商智能客服 API",
        description="基于 LangGraph 多智能体的电商客服系统",
        version="1.0.0",
        lifespan=lifespan,
    )

    # CORS — 前后端分离，允许前端开发服务器跨域
    app.add_middleware(
        CORSMiddleware,
        allow_origins=CORS_ORIGINS or [
            "http://localhost:5173",
            "http://localhost:5174",
            "http://127.0.0.1:5173",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 速率限制
    app.add_middleware(RateLimitMiddleware)

    # 路由
    app.include_router(auth_router)
    app.include_router(chat_router)
    app.include_router(region_router)

    # 健康检查
    @app.get("/api/health")
    async def health():
        return {"status": "ok"}

    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn
    from langgraph_cs.config import API_HOST, API_PORT

    uvicorn.run("langgraph_cs.main:app", host=API_HOST, port=API_PORT, reload=False)
