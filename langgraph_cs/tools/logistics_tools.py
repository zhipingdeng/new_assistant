"""物流工具：查询物流、快递公司列表、投诉。"""

from __future__ import annotations

from datetime import datetime

from langchain_core.tools import tool
from sqlalchemy.orm import joinedload

from db.db_table_class import (
    LogisticsComplaint,
    LogisticsComplaintsRecord,
    LogisticsCompany,
    OrderInfo,
)
from langgraph_cs.database.engine import get_session


@tool
def list_carriers() -> str:
    """查询支持的快递公司列表。"""
    with get_session(read_only=True) as session:
        companies = session.query(LogisticsCompany).all()
    if not companies:
        return "暂无快递公司信息"
    return "支持的快递有:\n" + "\n".join(f"- {c.company_name}" for c in companies)


@tool
def query_logistics(order_id: str) -> str:
    """根据订单ID查询物流信息。

    Args:
        order_id: 订单ID
    """
    with get_session(read_only=True) as session:
        order = (
            session.query(OrderInfo)
            .options(joinedload(OrderInfo.logistics), joinedload(OrderInfo.order_detail))
            .filter_by(order_id=order_id)
            .first()
        )

    if not order:
        return f"订单 {order_id} 不存在"
    if not order.logistics:
        return f"订单 {order_id} 暂无物流信息"

    logistics = order.logistics[0]
    items = " | ".join(f"{d.sku_name}×{d.sku_count}" for d in order.order_detail)
    tracking = logistics.logistics_tracking.split("\n")

    msg = [f"订单ID：{order_id}", f"商品：{items}", f"物流ID：{logistics.logistics_id}", "物流信息："]
    msg.extend(f"  {t}" for t in tracking)
    return "\n".join(msg)


@tool
def get_complaint_reasons(logistics_id: str) -> str:
    """查询指定物流可选的投诉原因。

    Args:
        logistics_id: 物流ID
    """
    from db.db_table_class import Logistics

    with get_session(read_only=True) as session:
        logistics = session.query(Logistics).filter_by(logistics_id=logistics_id).first()
        if not logistics:
            return f"物流 {logistics_id} 不存在"

        status = "已发货" if logistics.delivered_time is None else "已签收"
        complaints = (
            session.query(LogisticsComplaint)
            .filter_by(logistics_status=status)
            .all()
        )

    reasons = [c.logistics_complaint for c in complaints]
    reasons.append("其他")
    return f"当前物流状态：{status}\n可选投诉原因：\n" + "\n".join(f"- {r}" for r in reasons)


@tool
def file_complaint(logistics_id: str, complaint_text: str, user_id: str) -> str:
    """提交物流投诉。

    Args:
        logistics_id: 物流ID
        complaint_text: 投诉原因
        user_id: 用户ID
    """
    with get_session(read_only=True) as session:
        session.add(LogisticsComplaintsRecord(
            logistics_id=logistics_id,
            logistics_complaint=complaint_text,
            complaint_time=datetime.now(),
            user_id=user_id,
        ))
        session.commit()

    return f"已收到您对物流 {logistics_id} 的投诉（{complaint_text}），我们会尽快处理"
