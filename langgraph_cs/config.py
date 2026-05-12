"""环境与路径配置（扩展自 langchain_cs/config.py，新增 Redis/JWT）。"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(_ROOT / ".env", override=True)

# ── FAISS 知识库 ──
FAISS_DIR = Path(os.getenv("FAISS_KNOWLEDGE_DIR", str(_ROOT / "faiss_knowledge_db")))
DEFAULT_KNOWLEDGE_DOC = Path(
    os.getenv("KNOWLEDGE_DOC_PATH", str(_ROOT / "knowledge_base" / "sample.docx"))
)

# ── LLM（OpenAI 兼容，通义 DashScope）──
LLM_API_KEY = os.getenv("Api_Key") or os.getenv("API_KEY")
LLM_BASE_URL = os.getenv("Base_Url") or os.getenv(
    "OPENAI_API_BASE", "https://dashscope.aliyuncs.com/compatible-mode/v1"
)
LLM_MODEL = os.getenv("LLM_MODEL", "qwen-max")
SUPERVISOR_MODEL = os.getenv("SUPERVISOR_MODEL", "qwen-plus")  # 路由用快速模型

# ── Embedding ──
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
OLLAMA_EMBED_MODEL = os.getenv("OLLAMA_EMBED_MODEL", "bge-m3:latest")

# ── Neo4j ──
NEO4J_URI = os.getenv("NEO4J_URI", "bolt://127.0.0.1:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "root1234")
NEO4J_DATABASE = os.getenv("NEO4J_DATABASE", "shopping")

# ── MySQL ──
MYSQL_HOST = os.getenv("MYSQL_HOST", "127.0.0.1")
MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
MYSQL_USER = os.getenv("MYSQL_USER", "root")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "123456")
MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "ecs")
MYSQL_URL = os.getenv("MYSQL_URL")

# ── API / CORS ──
API_HOST = os.getenv("API_HOST", "0.0.0.0")
API_PORT = int(os.getenv("API_PORT", "8000"))
CORS_ORIGINS = [
    o.strip()
    for o in os.getenv("CORS_ORIGINS", "").split(",")
    if o.strip()
]

# ── Redis ──
REDIS_URL = os.getenv("REDIS_URL", "redis://127.0.0.1:6379/0")
REDIS_SESSION_TTL = int(os.getenv("REDIS_SESSION_TTL", "3600"))
REDIS_HISTORY_MAX = int(os.getenv("REDIS_HISTORY_MAX", "50"))
REDIS_RATE_LIMIT = int(os.getenv("REDIS_RATE_LIMIT", "30"))

# ── JWT ──
JWT_SECRET = os.getenv("JWT_SECRET", "change-me-in-production-abc123xyz")
JWT_ALGORITHM = "HS256"
JWT_ACCESS_EXPIRE_MINUTES = int(os.getenv("JWT_ACCESS_EXPIRE_MINUTES", "30"))
JWT_REFRESH_EXPIRE_DAYS = int(os.getenv("JWT_REFRESH_EXPIRE_DAYS", "7"))
