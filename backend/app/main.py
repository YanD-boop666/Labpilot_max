import base64
import json
import os
from dataclasses import asdict
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import ValidationError

# 固定从 backend/.env 读取配置，不再依赖启动时的当前目录。
BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_DIR = BACKEND_DIR.parent
load_dotenv(BACKEND_DIR / ".env")

from app.schemas.agent import AgentRequest, AgentResponse  # noqa: E402
from app.schemas.evidence import ArtifactInfo, CheckResult, EvidenceRequest, EvidenceResult  # noqa: E402
from app.services import store  # noqa: E402
from app.services.agent import agent_service, provider_status  # noqa: E402
from app.services.documents import extract_image_data, extract_text  # noqa: E402
from app.services.executor import ExecutionError, evaluate, resolve_python, run_python  # noqa: E402
from app.services.experiment_assertions import assertions_for, resolve_asset  # noqa: E402


def _cors_origins() -> list[str]:
    raw = os.getenv("CORS_ORIGINS", "")
    return [item.strip() for item in raw.split(",") if item.strip()]


def _resolve_dist_dir() -> Path:
    configured = os.getenv("FRONTEND_DIST_DIR", "").strip()
    if not configured:
        return (PROJECT_DIR / "frontend" / "dist").resolve()
    path = Path(configured).expanduser()
    return path.resolve() if path.is_absolute() else (BACKEND_DIR / path).resolve()


store.init_db()

DIST_DIR = _resolve_dist_dir()
INDEX_FILE = DIST_DIR / "index.html"

app = FastAPI(
    title="LabPilot API",
    version="0.3.0",
    description="实验指导书解析、错误诊断、渐进提示与图片问答的统一 Agent 服务。",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins(),
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)

API_INDEX = {
    "service": "LabPilot API",
    "version": app.version,
    "endpoints": {
        "health": "GET /api/v1/health",
        "run": "POST /api/v1/agent/run",
        "stream": "POST /api/v1/agent/stream (SSE 轨迹)",
        "parse_upload": "POST /api/v1/agent/parse-upload",
        "analyze_image": "POST /api/v1/agent/analyze-image",
        "evidence_run": "POST /api/v1/evidence/run",
        "docs": "GET /docs",
    },
}


@app.get("/api/v1/", include_in_schema=False)
@app.get("/api/v1", include_in_schema=False)
def api_index() -> dict[str, object]:
    """以前访问 /api/v1/ 会直接 404，这里给出可用的接口清单。"""
    return API_INDEX


@app.get("/api/v1/health")
def health() -> dict[str, object]:
    """上场前自检入口：模型来源、可达性、前端产物与执行环境。"""
    return {
        "status": "ok",
        "stage": "agent-service",
        **provider_status(),
        "api_key_configured": "yes" if os.getenv("AI_API_KEY") else "no",
        "frontend_built": "yes" if INDEX_FILE.is_file() else "no",
        "executor_python": resolve_python(),
    }


@app.post("/api/v1/agent/run", response_model=AgentResponse)
async def run_agent(payload: AgentRequest, request: Request) -> AgentResponse:
    response = await agent_service.run(payload)
    _record_agent_event(request, payload, response)
    return response


@app.post("/api/v1/agent/stream", include_in_schema=False)
async def stream_agent(payload: AgentRequest, request: Request) -> StreamingResponse:
    """SSE 流式执行：实时推送"读取上下文 → 选择模型 → 调用 → 校验 → 结果"的轨迹。"""
    session_id = _session_of(request)

    async def events():
        snapshot: dict[str, Any] | None = None
        try:
            async for event in agent_service.stream(payload):
                if event.get("type") == "result":
                    snapshot = event.get("response")
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
        except Exception as exc:  # 流已开始后不能再返回 500，用事件告知前端
            detail = str(exc)[:160]
            yield f"data: {json.dumps({'type': 'error', 'detail': detail}, ensure_ascii=False)}\n\n"
        finally:
            if snapshot is not None:
                store.record(
                    session_id,
                    payload.action,
                    experiment_code=str(payload.experiment.get("code") or payload.experiment.get("name") or ""),
                    step_id=_step_id(payload),
                    step_title=str(payload.current_step.get("title") or ""),
                    detail=str(snapshot.get("problem_type") or ""),
                    code=payload.student_input,
                )

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def _session_of(request: Request) -> str:
    value = (request.headers.get("X-LabPilot-Session") or "anonymous").strip()
    return value[:64] or "anonymous"


def _step_id(payload: AgentRequest) -> int | None:
    try:
        value = payload.current_step.get("id")
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _record_agent_event(request: Request, payload: AgentRequest, response: AgentResponse) -> None:
    """把一次 Agent 调用记进过程留痕（不存代码正文，只存指纹）。"""
    store.record(
        _session_of(request),
        payload.action,
        experiment_code=str(payload.experiment.get("code") or payload.experiment.get("name") or ""),
        step_id=_step_id(payload),
        step_title=str(payload.current_step.get("title") or ""),
        passed=response.evidence_verified if payload.action == "verify_evidence" else None,
        detail=str(response.problem_type or ""),
        code=payload.student_input,
    )


@app.get("/api/v1/teacher/overview")
def teacher_overview(limit: int = 20) -> dict[str, Any]:
    """教师端概览：整体通过率、常见问题、最近活跃会话。"""
    return store.teacher_overview(limit=limit)


@app.get("/api/v1/session/events")
def my_session_events(request: Request, limit: int = 50) -> dict[str, Any]:
    """当前浏览器会话的过程记录（学生侧时间线，跨刷新保留）。"""
    session_id = _session_of(request)
    return {"session_id": session_id, "events": store.session_events(session_id, limit=limit)}


@app.get("/api/v1/teacher/sessions/{session_id}")
def teacher_session(session_id: str) -> dict[str, Any]:
    """单个会话的详情与事件时间线。"""
    return {
        "session_id": session_id,
        "summary": store.session_summary(session_id),
        "events": store.session_events(session_id),
    }


@app.post("/api/v1/agent/analyze-image", response_model=AgentResponse)
async def analyze_image(
    file: UploadFile = File(...),
    question: str = Form("请描述图片中与当前实验相关的内容，并指出不确定之处。"),
    experiment: str = Form("{}"),
    current_step: str = Form("{}"),
    experiment_requirements: str = Form("{}"),
    previous_errors: str = Form("[]"),
    progress: str = Form("{}"),
    student_input: str = Form(""),
    request: Request = None,
) -> AgentResponse:
    try:
        context = {
            "experiment": json.loads(experiment),
            "current_step": json.loads(current_step),
            "experiment_requirements": json.loads(experiment_requirements),
            "previous_errors": json.loads(previous_errors),
            "progress": json.loads(progress),
        }
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail="实验上下文格式无效。") from exc
    raw, media_type, filename = await extract_image_data(file)
    payload = AgentRequest(
        action="analyze_image",
        image_data=f"data:{media_type};base64,{base64.b64encode(raw).decode('ascii')}",
        image_media_type=media_type,
        image_name=filename,
        image_question=question.strip() or "请描述图片中与当前实验相关的内容。",
        student_input=student_input,
        **context,
    )
    return await agent_service.run(payload)


@app.post("/api/v1/agent/parse-upload", response_model=AgentResponse)
async def parse_upload(
    file: UploadFile = File(...),
    experiment: str = Form("{}"),
    current_step: str = Form("{}"),
    experiment_requirements: str = Form("{}"),
    previous_errors: str = Form("[]"),
    progress: str = Form("{}"),
    request: Request = None,
) -> AgentResponse:
    try:
        context = {
            "experiment": json.loads(experiment),
            "current_step": json.loads(current_step),
            "experiment_requirements": json.loads(experiment_requirements),
            "previous_errors": json.loads(previous_errors),
            "progress": json.loads(progress),
        }
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail="实验上下文格式无效。") from exc
    material_text = await extract_text(file)
    try:
        payload = AgentRequest(action="parse_experiment", material_text=material_text, student_input=material_text, **context)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail="实验上下文字段类型无效。") from exc
    return await agent_service.run(payload)


@app.post("/api/v1/evidence/run", response_model=EvidenceResult)
def run_evidence(payload: EvidenceRequest, request: Request) -> EvidenceResult:
    """在受控环境执行学生代码，用断言核验产物，产出可审计的实验证据。

    同步路由：FastAPI 会放到线程池执行，不会阻塞事件循环。
    """
    assertions = [item.model_dump() for item in payload.assertions]
    if not assertions:
        assertions = assertions_for(payload.experiment_code, payload.step_id)
    try:
        assets = [resolve_asset(name) for name in payload.assets]
        files = [(item.name, base64.b64decode(item.data_base64)) for item in payload.files if item.data_base64]
        result = run_python(payload.code, files=files, assets=assets, timeout_seconds=payload.timeout_seconds)
    except ExecutionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except (ValueError, OSError) as exc:
        raise HTTPException(status_code=400, detail="证据请求格式无效。") from exc
    evaluated = evaluate(result, assertions)
    failed_labels = [item.label or item.name for item in evaluated.checks if not item.ok]
    store.record(
        _session_of(request) if request is not None else "anonymous",
        "evidence",
        experiment_code=payload.experiment_code,
        step_id=payload.step_id,
        passed=evaluated.passed,
        detail=failed_labels[0] if failed_labels else "全部断言通过",
        code=payload.code,
        payload={
            "checks": len(evaluated.checks),
            "passed": len(evaluated.checks) - len(failed_labels),
            "artifacts": [item.name for item in evaluated.artifacts],
            "duration_ms": evaluated.duration_ms,
            "exit_code": evaluated.exit_code,
        },
    )
    return EvidenceResult(
        passed=evaluated.passed,
        exit_code=evaluated.exit_code,
        timed_out=evaluated.timed_out,
        duration_ms=evaluated.duration_ms,
        isolation=evaluated.isolation,
        note=evaluated.note,
        stdout=evaluated.stdout,
        stderr=evaluated.stderr,
        checks=[CheckResult(**asdict(item)) for item in evaluated.checks],
        artifacts=[ArtifactInfo(**asdict(item)) for item in evaluated.artifacts],
        used_assertions=assertions,
    )


@app.get("/{full_path:path}", include_in_schema=False)
def serve_frontend(full_path: str):
    """托管 frontend/dist：静态文件直接返回，其余路径回落到 index.html 以支持前端路由。

    dist 不存在时返回明确提示，而不是让浏览器看到一个费解的 404。
    """
    if full_path.startswith("api/"):
        raise HTTPException(status_code=404, detail="接口不存在，请查看 GET /api/v1 的接口清单。")
    if full_path:
        candidate = (DIST_DIR / full_path).resolve()
        if candidate.is_file() and DIST_DIR in candidate.parents:
            return FileResponse(candidate)
    if INDEX_FILE.is_file():
        return FileResponse(INDEX_FILE)
    raise HTTPException(
        status_code=404,
        detail="前端尚未构建：请在 frontend 目录执行 pnpm build，或改用 pnpm dev 启动开发服务器。",
    )
