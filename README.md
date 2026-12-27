# SmartVoyage · 智慧旅行多 Agent 助手

基于 **A2A + MCP** 的多 Agent 旅行助手：主 Agent 负责意图识别、任务规划与结果汇总，调度天气、票务、行程 3 个子 Agent；子 Agent 再通过 MCP 工具查询 MySQL / Milvus，并通过 FastAPI 提供网页和流式接口。

> **项目性质：** 本项目为课程实训/学习项目，重点用于演示 A2A、MCP、多 Agent 协作、RAG 与多轮记忆。票务、租车、演唱会、保险和天气（数据库模式）使用本地 MySQL 演示数据，预订为模拟操作，不接入真实 12306、航司或支付系统。

## 项目解决什么问题

旅行计划通常需要同时完成查天气、查火车票/机票、查演唱会、租车、看旅游团和了解保险。用户需要在多个 App 之间切换，还要自己把零散信息拼成完整行程；普通聊天模型能回答通用问题，但无法直接查询本地的票务、天气和行程数据。

SmartVoyage 把用户的自然语言请求转换为一条可执行的任务链：

1. 主 Agent 识别用户意图，判断应该交给天气、票务还是行程子 Agent；
2. 主 Agent 通过 A2A 协议向对应子 Agent 发起任务；
3. 子 Agent 使用 MCP 工具完成查询或预订；
4. 工具访问 MySQL 业务表与 Milvus 向量库，返回结构化结果；
5. 主 Agent 汇总工具结果，生成最终中文回复。

项目同时实现短期对话记忆、用户偏好、当前任务上下文、SSE 流式输出和网页前端，适合作为 AI Agent / RAG 应用开发的学习和演示项目。

## 主要功能

| 模块 | 功能 | 实现说明 |
| --- | --- | --- |
| 主 Agent | 意图识别、任务规划、结果汇总 | LangChain + OpenAI 兼容接口；支持 Planning/ReAct 模式 |
| A2A 子 Agent | 天气、票务、行程 3 个独立 Agent | 基于 `python-a2a` 的 AgentCard / AgentSkill / A2AServer |
| MCP 工具服务 | 3 个 MCP 服务，共 13 个工具 | 天气 1 个、票务 6 个（查询/预订各 3 个）、行程 6 个（查询/预订各 3 个） |
| 天气查询 | 按城市和日期查询天气 | 支持和风天气 API，或读取本地 MySQL `weather_data` 表 |
| 票务服务 | 火车票、机票、演唱会票查询与预订 | 查询本地 MySQL 演示数据；预订为模拟返回 |
| 行程服务 | 租车、旅游团、保险查询与预订 | 租车/保险读 MySQL；旅游团查询使用 Milvus RAG |
| 对话记忆 | 短期消息、用户偏好、任务上下文 | `memory.py` 管理，持久化到 MySQL |
| Web / API | 聊天、流式聊天、记忆管理、Agent 列表 | FastAPI + 原生 HTML/CSS/JS 前端 |
| 一键启动 | 一次启动 3 个 MCP 服务、3 个 A2A 子 Agent 和 Web API | `start_all.py`，共 7 个进程 |
| 测试 | MCP 服务、A2A 子 Agent 与工具函数的测试脚本 | `tests/` 目录，部分集成测试需先启动数据库或服务 |

## 系统架构

```mermaid
flowchart LR
    U[浏览器 / curl] --> API[FastAPI<br/>api_server.py:8080]
    API --> C[ChatService<br/>意图识别·Planning/ReAct·结果汇总]

    C -->|A2A| W[WeatherQueryAssistant<br/>:5005]
    C -->|A2A| T[TicketAssistant<br/>:5006]
    C -->|A2A| R[TripAssistant<br/>:5007]

    W -->|MCP| MW[WeatherTools<br/>:8002]
    T -->|MCP| MT[TicketTools<br/>:8001]
    R -->|MCP| MR[TripTools<br/>:8003]

    MW -->|api 模式| QW[和风天气 API]
    MW -->|database 模式| DB[(MySQL<br/>travel_rag)]
    MT --> DB
    MR --> DB
    MR --> MV[(Milvus<br/>tour_groups)]

    C --> MEM[ConversationMemory]
    MEM --> DB
```

**技术选型：**

- **A2A** 用于主 Agent 与领域子 Agent 之间的任务委派，每个子 Agent 有独立的 AgentCard、技能描述和服务端口；
- **MCP** 用于把天气、票务、行程能力封装成工具，让子 Agent 通过统一协议发现和调用；
- **MySQL** 保存业务数据与对话记忆，**Milvus** 保存旅游团向量用于 RAG 检索；
- **SSE** 用于把模型回复逐段推送到前端。

## 技术栈

| 类别 | 技术 |
| --- | --- |
| 语言 | Python 3.10+ |
| Web 服务 | FastAPI、Uvicorn、SSE |
| Agent 框架 | LangChain、python-a2a（A2A） |
| 工具协议 | MCP（FastMCP，HTTP） |
| 大模型 | 通义千问 / OpenAI 兼容接口（默认模型名 `qwen4-max`） |
| Embedding / RAG | DashScope `text-embedding-v3`、Milvus |
| 数据存储 | MySQL 8.x、Milvus 2.x |
| 外部数据 | 和风天气 API |
| 前端 | HTML / CSS / JavaScript（`static/index.html`） |
| 工程化 | python-dotenv、unittest、日志文件 |

## 项目结构

```text
SmartVoyage/
├── api_server.py                 # FastAPI 入口，聊天/流式/记忆/Agent 接口
├── chat_service.py               # 主 Agent：意图识别、Planning/ReAct、A2A 调度
├── memory.py                     # 短期记忆、用户偏好、任务上下文持久化
├── main_prompts.py               # 意图识别、规划、ReAct、总结等 Prompt
├── config.py                     # 模型、MySQL、Milvus、天气等配置
├── create_logger.py              # 日志初始化
├── start_all.py                  # 一键启动 7 个进程
├── hefeng_api.py                 # 和风天气接口封装
├── test.py                       # 和风天气 3 天预报冒烟测试
├── a2a_server/
│   ├── weather_server.py         # 天气子 Agent（5005）
│   ├── ticket_server.py          # 票务子 Agent（5006）
│   └── trip_server.py            # 行程子 Agent（5007）
├── mcp_server/
│   ├── mcp_weather_server.py     # 天气 MCP 工具服务（8002）
│   ├── mcp_ticket_server.py      # 票务 MCP 工具服务（8001）
│   └── mcp_trip_server.py        # 行程 MCP 工具服务（8003）
├── sql/
│   ├── create_all_tables.sql     # 创建 travel_rag 库和全部业务表
│   ├── insert_may01_data.sql     # 插入 2027-05-01 演示数据
│   └── init_tour_group_rag.py    # 初始化旅游团 Milvus 向量集合
├── static/index.html             # 聊天网页
├── tests/                        # MCP / A2A 测试脚本
├── utils/                        # 日期序列化、天气爬虫等
├── requirements.txt
├── .env.example
└── LICENSE
```

> 代码中存在 `from SmartVoyage.config import Config` 这类导入，因此克隆后的项目目录名建议保持为 **`SmartVoyage`**。如果仓库改名或放到其他目录，需要同步修改相关导入。

## 安装方法

### 1. 环境要求

- Python 3.10 及以上（开发环境使用 Python 3.12）
- MySQL 8.x，创建数据库 `travel_rag`
- Milvus 2.x（Standalone 即可），默认 `19530` 端口
- 通义千问 / DashScope API Key（用于大模型和 `text-embedding-v3`）
- 和风天气 API Key 与 API Host（使用 `WEATHER_SOURCE=api` 时需要）
- Windows 10/11 或 Linux；Windows 下可直接使用 PowerShell

### 2. 获取代码并安装依赖

```powershell
git clone https://github.com/wuwuwalnut/SmartVoyage.git SmartVoyage
cd SmartVoyage

python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
# macOS / Linux
# source .venv/bin/activate

pip install -r requirements.txt
```

> `requirements.txt` 中包含 `mysqlclient`。Windows 下如果安装失败，可以先删除该行；项目实际使用的是 `mysql-connector-python`。

### 3. 配置环境变量

```powershell
# Windows PowerShell
Copy-Item .env.example .env
# 或
# cp .env.example .env
```

编辑 `.env`：

```dotenv
DASHSCOPE_API_KEY=你的 DashScope Key

MYSQL_HOST=localhost
MYSQL_USER=root
MYSQL_PASSWORD=你的 MySQL 密码
MYSQL_DATABASE=travel_rag

MILVUS_HOST=localhost
MILVUS_PORT=19530

WEATHER_SOURCE=api
QWEATHER_API_KEY=你的和风天气 Key
QWEATHER_API_HOST=你的和风天气 API 主机
```

`config.py` 和 `start_all.py` 都会加载项目根目录下的 `.env`。如果使用 `WEATHER_SOURCE=database`，天气从 MySQL `weather_data` 表读取；使用 `api` 时调用和风天气 API。

如需切换到其他 OpenAI 兼容模型，可在 `.env` 中设置 `LLM_BASE_URL` 和 `LLM_MODEL`；不设置时使用 `config.py` 中的默认值。`QWEATHER_API_HOST` 只填主机名，不要带 `https://`。

> 真实密钥不要写入代码或提交到 Git。`.env` 已被 `.gitignore` 忽略。

### 4. 初始化 MySQL

使用 MySQL 客户端依次执行：

```sql
sql/create_all_tables.sql
sql/insert_may01_data.sql
```

也可以使用命令行（请先确认本机有 `mysql` 客户端）：

```powershell
mysql -u root -p < sql/create_all_tables.sql
mysql -u root -p < sql/insert_may01_data.sql
```

> `create_all_tables.sql` 包含 `DROP DATABASE IF EXISTS travel_rag`，会清空同名数据库，请先确认没有需要保留的数据。

### 5. 初始化 Milvus 中的旅游团向量

确保 Milvus 已启动并监听 `19530`，然后执行一次：

```powershell
python sql/init_tour_group_rag.py
```

脚本会调用 DashScope 生成向量，并在 Milvus 中创建/重建 `tour_groups` 集合。需要 `DASHSCOPE_API_KEY` 可用。

### 6. 准备天气数据（可选）

- 使用 `WEATHER_SOURCE=api`：不需要本地天气数据，直接调用和风天气；
- 使用 `WEATHER_SOURCE=database`：可运行天气更新脚本：

```powershell
python utils/spider_weather.py
```

该脚本会立即更新一次天气数据，然后启动定时更新任务，需要保持运行。演示数据中已包含部分城市天气。

## 使用方法

### 一键启动

```powershell
cd SmartVoyage
python start_all.py
```

脚本会按顺序启动：

1. 3 个 MCP 工具服务：`8001` / `8002` / `8003`
2. 3 个 A2A 子 Agent：`5005` / `5006` / `5007`
3. FastAPI Web 服务：`8080`

启动完成后访问：

```text
http://127.0.0.1:8080
```

按 `Ctrl+C` 可以停止全部子进程。启动脚本会自动设置 `PYTHONPATH`，并加载 `.env`。

### 手动启动

如果希望单独调试某个服务，在 PowerShell 中先设置：

```powershell
$env:PYTHONPATH = ".;.."
$env:PYTHONUTF8 = "1"
```

然后按顺序启动：

```powershell
python mcp_server/mcp_ticket_server.py
python mcp_server/mcp_weather_server.py
python mcp_server/mcp_trip_server.py
python a2a_server/weather_server.py
python a2a_server/ticket_server.py
python a2a_server/trip_server.py
python api_server.py
```

| 服务 | 端口 | 说明 |
| --- | ---: | --- |
| 票务 MCP | 8001 | 火车票、机票、演唱会票查询/预订 |
| 天气 MCP | 8002 | 天气查询 |
| 行程 MCP | 8003 | 租车、旅游团、保险查询/预订 |
| 天气 A2A Agent | 5005 | 天气子 Agent |
| 票务 A2A Agent | 5006 | 票务子 Agent |
| 行程 A2A Agent | 5007 | 行程子 Agent |
| FastAPI | 8080 | 网页与后端接口 |

## 输入输出示例

### 示例一：查询火车票

输入：

```text
帮我查询 2027 年 5 月 1 日北京到成都的火车票
```

示例输出（由模型组织，具体措辞和排序可能不同）：

```text
2027 年 5 月 1 日北京到成都的高铁/动车包括：
- G351，06:30-14:45，二等座 ¥796，余票 128 张
- G349，08:00-16:20，二等座 ¥796，余票 67 张
- G89，10:15-18:30，二等座 ¥796，余票 203 张
- D19，20:30-次日 08:10，二等座 ¥623，余票 445 张
```

### 示例二：模拟预订

输入：

```text
帮我预订 2027 年 5 月 1 日 G351 二等座 1 张
```

示例输出：

```text
恭喜，火车票预定成功！日期：2027-05-01，车次：G351，座位：二等座，数量：1张。
```

> 预订工具返回模拟成功信息，不扣减库存、不发起支付。

### 示例三：调用 HTTP 接口

```bash
curl -X POST http://127.0.0.1:8080/api/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"帮我查询 2027 年 5 月 1 日北京到成都的火车票"}'
```

响应格式：

```json
{
  "status": "success",
  "message": "2027 年 5 月 1 日北京到成都的高铁/动车包括：..."
}
```

流式接口：

```bash
curl -N -X POST http://127.0.0.1:8080/api/chat/stream \
  -H "Content-Type: application/json" \
  -d '{"message":"帮我查询 2027 年 5 月 1 日北京到成都的火车票"}'
```

返回 SSE：

```text
data: {"chunk": "2027"}
data: {"chunk": " 年 5 月 1 日"}
...
data: [DONE]
```

### 示例四：查询记忆状态

```bash
curl http://127.0.0.1:8080/api/memory
```

## API 接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/` | 返回聊天网页 |
| POST | `/api/chat` | 发送消息，返回完整回复 |
| POST | `/api/chat/stream` | 发送消息，SSE 流式返回 |
| GET | `/api/memory` | 查看当前记忆状态 |
| POST | `/api/memory/clear` | 清空记忆 |
| POST | `/api/memory/profile` | 更新用户偏好 |
| GET | `/api/agents` | 查看子 Agent 卡片信息 |
| GET | `/docs` | Swagger 接口文档 |

`/api/chat` 请求体：

```json
{
  "message": "帮我查询 2027 年 5 月 1 日北京到成都的火车票"
}
```

`/api/memory/profile` 请求体：

```json
{
  "profile": {
    "preferred_city": "成都",
    "budget": 3000
  }
}
```

## 测试

项目提供 `unittest` 风格的测试脚本。部分测试会连接数据库或已启动的 MCP / A2A 服务，运行前请先完成 MySQL 初始化并启动对应服务：

```powershell
python -m tests.test_mcp_servers
python -m tests.test_weather_server
python -m tests.test_ticket_server
python -m tests.test_trip_server
```

和风天气接口冒烟测试：

```powershell
python test.py
```

## 常见问题

**`ModuleNotFoundError: No module named 'SmartVoyage'`**

确认项目目录名为 `SmartVoyage`，并在 `SmartVoyage` 目录下执行命令；使用 `start_all.py` 时会自动设置 `PYTHONPATH`。手动启动时设置 `$env:PYTHONPATH = ".;.."`。

**MySQL 连接失败**

检查 `.env` 中的 `MYSQL_HOST`、`MYSQL_USER`、`MYSQL_PASSWORD`、`MYSQL_DATABASE`，确认 MySQL 已启动，且已执行建表和演示数据脚本。

**Milvus 连接失败**

确认 Milvus 已启动并监听 `19530`，检查 `.env` 中的 `MILVUS_HOST`、`MILVUS_PORT`，并确认已执行 `python sql/init_tour_group_rag.py`。

**天气查询无结果或返回 401/403**

检查 `QWEATHER_API_KEY`、`QWEATHER_API_HOST` 是否正确；如果使用本地数据，将 `WEATHER_SOURCE` 改为 `database`，并确认 `weather_data` 表中有对应城市和日期。

**端口被占用**

默认使用 `8001`、`8002`、`8003`、`5005`、`5006`、`5007`、`8080`。结束占用端口的旧进程后重新启动，或修改对应脚本端口。

**日志位置**

默认写入 `logs/app.log`，同时输出到控制台。

## 已知限制

- 本项目是课程实训/学习项目，不是生产系统；
- 票务、租车、演唱会、保险数据来自本地 MySQL 演示数据，订单为模拟操作，不接入真实交易系统；
- 没有用户登录、支付、订单持久化和权限控制；
- RAG 目前只用于旅游团信息的 Milvus 向量检索，不是通用文档知识库；
- 大模型和 Embedding 依赖外部 API，运行会产生调用费用；
- 天气 API 的可用日期范围取决于和风天气套餐；演示数据集中在 `2027-05-01`，查询其他日期可能没有结果。

## 安全提示

- 不要提交 `.env`、真实 API Key、数据库密码或包含密钥的日志；
- 如果曾经把旧版 `config.py`、`test.py` 或其他配置文件分享给他人，建议到 DashScope 与和风天气控制台重置旧 Key；
- 对外演示前，建议先用测试账号和测试数据验证。

## License

本项目使用 [MIT License](./LICENSE)。

## 作者

彭东阳  
邮箱：1246389301@qq.com

## 致谢

感谢课程实训中对 A2A、MCP 和多 Agent 架构的讲解。项目使用了 Python、FastAPI、LangChain、python-a2a、MCP / FastMCP、Milvus、MySQL 等开源项目。
