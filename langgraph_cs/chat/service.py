"""对话服务：管理图调用、会话历史、流式输出。"""

from __future__ import annotations

import json
import logging
from collections.abc import AsyncIterator

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from langgraph_cs.database.redis_client import get_session_history, push_message

logger = logging.getLogger(__name__)

# 子智能体工具映射
_AGENT_TOOLS: dict[str, list] = {}


def _get_agent_tools() -> dict[str, list]:
    """延迟加载子智能体工具映射。"""
    if _AGENT_TOOLS:
        return _AGENT_TOOLS

    from langgraph_cs.tools.order_tools import (
        query_orders, get_order_detail, modify_shipping_address, cancel_order,
    )
    from langgraph_cs.tools.logistics_tools import (
        query_logistics, list_carriers, file_complaint,
    )
    from langgraph_cs.tools.postsale_tools import (
        select_eligible_items, get_postsale_reasons, commit_postsale,
    )
    from langgraph_cs.tools.product_tools import search_product_graph, list_categories
    from langgraph_cs.tools.faq_tools import search_faq

    _AGENT_TOOLS["order"] = [query_orders, get_order_detail, modify_shipping_address, cancel_order]
    _AGENT_TOOLS["logistics"] = [query_logistics, list_carriers, file_complaint]
    _AGENT_TOOLS["postsale"] = [select_eligible_items, get_postsale_reasons, commit_postsale]
    _AGENT_TOOLS["product"] = [search_product_graph, list_categories]
    _AGENT_TOOLS["faq"] = [search_faq]
    _AGENT_TOOLS["general"] = []
    return _AGENT_TOOLS


def _build_messages(history: list[dict], user_msg: str) -> list:
    """从 Redis 历史 + 用户新消息构建 LangChain 消息列表。"""
    messages = []
    for h in history[-10:]:
        if h["role"] == "user":
            messages.append(HumanMessage(content=h["content"]))
        else:
            messages.append(AIMessage(content=h["content"]))
    messages.append(HumanMessage(content=user_msg))
    return messages


def _get_supervisor():
    """获取 supervisor LLM（带结构化输出）。"""
    from langchain_openai import ChatOpenAI
    from langgraph_cs.config import LLM_API_KEY, LLM_BASE_URL, SUPERVISOR_MODEL
    from langgraph_cs.agents.supervisor import RouteDecision

    return ChatOpenAI(
        model=SUPERVISOR_MODEL,
        api_key=LLM_API_KEY,
        base_url=LLM_BASE_URL,
        temperature=0,
    ).with_structured_output(RouteDecision)


def _get_agent_llm(streaming: bool = False):
    """获取子智能体 LLM。"""
    from langchain_openai import ChatOpenAI
    from langgraph_cs.config import LLM_API_KEY, LLM_BASE_URL, LLM_MODEL

    return ChatOpenAI(
        model=LLM_MODEL,
        api_key=LLM_API_KEY,
        base_url=LLM_BASE_URL,
        temperature=0.3,
        streaming=streaming,
    )


# ── 子智能体系统提示词 ──
_AGENT_PROMPTS = {
    "order": "你是订单管理智能体。可以查询订单、查看详情、修改收货地址、取消订单。用中文回复。",
    "logistics": "你是物流服务智能体。可以查询物流信息、快递公司列表、提交物流投诉。用中文回复。",
    "postsale": "你是售后服务智能体。可以选择售后商品、查看售后原因、提交售后申请。用中文回复。",
    "product": "你是商品知识问答智能体，基于知识图谱回答商品相关问题。用中文回复。",
    "faq": "你是常见问题智能体，回答平台政策、退换货规则等FAQ。用中文回复。",
    "general": "你是友好的电商客服助手。用中文简洁回复用户的问候和闲聊。",
}


async def _run_supervisor(messages: list) -> str:
    """运行 supervisor 路由，返回目标智能体名称。"""
    from langgraph_cs.agents.supervisor import SYSTEM_PROMPT

    supervisor = _get_supervisor()
    result = supervisor.invoke([
        SystemMessage(content=SYSTEM_PROMPT),
        *messages,
    ])
    return result.agent


async def _run_tool_calls(tools: list, tool_calls: list) -> list:
    """执行工具调用，返回 ToolMessage 列表。"""
    tool_map = {t.name: t for t in tools}
    results = []
    for tc in tool_calls:
        fn_name = tc["name"]
        fn_args = tc["args"]
        tool = tool_map.get(fn_name)
        if tool:
            try:
                output = tool.invoke(fn_args)
            except Exception as e:
                output = f"工具执行出错: {e}"
        else:
            output = f"未知工具: {fn_name}"
        results.append(ToolMessage(content=str(output), tool_call_id=tc["id"]))
    return results


async def chat(message: str, user_id: str) -> str:
    """同步对话：手动 agent 循环。"""
    history = await get_session_history(user_id)
    messages = _build_messages(history, message)
    agent_tools = _get_agent_tools()

    # Supervisor 路由
    agent_name = await _run_supervisor(messages)
    tools = agent_tools.get(agent_name, [])
    system_prompt = _AGENT_PROMPTS.get(agent_name, _AGENT_PROMPTS["general"])

    # 子智能体 LLM 调用（带工具）
    llm = _get_agent_llm(streaming=False)
    if tools:
        llm_with_tools = llm.bind_tools(tools)
    else:
        llm_with_tools = llm

    agent_messages = [SystemMessage(content=system_prompt), *messages]
    ai_msg = llm_with_tools.invoke(agent_messages)

    # 如果有工具调用，执行后再次调用 LLM
    if ai_msg.tool_calls:
        tool_results = await _run_tool_calls(tools, ai_msg.tool_calls)
        agent_messages.extend([ai_msg, *tool_results])
        ai_msg = llm.invoke(agent_messages)

    reply = ai_msg.content if isinstance(ai_msg.content, str) else str(ai_msg.content)

    await push_message(user_id, "user", message)
    await push_message(user_id, "assistant", reply)
    return reply


async def chat_stream(message: str, user_id: str) -> AsyncIterator[str]:
    """流式对话：手动 agent 循环 + 流式 LLM 输出。

    步骤：
    1. Supervisor 路由（快速模型，~1s）
    2. 子智能体第一次 LLM 调用（带工具，决定是否调用工具）
    3. 如有工具调用，执行工具
    4. 子智能体第二次 LLM 调用，流式生成最终回复
    无工具时直接流式生成回复（跳过第一次调用）。
    """
    history = await get_session_history(user_id)
    messages = _build_messages(history, message)
    agent_tools = _get_agent_tools()

    # ── Supervisor 路由 ──
    agent_name = await _run_supervisor(messages)
    tools = agent_tools.get(agent_name, [])
    system_prompt = _AGENT_PROMPTS.get(agent_name, _AGENT_PROMPTS["general"])
    agent_messages = [SystemMessage(content=system_prompt), *messages]

    if tools:
        # ── 有工具的智能体：先非流式调用决定工具 → 执行工具 → 流式生成回复 ──
        llm = _get_agent_llm(streaming=False)
        llm_with_tools = llm.bind_tools(tools)
        ai_msg = llm_with_tools.invoke(agent_messages)

        if ai_msg.tool_calls:
            tool_results = await _run_tool_calls(tools, ai_msg.tool_calls)
            agent_messages.extend([ai_msg, *tool_results])

        # 流式生成最终回复
        stream_llm = _get_agent_llm(streaming=True)
        full_reply = ""
        async for chunk in stream_llm.astream(agent_messages):
            text = chunk.content
            if isinstance(text, str) and text:
                full_reply += text
                yield f"data: {json.dumps({'type': 'token', 'text': text}, ensure_ascii=False)}\n\n"

        # 兜底
        if not full_reply:
            full_reply = ai_msg.content if isinstance(ai_msg.content, str) else str(ai_msg.content)
    else:
        # ── 无工具的智能体（general）：直接流式生成回复 ──
        stream_llm = _get_agent_llm(streaming=True)
        full_reply = ""
        async for chunk in stream_llm.astream(agent_messages):
            text = chunk.content
            if isinstance(text, str) and text:
                full_reply += text
                yield f"data: {json.dumps({'type': 'token', 'text': text}, ensure_ascii=False)}\n\n"

    # 最终兜底
    if not full_reply:
        full_reply = "抱歉，暂时无法回复，请稍后再试。"
        yield f"data: {json.dumps({'type': 'token', 'text': full_reply}, ensure_ascii=False)}\n\n"

    # 保存到 Redis
    await push_message(user_id, "user", message)
    await push_message(user_id, "assistant", full_reply)

    yield f"data: {json.dumps({'type': 'end', 'reply': full_reply}, ensure_ascii=False)}\n\n"
