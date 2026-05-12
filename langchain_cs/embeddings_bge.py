"""本地 BGE 中文向量（与 `addons/create_indexing.py` / Rasa embedding 配置一致）。"""

from __future__ import annotations

from pathlib import Path

from langchain_core.embeddings import Embeddings
from sentence_transformers import SentenceTransformer

from langchain_cs.config import _ROOT


class BgeZhEmbeddings(Embeddings):
    def __init__(self, model_path: str | Path | None = None):
        path = Path(model_path) if model_path else _ROOT / "models" / "bge-base-zh-v1.5"
        self.model = SentenceTransformer(str(path))

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        embeddings = self.model.encode(
            texts, batch_size=64, normalize_embeddings=True
        )
        return [list(map(float, emb)) for emb in embeddings]
