# LabPilot 智实验

LabPilot 将实验指导书解析、任务导航、错误诊断和渐进提示放进一个实验工作台。当前版本接入统一的 Python Agent Service，支持 `parse_experiment`、`diagnose_error` 和 `generate_hint`；实验完成验收和总结页面仍保留演示逻辑。

## 配置 AI 服务

在 `backend` 目录复制 `.env.example` 为 `.env`，并填写 OpenAI-compatible Chat Completions 服务的地址、密钥和模型名：

```env
AI_BASE_URL=https://api.example.com/v1
AI_API_KEY=在本机填写你的密钥
AI_TEXT_MODEL=模型名称
AI_VISION_MODEL=qwen-vl-plus
AI_TIMEOUT_SECONDS=25
```

密钥只放在后端 `backend/.env`，不要加 `VITE_` 前缀，也不要提交到版本库。`.env` 已被 Git 忽略。启动或重启后端后，服务会读取这份配置。未配置密钥、模型超时或返回内容无效时，Agent 会返回结构化的本地 Fallback，并以 `source: "fallback"` 标明来源。

## 启动后端

需要 Python 3.11 或更高版本。在 `backend` 目录运行：

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m uvicorn app.main:app --reload
```

健康检查：`http://127.0.0.1:8000/api/v1/health`

Agent 接口：

- `POST /api/v1/agent/run`：接收 JSON，`action` 为 `parse_experiment`、`diagnose_error` 或 `generate_hint`。
- `POST /api/v1/agent/parse-upload`：接收指导书文件和实验上下文，提取文字后执行解析。
- `POST /api/v1/agent/analyze-image`：接收 PNG/JPG/JPEG/WEBP 图片、问题和实验上下文，调用千问视觉模型；未配置视觉模型时返回可继续使用的 Fallback 能力提示。

指导书上传支持 PDF、DOCX 和 TXT，文件上限为 10 MB。扫描版 PDF 暂不做 OCR；无法提取文字时会返回明确错误。每个请求可以包含 `experiment`、`current_step`、`experiment_requirements`、`student_input`、`previous_errors`、`progress` 和可选的 `hint_level`。

## 启动前端

需要 Node.js 和 pnpm。在 `frontend` 目录运行：

```powershell
pnpm install
pnpm dev
```

前端默认连接 `http://127.0.0.1:8000/api/v1`。如后端使用其他地址，在 `frontend/.env.local` 设置 `VITE_API_BASE_URL`，例如 `http://127.0.0.1:8001/api/v1`，然后重启前端。浏览器只访问后端 API，不会接触 AI 密钥。

## 当前体验

- `/`：LabPilot 首页。
- `/experiments/new`：上传实验材料或使用内置演示指导书解析。
- `/experiments/review`：查看结构化实验目标、环境、步骤和提交物。
- `/experiments/demo/workspace`：根据当前解析结果导航步骤，输入代码或报错文本触发诊断，并请求渐进提示。也可载入 `.py`、`.txt`、`.log` 文本文件（100 KB 以内）。
- `/experiments/demo/completed`：基于本次记录的规则统计与学习总结页。

浏览器 `localStorage` 保存当前实验状态；图片只在当前浏览器会话中随状态暂存，重置实验会清除图片。步骤复验和完成标记仍为模拟验收，学习总结使用本次记录做规则统计；Agent 解析、错误诊断、提示和图片问答均经后端统一服务调用。

## 测试

在 `backend` 目录运行：

```powershell
.venv\Scripts\python -m unittest discover -s tests -v
```

测试使用本机 OpenAI-compatible stub 和 ASGI 请求验证模型 HTTP 调用、文件解析、结构化响应、异常输入及 Fallback，不会调用真实供应商。

## 比赛现场演示

`demo/README.md` 包含演示材料、启动方式、逐页操作顺序与故障预案；`demo/3分钟讲解稿.md` 是现场讲解稿。演示模式只对带 `LABPILOT_DEMO_V1` 标识的配套材料启用确定性 Fallback，并在页面明确标注。预置完成记录用于展示 100% 完成态；现场互动的诊断、提示和修复次数仍来自本次操作。静态结果示意图不代表系统已执行上传代码。
