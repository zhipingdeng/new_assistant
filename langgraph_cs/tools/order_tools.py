"""订单管理工具：查询、详情、取消、地址修改。"""

from __future__ import annotations

from datetime import datetime, timedelta
from uuid import uuid4

from langchain_core.tools import tool
from sqlalchemy import and_, func, or_
from sqlalchemy.orm import joinedload

from db.db_table_class import (
    OrderDetail,
    OrderInfo,
    OrderStatus,
    Postsale,
    ReceiveInfo,
    Region,
)
from langgraph_cs.database.engine import get_session


def _get_query_condition(user_id: str, filter_mode: str):
    """根据 filter_mode 构建订单查询条件（6 种模式）。"""
    match filter_mode:
        case "shipped":
            return and_(OrderInfo.user_id == user_id, OrderInfo.order_status == "已发货")
        case "shipped_delivered":
            return and_(
                OrderInfo.user_id == user_id,
                OrderInfo.order_status.in_(["已发货", "已签收"]),
            )
        case "before_completed_3_days":
            return and_(
                OrderInfo.user_id == user_id,
                OrderInfo.order_status != "已取消",
                or_(
                    OrderInfo.order_status != "已完成",
                    OrderInfo.complete_time > datetime.now() - timedelta(days=3),
                ),
            )
        case "before_delivered":
            return and_(
                OrderInfo.user_id == user_id,
                OrderInfo.order_status != "已取消",
                OrderStatus.status_code <= 320,
            )
        case "before_shipped":
            return and_(
                OrderInfo.user_id == user_id,
                OrderInfo.order_status != "已取消",
                OrderStatus.status_code <= 310,
            )
        case "after_delivered":
            return and_(
                OrderInfo.user_id == user_id,
                OrderInfo.order_status != "已取消",
                OrderStatus.status_code >= 330,
            )
        case _:
            return OrderInfo.user_id == user_id


@tool
def query_orders(user_id: str, filter_mode: str = "all") -> str:
    """查询用户的订单列表。

    Args:
        user_id: 用户ID
        filter_mode: 过滤模式，可选值: all/shipped/shipped_delivered/before_completed_3_days/before_delivered/before_shipped/after_delivered
    """
    with get_session(read_only=True) as session:
        q = session.query(OrderInfo).join(OrderInfo.order_status_).options(
            joinedload(OrderInfo.order_detail)
        )
        if filter_mode != "all":
            q = q.filter(_get_query_condition(user_id, filter_mode))
        else:
            q = q.filter(OrderInfo.user_id == user_id)
        orders = q.all()

    if not orders:
        return "未查询到订单"

    lines = []
    for o in orders:
        items = " | ".join(
            f"{d.sku_name}×{d.sku_count}" for d in o.order_detail
        )
        lines.append(f"[{o.order_status}] 订单{o.order_id}：{items}")
    return "\n".join(lines)


@tool
def get_order_detail(order_id: str) -> str:
    """获取订单完整详情，包括明细、收货信息、物流、售后。

    Args:
        order_id: 订单ID
    """
    with get_session(read_only=True) as session:
        order = (
            session.query(OrderInfo)
            .options(
                joinedload(OrderInfo.order_detail),
                joinedload(OrderInfo.logistics),
                joinedload(OrderInfo.receive),
                joinedload(OrderInfo.order_status_),
            )
            .filter_by(order_id=order_id)
            .first()
        )

    if not order:
        return f"订单 {order_id} 不存在"

    msg = [f"[{order.order_status}] 订单ID：{order.order_id}"]
    for k, v in {
        "创建时间": order.create_time,
        "支付时间": order.payment_time,
        "签收时间": order.delivered_time,
        "完成时间": order.complete_time,
    }.items():
        if v:
            msg.append(f"  {k}：{v}")

    msg.append("订单明细：")
    total = discount = final = 0.0
    for d in order.order_detail:
        msg.append(f"  {d.sku_name}×{d.sku_count} | {d.total_amount}-{d.discount_amount}={d.final_amount}")
        total += float(d.total_amount)
        discount += float(d.discount_amount)
        final += float(d.final_amount)
    msg.append(f"  合计：{total}-{discount}={final}")

    if order.receive:
        r = order.receive
        msg.append(f"收货人：{r.receiver_name} {r.receiver_phone}")
        msg.append(f"收货地址：{r.receive_province}{r.receive_city}{r.receive_district}{r.receive_street_address}")

    if order.logistics:
        tracking = order.logistics[0].logistics_tracking.splitlines()
        msg.append(f"最新物流：{tracking[-1] if tracking else '无'}")

    # 售后信息
    if order.order_status_.status_code >= 400:
        detail_ids = [d.order_detail_id for d in order.order_detail]
        with get_session(read_only=True) as session:
            subq = (
                session.query(Postsale.order_detail_id, func.max(Postsale.create_time).label("max_t"))
                .filter(Postsale.order_detail_id.in_(detail_ids))
                .group_by(Postsale.order_detail_id)
                .subquery()
            )
            postsales = (
                session.query(Postsale)
                .join(subq, and_(
                    Postsale.order_detail_id == subq.c.order_detail_id,
                    Postsale.create_time == subq.c.max_t,
                ))
                .options(joinedload(Postsale.order_detail), joinedload(Postsale.logistics))
                .all()
            )
        for p in postsales:
            msg.append(f"[{p.postsale_status}] 售后ID：{p.postsale_id}")
            msg.append(f"  {p.order_detail.sku_name}×{p.order_detail.sku_count}")
            msg.append(f"  退款金额：{p.refund_amount}")
            if p.logistics:
                sorted_l = sorted(p.logistics, key=lambda x: x.create_time, reverse=True)
                tracking = sorted_l[0].logistics_tracking.splitlines()
                msg.append(f"  最新物流：{tracking[-1] if tracking else '无'}")

    return "\n".join(msg)


@tool
def get_user_addresses(user_id: str) -> str:
    """查询用户的所有收货地址。

    Args:
        user_id: 用户ID
    """
    with get_session(read_only=True) as session:
        addresses = session.query(ReceiveInfo).filter_by(user_id=user_id).all()

    if not addresses:
        return "暂无收货地址"

    lines = []
    for a in addresses:
        lines.append(
            f"[{a.receive_id}] {a.receiver_name} {a.receiver_phone} "
            f"{a.receive_province}{a.receive_city}{a.receive_district}{a.receive_street_address}"
        )
    return "\n".join(lines)


@tool
def modify_shipping_address(
    order_id: str,
    user_id: str,
    receiver_name: str,
    receiver_phone: str,
    province: str,
    city: str,
    district: str,
    street_address: str,
) -> str:
    """修改订单的收货地址（自动去重）。

    Args:
        order_id: 订单ID
        user_id: 用户ID
        receiver_name: 收货人姓名
        receiver_phone: 联系电话
        province: 省份
        city: 城市
        district: 区县
        street_address: 街道地址
    """
    with get_session(read_only=True) as session:
        # 查重
        existing = (
            session.query(ReceiveInfo)
            .filter(
                ReceiveInfo.user_id == user_id,
                ReceiveInfo.receiver_name == receiver_name,
                ReceiveInfo.receiver_phone == receiver_phone,
                ReceiveInfo.receive_province == province,
                ReceiveInfo.receive_city == city,
                ReceiveInfo.receive_district == district,
                ReceiveInfo.receive_street_address == street_address,
            )
            .first()
        )
        if existing:
            receive_id = existing.receive_id
        else:
            receive_id = "rec" + uuid4().hex[:16]
            session.add(ReceiveInfo(
                receive_id=receive_id,
                user_id=user_id,
                receiver_name=receiver_name,
                receiver_phone=receiver_phone,
                receive_province=province,
                receive_city=city,
                receive_district=district,
                receive_street_address=street_address,
            ))
            session.flush()

        order = session.query(OrderInfo).filter_by(order_id=order_id).first()
        if not order:
            return f"订单 {order_id} 不存在"
        order.receive_id = receive_id
        session.commit()

    return f"订单 {order_id} 收货地址已更新为：{province}{city}{district}{street_address} {receiver_name} {receiver_phone}"


@tool
def cancel_order(order_id: str) -> str:
    """取消订单。

    Args:
        order_id: 订单ID
    """
    with get_session(read_only=True) as session:
        order = session.query(OrderInfo).filter_by(order_id=order_id).first()
        if not order:
            return f"订单 {order_id} 不存在"
        old_status = order.order_status
        order.order_status = "已取消"
        order.complete_time = datetime.now()
        session.commit()

    msg = "订单已取消"
    if old_status == "待发货":
        msg += "，退款金额将在24小时内返还您的账户"
    return msg
