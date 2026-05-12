"""LangGraph 多智能体图构建器。"""

from __future__ import annotations

from functools import lru_cache

from langchain_core.messages import AIMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph

from langgraph_cs.agents.faq_agent import faq_agent_node
from langgraph_cs.agents.logistics_agent import logistics_agent_node
from langgraph_cs.agents.order_agent import order_agent_node
from langgraph_cs.agents.postsale_agent import postsale_agent_node
from langgraph_cs.agents.product_agent import product_agent_node
from langgraph_cs.agents.state import AgentState
from langgraph_cs.agents.supervisor import supervisor_node
from langgraph_cs.config import LLM_API_KEY, LLM_BASE_URL, LLM_MODEL, SUPERVISOR_MODEL


def general_node(state: AgentState) -> dict:
    """通用对话节点：处理问候、闲聊等。"""
    llm = ChatOpenAI(
        model=SUPERVISOR_MODEL,
        api_key=LLM_API_KEY,
        base_url=LLM_BASE_URL,
        temperature=0.7,
    )
    response = llm.invoke([
        {"role": "system", "content": "你是一个友好的电商客服助手。用中文简洁回复用户的问候和闲聊。"},
        *state["messages"],
    ])
    return {"messages": [AIMessage(content=response.content)]}


def _route_next(state: AgentState) -> str:
    """根据 supervisor 的决策路由到对应智能体。"""
    next_agent = state.get("next_agent", "general")
    if next_agent == "__end__":
        return END
    return next_agent


def build_multi_agent_graph():
    """构建并编译多智能体 LangGraph。"""
    graph = StateGraph(AgentState)

    # 添加节点
    graph.add_node("supervisor", supervisor_node)
    graph.add_node("order", order_agent_node)
    graph.add_node("logistics", logistics_agent_node)
    graph.add_node("postsale", postsale_agent_node)
    graph.add_node("product", product_agent_node)
    graph.add_node("faq", faq_agent_node)
    graph.add_node("general", general_node)

    # 入口
    graph.add_edge(START, "supervisor")

    # supervisor 条件路由
    graph.add_conditional_edges(
        "supervisor",
        _route_next,
        {
            "order": "order",
            "logistics": "logistics",
            "postsale": "postsale",
            "product": "product",
            "faq": "faq",
            "general": "general",
            END: END,
        },
    )

    # 每个子智能体执行完返回 supervisor
    for agent_name in ["order", "logistics", "postsale", "product", "faq", "general"]:
        graph.add_edge(agent_name, "supervisor")

    return graph.compile()


@lru_cache(maxsize=1)
def get_compiled_graph():
    """获取编译后的图（单例）。"""
    return build_multi_agent_graph()
