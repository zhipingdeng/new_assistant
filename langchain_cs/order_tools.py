"""从 MySQL 读取订单摘要，供 Agent 工具调用（实现见 `mysql_client`）。"""

from __future__ import annotations

from langchain_cs.mysql_client import list_recent_orders_text

__all__ = ["list_recent_orders_text"]
