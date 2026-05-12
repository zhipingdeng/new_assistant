"""环境与路径配置。"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(_ROOT / ".env", override=True)

# FAISS 知识库（与根目录 index.py 默认一致）
FAISS_DIR = Path(os.getenv("FAISS_KNOWLEDGE_DIR", str(_ROOT / "faiss_knowledge_db")))

# 文档入库源
DEFAULT_KNOWLEDGE_DOC = Path(
    os.getenv("KNOWLEDGE_DOC_PATH", str(_ROOT / "knowledge_base" / "sample.docx"))
)

# LLM（OpenAI 兼容，如通义 DashScope）
LLM_API_KEY = os.getenv("Api_Key") or os.getenv("API_KEY")
LLM_BASE_URL = os.getenv("Base_Url") or os.getenv(
    "OPENAI_API_BASE", "https://dashscope.aliyuncs.com/compatible-mode/v1"
)
LLM_MODEL = os.getenv("LLM_MODEL", "qwen-max")

# Embedding：Ollama bge-m3（与参考代码一致）
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
OLLAMA_EMBED_MODEL = os.getenv("OLLAMA_EMBED_MODEL", "bge-m3:latest")

# Neo4j（与 endpoints.yml 一致）
NEO4J_URI = os.getenv("NEO4J_URI", "neo4j://127.0.0.1")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "root1234")
NEO4J_DATABASE = os.getenv("NEO4J_DATABASE", "shopping")

# MySQL（与 actions/db.py 可一致，支持 MYSQL_URL 或分项配置）
MYSQL_HOST = os.getenv("MYSQL_HOST", "127.0.0.1")
MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
MYSQL_USER = os.getenv("MYSQL_USER", "root")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "123456")
MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "ecs")
# 示例: mysql+pymysql://user:pass@host:3306/dbname?charset=utf8
MYSQL_URL = os.getenv("MYSQL_URL")

# API / CORS
API_HOST = os.getenv("API_HOST", "0.0.0.0")
API_PORT = int(os.getenv("API_PORT", "8000"))
# 逗号分隔，空则非生产环境放通常见本地前端端口
CORS_ORIGINS = [
    o.strip()
    for o in os.getenv("CORS_ORIGINS", "").split(",")
    if o.strip()
]
# 可选：网关鉴权
API_BEARER_TOKEN = os.getenv("CS_API_BEARER_TOKEN", "").strip() or None
