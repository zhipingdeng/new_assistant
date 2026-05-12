"""商品问答子智能体（GraphRAG）。"""

from __future__ import annotations

from langgraph.prebuilt import create_react_agent

from langgraph_cs.agents.state import AgentState
from langgraph_cs.config import LLM_API_KEY, LLM_BASE_URL, LLM_MODEL
from langgraph_cs.tools.product_tools import search_product_graph, list_categories

SYSTEM_PROMPT = """你是商品知识问答智能体，基于 Neo4j 知识图谱回答用户关于商品的问题。

你的能力：
- 搜索商品信息（名称、价格、库存、分类）
- 查询商品分类列表
- 商品推荐

请用中文回复。回复时请格式化商品信息，让用户容易阅读。
如果知识图谱中没有找到相关信息，请如实告知用户。"""


def create_product_agent():
    from langchain_openai import ChatOpenAI

    llm = ChatOpenAI(
        model=LLM_MODEL,
        api_key=LLM_API_KEY,
        base_url=LLM_BASE_URL,
        temperature=0.3,
    )
    return create_react_agent(
        llm,
        tools=[search_product_graph, list_categories],
        prompt=SYSTEM_PROMPT,
    )


def product_agent_node(state: AgentState) -> dict:
    agent = create_product_agent()
    result = agent.invoke({"messages": state["messages"]})
    return {"messages": result["messages"]}
