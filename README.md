# 🛒 智选商城 — 电商智能客服系统

基于 **LangGraph 多智能体架构** 的电商智能客服系统，支持订单查询、物流追踪、售后服务、商品问答、FAQ 检索等场景。

## ✨ 功能特性

| Agent | 功能 | 技术实现 |
|-------|------|----------|
| 🎯 Supervisor | 意图分类与路由 | LLM 结构化输出 |
| 📦 Order Agent | 订单查询/详情/改地址/取消 | MySQL CRUD |
| 🚚 Logistics Agent | 物流查询/快递公司/投诉 | MySQL + 物流 API |
| 🔄 Postsale Agent | 退款/退货/换货（7天无理由自动审批） | MySQL 事务 |
| 📱 Product Agent | 商品问答（名称/分类/价格） | Neo4j 知识图谱 |
| 📋 FAQ Agent | 政策文档问答 | FAISS + BM25 混合检索 (RAG) |
| 💬 General Agent | 通用闲聊 | LLM 直接回复 |

## 🏗️ 系统架构

```
┌─────────────────────────────────────────────────────────────┐
│                     前端 (Vue 3 + Vite)                      │
│              http://localhost:5173                           │
└──────────────────────────┬──────────────────────────────────┘
                           │ SSE 流式请求
┌──────────────────────────▼──────────────────────────────────┐
│                 后端 (FastAPI + LangGraph)                    │
│              http://localhost:8000                           │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐  │
│  │  Supervisor  │→│  子 Agent    │→│  工具执行 + LLM 回复  │  │
│  └─────────────┘  └─────────────┘  └─────────────────────┘  │
└──────┬──────────────┬──────────────┬──────────────┬─────────┘
       │              │              │              │
  ┌────▼────┐   ┌─────▼─────┐  ┌────▼────┐  ┌─────▼─────┐
  │  MySQL  │   │   Neo4j   │  │  Redis  │  │  Ollama   │
  │ :3307   │   │   :7687   │  │  :6380  │  │ bge-m3    │
  └─────────┘   └───────────┘  └─────────┘  └───────────┘
```

## 🛠️ 技术栈

**前端**
- Vue 3 + TypeScript + Vite
- Pinia 状态管理
- SSE (Server-Sent Events) 流式通信
- Markdown 渲染

**后端**
- Python 3.11 + FastAPI
- LangChain + LangGraph 多智能体
- MiMo v2.5-pro（小米 LLM，OpenAI 兼容接口）
- JWT 认证 + Redis 会话管理

**数据层**
- MySQL 8.0 — 业务数据（用户/订单/商品/物流/售后）
- Neo4j 5.x — 商品知识图谱（SKU-[:BELONG]->Category）
- Redis 7.x — 会话历史 + 速率限制
- FAISS — 向量检索（FAQ 知识库）

**外部服务**
- Ollama — 本地 Embedding（bge-m3）
- MiMo API — LLM 推理

## 📁 项目结构

```
new_assistant/
├── docker-compose.yml          # Docker 容器编排
├── .env                        # 环境变量配置
├── config.py                   # 根目录配置
├── ecs.sql                     # MySQL 建表 + 测试数据
├── neo4j_init.py               # Neo4j 数据导入脚本
├── generate_faq_docs.py        # FAQ 文档生成
│
├── langgraph_cs/               # 🧠 后端核心
│   ├── main.py                 # FastAPI 入口
│   ├── config.py               # 后端配置
│   ├── agents/                 # 多智能体模块
│   │   ├── supervisor.py       # 意图路由
│   │   ├── order_agent.py      # 订单 Agent
│   │   ├── logistics_agent.py  # 物流 Agent
│   │   ├── postsale_agent.py   # 售后 Agent
│   │   ├── product_agent.py    # 商品 Agent
│   │   └── faq_agent.py        # FAQ Agent
│   ├── tools/                  # 工具函数
│   ├── rag/                    # RAG 检索模块
│   ├── auth/                   # JWT 认证
│   ├── chat/                   # 对话模块
│   ├── database/               # 数据库连接
│   └── middleware/              # 限流中间件
│
├── langchain_cs/               # 📚 LangChain 实现
│   ├── hybrid_rag.py           # FAISS + BM25 混合检索
│   └── index_builder.py        # FAISS 索引构建
│
├── frontend/                   # 🖥️ 前端
│   ├── src/
│   │   ├── views/              # 页面（首页/订单/聊天）
│   │   ├── components/         # 组件（ChatWidget/NavBar）
│   │   ├── stores/             # Pinia 状态
│   │   └── api/                # API 封装
│   └── vite.config.ts          # Vite 配置
│
├── db/                         # 数据库 ORM
├── knowledge_base/             # FAQ 文档（7 个 docx）
└── faiss_knowledge_db/         # FAISS 向量索引
```

## 🚀 快速开始

### 1. 环境要求

- Python 3.11+
- Node.js 18+
- Docker + Docker Compose
- Ollama（可选，用于 Embedding）

### 2. 克隆项目

```bash
git clone https://github.com/zhipingdeng/new_assistant.git
cd new_assistant
```

### 3. 启动数据库

```bash
docker-compose up -d

# 验证
docker ps  # 确认 mysql8-assistant / redis-assistant / neo4j-assistant 状态为 healthy
```

### 4. 配置环境变量

复制并修改 `.env` 文件：

```bash
# LLM 配置
API_KEY=your-api-key
Base_Url=https://your-llm-api-endpoint/v1
LLM_MODEL=your-model-name
SUPERVISOR_MODEL=your-model-name

# 数据库（Docker 默认端口）
MYSQL_PORT=3307
REDIS_URL=redis://127.0.0.1:6380/0
NEO4J_URI=bolt://127.0.0.1:7687

# Ollama Embedding
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_EMBED_MODEL=bge-m3:latest
```

### 5. 安装 Python 依赖

```bash
conda create -n new_assistant python=3.11 -y
conda activate new_assistant
pip install -r requirements.txt  # 或手动安装（见下方）
```

<details>
<summary>手动安装依赖列表</summary>

```bash
pip install fastapi "uvicorn[standard]" sqlalchemy pymysql redis python-dotenv
pip install python-multipart "passlib[bcrypt]" "python-jose[cryptography]" bcrypt pyjwt
pip install langchain langchain-openai langchain-community langchain-core langgraph langsmith
pip install neo4j faiss-cpu jieba python-docx langchain-ollama sentence-transformers
pip install httpx pydantic unstructured
```
</details>

### 6. 初始化数据

```bash
# MySQL 数据（docker-compose 已自动导入 ecs.sql）
docker exec mysql8-assistant mysql -uroot -p123456 -e "USE ecs; SHOW TABLES;"

# Neo4j 知识图谱
python neo4j_init.py

# FAISS 知识库（需要 Ollama 运行）
python -m langchain_cs.index_builder
```

### 7. 启动服务

```bash
# 终端 1：启动后端
python -m langgraph_cs.main

# 终端 2：启动前端
cd frontend && npm install && npm run dev
```

### 8. 访问

- 🌐 前端商城：http://localhost:5173
- 📖 API 文档：http://localhost:8000/docs
- 🔍 Neo4j 控制台：http://localhost:7474

## 📊 数据库设计

| 表名 | 说明 | 关键字段 |
|------|------|----------|
| user_info | 用户信息 | user_id, username |
| auth_user | 认证用户 | username, password_hash |
| order_info | 订单 | order_id, user_id, order_status |
| order_detail | 订单明细 | sku_id, sku_name, total_amount |
| sku_info | 商品 SKU | sku_id, sku_name, sku_price |
| product_category | 商品类别 | product_category |
| logistics | 物流记录 | logistics_id, logistics_tracking |
| postsale | 售后记录 | postsale_type, refund_amount |
| receive_info | 收货地址 | receiver_name, phone, 省市区 |

## 🔌 API 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/v1/auth/register` | 用户注册 |
| POST | `/api/v1/auth/login` | 用户登录（返回 JWT） |
| POST | `/api/v1/chat` | 同步对话 |
| POST | `/api/v1/chat/stream` | 流式对话（SSE） |
| GET | `/api/v1/chat/history` | 获取对话历史 |
| GET | `/api/v1/regions/provinces` | 省份列表 |
| GET | `/api/health` | 健康检查 |

## 🐳 Docker 服务

```bash
# 启动
docker-compose up -d

# 停止
docker-compose down

# 查看日志
docker-compose logs -f mysql
```

| 容器 | 镜像 | 端口 | 用途 |
|------|------|------|------|
| mysql8-assistant | mysql:8.0 | 3307 | 业务数据 |
| redis-assistant | redis:7-alpine | 6380 | 会话/限流 |
| neo4j-assistant | neo4j:5-community | 7474/7687 | 知识图谱 |

## 📝 License

MIT

## 🙏 致谢

- [LangChain](https://github.com/langchain-ai/langchain) — LLM 应用框架
- [LangGraph](https://github.com/langchain-ai/langgraph) — 多智能体编排
- [FastAPI](https://github.com/tiangolo/fastapi) — Web 框架
- [Vue 3](https://github.com/vuejs/core) — 前端框架
