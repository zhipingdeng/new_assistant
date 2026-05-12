"""认证用户表模型。"""

from __future__ import annotations

import datetime

from sqlalchemy import BigInteger, ForeignKey, String, TIMESTAMP, text
from sqlalchemy.orm import Mapped, mapped_column

from db.db_table_class import Base


class AuthUser(Base):
    __tablename__ = "auth_user"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    user_id: Mapped[str] = mapped_column(
        String(50), ForeignKey("user_info.user_id"), nullable=False, unique=True
    )
    email: Mapped[str | None] = mapped_column(String(100))
    is_active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime.datetime] = mapped_column(
        TIMESTAMP, server_default=text("CURRENT_TIMESTAMP")
    )
