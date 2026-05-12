# New Assistant 项目搭建计划

## Goal

将 `E:\PycharmProjects\code0114\new_assistant` 的电商智能客服系统完整复制到工作区 `/mnt/e/hermes_code_workspace/new_assistant/`，并使其可运行。

## 项目概述

电商智能客服系统（ECS 智选商城），架构：
- 前端：Vue 3 + TypeScript + Vite（端口 5173）
- 后端：Python FastAPI + LangGraph 多智能体（端口 8000）
- 数据库：MySQL（业务数据）+ Neo4j（商品知识图谱）+ Redis（会话/限流）
- LLM：通义 DashScope（qwen3.5-plus）
- Embedding：Ollama bge-m3

## 当前状态

- 原始项目完整存在于 `/mnt/e/PycharmProjects/code0114/new_assistant/`
- 工作区 `/mnt/e/hermes_code_workspace/new_assistant/` 仅有 README.md
- 需要复制全部代码 + 配置环境 + 启动测试

## 外部服务依赖

| 服务     | 用途              | 连接方式        |
|----------|-------------------|-----------------|
| MySQL    | 业务数据          | localhost:3306  |
| Redis    | 会话历史+限流     | localhost:6379  |
| Neo4j    | 商品知识图谱      | bolt://localhost:7687 |
| Ollama   | Embedding (bge-m3)| http://172.22.80.1:11434 |
| DashScope| LLM (qwen3.5-plus)| HTTPS API       |

## Step-by-step Plan

### Phase 1: 复制项目文件

1. 复制整个项目（排除 __pycache__、node_modules、.claude、faiss_knowledge_db）
   ```bash
   rsync -av --exclude='__pycache__' --exclude='node_modules' --exclude='.claude' \
     /mnt/e/PycharmProjects/code0114/new_assistant/ \
     /mnt/e/hermes_code_workspace/new_assistant/
   ```

### Phase 2: 创建 conda 环境 & 安装依赖

2. 创建 conda 环境 `new_assistant` (Python 3.11)
   ```bash
   source ~/miniconda3/etc/profile.d/conda.sh
   conda create -n new_assistant python=3.11 -y
   conda activate new_assistant
   ```

3. 分析并安装 Python 依赖
   从源码 import 中提取依赖列表：
   - fastapi, uvicorn[standard]
   - langchain, langchain-openai, langchain-community, langgraph
   - sqlalchemy, pymysql
   - neo4j
   - redis[hiredis]
   - python-dotenv
   - bcrypt, pyjwt
   - faiss-cpu
   - jieba
   - python-docx
   - sentence-transformers (或通过 Ollama)
   - httpx / aiohttp
   - langsmith

   生成 requirements.txt 并安装。

### Phase 3: 配置 .env

4. 创建 `.env` 文件，配置：
   - LLM_API_KEY / Base_Url / LLM_MODEL — 使用 DashScope
   - SUPERVISOR_MODEL — 快速模型
   - MySQL 连接信息
   - Redis URL
   - Neo4j 连接信息
   - OLLAMA_BASE_URL — 使用 WSL 网关 IP 172.22.80.1:11434
   - JWT_SECRET
   - LangSmith（可选）

### Phase 4: 启动外部服务

5. 确认 MySQL 运行并创建 ecs 数据库
   ```bash
   mysql -u root -p123456 -e "CREATE DATABASE IF NOT EXISTS ecs CHARACTER SET utf8mb4;"
   ```

6. 导入 MySQL 表结构和测试数据
   ```bash
   mysql -u root -p123456 ecs < ecs_new.sql
   ```

7. 确认 Redis 运行
   ```bash
   redis-cli ping
   ```

8. 确认 Neo4j 运行（或跳过，FAQ 功能不依赖 Neo4j）

9. 确认 Ollama 可访问（bge-m3 模型）
   ```bash
   curl http://172.22.80.1:11434/api/tags
   ```

### Phase 5: 数据初始化

10. 运行 init_db.py 创建 ORM 表
    ```bash
    python init_db.py
    ```

11. 运行 neo4j_init.py 导入商品知识图谱（可选，需要 Neo4j）

12. 生成 FAQ 知识库文档 + FAISS 索引
    ```bash
    python generate_faq_docs.py
    ```

### Phase 6: 启动后端

13. 启动 FastAPI 后端
    ```bash
    python -m langgraph_cs.main
    # 或
    uvicorn langgraph_cs.main:app --host 0.0.0.0 --port 8000
    ```

14. 测试健康检查
    ```bash
    curl http://localhost:8000/api/health
    ```

### Phase 7: 启动前端

15. 安装前端依赖
    ```bash
    cd frontend && npm install
    ```

16. 启动前端开发服务器
    ```bash
    npm run dev
    ```

17. 浏览器访问 http://localhost:5173 验证

### Phase 8: 端到端测试

18. 注册用户 → 登录 → 发送客服消息 → 验证 SSE 流式回复

## Files Likely to Change

| 文件/目录 | 操作 |
|-----------|------|
| 整个项目目录 | 从原始位置复制 |
| `.env` | 根据当前环境重新配置 |
| `requirements.txt` | 新建（提取自源码依赖） |
| `faiss_knowledge_db/` | 由 generate_faq_docs.py 生成 |

## Risks & Tradeoffs

1. **Neo4j 可能未安装** — product_agent 功能受限，但其他 5 个 agent 正常工作
2. **MySQL 密码可能不同** — 需要根据实际环境调整 .env
3. **DashScope API Key 有效性** — 需确认 key 未过期
4. **Ollama WSL2 网络** — 需确认 Windows 防火墙允许 11434 端口
5. **langchain 版本兼容** — 项目可能依赖特定版本，需从源码 import 推断

## Open Questions

- 用户希望使用原始 DashScope API Key 还是替换为其他 LLM 提供商？
- Neo4j 是否已安装？如未安装，是否跳过知识图谱功能？
- 是否需要创建 GitHub 仓库并推送？
