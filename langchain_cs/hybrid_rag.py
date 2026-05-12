"""
混合检索 + 问题重写 + RRF 融合 + 生成（整合 `retriever_HyRe.py` 与 RRF 流程）。
"""

from __future__ import annotations

from typing import Any

import jieba
from langchain_community.retrievers import BM25Retriever
from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_core.language_models import BaseChatModel
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import PromptTemplate
from langchain_core.runnables import RunnablePassthrough
from langchain_openai import ChatOpenAI

from langchain_cs.config import (
    FAISS_DIR,
    LLM_API_KEY,
    LLM_BASE_URL,
    LLM_MODEL,
)
from langchain_cs.index_builder import build_embeddings
from langchain_cs.rrf import reciprocal_rank_fusion


def format_history(history: list[dict[str, str]] | None, max_turns: int = 10) -> str:
    if not history:
        return ""
    h = history
    if len(h) > 2 * max_turns:
        h = h[-2 * max_turns :]
    return "\n".join(f"{m['role']}:{m['content']}" for m in h)


def format_docs(docs: list[Document]) -> str:
    return "\n".join(d.page_content for d in docs)


def get_default_llm() -> BaseChatModel:
    if not LLM_API_KEY:
        raise ValueError("请配置环境变量 Api_Key 或 API_KEY")
    return ChatOpenAI(
        model=LLM_MODEL,
        api_key=LLM_API_KEY,
        base_url=LLM_BASE_URL,
        temperature=0.2,
    )


class HybridRAGChain:
    """FAISS 相似度 + BM25（jieba），重写查询后经 RRF 融合再回答。"""

    def __init__(
        self,
        *,
        faiss_dir: str | None = None,
        embeddings=None,
        llm: BaseChatModel | None = None,
        retrieve_k: int = 3,
        rrf_k: int = 6,
        rrf_top_n: int = 3,
    ):
        self.faiss_dir = str(faiss_dir or FAISS_DIR)
        self.embeddings = embeddings or build_embeddings()
        self.llm = llm or get_default_llm()
        self.retrieve_k = retrieve_k
        self.rrf_k = rrf_k
        self.rrf_top_n = rrf_top_n
        self._vectorstore: FAISS | None = None
        self._bm25: BM25Retriever | None = None

    def _load_vectorstore(self) -> FAISS:
        if self._vectorstore is None:
            self._vectorstore = FAISS.load_local(
                folder_path=self.faiss_dir,
                embeddings=self.embeddings,
                allow_dangerous_deserialization=True,
            )
        return self._vectorstore

    def _load_bm25(self) -> BM25Retriever:
        if self._bm25 is None:
            vs = self._load_vectorstore()
            docs = list(vs.docstore._dict.values())
            if not docs:
                raise ValueError("知识库为空，请先运行 python -m langchain_cs.index_builder")

            def chinese_preprocess(text: str):
                return list(jieba.cut(text))

            self._bm25 = BM25Retriever.from_documents(
                docs, preprocess_func=chinese_preprocess
            )
            self._bm25.k = self.retrieve_k
        return self._bm25

    def rephrase(self, query: str, history: list[dict[str, str]] | None) -> str:
        tmpl = PromptTemplate(
            input_variables=["query", "history"],
            template=(
                "根据消息简要完善用户的问题，使其更加具体。只输出完善后的问题。\n"
                "历史消息:{history}\n"
                "问题:{query}\n"
            ),
        )
        chain = tmpl | self.llm | StrOutputParser()
        return chain.invoke(
            {"query": query, "history": format_history(history)}
        ).strip()

    def retrieve_rrf(
        self, query: str, history: list[dict[str, str]] | None = None
    ) -> tuple[list[Document], str]:
        rewritten = self.rephrase(query, history)
        vs = self._load_vectorstore()
        dense = vs.as_retriever(
            search_type="similarity", search_kwargs={"k": self.retrieve_k}
        )
        bm25 = self._load_bm25()
        lists = [dense.invoke(rewritten), bm25.invoke(rewritten)]
        fused = reciprocal_rank_fusion(
            lists, k=self.rrf_k, docs_return_num=self.rrf_top_n
        )
        return fused, rewritten

    def answer(
        self,
        query: str,
        history: list[dict[str, str]] | None = None,
        *,
        stream: bool = False,
    ) -> str | Any:
        fused, _ = self.retrieve_rrf(query, history)
        prompt = PromptTemplate(
            input_variables=["context", "query", "history"],
            template=(
                "你是专业的电商客服助手，请根据历史消息与检索到的资料回答用户。"
                "若资料不足以回答，请直接说「当前知识库中没有相关信息」，不要编造。\n"
                "历史消息:{history}\n"
                "背景资料：{context}\n"
                "问题：{query}\n"
                "回答："
            ),
        )
        chain = (
            RunnablePassthrough.assign(
                context=lambda x: format_docs(fused),
                history=lambda x: format_history(x.get("history")),
            )
            | prompt
            | self.llm
            | StrOutputParser()
        )
        inp = {"query": query, "history": history or []}
        if stream:
            return chain.stream(inp)
        return chain.invoke(inp)


def create_hybrid_rag(**kwargs) -> HybridRAGChain:
    return HybridRAGChain(**kwargs)
