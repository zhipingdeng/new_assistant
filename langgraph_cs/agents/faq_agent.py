"""FAQ 子智能体（HybridRAG）。"""

from __future__ import annotations

from langgraph.prebuilt import create_react_agent

from langgraph_cs.agents.state import AgentState
from langgraph_cs.config import LLM_API_KEY, LLM_BASE_URL, LLM_MODEL
from langgraph_cs.tools.faq_tools import search_faq

SYSTEM_PROMPT = """你是FAQ智能体，基于平台知识库回答用户的常见问题。

你的能力：
- 回答平台政策相关问题
- 回答退换货规则
- 回答配送、支付等常见问题
- 回答售后流程相关问题

请用中文回复。如果知识库中没有找到相关信息，请如实告知用户。"""


def create_faq_agent():
    from langchain_openai import ChatOpenAI

    llm = ChatOpenAI(
        model=LLM_MODEL,
        api_key=LLM_API_KEY,
        base_url=LLM_BASE_URL,
        temperature=0.3,
    )
    return create_react_agent(
        llm,
        tools=[search_faq],
        prompt=SYSTEM_PROMPT,
    )


def faq_agent_node(state: AgentState) -> dict:
    agent = create_faq_agent()
    result = agent.invoke({"messages": state["messages"]})
    return {"messages": result["messages"]}
