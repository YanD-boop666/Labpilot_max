import base64
import json

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import ValidationError

load_dotenv()

from app.schemas.agent import AgentRequest, AgentResponse
from app.services.agent import agent_service
from app.services.documents import extract_image_data, extract_text

app = FastAPI(title="LabPilot API", version="0.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)


@app.get("/api/v1/health")
def health() -> dict[str, str]:
    return {"status": "ok", "stage": "agent-service"}


@app.post("/api/v1/agent/run", response_model=AgentResponse)
async def run_agent(payload: AgentRequest) -> AgentResponse:
    return await agent_service.run(payload)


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
