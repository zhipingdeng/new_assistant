"""项目根目录配置（供 neo4j入库.py、index_builder.py 等脚本使用）。"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

_ROOT = Path(__file__).resolve().parent
load_dotenv(_ROOT / ".env", override=True)

# FAISS 知识库
FAISS_DIR = Path(os.getenv("FAISS_KNOWLEDGE_DIR", str(_ROOT / "faiss_knowledge_db")))
DEFAULT_KNOWLEDGE_DOC = Path(
    os.getenv("KNOWLEDGE_DOC_PATH", str(_ROOT / "knowledge_base" / "sample.docx"))
)

# LLM
LLM_API_KEY = os.getenv("Api_Key") or os.getenv("API_KEY")
LLM_BASE_URL = os.getenv("Base_Url") or os.getenv("OPENAI_API_BASE", "")
LLM_MODEL = os.getenv("LLM_MODEL", "mimo-v2.5-pro")

# Embedding
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
OLLAMA_EMBED_MODEL = os.getenv("OLLAMA_EMBED_MODEL", "bge-m3:latest")

# MySQL
MYSQL_CONFIG = {
    "host": os.getenv("MYSQL_HOST", "127.0.0.1"),
    "port": int(os.getenv("MYSQL_PORT", "3306")),
    "user": os.getenv("MYSQL_USER", "root"),
    "password": os.getenv("MYSQL_PASSWORD", "123456"),
    "database": os.getenv("MYSQL_DATABASE", "ecs"),
    "charset": "utf8mb4",
}

# Neo4j
NEO4J_URI = os.getenv("NEO4J_URI", "bolt://127.0.0.1:7687")
NEO4J_AUTH = (
    os.getenv("NEO4J_USER", "neo4j"),
    os.getenv("NEO4J_PASSWORD", "root1234"),
)
NEO4J_DATABASE = os.getenv("NEO4J_DATABASE", "shopping")
