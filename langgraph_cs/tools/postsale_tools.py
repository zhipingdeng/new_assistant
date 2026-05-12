"""售后工具：选择明细、选择类型/原因、提交售后。"""

from __future__ import annotations

from datetime import datetime, timedelta
from uuid import uuid4

from langchain_core.tools import tool
from sqlalchemy import and_, or_
from sqlalchemy.orm import joinedload

from db.db_table_class import OrderDetail, Postsale, PostsaleReason
from langgraph_cs.database.engine import get_session


@tool
def select_eligible_items(order_id: str) -> str:
    """查询订单中可申请售后的商品明细（无售后或售后已完成）。

    Args:
        order_id: 订单ID
    """
    with get_session(read_only=True) as session:
        items = (
            session.query(OrderDetail)
            .filter(
                OrderDetail.order_id == order_id,
                or_(
                    ~OrderDetail.postsale.any(),
                    and_(
                        OrderDetail.postsale.any(),
                        OrderDetail.postsale.any(Postsale.complete_time != None),
                    ),
                ),
            )
            .all()
        )

    if not items:
        return "没有可申请售后的订单明细"

    lines = []
    for d in items:
        lines.append(
            f"{d.order_detail_id} - {d.sku_name}×{d.sku_count} - "
            f"{d.total_amount}-{d.discount_amount}={d.final_amount}"
        )
    return "可售后明细：\n" + "\n".join(lines)


@tool
def get_postsale_reasons(order_detail_id: str) -> str:
    """查询指定商品可选的售后原因。

    Args:
        order_detail_id: 订单明细ID
    """
    with get_session(read_only=True) as session:
        detail = session.query(OrderDetail).get(order_detail_id)
        if not detail:
            return f"订单明细 {order_detail_id} 不存在"
        category = detail.sku.product_category
        reasons = (
            session.query(PostsaleReason)
            .filter(or_(
                PostsaleReason.product_category.is_(None),
                PostsaleReason.product_category == category.product_category,
            ))
            .all()
        )

    reason_list = [r.postsale_reason for r in reasons]
    reason_list.append("其他")
    return "可选售后原因：\n" + "\n".join(f"- {r}" for r in reason_list)


@tool
def commit_postsale(
    order_detail_id: str,
    postsale_type: str,
    postsale_reason: str,
    user_id: str,
    custom_reason: str = "",
) -> str:
    """提交售后申请。

    Args:
        order_detail_id: 订单明细ID
        postsale_type: 售后类型，可选: 退款/退货/换货
        postsale_reason: 售后原因
        user_id: 用户ID
        custom_reason: 当原因选择"其他"时的自定义原因
    """
    with get_session(read_only=True) as session:
        detail = session.query(OrderDetail).options(
            joinedload(OrderDetail.order)
        ).get(order_detail_id)
        if not detail:
            return f"订单明细 {order_detail_id} 不存在"

        reason = custom_reason if postsale_reason == "其他" else postsale_reason

        postsale = Postsale(
            postsale_id="pts" + uuid4().hex[:16],
            create_time=datetime.now(),
            order_detail_id=order_detail_id,
            postsale_reason=reason,
            postsale_status="审核中",
            receive_id=detail.order.receive_id,
            complete_time=None,
            refund_amount=None if postsale_type == "换货" else detail.final_amount,
            postsale_type=postsale_type,
        )

        # 7天无理由退换货自动审批
        if (
            reason == "不喜欢/不想要了"
            and detail.order.delivered_time
            and datetime.now() - detail.order.delivered_time < timedelta(days=7)
            and detail.total_amount < 100
            and postsale_type in ["退货", "换货"]
        ):
            postsale.postsale_status = "退货中" if postsale_type == "退货" else "换退货"
            msg = f"满足7天退换货条件，系统将自动为您安排{postsale_type}"
        else:
            msg = f"您的{postsale_type}申请已提交，审核结果将在48小时内通知您"

        session.add(postsale)
        session.commit()

    return msg
