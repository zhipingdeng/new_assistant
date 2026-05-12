# ECS 智选商城 - 项目开发文档

本文档面向开发者，详细说明项目架构设计、模块职责、开发规范与扩展指南。

## 目录

1. [架构设计](#1-架构设计)
2. [模块详解](#2-模块详解)
3. [数据模型](#3-数据模型)
4. [开发环境搭建](#4-开发环境搭建)
5. [开发规范](#5-开发规范)
6. [扩展指南](#6-扩展指南)
7. [故障排查](#7-故障排查)

---

## 1. 架构设计

### 1.1 整体架构

系统采用 **前后端分离 + 多智能体** 架构：

```
前端 (Vue 3 SPA)
    │
    │ HTTP / SSE
    ▼
FastAPI 后端
    ├── 认证层 (JWT + bcrypt)
    ├── 中间件层 (CORS, Rate Limiting)
    ├── 路由层 (Auth, Chat, Region)
    ├── 服务层 (Chat Service)
    ├── 智能体层 (Supervisor + 6 Sub-Agents)
    └── 工具层 (MySQL Tools, Neo4j Tools, RAG Tools)
         │
         ▼
    数据层 (MySQL, Redis, Neo4j, FAISS)
```

### 1.2 多智能体架构

系统核心采用 **Supervisor 模式** 的 LangGraph StateGraph：

```
START
  │
  ▼
┌────────────┐
│ Supervisor │ ◄─────────────────────┐
│ (意图分类)  │                       │
└─────┬──────┘                       │
      │ next_agent                   │
      ▼                              │
┌─────────────────────────┐         │
│  order / logistics /     │         │
│  postsale / product /    │─────────┘
│  faq / general           │  (返回 Supervisor)
└─────────────────────────┘
      │
      ▼
    END
```

**关键设计决策：**

- **手动编排而非编译图执行**：`langgraph_cs/chat/service.py` 实现了手动的 Supervisor -> Tool Binding -> LLM Call -> Tool Execute -> Final LLM Call 循环，而非直接使用 `graph.compile().invoke()`。这样做的原因是需要对流式输出（SSE）进行精细控制。
- **共享状态**：`AgentState` TypedDict 包含 `messages`、`user_id`、`next_agent`、`context` 四个字段，在智能体间传递上下文。
- **双模型策略**：Supervisor 使用 `qwen-plus`（快速、低成本）做意图路由，子智能体使用 `qwen3.5-397b-a17b`（强能力）做业务推理。

### 1.3 RAG 管线架构

#### 混合 RAG（FAQ 场景）

```
用户问题
    │
    ▼
查询改写 (LLM) ── 上下文感知，将代词替换为具体实体
    │
    ▼
┌──────────────┐    ┌──────────────┐
│ FAISS 稠密检索 │    │ BM25 稀疏检索 │
│ (BGE 向量)    │    │ (jieba 分词)  │
└──────┬───────┘    └──────┬───────┘
       │                   │
       └─────────┬─────────┘
                 ▼
          RRF 融合排序
                 │
                 ▼
          上下文注入 + LLM 生成
```

#### 图谱 RAG（商品场景）

```
用户问题
    │
    ▼
路由标签提取 (结构化输出: 实体类型 + 关键词)
    │
    ▼
Neo4j 混合节点检索 (向量索引 + 全文索引)
    │
    ▼
Cypher 生成 (LLM)
    │
    ▼
Cypher 校验 (语法检查)
    │
    ▼
Cypher 修正 (错误时重新生成，最多 3 次)
    │
    ▼
执行查询 + 结果返回
```

---

## 2. 模块详解

### 2.1 langgraph_cs/ - 主服务模块

#### 2.1.1 入口与配置

**`main.py`** - FastAPI 应用工厂

- 使用 `lifespan` 管理 Redis 连接的启动/关闭
- 注册 CORS 中间件、速率限制中间件
- 挂载 Auth、Chat、Region 三个路由模块

**`config.py`** - 集中配置

从 `.env` 加载所有配置，提供类型安全的默认值。关键配置分组：

- `LLM_*` - LLM 模型与 API 配置
- `MYSQL_*` - MySQL 连接配置
- `REDIS_*` - Redis 连接配置
- `NEO4J_*` - Neo4j 连接配置
- `JWT_*` - JWT 认证配置
- `FAISS_*` / `EMBEDDING_*` - 向量检索配置
- `APP_*` / `CORS_*` - 应用与跨域配置

#### 2.1.2 智能体模块 (agents/)

**`state.py`** - 共享状态

```python
class AgentState(TypedDict):
    messages: list          # 对话消息列表
    user_id: str            # 当前用户 ID
    next_agent: str         # Supervisor 路由目标
    context: dict           # 业务上下文（订单号、物流单号等）
```

**`supervisor.py`** - 主管智能体

- 使用 `qwen-plus` 模型进行意图分类
- 通过结构化输出（Structured Output）将用户意图映射到 6 个子智能体之一
- 支持从对话上下文中提取补充信息（如订单号）

**`graph_builder.py`** - LangGraph 图构建

- 构建包含 7 个节点（supervisor + 6 子智能体）的 StateGraph
- Supervisor 节点通过 `add_conditional_edges` 动态路由到对应子智能体
- 每个子智能体执行完毕后通过普通边返回 Supervisor

**子智能体 (order/logistics/postsale/product/faq_agent.py)**

每个子智能体遵循相同模式：
1. 定义系统提示词（System Prompt），描述角色与可用工具
2. 绑定对应的 `@tool` 函数列表
3. 创建 ReAct Agent（`create_react_agent`）
4. 返回可调用的智能体节点

#### 2.1.3 工具模块 (tools/)

所有工具使用 LangChain 的 `@tool` 装饰器定义，支持类型注解和文档字符串自动生成工具描述。

**`order_tools.py`** - 5 个工具：

| 工具名 | 功能 | 关键参数 |
|--------|------|---------|
| `query_orders` | 查询用户订单列表 | user_id, status, date_range |
| `get_order_detail` | 获取订单详情 | order_id |
| `get_user_addresses` | 获取收货地址列表 | user_id |
| `modify_shipping_address` | 修改订单收货地址 | order_id, address_id |
| `cancel_order` | 取消订单 | order_id, reason |

**`logistics_tools.py`** - 4 个工具：

| 工具名 | 功能 |
|--------|------|
| `list_carriers` | 获取承运商列表 |
| `query_logistics` | 查询物流信息 |
| `get_complaint_reasons` | 获取投诉原因列表 |
| `file_complaint` | 提交物流投诉 |

**`postsale_tools.py`** - 3 个工具：

| 工具名 | 功能 |
|--------|------|
| `select_eligible_items` | 筛选可申请售后的商品 |
| `get_postsale_reasons` | 获取售后原因列表 |
| `commit_postsale` | 提交售后申请 |

**`product_tools.py`** - 2 个工具：

| 工具名 | 功能 |
|--------|------|
| `search_product_graph` | Neo4j 图谱商品搜索 |
| `list_categories` | 获取商品分类列表 |

**`faq_tools.py`** - 1 个工具：

| 工具名 | 功能 |
|--------|------|
| `search_faq` | 混合 RAG 检索 FAQ |

#### 2.1.4 对话模块 (chat/)

**`router.py`** - API 路由

- `POST /api/v1/chat` - 同步对话，返回完整响应
- `POST /api/v1/chat/stream` - SSE 流式对话，逐 token 推送
- `GET /api/v1/chat/history` - 从 Redis 获取对话历史
- `DELETE /api/v1/chat/history` - 清空 Redis 中的对话历史

**`service.py`** - 核心服务层

这是系统最核心的模块，实现了手动的多智能体编排循环：

```python
async def chat(user_id, message, session_id):
    # 1. 从 Redis 加载历史消息
    # 2. Supervisor 意图分类
    # 3. 根据意图选择子智能体
    # 4. 绑定工具并调用 LLM
    # 5. 如果 LLM 返回 tool_calls，执行工具
    # 6. 将工具结果反馈给 LLM，获取最终回复
    # 7. 保存消息到 Redis
    # 8. 返回响应（支持流式/同步）
```

**`schemas.py`** - 数据模型

```python
class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str]  # 可选，用于多轮对话

class ChatResponse(BaseModel):
    reply: str
    session_id: str
    agent: str  # 实际处理的智能体名称
```

#### 2.1.5 认证模块 (auth/)

完整的 JWT 认证实现：

- **`models.py`** - `AuthUser` SQLAlchemy 模型，映射 `auth_user` 表
- **`password.py`** - bcrypt 哈希与验证
- **`dependencies.py`** - JWT 编解码 + FastAPI `Depends` 注入当前用户
- **`router.py`** - 注册、登录、刷新、用户信息四个端点
- **`schemas.py`** - 请求/响应的 Pydantic 模型

**注册流程：**
1. 校验用户名/邮箱唯一性
2. bcrypt 哈希密码
3. 在 `auth_user` 表创建认证记录
4. 在 `user_info` 表创建用户信息记录（同一事务）
5. 返回用户 ID

**登录流程：**
1. 根据用户名查询 `auth_user`
2. bcrypt 验证密码
3. 生成 Access Token（30 分钟）+ Refresh Token（7 天）
4. 返回 Token 对

#### 2.1.6 数据库模块 (database/)

**`engine.py`** - SQLAlchemy 引擎

- 使用 `create_engine` 创建同步引擎
- `sessionmaker` 工厂 + `contextmanager` 确保会话正确关闭
- 从 `langgraph_cs.config` 读取连接配置

**`redis_client.py`** - 异步 Redis 客户端

- 使用 `redis.asyncio` 实现异步操作
- 会话历史以 List 结构存储：`chat:{session_id}`
- 速率限制使用滑动窗口计数器

#### 2.1.7 中间件 (middleware/)

**`rate_limit.py`** - 速率限制

- 基于客户端 IP 的请求频率限制
- 使用 Redis INCR + EXPIRE 实现滑动窗口
- 超限返回 HTTP 429

#### 2.1.8 地区模块 (region/)

**`router.py`** - 省市区级联查询

- 从 MySQL `region` 表查询省/市/区三级数据
- 支持按父级 ID 筛选子级地区

### 2.2 langchain_cs/ - 辅助服务模块

#### 2.2.1 核心组件

**`hybrid_rag.py`** - 混合 RAG 管线

```python
class HybridRAGChain:
    def __init__(self):
        # 初始化 FAISS 向量存储、BM25 检索器、RRF 融合器

    def retrieve(self, query, k=5):
        # 1. LLM 查询改写（上下文感知）
        # 2. FAISS 检索 top-k
        # 3. BM25 检索 top-k
        # 4. RRF 融合排序
        # 5. 返回合并后的文档列表

    def generate(self, query, context):
        # 注入检索上下文，调用 LLM 生成回答
```

**`ecommerce_graph_rag.py`** - 图谱 RAG 管线

```python
class EcommerceGraphRAG:
    def retrieve(self, query):
        # 1. 路由标签提取 (structured output)
        # 2. 混合节点检索 (vector + fulltext)
        # 3. Cypher 生成
        # 4. Cypher 校验
        # 5. 错误修正 (最多 3 次)
        # 6. 执行查询
```

**`embeddings_bge.py`** - BGE 嵌入模型

- 使用 `sentence-transformers` 加载本地 `BAAI/bge-base-zh-v1.5` 模型
- 提供 `embed_query` 和 `embed_documents` 接口

**`index_builder.py`** - FAISS 索引构建

- 批量加载 `knowledge_base/` 目录下所有 `.docx` 文件
- 按「第X条」结构解析文档为独立知识块
- 文本分块后通过 BGE 模型生成向量
- 写入 FAISS 索引文件

**知识库文档** (`knowledge_base/` 目录)

系统预置了 7 份 FAQ 知识库文档，覆盖退换货、配送物流、支付发票、会员积分、账户安全、售后服务、平台规则等主题，共 72 个知识条目。可通过 `python generate_faq_docs.py` 重新生成。

**`rrf.py`** - Reciprocal Rank Fusion

```python
def reciprocal_rank_fusion(results_list, k=60):
    # 对多个排序结果列表进行 RRF 融合
    # score = sum(1 / (k + rank)) for each list
```

#### 2.2.2 独立 Web 应用

`langchain_cs/api.py` 提供一个独立的 FastAPI 应用，包含内嵌的 Web UI（`web/` 目录），适合快速演示和调试。

启动方式：
```bash
uvicorn langchain_cs.api:app --port 8000
```

访问 `http://localhost:8000` 即可使用内置聊天界面。

### 2.3 db/ - 数据库模块

`db/` 目录包含项目共享的数据库定义，被 `langgraph_cs` 和 `langchain_cs` 直接引用：

- **`db_table_class.py`** - 完整的 SQLAlchemy ORM 数据表定义（14 张表），通过 `sqlacodegen` 从 MySQL 自动生成，包含所有表的模型类、关系映射和关联表
- **`db.py`** - MySQL 连接引擎与 `SessionLocal` 会话工厂，被 `langchain_cs/mysql_client.py` 复用

---

## 3. 数据模型

### 3.1 ER 关系图

```
┌───────────┐     ┌────────────┐     ┌──────────────┐
│ user_info │◄────│ order_info │────►│ receive_info │
│  用户信息   │     │   订单主表   │     │   收货地址    │
└─────┬─────┘     └─────┬──────┘     └──────┬───────┘
      │                 │                    │
      │                 ▼                    ▼
      │          ┌────────────┐       ┌──────────┐
      │          │order_detail│       │  region   │
      │          │  订单明细    │       │ 省市区    │
      │          └─────┬──────┘       └──────────┘
      │                │
      │                ▼
      │          ┌────────────┐
      │          │  sku_info  │
      │          │   商品SKU   │
      │          └─────┬──────┘
      │                │
      │                ▼
      │          ┌────────────────┐
      │          │product_category│
      │          │   商品分类      │
      │          └────────────────┘
      │
      ▼
┌───────────┐     ┌─────────────────┐
│ auth_user │     │   logistics     │
│  认证凭证  │     │    物流记录      │
└───────────┘     └────────┬────────┘
                           │
                    ┌──────┴───────┐
                    ▼              ▼
            ┌────────────┐ ┌──────────────────┐
            │logistics_  │ │logistics_        │
            │company     │ │complaints_record │
            │ 承运商      │ │  投诉记录         │
            └────────────┘ └──────────────────┘

┌────────────┐     ┌──────────────┐
│  postsale  │────►│postsale_status│
│  售后记录   │     │  售后状态      │
└────────────┘     └──────────────┘
```

### 3.2 核心表字段说明

#### order_info（订单主表）

| 字段 | 类型 | 说明 |
|------|------|------|
| order_id | VARCHAR | 主键，订单编号 |
| user_id | VARCHAR | 外键，关联 user_info |
| receive_id | VARCHAR | 外键，关联 receive_info |
| status_id | VARCHAR | 外键，关联 order_status |
| total_amount | DECIMAL | 订单总金额 |
| create_time | DATETIME | 创建时间 |
| pay_time | DATETIME | 支付时间 |
| finish_time | DATETIME | 完成时间 |

#### order_status（状态字典）

| status_code | 含义 |
|-------------|------|
| 01 | 待支付 |
| 02 | 已支付 |
| 03 | 已发货 |
| 04 | 已签收 |
| 05 | 已完成 |
| 06 | 已取消 |
| 07 | 退款中 |

#### postsale（售后记录）

| 字段 | 说明 |
|------|------|
| postsale_id | 售后单号 |
| order_id | 关联订单 |
| order_detail_id | 关联订单明细 |
| postsale_type | 类型：1-退款 2-退货 3-换货 |
| status_id | 售后状态 |
| reason | 售后原因 |
| create_time | 申请时间 |

---

## 4. 开发环境搭建

### 4.1 前置依赖

```bash
# Python 依赖
pip install fastapi uvicorn langchain langchain-openai langchain-community
pip install langgraph neo4j faiss-cpu sentence-transformers
pip install sqlalchemy pymysql redis python-jose[cryptography] bcrypt
pip install jieba unstructured python-docx python-dotenv anyio

# 前端依赖
cd frontend && npm install
```

### 4.2 基础服务

```bash
# MySQL - 创建数据库
mysql -u root -p -e "CREATE DATABASE ecs CHARACTER SET utf8mb4;"

# Redis - 默认配置即可
redis-server

# Neo4j - 创建数据库
# 在 Neo4j Browser 中执行: CREATE DATABASE shopping
```

### 4.3 数据初始化

1. 导入数据库表结构（参考 `db/db_table_class.py` 中的 ORM 定义）
2. 导入基础数据（省市区、商品分类、承运商等）
3. 构建 FAISS 索引：`python -m langchain_cs.index_builder`
4. 在 Neo4j 中导入商品知识图谱数据

### 4.4 启动服务

```bash
# 终端 1 - 后端
uvicorn langgraph_cs.main:app --reload --port 8000

# 终端 2 - 前端
cd frontend && npm run dev

# 终端 3 - Redis（如未作为服务运行）
redis-server

# 可选 - CLI 调试模式
python -m langchain_cs.run_chat --user-id test_user
```

---

## 5. 开发规范

### 5.1 代码组织

- **新增业务工具**：在 `langgraph_cs/tools/` 下按业务域创建文件，使用 `@tool` 装饰器
- **新增智能体**：在 `langgraph_cs/agents/` 下创建文件，遵循现有子智能体模式
- **新增 API 端点**：创建独立的 router 模块，在 `main.py` 中注册
- **RAG 组件**：核心实现放在 `langchain_cs/`，`langgraph_cs/rag/` 通过 re-export 复用

### 5.2 工具开发规范

```python
from langchain.tools import tool
from pydantic import BaseModel, Field

# 对于复杂参数，使用 Pydantic Schema 定义输入
class QueryOrdersInput(BaseModel):
    user_id: str = Field(description="用户 ID")
    status: str = Field(default="", description="订单状态筛选")

@tool(args_schema=QueryOrdersInput)
def query_orders(user_id: str, status: str = "") -> str:
    """查询用户的订单列表。支持按状态筛选。"""
    # 实现逻辑
    pass
```

**注意事项：**
- 工具函数的 docstring 会被 LLM 用作工具描述，务必清晰准确
- 返回值应为字符串格式，便于 LLM 理解
- 异常情况返回错误描述字符串，而非抛出异常

### 5.3 智能体开发规范

```python
from langchain.agents import create_react_agent
from langchain.prompts import ChatPromptTemplate

def create_xxx_agent(llm, tools):
    """创建 XXX 业务智能体"""
    system_prompt = """你是一个专业的 XXX 客服助手。
    你的职责是：
    1. ...
    2. ...

    可用工具：{tools}
    工具名称：{tool_names}
    """

    prompt = ChatPromptTemplate.from_messages([
        ("system", system_prompt),
        ("human", "{input}"),
        ("placeholder", "{agent_scratchpad}"),
    ])

    agent = create_react_agent(llm, tools, prompt)
    return agent
```

### 5.4 前端开发规范

- **组件**：使用 `<script setup lang="ts">` 语法
- **状态管理**：全局状态使用 Pinia store，局部状态使用 `ref`/`reactive`
- **API 调用**：通过 `src/api/` 模块封装，使用 Axios 实例自带 JWT 拦截器
- **样式**：全局样式在 `styles/main.css`，组件级样式使用 `<style scoped>`

---

## 6. 扩展指南

### 6.1 新增业务智能体

以"投诉智能体"为例：

**步骤 1** - 创建工具文件 `langgraph_cs/tools/complaint_tools.py`

```python
from langchain.tools import tool

@tool
def file_complaint(user_id: str, complaint_type: str, description: str) -> str:
    """提交投诉"""
    # 实现逻辑
    pass

@tool
def get_complaint_status(complaint_id: str) -> str:
    """查询投诉处理状态"""
    # 实现逻辑
    pass
```

**步骤 2** - 创建智能体文件 `langgraph_cs/agents/complaint_agent.py`

```python
from langchain_openai import ChatOpenAI
from langchain.agents import create_react_agent
from langchain.prompts import ChatPromptTemplate
from langgraph_cs.tools.complaint_tools import file_complaint, get_complaint_status

def create_complaint_agent(llm: ChatOpenAI):
    tools = [file_complaint, get_complaint_status]
    prompt = ChatPromptTemplate.from_messages([...])
    return create_react_agent(llm, tools, prompt)
```

**步骤 3** - 注册到 Supervisor

在 `langgraph_cs/agents/supervisor.py` 的意图分类列表中添加 `complaint`。

**步骤 4** - 注册到图构建器

在 `langgraph_cs/agents/graph_builder.py` 中添加 complaint 节点和条件边。

**步骤 5** - 更新对话服务

在 `langgraph_cs/chat/service.py` 的智能体路由映射中添加 complaint。

### 6.2 新增 RAG 数据源

**文档型 RAG（如政策文档）：**

1. 将文档放入指定目录
2. 运行 `python -m langchain_cs.index_builder` 更新 FAISS 索引
3. 在 `search_faq` 工具中自动被检索

**图谱型 RAG（如商品图谱）：**

1. 在 Neo4j 中导入新的节点和关系
2. 创建向量索引和全文索引
3. 在 `ecommerce_graph_rag.py` 的路由标签中添加新的节点类型

### 6.3 集成新的 LLM 服务

修改 `langgraph_cs/config.py` 中的 LLM 配置：

```python
# 替换为其他 OpenAI 兼容的 API
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
LLM_API_KEY = os.getenv("LLM_API_KEY")
LLM_MODEL_NAME = os.getenv("LLM_MODEL_NAME", "gpt-4o")
```

---

## 7. 故障排查

### 7.1 常见问题

| 问题 | 可能原因 | 解决方案 |
|------|---------|---------|
| LLM 无响应 | DashScope API Key 无效或过期 | 检查 `.env` 中的 `DASHSCOPE_API_KEY` |
| 工具调用失败 | MySQL 连接异常 | 检查 MySQL 服务状态和连接配置 |
| 知识图谱查询无结果 | Neo4j 索引未创建 | 在 Neo4j 中创建向量索引和全文索引 |
| 前端无法连接后端 | CORS 配置或代理问题 | 检查 `CORS_ORIGINS` 和 Vite 代理配置 |
| Redis 连接失败 | Redis 服务未启动 | 启动 Redis 服务 |
| 流式响应中断 | SSE 连接超时 | 检查网络和 Nginx 超时配置 |
| FAISS 索引为空 | 未运行索引构建 | 执行 `python -m langchain_cs.index_builder` |

### 7.2 日志调试

后端使用 Python 标准 `logging` 模块，可通过环境变量调整日志级别：

```bash
# 启动时设置
LOG_LEVEL=DEBUG uvicorn langgraph_cs.main:app --port 8000

# 或在 .env 中添加
LOG_LEVEL=DEBUG
```

### 7.3 健康检查

```bash
# 后端健康检查
curl http://localhost:8000/api/health

# Redis 连接检查
redis-cli ping

# MySQL 连接检查
mysql -u root -p -e "SELECT 1;"

# Neo4j 连接检查
# 在 Neo4j Browser 中执行: RETURN 1
```

### 7.4 性能调优

- **LLM 响应速度**：Supervisor 路由使用 `qwen-plus`（轻量模型），子智能体使用 `qwen3.5-397b-a17b`（强能力模型），平衡速度与质量
- **RAG 检索质量**：调整 `hybrid_rag.py` 中 FAISS 和 BM25 的 top-k 值，以及 RRF 的 k 参数
- **Redis 内存**：对话历史默认保留最近 50 条消息，可在 `redis_client.py` 中调整
- **速率限制**：默认 60 次/分钟/IP，可在 `rate_limit.py` 中调整阈值
