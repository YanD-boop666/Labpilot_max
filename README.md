# LabPilot 智实验

LabPilot 把实验指导书解析、任务导航、错误诊断、渐进提示和实验结果自测放进一个实验工作台。
后端是一个统一的 Python Agent Service（FastAPI），前端是 React + TypeScript + Vite 单页应用。
所有模型调用都发生在后端，浏览器只访问 `/api/v1`，不会接触 AI 密钥。

## 目录结构

```
.
├── backend/                 # FastAPI Agent Service
│   ├── app/
│   │   ├── main.py          # 路由：健康检查、Agent 接口、证据执行、（可选）托管前端 dist
│   │   ├── schemas/         # 请求/响应模型（agent.py / evidence.py）
│   │   └── services/
│   │       ├── agent.py     # 统一 Agent：模型调用 + 结构化校验 + 兜底
│   │       ├── store.py     # 过程留痕（SQLite，只存指纹不存代码正文）
│   │       ├── executor.py  # 受控执行学生代码，收集 stdout/产物证据
│   │       ├── experiment_assertions.py  # 验收断言库（来自指导书验收标准）
│   │       └── documents.py # PDF / DOCX / TXT / 图片解析
│   ├── tests/               # unittest + ASGI 请求测试（不访问真实供应商）
│   ├── run.py               # 单进程启动入口（任意目录可用）
│   ├── requirements.txt
│   └── .env.example         # 复制为 .env 后填写
├── frontend/                # React 前端
│   ├── src/
│   │   ├── api/agent.ts     # 唯一的后端调用出口
│   │   ├── components/      # DiagnosisCard / EvidencePanel
│   │   ├── data/mock.ts     # 内置演示实验（指导书文本、5 个步骤、示例代码）
│   │   ├── pages/           # 首页 / 新建实验 / 确认要求 / 工作台 / 学习分析
│   │   ├── state/demo.tsx   # 会话状态（localStorage）
│   │   └── utils/           # 会话派生、学习分析
│   ├── vite.config.ts       # 开发/预览端口 + /api 代理
│   └── .env.example
├── demo/                    # 比赛现场演示材料与讲解稿
├── docs/                    # 国赛备赛手册（方案目录、视频分镜、答辩问答、试点方案）
└── README.md
```

## 快速开始（推荐：一条命令跑整站）

需要 Python 3.11+、Node.js 20+、pnpm。

```powershell
# 1. 后端依赖（首次）
cd backend
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt

# 2. 前端依赖与构建（首次以及每次改前端后）
cd ..\frontend
pnpm install
pnpm build

# 3. 启动：后端同时托管 frontend/dist
cd ..\backend
Copy-Item .env.example .env    # 首次：填写 AI_BASE_URL / AI_API_KEY / 模型名
.venv\Scripts\python run.py
```

打开 `http://127.0.0.1:8000/` 就是完整应用（前端路由如 `/experiments/demo/workspace` 也已处理好回落），
同源访问没有 CORS 问题。`http://127.0.0.1:8000/docs` 是接口文档。

`run.py` 支持这些环境变量：

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `LABPILOT_HOST` | `127.0.0.1` | 监听地址；容器/局域网部署用 `0.0.0.0` |
| `LABPILOT_PORT` | `8000` | 监听端口 |
| `LABPILOT_RELOAD` | `0` | 设为 `1` 开启代码热重载（开发用） |

也可以继续用原来的方式启动，效果等价（必须在 `backend` 目录下执行）：

```powershell
.venv\Scripts\python -m uvicorn app.main:app --reload
```

## 本地一键启动（推荐，离线演示）

```powershell
.\prepare-offline.ps1     # 首次/换机：装依赖 + 构建 dist + 拉取离线模型
.\start.ps1               # 每次演示：起后端并自动打开浏览器
.\check-offline.ps1       # 上场前 10 分钟：7 项自检（含证据链路真实跑通）
```

`.ps1` 无法执行时先运行 `Set-ExecutionPolicy -Scope Process Bypass`。
离线模型走本机 Ollama（`AI_LOCAL_*` 配置见 `backend/.env.offline.example`），
不配本地模型时自动回落到云端或规则兜底，**验收判定标准不变**。
详见 [`docs/本地离线演示方案.md`](docs/本地离线演示方案.md)。

换电脑演示可用 Docker 还原同一应用环境（模型仍走宿主机 Ollama）：

```powershell
docker compose up -d --build
```

## 前后端分离开发

```powershell
# 终端 1：后端
cd backend
.venv\Scripts\python -m uvicorn app.main:app --reload

# 终端 2：前端开发服务器（带 HMR）
cd frontend
pnpm dev
```

打开 `http://127.0.0.1:5173/`。前端默认用同源 `/api/v1`，由 `vite.config.ts` 代理到
`http://127.0.0.1:8000`；后端换端口时用 `VITE_PROXY_TARGET` 覆盖代理目标，或用
`VITE_API_BASE_URL` 直接指定绝对地址（写进 `frontend/.env.local`，重启生效）。

只想看构建后的产物：`pnpm build` 后执行 `pnpm preview`，打开 `http://127.0.0.1:4173/`。

## 配置 AI 服务

在 `backend` 目录把 `.env.example` 复制成 `.env`（`.env` 已被 Git 忽略），填写 OpenAI 兼容的
Chat Completions 服务：

```env
AI_BASE_URL=https://api.example.com/v1
AI_API_KEY=在本机填写你的密钥
AI_TEXT_MODEL=qwen-plus
AI_VISION_MODEL=qwen-vl-plus
AI_TIMEOUT_SECONDS=25
```

未配置密钥、模型超时或返回内容不合法时，Agent 会返回结构化的本地兜底结果，
并以 `source: "fallback"` 标明来源，页面不会白屏。

其他配置：

| 变量 | 说明 |
| --- | --- |
| `AI_PROVIDER` | `auto`（本地优先，默认）/ `local` / `cloud`；本地失败自动降级到云端，再失败用规则兜底 |
| `AI_LOCAL_BASE_URL` 等 | 本地 Ollama 配置，见 `.env.offline.example`；模型服务需支持 OpenAI 兼容接口 |
| `LABPILOT_DEMO_MODE` | `1` 时对带 `LABPILOT_DEMO_V1` 标识的配套材料启用确定性结果（**国赛演示请保持 0**） |
| `CORS_ORIGINS` | 允许跨域的前端地址，逗号分隔；同源访问可留空，`localhost`/`127.0.0.1` 任意端口默认放行 |
| `FRONTEND_DIST_DIR` | 前端产物目录，默认 `../frontend/dist`（相对 backend） |

## 接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/v1` | 接口清单（直接访问 API 根路径时给出可用的入口，而不是 404） |
| GET | `/api/v1/health` | 健康检查，含是否已配置模型密钥、是否已构建前端 |
| POST | `/api/v1/agent/run` | JSON 请求，`action` 为 `parse_experiment` / `diagnose_error` / `generate_hint` / `ask_question` / `verify_evidence` |
| POST | `/api/v1/agent/stream` | 同一套逻辑的 **SSE 流式版本**：推送"读取上下文 → 规划 → 调用模型 → 校验 → 结果"轨迹，含等待心跳 |
| POST | `/api/v1/agent/parse-upload` | 上传指导书（PDF/DOCX/TXT ≤ 10 MB），提取文字后解析 |
| POST | `/api/v1/agent/analyze-image` | 上传 PNG/JPG/JPEG/WEBP 图片（≤ 8 MB）+ 问题，调用视觉模型 |
| POST | `/api/v1/evidence/run` | **在受控环境真实执行学生代码**，按断言核验产物，返回可审计证据 |
| GET | `/api/v1/teacher/overview` | 教师视图数据：会话数、证据通过率、常见问题分布、最近活跃会话 |
| GET | `/api/v1/teacher/sessions/{id}` | 单个会话的过程时间线（不含代码正文，只留指纹） |
| GET | `/docs` | 交互式接口文档 |

请求可携带 `experiment`、`current_step`、`experiment_requirements`、`student_input`、
`previous_errors`、`progress`、`hint_level`（1–3）。扫描版 PDF 不做 OCR，无法提取文字时会返回明确错误。

## 真实执行证据链

`POST /api/v1/evidence/run` 把"学生自述"换成"可复现的运行证据"：

```json
{
  "code": "<学生提交的 Python 代码>",
  "step_id": 3,
  "experiment_code": "CV-LAB-03",
  "assets": ["demo_input.png"],
  "timeout_seconds": 8
}
```

后端在独立工作目录执行代码，收集退出码、标准输出、产物文件（含图像尺寸与 sha256），
再用断言库判定（`backend/app/services/experiment_assertions.py`）：

- `exit_code` / `stdout_contains` / `stdout_absent` / `stdout_regex`
- `artifact_exists` / `artifact_size`（校验输出图宽高）/ `artifact_bytes_gt`

`verify_evidence` 会以这份证据为唯一判定依据：`evidence.passed` 为真才可能通过，
未通过的断言会原样写进反馈。**判定不依赖学生的文字描述**。

隔离级别会写进响应（`isolation`），评审现场可以如实说明：

| 级别 | 触发方式 | 隔离内容 | 适用场景 |
| --- | --- | --- | --- |
| `process` | 默认 | 独立临时目录、独立进程、超时强杀、最小环境变量、输入白名单、输出截断 | 本地演示、课程内网 |
| `container` | `EXEC_BACKEND=docker` | 额外：`--network none --memory 256m --cpus 1 --pids-limit 64` | 生产/公网 |

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `EXEC_PYTHON` | 自动探测 `demo/.venv` | 执行用的解释器（需要装有实验依赖，如 numpy/opencv） |
| `EXEC_BACKEND` | `process` | `docker` 时启用容器沙箱 |
| `EXEC_IMAGE` | `labpilot-sandbox:latest` | 容器镜像（需预装 numpy、opencv-python-headless） |
| `EXEC_WORKDIR` | 仓库内 `.labpilot-exec` | 执行工作目录的父目录，生产指向独立卷 |

## 测试

```powershell
cd backend
.venv\Scripts\python -m unittest discover -s tests -v
```

40 个用例覆盖模型 HTTP 调用、文件解析、结构化响应校验、异常输入与兜底、
以及**真实执行沙箱**（进程隔离、超时强杀、产物尺寸断言、路径穿越防护），不访问真实供应商。
其中 OpenCV 用例需要执行解释器装有 numpy/opencv（默认使用 `demo/.venv`）。

> 用例分布：`test_agent_service.py` 13 / `test_api_flows.py` 6 / `test_evidence.py` 16 / `test_store.py` 5。
> 早期文档里写的"27 个用例"是旧版本数量，以实际 `unittest discover` 结果为准。

端到端冒烟（需先启动后端，会真实执行 demo 里的错误/正确代码）：

```powershell
cd backend
.venv\Scripts\python tests\smoke_evidence.py
```

前端类型检查与构建：

```powershell
cd frontend
pnpm typecheck   # tsc -b
pnpm build       # tsc -b && vite build
```

## 当前体验

- `/`：LabPilot 首页。
- `/experiments/new`：上传实验材料，或使用内置演示指导书解析。
- `/experiments/review`：查看结构化实验目标、环境、步骤和提交物。
- `/experiments/demo/workspace`：按步骤导航，输入代码或报错文本触发诊断，并请求渐进提示；
  也可载入 `.py`/`.txt`/`.log` 文本文件（100 KB 以内）。
- `/experiments/demo/completed`：基于本次记录的规则统计与学习总结页。

浏览器 `localStorage` 保存当前实验状态；图片只在当前会话内暂存，重置实验会清除。
步骤复验和完成标记仍是模拟验收，学习总结使用本次记录做规则统计。Agent 的解析、诊断、提示、
图片问答均经后端统一服务调用。

## 故障排查

| 现象 | 原因与处理 |
| --- | --- |
| `tsc -b` 报 `No inputs were found in config file ... 'include' paths were '["src"]'` | `frontend/src` 不存在或为空（源码被删、被移动，或 `pnpm install` 在错误目录执行）。确认 `frontend/src/main.tsx` 存在；本仓库已修复 `.gitignore` 对 `src/data/` 的误伤。 |
| 浏览器访问 `http://127.0.0.1:8000/api/v1/` 返回 404 | 旧版本没有注册 API 根路径，只有 `/api/v1/health` 等具体接口。现在 `/api/v1` 会返回接口清单。 |
| 页面报「无法连接 Agent 服务」 | 后端没启动，或前端指向了别的端口。先访问 `/api/v1/health` 确认，再检查 `VITE_API_BASE_URL` / `VITE_PROXY_TARGET`。 |
| 页面能打开但接口 404 | 用 `pnpm dev`/`pnpm preview` 时请求应经由 Vite 代理；直接用静态服务器托管 `dist` 时，需要把 `/api` 反向代理到后端，或构建前设置 `VITE_API_BASE_URL`。 |
| `python -m uvicorn app.main:app` 报 `Could not import module "app.main"` | 当前目录不是 `backend`。改用 `python backend/run.py`，它与当前目录无关。 |

## 走向生产还需要补齐的部分

当前版本是一个完整可演示、可本地部署的原型，距离生产系统还差这些（按优先级）：

1. **账号与鉴权**：现在没有登录，也没有按用户隔离的数据；多用户使用前需要引入认证、会话和配额。
2. **数据持久化（已部分完成）**：过程事件已落 SQLite（`backend/data/labpilot.db`，只存指纹）；实验草稿仍在 `localStorage`，跨设备同步待做。
3. **评测集**：沙箱证据已可复现，但"诊断准不准"还没有量化；需要 30–50 条真实错误样本做准确率评测。
4. **可观测性与稳定性**：补结构化日志、请求 ID、模型调用耗时/失败率指标，以及超时重试与限流。
5. **部署**：加 Dockerfile + 反向代理（HTTPS、静态资源缓存），并把 `CORS_ORIGINS` 收紧为真实域名；沙箱切到 `container` 并用独立卷。
6. **性能**：解析大文档时用后台任务和流式返回，避免长连接占用；Agent 多步推理改为 SSE 推送过程。
