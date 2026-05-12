"""
LangChain 1.x `create_agent`：编排 FAQ 混合检索、商品图谱检索与订单查询工具。
"""

from __future__ import annotations

import asyncio
import concurrent.futures
from typing import Any, Sequence

from langchain.agents import create_agent
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.tools import tool

from langchain_cs.config import (
    NEO4J_DATABASE,
    NEO4J_PASSWORD,
    NEO4J_URI,
    NEO4J_USER,
)
from langchain_cs.hybrid_rag import HybridRAGChain, get_default_llm
from langchain_cs.order_tools import list_recent_orders_text


def _run_async_safely(coro):
    """在 FastAPI / 其它已有事件循环环境下也能执行图谱异步检索。"""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as ex:
        return ex.submit(lambda: asyncio.run(coro)).result()


def build_tools(
    rag: HybridRAGChain,
    graph: Any | None,
    *,
    user_id: str | None,
):
    @tool
    def search_faq_knowledge(user_question: str) -> str:
        """政策/规则/售后说明等静态知识。从 FAQ 向量库检索（多路检索+RRF 融合后的片段）。"""
        docs, rewritten = rag.retrieve_rrf(user_question, history=None)
        if not docs:
            return "未检索到相关片段。"
        parts = [f"(重写问句: {rewritten})", "---"] if rewritten else []
        parts.extend(d.page_content for d in docs)
        return "\n".join(parts)

    @tool
    def search_product_knowledge_graph(user_question: str) -> str:
        """商品、品类、品牌、属性、SKU 等，需查商品图谱时调用。不要用此工具查纯政策条文。"""
        if graph is None:
            return "商品图谱未启用或连接失败。"
        uid = user_id.strip() if user_id else None
        return _run_async_safely(
            graph.search_as_context(user_question, user_id=uid, events=None)
        )

    @tool
    def get_user_order_list(query_user_id: str) -> str:
        """查询某用户近期订单列表。query_user_id 须与当前登录用户一致。"""
        if user_id and query_user_id.strip() != str(user_id).strip():
            return "只能查询当前登录用户本人的订单。"
        return list_recent_orders_text(query_user_id.strip())

    tools: list = [search_faq_knowledge, get_user_order_list]
    if graph is not None:
        tools.insert(1, search_product_knowledge_graph)
    return tools


def build_graph_rag():
    try:
        from langchain_cs.ecommerce_graph_rag import EcommerceGraphRAG
        from langchain_cs.embeddings_bge import BgeZhEmbeddings

        emb = BgeZhEmbeddings()
        g = EcommerceGraphRAG(emb)
        g.connect(NEO4J_URI, (NEO4J_USER, NEO4J_PASSWORD), database=NEO4J_DATABASE)
        return g
    except Exception:
        return None


SYSTEM_PROMPT = """你是电商智能客服。你必须使用工具来回答用户问题，禁止编造数据。

工具使用规则：
- 规则/退换货政策/平台说明：必须用 search_faq_knowledge 工具检索。
- 有哪些商品、品牌、分类、属性筛选：必须用 search_product_knowledge_graph 工具查询。
- 我的订单、订单列表、查询订单：必须用 get_user_order_list 工具查询，传入正确的用户ID。

重要：
1. 当用户询问订单相关问题时，你必须调用 get_user_order_list 工具，不能自己编造订单数据。
2. 如果没有提供用户ID，请要求用户提供。
3. 回答时简洁、用中文；若工具无结果请如实说明。"""


def create_cs_agent(
    *,
    user_id: str | None = None,
    llm=None,
    rag: HybridRAGChain | None = None,
    graph: Any | None | bool = None,
):
    """
    graph=True 时尝试连接 Neo4j；graph=False 跳过；传入实例则直接使用。
    """
    llm = llm or get_default_llm()
    rag = rag or HybridRAGChain()

    if graph is True:
        graph = build_graph_rag()
    elif graph is False:
        graph = None
    elif graph is None:
        graph = build_graph_rag()

    tools = build_tools(rag, graph, user_id=user_id)
    sys_prompt = SYSTEM_PROMPT
    if user_id:
        sys_prompt += f"\n当前登录 user_id={user_id}。"

    return create_agent(llm, tools, system_prompt=sys_prompt)


_shared_rag: HybridRAGChain | None = None
_shared_graph: Any = None
_graph_attempted: bool = False


def get_shared_rag() -> HybridRAGChain:
    global _shared_rag
    if _shared_rag is None:
        _shared_rag = HybridRAGChain()
    return _shared_rag


def get_shared_graph(connect: bool = True) -> Any | None:
    """懒加载 Neo4j 商品图谱；失败时缓存 None 避免每次重试卡慢。"""
    global _shared_graph, _graph_attempted
    if not connect:
        return None
    if _shared_graph is not None:
        return _shared_graph
    if _graph_attempted:
        return None
    _graph_attempted = True
    _shared_graph = build_graph_rag()
    return _shared_graph


def last_ai_text(messages: Sequence[BaseMessage]) -> str:
    for m in reversed(messages):
        if isinstance(m, AIMessage):
            if isinstance(m.content, str):
                return m.content
            if isinstance(m.content, list):
                parts = []
                for block in m.content:
                    if isinstance(block, dict) and block.get("type") == "text":
                        parts.append(block.get("text", ""))
                return "".join(parts)
    return ""
