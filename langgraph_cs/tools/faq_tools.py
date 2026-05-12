"""FAQ 混合检索 RAG 工具。"""

from __future__ import annotations

from langchain_core.tools import tool

from langgraph_cs.rag.hybrid_rag import HybridRAGChain

_rag: HybridRAGChain | None = None


def _get_rag() -> HybridRAGChain | None:
    global _rag
    if _rag is None:
        try:
            _rag = HybridRAGChain()
        except Exception as e:
            import logging
            logging.getLogger(__name__).error("FAQ RAG 初始化失败: %s", e)
            return None
    return _rag


@tool
def search_faq(query: str, history: str = "") -> str:
    """搜索 FAQ 知识库，回答平台政策、退换货规则、常见问题。

    Args:
        query: 用户的FAQ相关问题
        history: 对话历史（可选）
    """
    rag = _get_rag()
    if not rag:
        return "FAQ 知识库暂不可用"
    try:
        result = rag.retrieve_rrf(query, history=history)
        if not result:
            return "未找到相关FAQ信息"
        answer = rag.answer(query, context=result, history=history)
        return answer
    except Exception as e:
        return f"搜索FAQ时出错：{e}"
