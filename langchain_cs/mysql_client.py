"""MySQL 连接与订单摘要；优先复用项目 `db` ORM，否则用 SQLAlchemy + 原生 SQL。"""

from __future__ import annotations

import contextlib
from typing import Any, Generator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from langchain_cs.config import (
    MYSQL_DATABASE,
    MYSQL_HOST,
    MYSQL_PASSWORD,
    MYSQL_PORT,
    MYSQL_URL,
    MYSQL_USER,
)


def _default_mysql_url() -> str:
    if MYSQL_URL:
        return MYSQL_URL
    return (
        f"mysql+pymysql://{MYSQL_USER}:{MYSQL_PASSWORD}"
        f"@{MYSQL_HOST}:{MYSQL_PORT}/{MYSQL_DATABASE}?charset=utf8"
    )


@contextlib.contextmanager
def _session_from_actions() -> Generator[Any, None, None]:
    """若存在父项目 db.db.SessionLocal 则复用。"""
    from db.db import SessionLocal  # type: ignore

    with SessionLocal() as s:
        yield s


@contextlib.contextmanager
def _session_plain() -> Generator[Session, None, None]:
    eng = create_engine(_default_mysql_url(), pool_pre_ping=True)
    S = sessionmaker(bind=eng, autocommit=False, autoflush=False)
    with S() as s:
        yield s


@contextlib.contextmanager
def mysql_session() -> Generator[Any, None, None]:
    try:
        with _session_from_actions() as s:
            yield s
    except Exception:
        with _session_plain() as s:
            yield s


def list_recent_orders_text(user_id: str, limit: int = 8) -> str:
    """用户近期订单摘要，供智能客服工具与调试接口复用。"""
    uid = str(user_id).strip()
    if not uid:
        return "无效的用户ID"

    # 优先 ORM
    try:
        from sqlalchemy.orm import joinedload

        from db.db_table_class import OrderInfo  # type: ignore
    except Exception:
        OrderInfo = None  # type: ignore[assignment]

    if OrderInfo is not None:
        try:
            with mysql_session() as session:
                rows = (
                    session.query(OrderInfo)
                    .options(joinedload(OrderInfo.order_detail))
                    .filter(OrderInfo.user_id == uid)
                    .order_by(OrderInfo.create_time.desc())
                    .limit(limit)
                    .all()
                )
        except Exception as e:
            return f"查询订单失败(ORM): {e}"
        if not rows:
            return f"用户 {user_id} 暂无订单记录。"
        lines: list[str] = []
        for o in rows:
            skus = ", ".join(
                f"{d.sku_name}×{d.sku_count}" for d in (o.order_detail or [])[:3]
            )
            lines.append(
                f"- 订单 {o.order_id} | 状态:{o.order_status} | 商品:{skus or '无明细'}"
            )
        return "\n".join(lines)

    # 无 ORM 时：原生 SQL
    sql = text(
        """
        SELECT o.order_id, o.order_status, o.create_time
        FROM order_info o
        WHERE o.user_id = :uid
        ORDER BY o.create_time DESC
        LIMIT :lim
        """
    )
    try:
        with mysql_session() as session:
            r = session.execute(sql, {"uid": uid, "lim": limit})
            rows = r.mappings().all()
    except Exception as e:
        return f"订单数据库不可用(原生 SQL): {e}"
    if not rows:
        return f"用户 {user_id} 暂无订单记录。"
    lines = [f"- 订单 {row['order_id']} | 状态:{row['order_status']}" for row in rows]
    return "\n".join(lines)
