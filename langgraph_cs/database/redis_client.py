"""Redis 连接池与会话管理。"""

from __future__ import annotations

import json
from typing import Any

import redis.asyncio as aioredis

from langgraph_cs.config import REDIS_HISTORY_MAX, REDIS_SESSION_TTL, REDIS_URL

_pool: aioredis.Redis | None = None


async def get_redis() -> aioredis.Redis:
    """获取全局 Redis 连接（单例）。"""
    global _pool
    if _pool is None:
        _pool = aioredis.from_url(REDIS_URL, decode_responses=True)
    return _pool


async def close_redis() -> None:
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None


def _session_key(user_id: str) -> str:
    return f"session:{user_id}:messages"


async def get_session_history(user_id: str) -> list[dict[str, str]]:
    """从 Redis 加载用户对话历史（最新在前，需要反转）。"""
    r = await get_redis()
    raw = await r.lrange(_session_key(user_id), 0, -1)
    return [json.loads(item) for item in reversed(raw)]


async def push_message(user_id: str, role: str, content: str) -> None:
    """向 Redis 追加一条消息并维护长度上限。"""
    r = await get_redis()
    key = _session_key(user_id)
    await r.lpush(key, json.dumps({"role": role, "content": content}))
    await r.ltrim(key, 0, REDIS_HISTORY_MAX - 1)
    await r.expire(key, REDIS_SESSION_TTL)


async def clear_session(user_id: str) -> None:
    """清空用户对话历史。"""
    r = await get_redis()
    await r.delete(_session_key(user_id))


async def check_rate_limit(user_id: str, limit: int, window: int = 60) -> bool:
    """检查是否超出速率限制，返回 True 表示允许。"""
    r = await get_redis()
    key = f"ratelimit:{user_id}"
    count = await r.incr(key)
    if count == 1:
        await r.expire(key, window)
    return count <= limit
