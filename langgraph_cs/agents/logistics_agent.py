"""物流服务子智能体。"""

from __future__ import annotations

from langgraph.prebuilt import create_react_agent

from langgraph_cs.agents.state import AgentState
from langgraph_cs.config import LLM_API_KEY, LLM_BASE_URL, LLM_MODEL
from langgraph_cs.tools.logistics_tools import (
    file_complaint,
    get_complaint_reasons,
    list_carriers,
    query_logistics,
)

SYSTEM_PROMPT = """你是物流服务智能体，帮助用户处理物流相关事务。

你的能力：
1. 查询订单物流信息
2. 列出支持的快递公司
3. 查询投诉原因选项
4. 提交物流投诉

注意事项：
- 物流投诉需要先查询投诉原因，再让用户选择
- 投诉时需要提供物流ID和投诉原因
- 如果用户选择"其他"原因，需要用户提供具体投诉内容

请用中文回复，保持简洁专业。"""


def create_logistics_agent():
    from langchain_openai import ChatOpenAI

    llm = ChatOpenAI(
        model=LLM_MODEL,
        api_key=LLM_API_KEY,
        base_url=LLM_BASE_URL,
        temperature=0.2,
    )
    return create_react_agent(
        llm,
        tools=[query_logistics, list_carriers, get_complaint_reasons, file_complaint],
        prompt=SYSTEM_PROMPT,
    )


def logistics_agent_node(state: AgentState) -> dict:
    agent = create_logistics_agent()
    user_id = state.get("user_id", "")
    context = state.get("context", {})
    system_msg = f"当前用户ID: {user_id}\n上下文: {context}"

    result = agent.invoke({
        "messages": [{"role": "system", "content": system_msg}] + state["messages"],
    })
    new_msgs = [m for m in result["messages"] if getattr(m, "type", "") != "system"]
    return {"messages": new_msgs}
