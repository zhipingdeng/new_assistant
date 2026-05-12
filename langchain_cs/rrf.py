"""倒数排序融合（RRF），与参考 `rag_rrf(多路检索+rrf融合).py` 逻辑一致。"""

from __future__ import annotations

from hashlib import sha256

from langchain_core.documents import Document


def reciprocal_rank_fusion(
    docs: list[list[Document]],
    k: int = 60,
    docs_return_num: int = 10,
) -> list[Document]:
    fused_scores: dict[str, float] = {}
    unique_docs_by_content: dict[str, Document] = {}

    for doc_list in docs:
        for rank, doc in enumerate(doc_list):
            key = sha256(doc.page_content.encode("utf-8")).hexdigest()
            unique_docs_by_content[key] = doc
            fused_scores[key] = fused_scores.get(key, 0) + 1 / (rank + k)

    sorted_content_hashes = sorted(
        fused_scores.items(), key=lambda x: x[1], reverse=True
    )
    reranked: list[Document] = []
    for key, _ in sorted_content_hashes:
        reranked.append(unique_docs_by_content[key])
    return reranked[:docs_return_num]
