# New Assistant 电商智能客服系统 — 搭建实施计划

## 项目目标

将 `E:\PycharmProjects\code0114\new_assistant\` 的完整电商智能客服系统复制到工作区，使用 **MiMo 模型** 替代 DashScope，用 **Docker 容器** 运行 MySQL 和 Redis，完成环境搭建并验证运行。

## 当前状态

- 源项目完整位于 `/mnt/e/PycharmProjects/code0114/new_assistant/`
- 目标位置：`/mnt/e/hermes_code_workspace/new_assistant/`
- Docker Desktop 已安装在 Windows（`C:\Program Files\Docker`），但 WSL2 内未连接
- WSL 发行版：Ubuntu 24.04.4 LTS (Noble Numbat)
- Ollama 运行在 Windows（bge-m3 embedding 模型），WSL 通过 `http://172.22.80.1:11434` 访问
- MySQL 8.0 + Redis 运行中（端口 3306/6379），将改为 Docker 容器
- conda 环境 `new_assistant` 已创建（Python 3.11.15）

## LLM 配置变更

| 项目 | 原始值 | 新值 |
|------|--------|------|
| Provider | DashScope（阿里通义） | MiMo（小米） |
| Model | qwen-max / qwen-plus | mimo-v2.5-pro |
| Base URL | dashscope.aliyuncs.com | https://token-plan-cn.xiaomimimo.com/v1 |
| API Key | sk-*** | tp-cf1a50lgswg37l7viefuyk79hcda8r74ix0qgwnctbnhk3bn |

代码中使用 OpenAI 兼容接口（ChatOpenAI），只需修改 .env 中的 Base_Url / Api_Key / LLM_MODEL 即可，**无需改动 Python 代码**。

## 数据库配置变更

| 服务 | 原始方式 | 新方式 |
|------|----------|--------|
| MySQL | Windows 本地安装 | Docker 容器 `mysql8-assistant` |
| Redis | Windows 本地安装 | Docker 容器 `redis-assistant` |
| 端口 | 3306 / 6379 | 3307 / 6380（避免冲突） |
| Neo4j | Windows 本地安装 | Docker 容器 `neo4j-assistant` |

## 实施步骤

### 阶段 0：安装 Docker（WSL 内）
1. 在 WSL 内安装 Docker Engine（不依赖 Docker Desktop）
   ```bash
   sudo apt-get update
   sudo apt-get install -y docker.io docker-compose-plugin
   sudo systemctl start docker
   sudo systemctl enable docker
   sudo usermod -aG docker $USER
   ```
2. 验证 `docker --version` 和 `docker compose version`

### 阶段 1：复制项目文件
1. 使用 rsync 复制源项目到目标位置（排除缓存）
   ```bash
   rsync -av --exclude='__pycache__' --exclude='*.pyc' \
     /mnt/e/PycharmProjects/code0114/new_assistant/ \
     /mnt/e/hermes_code_workspace/new_assistant/
   ```
2. 验证文件完整性：对比文件数量

### 阶段 2：Docker 容器化数据库
1. 检查端口占用（避免冲突）：
   ```bash
   sudo lsof -i :3307 -i :6380 -i :7474 -i :7687
   ```
2. 创建 `docker-compose.yml`：
   ```yaml
   services:
     mysql:
       image: mysql:8.0
       container_name: mysql8-assistant
       environment:
         MYSQL_ROOT_PASSWORD: "123456"
         MYSQL_DATABASE: ecs
         MYSQL_CHARSET: utf8mb4
       ports:
         - "3307:3306"
       volumes:
         - mysql_data:/var/lib/mysql
       command: --character-set-server=utf8mb4 --collation-server=utf8mb4_unicode_ci
       healthcheck:
         test: ["CMD", "mysqladmin", "ping", "-h", "localhost"]
         interval: 10s
         timeout: 5s
         retries: 5

     redis:
       image: redis:7-alpine
       container_name: redis-assistant
       ports:
         - "6380:6379"
       volumes:
         - redis_data:/data
       healthcheck:
         test: ["CMD", "redis-cli", "ping"]
         interval: 10s
         timeout: 5s
         retries: 5

     neo4j:
       image: neo4j:5-community
       container_name: neo4j-assistant
       environment:
         NEO4J_AUTH: neo4j/12345678
       ports:
         - "7474:7474"  # Web UI
         - "7687:7687"  # Bolt protocol
       volumes:
         - neo4j_data:/data
         - neo4j_logs:/logs
       healthcheck:
         test: ["CMD", "neo4j", "status"]
         interval: 10s
         timeout: 5s
         retries: 5

   volumes:
     mysql_data:
     redis_data:
     neo4j_data:
     neo4j_logs:
   ```
3. 启动容器：`docker compose up -d`
4. 等待所有服务健康就绪：
   ```bash
   docker compose ps  # 检查 STATUS 列显示 healthy
   ```
5. 验证数据库连接：
   ```bash
   # MySQL
   docker exec mysql8-assistant mysql -uroot -p123456 -e "SHOW DATABASES;"
   
   # Redis
   docker exec redis-assistant redis-cli ping
   
   # Neo4j (需要等待几秒)
   curl -u neo4j:12345678 http://localhost:7474/db/system/
   ```

### 阶段 3：配置 .env
1. 复制 `.env.example` → `.env`（如存在），或手动创建
2. 关键配置项：
   ```env
   # LLM - MiMo
   Base_Url=https://token-plan-cn.xiaomimimo.com/v1
   Api_Key=tp-cf1a50lgswg37l7viefuyk79hcda8r74ix0qgwnctbnhk3bn
   LLM_MODEL=mimo-v2.5-pro
   SUPERVISOR_MODEL=mimo-v2.5-pro

   # MySQL - Docker
   MYSQL_HOST=127.0.0.1
   MYSQL_PORT=3307
   MYSQL_USER=root
   MYSQL_PASSWORD=123456
   MYSQL_DATABASE=ecs

   # Redis - Docker
   REDIS_URL=redis://127.0.0.1:6380/0

   # Ollama Embedding (WSL → Windows)
   OLLAMA_BASE_URL=http://172.22.80.1:11434
   OLLAMA_EMBED_MODEL=bge-m3:latest

   # Neo4j - Docker
   NEO4J_URI=bolt://127.0.0.1:7687
   NEO4J_USER=neo4j
   NEO4J_PASSWORD=12345678
   ```

### 阶段 4：Python 环境
1. 创建 conda 环境：
   ```bash
   source ~/miniconda3/etc/profile.d/conda.sh
   conda create -n new_assistant python=3.11 -y
   conda activate new_assistant
   ```
2. 安装依赖：
   ```bash
   pip install langchain langchain-openai langchain-community langgraph
   pip install fastapi uvicorn[standard] sqlalchemy[asyncio] aiomysql
   pip install redis python-dotenv python-multipart passlib[bcrypt]
   pip install python-jose[cryptography] pymysql faiss-cpu
   pip install pandas openpyxl python-docx neo4j
   ```

### 阶段 4.5：使用 Claude Code 编写代码
在 conda 环境中使用 Claude Code 进行代码编写：
```bash
# 激活环境
source ~/miniconda3/etc/profile.d/conda.sh && conda activate new_assistant

# 进入项目目录
cd /mnt/e/hermes_code_workspace/new_assistant

# 使用 Claude Code 编写代码（print 模式）
/mnt/e/Node_js_install/node_global/claude -p "你的任务描述" --max-turns 10

# 或使用交互模式（tmux）
tmux new-session -d -s claude-work -x 140 -y 40
tmux send-keys -t claude-work 'cd /mnt/e/hermes_code_workspace/new_assistant && /mnt/e/Node_js_install/node_global/claude' Enter
```

**Claude Code 工作流程：**
- Claude Code 负责编码（通过 `claude -p` 委派任务）
- 你（用户）负责代码审查和最终测试
- 使用 `--max-turns` 防止无限循环
- 使用 `--allowedTools` 限制工具权限

### 阶段 5：数据初始化
1. 检查 esc.sql 文件是否存在：
   ```bash
   ls -la /mnt/e/hermes_code_workspace/new_assistant/esc.sql
   ```
2. 使用 esc.sql 导入 MySQL 数据库：
   ```bash
   # 方法 1：通过 Docker 容器导入
   docker exec -i mysql8-assistant mysql -uroot -p123456 ecs < /mnt/e/hermes_code_workspace/new_assistant/esc.sql
   
   # 方法 2：进入容器后导入
   docker exec -it mysql8-assistant bash
   mysql -uroot -p123456 ecs
   source /path/to/esc.sql
   ```
3. 验证 MySQL 中有表和数据：
   ```bash
   docker exec mysql8-assistant mysql -uroot -p123456 -e "USE ecs; SHOW TABLES;"
   ```

### 阶段 5.5：从 MySQL 迁移数据到 Neo4j
1. 检查项目中是否有 Neo4j 初始化脚本：
   ```bash
   ls -la /mnt/e/hermes_code_workspace/new_assistant/*neo4j* /mnt/e/hermes_code_workspace/new_assistant/*graph* 2>/dev/null
   ```
2. 使用 Python 脚本从 MySQL 读取数据并导入 Neo4j：
   ```bash
   source ~/miniconda3/etc/profile.d/conda.sh && conda activate new_assistant
   
   # 运行 Neo4j 初始化脚本（如存在）
   python init_neo4j.py
   ```
3. 如无现成脚本，使用 Claude Code 创建迁移脚本：
   ```bash
   /mnt/e/Node_js_install/node_global/claude -p "创建一个 Python 脚本，从 MySQL ecs 数据库读取产品、分类、订单等数据，导入到 Neo4j 图数据库，建立商品-分类、用户-订单、订单-商品等关系" --max-turns 15
   ```
4. 验证 Neo4j 数据：
   ```bash
   # 通过 Neo4j Shell 验证
   docker exec neo4j-assistant cypher-shell -u neo4j -p 12345678 "MATCH (n) RETURN labels(n), count(n) LIMIT 10;"
   
   # 或通过 HTTP API
   curl -u neo4j:12345678 -X POST http://localhost:7474/db/neo4j/tx/commit \
     -H "Content-Type: application/json" \
     -d '{"statements":[{"statement":"MATCH (n) RETURN labels(n), count(n) LIMIT 10"}]}'
   ```

### 阶段 6：启动后端
1. 激活 conda 环境并进入目录：
   ```bash
   source ~/miniconda3/etc/profile.d/conda.sh && conda activate new_assistant
   cd /mnt/e/hermes_code_workspace/new_assistant/langgraph_cs/
   ```
2. 启动后端服务：
   ```bash
   python main.py
   # 或
   uvicorn langgraph_cs.main:app --host 0.0.0.0 --port 8000 --reload
   ```
3. 验证 http://127.0.0.1:8000/docs 可访问

### 阶段 7：启动前端
1. 进入 `frontend/customer-service-assistant/`
2. `npm install && npm run dev`
3. 验证 http://127.0.0.1:5173 可访问

### 阶段 8：端到端测试
1. 注册测试用户：POST /api/auth/register
2. 登录获取 JWT token
3. 发送聊天消息：POST /api/chat/send
4. 验证 AI 响应正常

## 文件变更清单

| 操作 | 文件 |
|------|------|
| 新建 | `docker-compose.yml` |
| 新建 | `.env`（基于配置创建） |
| 修改 | `langgraph_cs/config.py`（如有需要适配 MiMo） |
| 不变 | 所有 Python 源代码（使用 OpenAI 兼容接口） |
| 不变 | `frontend/customer-service-assistant/` |

## 风险与应对

| 风险 | 应对 |
|------|------|
| MiMo API 不兼容 OpenAI 格式 | 代码用 ChatOpenAI，MiMo 声称兼容，如失败改用 langchain-openai 的自定义配置 |
| Docker 在 WSL 中启动失败 | 改用 Docker Desktop WSL 集成（需在 Windows Docker Desktop 设置中开启） |
| Ollama Embedding 连接失败 | 检查 Windows 防火墙是否放行 11434 端口 |
| conda 环境依赖冲突 | 使用 `pip install --no-deps` 逐个安装并解决 |
| 端口 3307/6380/7474/7687 被占用 | 修改 docker-compose.yml 中的端口映射 |
| Neo4j APOC 插件不可用 | neo4j:5-community 不含 APOC，如需图算法可改用 neo4j:5-enterprise 或手动安装 |
| Docker 需要 sudo 权限 | 运行 `sudo usermod -aG docker $USER` 后重新登录 |
| esc.sql 文件不存在 | 检查源项目 `/mnt/e/PycharmProjects/code0114/new_assistant/esc.sql` |
| esc.sql 导入失败 | 检查 SQL 语法兼容性，可能需要调整 MySQL 版本或字符集 |
| Neo4j 初始化脚本不存在 | 使用 Claude Code 创建迁移脚本 |
| MySQL 到 Neo4j 数据映射错误 | 检查数据类型和关系映射，确保图结构正确 |
| Neo4j Cypher 语法错误 | 参考 Neo4j 官方文档，使用 APOC 库辅助数据导入 |

## 验证标准

### 环境验证
- [ ] Docker 安装成功：`docker --version` 和 `docker compose version`
- [ ] conda 环境可用：`conda activate new_assistant && python --version`

### 数据库验证
- [ ] `docker ps` 显示 mysql8-assistant、redis-assistant 和 neo4j-assistant 运行中（STATUS 为 healthy）
- [ ] MySQL 连接正常：`docker exec mysql8-assistant mysql -uroot -p123456 -e "SHOW DATABASES;"`
- [ ] MySQL 数据导入成功：`docker exec mysql8-assistant mysql -uroot -p123456 -e "USE ecs; SHOW TABLES;"`
- [ ] Redis 连接正常：`docker exec redis-assistant redis-cli ping` 返回 PONG
- [ ] Neo4j Web UI http://127.0.0.1:7474 可访问
- [ ] Neo4j 数据导入成功：`docker exec neo4j-assistant cypher-shell -u neo4j -p 12345678 "MATCH (n) RETURN labels(n), count(n) LIMIT 10;"`

### 应用验证
- [ ] .env 文件配置正确（LLM、数据库连接信息）
- [ ] `curl http://127.0.0.1:8000/docs` 返回 Swagger 页面
- [ ] 前端 http://127.0.0.1:5173 加载正常
- [ ] 发送聊天消息能收到 MiMo 模型的 AI 回复
