"""Supervisor 路由智能体：意图分类与子智能体调度。"""

from __future__ import annotations

from typing import Literal

from langchain_core.messages import SystemMessage
from langchain_openai import ChatOpenAI
from pydantic import BaseModel

from langgraph_cs.agents.state import AgentState
from langgraph_cs.config import LLM_API_KEY, LLM_BASE_URL, SUPERVISOR_MODEL

SYSTEM_PROMPT = """你是电商智能客服的路由调度员。根据用户消息，判断应该由哪个专业智能体处理。

可用智能体：
- order: 订单管理（查询订单、订单详情、修改收货地址、取消订单）
- logistics: 物流服务（物流查询、快递公司、物流投诉）
- postsale: 售后服务（退款、退货、换货）
- product: 商品问答（商品信息、品牌、类目、属性，基于知识图谱）
- faq: 常见问题（平台政策、退换货规则、FAQ）
- general: 通用对话（问候、闲聊、无法归类的问题）

请根据用户最新消息，以json格式选择最合适的智能体。"""


class RouteDecision(BaseModel):
    agent: Literal["order", "logistics", "postsale", "product", "faq", "general"]
    reason: str = ""


_llm = None


def _get_llm():
    global _llm
    if _llm is None:
        _llm = ChatOpenAI(
            model=SUPERVISOR_MODEL,
            api_key=LLM_API_KEY,
            base_url=LLM_BASE_URL,
            temperature=0,
        ).with_structured_output(RouteDecision)
    return _llm


def supervisor_node(state: AgentState) -> dict:
    """路由节点：分析用户意图，决定下一个执行的智能体。"""
    messages = state["messages"]

    # 如果最后一条是 AI 消息且包含工具调用结果，说明子智能体已完成
    # 检查是否需要结束
    if messages and hasattr(messages[-1], "type"):
        last = messages[-1]
        if last.type == "ai" and not last.tool_calls:
            content = last.content if isinstance(last.content, str) else str(last.content)
            # 如果回复已经完整，可以结束
            if content and len(content) > 10:
                return {"next_agent": "__end__"}

    llm = _get_llm()
    result = llm.invoke([
        SystemMessage(content=SYSTEM_PROMPT),
        *messages,
    ])

    return {"next_agent": result.agent}
