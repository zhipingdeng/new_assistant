"""订单管理子智能体。"""

from __future__ import annotations

from langgraph.prebuilt import create_react_agent

from langgraph_cs.agents.state import AgentState
from langgraph_cs.config import LLM_API_KEY, LLM_BASE_URL, LLM_MODEL
from langgraph_cs.tools.order_tools import (
    cancel_order,
    get_order_detail,
    get_user_addresses,
    modify_shipping_address,
    query_orders,
)

SYSTEM_PROMPT = """你是订单管理智能体，帮助用户处理订单相关事务。

你的能力：
1. 查询用户订单列表（支持多种过滤：已发货、已签收、3天内完成、发货前、签收前、签收后）
2. 查看订单完整详情（明细、收货信息、物流、售后）
3. 修改订单收货地址（自动去重）
4. 取消订单（待发货取消24小时内退款）

注意事项：
- 用户ID从上下文获取，不需要用户重复提供
- 查询订单时如果没有特殊要求，默认查询所有订单
- 修改地址时需要确认所有信息：收货人、电话、省、市、区、街道
- 取消订单前请确认用户意图

请用中文回复，保持简洁专业。"""


def create_order_agent():
    """创建订单管理 ReAct 智能体。"""
    from langchain_openai import ChatOpenAI

    llm = ChatOpenAI(
        model=LLM_MODEL,
        api_key=LLM_API_KEY,
        base_url=LLM_BASE_URL,
        temperature=0.2,
    )
    return create_react_agent(
        llm,
        tools=[query_orders, get_order_detail, get_user_addresses, modify_shipping_address, cancel_order],
        prompt=SYSTEM_PROMPT,
    )


def order_agent_node(state: AgentState) -> dict:
    """订单智能体节点。"""
    agent = create_order_agent()
    user_id = state.get("user_id", "")
    context = state.get("context", {})
    system_msg = f"当前用户ID: {user_id}\n上下文: {context}"

    result = agent.invoke({
        "messages": [{"role": "system", "content": system_msg}] + state["messages"],
    })
    # 过滤掉 system message，避免重复累积
    new_msgs = [m for m in result["messages"] if getattr(m, "type", "") != "system"]
    return {"messages": new_msgs}
