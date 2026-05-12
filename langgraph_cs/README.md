# 电商智能客服系统 — LangGraph 多智能体版

基于 **LangGraph 多智能体架构**的电商智能客服系统，采用 Vue 3 前端 + FastAPI 后端 + Redis 缓存，提供订单管理、物流跟踪、售后服务、商品问答等完整业务能力。

---

## 目录

- [系统架构](#系统架构)
- [技术栈](#技术栈)
- [项目结构](#项目结构)
- [环境准备](#环境准备)
- [快速启动](#快速启动)
- [多智能体设计](#多智能体设计)
- [API 接口文档](#api-接口文档)
- [前端说明](#前端说明)
- [配置说明](#配置说明)
- [数据层说明](#数据层说明)
- [与旧版对比](#与旧版对比)

---

## 系统架构

```
┌─────────────────────────────────────────────────────────────────┐
│                        Vue 3 前端 (Vite)                        │
│  LoginView / RegisterView / ChatView                            │
│  Pinia 状态管理 · Axios + SSE 流式 · Markdown 渲染              │
└────────────────────────┬────────────────────────────────────────┘
                         │ HTTP / SSE
┌────────────────────────▼────────────────────────────────────────┐
│                    FastAPI 后端 (main.py)                        │
│  JWT 认证 · Redis 会话 · 速率限制 · CORS                        │
├─────────┬──────────┬───────────┬─────────────────────────────────┤
│  /auth  │  /chat   │ /regions  │         /health                 │
└────┬────┴────┬─────┴─────┬─────┴─────────────────────────────────┘
     │         │           │
     │    ┌────▼────┐      │
     │    │ChatService│     │
     │    └────┬────┘      │
     │         │           │
     │    ┌────▼──────────────────────┐
     │    │   LangGraph 多智能体图     │
     │    │                           │
     │    │  START → Supervisor       │
     │    │    ├→ Order Agent         │
     │    │    ├→ Logistics Agent     │
     │    │    ├→ Postsale Agent      │
     │    │    ├→ Product Agent       │
     │    │    ├→ FAQ Agent           │
     │    │    └→ General Agent       │
     │    │    ↓                      │
     │    │  (循环路由或 END)          │
     │    └───────────────────────────┘
     │         │
     │    ┌────▼────────────────────────────────────────┐
     │    │              工具层 (tools/)                  │
     │    │  order_tools · logistics_tools               │
     │    │  postsale_tools · product_tools · faq_tools  │
     │    └────┬──────────┬──────────┬──────────────────┘
     │         │          │          │
┌────▼────┐ ┌──▼───┐ ┌───▼───┐ ┌───▼────┐
│  MySQL  │ │Neo4j │ │ FAISS │ │DashScope│
│ (ecs)   │ │(shop)│ │(RAG)  │ │ (LLM)  │
└─────────┘ └──────┘ └───────┘ └────────┘
     │
┌────▼────┐
│  Redis  │
│(会话/限流)│
└─────────┘
```

---

## 技术栈

| 层级 | 技术 | 说明 |
|------|------|------|
| **前端** | Vue 3 + TypeScript + Vite | SPA 单页应用 |
| **状态管理** | Pinia | 用户认证 + 对话状态 |
| **路由** | Vue Router 4 | 登录守卫 + 页面路由 |
| **HTTP 客户端** | Axios + Fetch API | REST + SSE 流式 |
| **后端框架** | FastAPI | 异步 API + 自动文档 |
| **多智能体** | LangGraph + LangChain | Supervisor + 6 个子智能体 |
| **LLM** | 通义千问 (qwen-max) | DashScope OpenAI 兼容接口 |
| **关系数据库** | MySQL (ecs) | 14 张业务表 |
| **图数据库** | Neo4j (shopping) | 商品知识图谱 |
| **向量库** | FAISS | FAQ 文档检索 |
| **Embedding** | bge-base-zh-v1.5 | 768 维中文向量 |
| **缓存** | Redis | 会话历史 / 限流 / Token 黑名单 |
| **认证** | JWT (HS256) | access_token + refresh_token |
| **密码** | bcrypt (passlib) | 单向哈希 |

---

## 项目结构

前后端分离，分为两个独立项目：

```
rasa_ecs_0319/
├── langgraph_cs/                  # 后端（FastAPI）
│   ├── __init__.py
│   ├── config.py                  #   全局配置（环境变量加载）
│   ├── main.py                    #   FastAPI 应用工厂 + uvicorn 入口
│   ├── auth/                      #   认证模块
│   ├── database/                  #   数据层（MySQL + Redis）
│   ├── agents/                    #   LangGraph 多智能体
│   ├── tools/                     #   LangChain @tool 工具
│   ├── rag/                       #   RAG 封装（复用 langchain_cs）
│   ├── chat/                      #   对话服务
│   ├── region/                    #   地区服务
│   ├── middleware/                 #   限流中间件
│   └── tests/
│
├── frontend/                      # 前端（Vue 3 + Vite）
│   ├── package.json
│   ├── vite.config.ts
│   ├── index.html
│   └── src/
│       ├── main.ts
│       ├── App.vue
│       ├── router/index.ts
│       ├── stores/                #   Pinia 状态管理
│       ├── api/                   #   API 请求封装
│       ├── views/                 #   页面组件
│       ├── components/            #   通用组件
│       └── styles/main.css
│
├── .env                           # 环境变量（后端读取）
└── requirements-langgraph.txt     # Python 依赖
```

---

## 环境准备

### 基础服务

| 服务 | 版本要求 | 默认端口 | 说明 |
|------|----------|----------|------|
| Python | 3.10+ | — | 后端运行环境 |
| Node.js | 18+ | — | 前端构建环境 |
| MySQL | 5.7+ / 8.0 | 3306 | 业务数据库 `ecs` |
| Neo4j | 5.x | 7687 | 商品图数据库 `shopping` |
| Redis | 6.0+ | 6379 | 会话缓存 / 限流 |

### 环境变量

在项目根目录 `.env` 文件中配置：

```bash
# LLM（通义 DashScope）
API_KEY=sk-xxxxxxxxxxxxxxxx
LLM_MODEL=qwen-max
Base_Url=https://dashscope.aliyuncs.com/compatible-mode/v1

# MySQL
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=123456
MYSQL_DATABASE=ecs

# Neo4j
NEO4J_URI=neo4j://127.0.0.1
NEO4J_USER=neo4j
NEO4J_PASSWORD=root1234
NEO4J_DATABASE=shopping

# Redis
REDIS_URL=redis://127.0.0.1:6379/0
REDIS_SESSION_TTL=3600
REDIS_HISTORY_MAX=50
REDIS_RATE_LIMIT=30

# JWT（生产环境务必修改）
JWT_SECRET=your-production-secret-key
JWT_ACCESS_EXPIRE_MINUTES=30
JWT_REFRESH_EXPIRE_DAYS=7

# API
API_HOST=0.0.0.0
API_PORT=8000
CORS_ORIGINS=http://localhost:5173,http://localhost:8000
```

---

## 快速启动

### 1. 安装后端依赖

```bash
cd rasa_ecs_0319
pip install -r requirements-langgraph.txt
```

### 2. 准备数据库

```bash
# 确保 MySQL 中已有 ecs 数据库和 14 张业务表
# 如需生成测试数据：
python gen_data.py

# 确保 Neo4j 中已有商品知识图谱
# 如需导入数据：
python neo4j入库.py

# 如需构建向量/全文索引：
python addons/create_indexing.py
```

### 3. 启动后端

```bash
cd rasa_ecs_0319
python -m langgraph_cs.main
```

后端启动后：
- API 文档：http://localhost:8000/docs
- 健康检查：http://localhost:8000/api/health

### 4. 安装并启动前端

```bash
cd rasa_ecs_0319/frontend
npm install
npm run dev
```

前端访问：http://localhost:5173

> 前端通过 Vite 代理将 `/api` 请求转发到 `localhost:8000`，开发时前后端独立运行。

### 5. 生产部署

```bash
# 构建前端
cd rasa_ecs_0319/frontend
npm run build

# 启动后端
cd ..
python -m langgraph_cs.main
# API 地址：http://localhost:8000
# 前端 dist/ 需单独用 Nginx 或其他 Web 服务器托管
```

---

## 多智能体设计

### 整体拓扑

```
START → Supervisor → [子智能体] → Supervisor → ... → END
```

每个子智能体执行完毕后，控制权返回 Supervisor，由 Supervisor 决定：
- 路由到另一个子智能体（跨域对话）
- 结束当前轮次（`__end__`）

### Supervisor 路由

Supervisor 使用 LLM + `with_structured_output(RouteDecision)` 做意图分类：

```python
class RouteDecision(BaseModel):
    agent: Literal["order", "logistics", "postsale", "product", "faq", "general"]
    reason: str
```

| 目标 | 触发条件 | 示例 |
|------|----------|------|
| `order` | 订单查询、详情、修改地址、取消 | "查一下我的订单" |
| `logistics` | 物流跟踪、快递公司、投诉 | "我的快递到哪了" |
| `postsale` | 退款、退货、换货 | "我要退货" |
| `product` | 商品信息、品牌、类目、属性 | "推荐一款手机" |
| `faq` | 平台政策、退换货规则 | "退换货政策是什么" |
| `general` | 问候、闲聊、无法归类 | "你好" |

### 子智能体实现

每个子智能体使用 `create_react_agent` + 领域工具：

| 智能体 | 工具 | 业务逻辑来源 |
|--------|------|--------------|
| Order Agent | `query_orders` `get_order_detail` `get_user_addresses` `modify_shipping_address` `cancel_order` | `actions/action_order.py` |
| Logistics Agent | `query_logistics` `list_carriers` `get_complaint_reasons` `file_complaint` | `actions/action_logistics.py` |
| Postsale Agent | `select_eligible_items` `get_postsale_reasons` `commit_postsale` | `actions/action_postsale.py` |
| Product Agent | `search_product_graph` | `langchain_cs/ecommerce_graph_rag.py` |
| FAQ Agent | `search_faq` | `langchain_cs/hybrid_rag.py` |
| General Agent | 无工具，直接 LLM 对话 | — |

### 共享状态

```python
class AgentState(TypedDict):
    messages: Annotated[list, add_messages]  # 对话消息
    user_id: str | None                       # JWT 用户 ID
    next_agent: str | None                    # Supervisor 路由决策
    context: dict                             # 跨智能体上下文
```

`context` 字典替代原 Rasa slot 系统，携带：`order_id`、`logistics_id`、`postsale_type`、`region` 等业务状态。

### 核心业务规则（完整保留）

| 规则 | 说明 |
|------|------|
| 订单状态码 | ≤310 发货前、≤320 签收前、≥330 签收后、≥400 售后中 |
| 6 种订单过滤 | shipped / shipped_delivered / before_completed_3_days / before_delivered / before_shipped / after_delivered |
| 7 天无理由退换 | 原因="不喜欢/不想要了" + 签收 7 天内 + 金额 <100 + 类型=退货/换货 → 自动审批 |
| 退款逻辑 | 换货退款=0；退货/退款退款=实付金额；待发货取消 24 小时退款 |
| 地址去重 | 修改收货地址前查询是否已存在相同地址 |
| 多明细售后 | `order_detail_ids` 用 `&` 分隔，逐个处理 |
| 省市区级联 | Province → City → District 三级联动 |

---

## API 接口文档

### 认证接口

| 方法 | 路径 | 说明 | 认证 |
|------|------|------|------|
| POST | `/api/v1/auth/register` | 注册新用户 | 否 |
| POST | `/api/v1/auth/login` | 登录获取 JWT | 否 |
| POST | `/api/v1/auth/refresh` | 刷新 access_token | refresh_token |
| GET | `/api/v1/auth/me` | 获取当前用户信息 | Bearer |

**注册请求：**
```json
POST /api/v1/auth/register
{
  "username": "testuser",
  "password": "123456",
  "email": "test@example.com"  // 可选
}
```

**注册响应：**
```json
{
  "id": 1,
  "username": "testuser",
  "user_id": "u1a2b3c4d5e6f7g8h",
  "email": "test@example.com",
  "is_active": true
}
```

**登录请求：**
```json
POST /api/v1/auth/login
{
  "username": "testuser",
  "password": "123456"
}
```

**登录响应：**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "refresh_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer"
}
```

### 对话接口

| 方法 | 路径 | 说明 | 认证 |
|------|------|------|------|
| POST | `/api/v1/chat` | 同步对话 | Bearer |
| POST | `/api/v1/chat/stream` | SSE 流式对话 | Bearer |
| GET | `/api/v1/chat/history` | 获取对话历史 | Bearer |
| DELETE | `/api/v1/chat/history` | 清空对话历史 | Bearer |

**对话请求：**
```json
POST /api/v1/chat
Authorization: Bearer <access_token>
{
  "message": "查询我的订单",
  "history": []  // 可选，Redis 已管理历史
}
```

**对话响应：**
```json
{
  "reply": "您有以下订单：\n[已发货] 订单ORD001：iPhone 15×1"
}
```

**SSE 流式响应格式：**
```
data: {"type": "token", "text": "您有以"}
data: {"type": "token", "text": "下订单："}
data: {"type": "end", "reply": "您有以下订单：\n[已发货] 订单ORD001：iPhone 15×1"}
```

### 地区接口

| 方法 | 路径 | 说明 | 认证 |
|------|------|------|------|
| GET | `/api/v1/regions/provinces` | 获取所有省份 | Bearer |
| GET | `/api/v1/regions/cities?province=广东省` | 获取城市 | Bearer |
| GET | `/api/v1/regions/districts?province=广东省&city=深圳市` | 获取区县 | Bearer |

### 健康检查

| 方法 | 路径 | 说明 | 认证 |
|------|------|------|------|
| GET | `/api/health` | 系统健康状态 | 否 |

---

## 前端说明

前端为独立项目，位于 `rasa_ecs_0319/frontend/`。

### 页面路由

| 路径 | 组件 | 说明 |
|------|------|------|
| `/login` | LoginView | 登录页 |
| `/register` | RegisterView | 注册页 |
| `/` | HomeView | 商品展示首页（需登录） |
| `/orders` | OrdersView | 我的订单（需登录） |

### 核心组件

| 组件 | 功能 |
|------|------|
| `ChatWidget` | 右下角浮动客服按钮 + 可展开聊天面板 |
| `HomeView` | 电商首页：分类导航、商品展示、搜索筛选 |
| `OrdersView` | 订单页面 |
| `LoginView` | 登录页（左右分栏布局） |
| `RegisterView` | 注册页 |

### 状态管理

**auth store (Pinia)：**
- `token` / `refreshToken` — JWT 令牌
- `username` / `userId` — 用户信息
- `login()` / `register()` / `logout()` — 认证操作

**chat store (Pinia)：**
- `messages: ChatMessage[]` — 对话消息列表
- `isStreaming: boolean` — 流式传输状态
- `sendMessage(content)` — 发送消息（自动 SSE 流式）
- `clearMessages()` — 清空消息

### SSE 流式实现

```typescript
// api/chat.ts
export async function* streamMessageApi(message, history, token) {
  const res = await fetch('/api/v1/chat/stream', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ message, history }),
  })
  const reader = res.body.getReader()
  // 逐行解析 data: {...} 事件
  // yield { type: 'token', text: '...' }
  // yield { type: 'end', reply: '...' }
}
```

---

## 配置说明

所有配置通过环境变量管理，定义在 `config.py` 中：

| 配置项 | 环境变量 | 默认值 | 说明 |
|--------|----------|--------|------|
| LLM_API_KEY | `API_KEY` | — | DashScope API Key |
| LLM_MODEL | `LLM_MODEL` | `qwen-max` | LLM 模型名 |
| LLM_BASE_URL | `Base_Url` | DashScope | LLM 接口地址 |
| MYSQL_HOST | `MYSQL_HOST` | `127.0.0.1` | MySQL 主机 |
| MYSQL_PORT | `MYSQL_PORT` | `3306` | MySQL 端口 |
| MYSQL_DATABASE | `MYSQL_DATABASE` | `ecs` | 数据库名 |
| NEO4J_URI | `NEO4J_URI` | `neo4j://127.0.0.1` | Neo4j 地址 |
| NEO4J_DATABASE | `NEO4J_DATABASE` | `shopping` | 图数据库名 |
| REDIS_URL | `REDIS_URL` | `redis://127.0.0.1:6379/0` | Redis 地址 |
| REDIS_SESSION_TTL | `REDIS_SESSION_TTL` | `3600` | 会话过期时间（秒） |
| REDIS_HISTORY_MAX | `REDIS_HISTORY_MAX` | `50` | 最大历史消息数 |
| REDIS_RATE_LIMIT | `REDIS_RATE_LIMIT` | `30` | 每分钟请求限制 |
| JWT_SECRET | `JWT_SECRET` | — | JWT 签名密钥 |
| JWT_ACCESS_EXPIRE_MINUTES | `JWT_ACCESS_EXPIRE_MINUTES` | `30` | access_token 有效期 |
| JWT_REFRESH_EXPIRE_DAYS | `JWT_REFRESH_EXPIRE_DAYS` | `7` | refresh_token 有效期 |
| API_HOST | `API_HOST` | `0.0.0.0` | 监听地址 |
| API_PORT | `API_PORT` | `8000` | 监听端口 |
| CORS_ORIGINS | `CORS_ORIGINS` | `*` | 允许的跨域来源 |

---

## 数据层说明

### MySQL (ecs 数据库)

14 张业务表，定义在 `actions/db_table_class.py`：

| 领域 | 表名 | 说明 |
|------|------|------|
| 用户 | `user_info` | 用户账户 |
| 用户 | `receive_info` | 收货地址 |
| 商品 | `sku_info` | 商品 SKU |
| 商品 | `product_category` | 商品类目 |
| 订单 | `order_info` | 订单主表 |
| 订单 | `order_detail` | 订单明细 |
| 订单 | `order_status` | 订单状态（含 status_code） |
| 物流 | `logistics` | 物流记录 |
| 物流 | `logistics_company` | 快递公司 |
| 物流 | `logistics_complaint` | 投诉原因 |
| 物流 | `logistics_complaints_record` | 投诉记录 |
| 售后 | `postsale` | 售后记录 |
| 售后 | `postsale_status` | 售后状态 |
| 售后 | `postsale_reason` | 售后原因 |
| 关联 | `order_logistics` | 订单-物流关联 |
| 关联 | `postsale_logistics` | 售后-物流关联 |
| 地区 | `region` | 省市区三级数据 |

### Neo4j (shopping 数据库)

商品知识图谱，节点和关系：

```
(SKU)-[:BELONG]->(SPU)-[:BELONG]->(Category3)-[:BELONG]->(Category2)-[:BELONG]->(Category1)
(SPU)-[:BELONG]->(Trademark)
(SKU)-[:HAVE]->(Attr)
(User)-[:VIEW {view_time}]->(SKU)
```

| 节点类型 | 向量索引 | 全文索引 |
|----------|----------|----------|
| Category1 | `category1_vector` | `category1_fulltext` |
| Category2 | `category2_vector` | `category2_fulltext` |
| Category3 | `category3_vector` | `category3_fulltext` |
| Trademark | `trademark_vector` | `trademark_fulltext` |
| SPU | `spu_vector` | `spu_fulltext` |
| SKU | `sku_vector` | `sku_fulltext` |
| Attr | `attr_vector` | `attr_fulltext` |

### Redis 键模式

| 键模式 | 类型 | TTL | 说明 |
|--------|------|-----|------|
| `session:{user_id}:messages` | List | 3600s | 对话历史（最新在前） |
| `ratelimit:{ip}` | String | 60s | 速率限制计数器 |
| `blacklist:{jti}` | String | token 过期时间 | JWT 黑名单（注销用） |

---

## 与旧版对比

| 维度 | 旧版 (langchain_cs) | 新版 (langgraph_cs) |
|------|---------------------|---------------------|
| **架构** | 单 Agent + 3 工具 | Supervisor + 6 子智能体 |
| **框架** | LangChain create_agent | LangGraph StateGraph |
| **前端** | 原生 HTML/JS/CSS | Vue 3 + TypeScript + Vite |
| **认证** | 静态 Bearer Token | JWT (注册/登录/刷新) |
| **会话存储** | 前端请求体携带历史 | Redis 服务端管理 |
| **限流** | 无 | Redis 滑动窗口 |
| **路由** | LLM 自行判断工具 | Supervisor 结构化输出路由 |
| **多轮对话** | 单次工具调用 | 子智能体循环 + 跨域路由 |
| **ORM** | 复用 actions/db_table_class.py | 复用 actions/db_table_class.py |
| **GraphRAG** | 复用 ecommerce_graph_rag.py | 薄封装复用 |
| **HybridRAG** | 复用 hybrid_rag.py | 薄封装复用 |
