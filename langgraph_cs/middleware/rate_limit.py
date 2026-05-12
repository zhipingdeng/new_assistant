"""Redis 速率限制中间件。"""

from __future__ import annotations

from fastapi import HTTPException, Request
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from langgraph_cs.config import REDIS_RATE_LIMIT
from langgraph_cs.database.redis_client import check_rate_limit


class RateLimitMiddleware(BaseHTTPMiddleware):
    """基于 Redis 的每用户速率限制。"""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        # 只限制 API 接口
        if not request.url.path.startswith("/api/"):
            return await call_next(request)

        # 从 token 中提取 user_id（简化处理，实际应从 JWT 解析）
        auth = request.headers.get("Authorization", "")
        if not auth.startswith("Bearer "):
            return await call_next(request)

        # 使用 IP 作为兜底限制标识
        client_ip = request.client.host if request.client else "unknown"
        allowed = await check_rate_limit(client_ip, REDIS_RATE_LIMIT)
        if not allowed:
            raise HTTPException(status_code=429, detail="请求过于频繁，请稍后再试")

        return await call_next(request)
