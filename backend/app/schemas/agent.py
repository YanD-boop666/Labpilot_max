from typing import Any, Literal

from pydantic import BaseModel, Field


class AgentRequest(BaseModel):
    action: Literal["parse_experiment", "diagnose_error", "generate_hint", "analyze_image", "ask_question", "verify_evidence"]
    experiment: dict[str, Any] = Field(default_factory=dict)
    current_step: dict[str, Any] = Field(default_factory=dict)
    experiment_requirements: dict[str, Any] | list[Any] | str = Field(default_factory=dict)
    student_input: str = ""
    previous_errors: list[dict[str, Any] | str] = Field(default_factory=list)
    progress: dict[str, Any] = Field(default_factory=dict)
    material_text: str = ""
    hint_level: int = Field(default=1, ge=1, le=3)
    image_data: str = ""
    image_media_type: str = ""
    image_name: str = ""
    image_question: str = ""
    question: str = ""
    # 沙箱真实执行证据（/api/v1/evidence/run 的结果），用于 verify_evidence 的判定依据
    evidence: dict[str, Any] = Field(default_factory=dict)


class ExperimentStep(BaseModel):
    id: int
    title: str
    objective: str = ""
    acceptance_criteria: list[str] = Field(default_factory=list)
    deliverable: str = ""


class AgentResponse(BaseModel):
    action: str
    source: Literal["model", "fallback"]
    status: Literal["ok", "fallback"]
    experiment_name: str = ""
    experiment_goal: str = ""
    environment: list[str] = Field(default_factory=list)
    steps: list[ExperimentStep] = Field(default_factory=list)
    final_deliverables: list[str] = Field(default_factory=list)
    problem_type: str = ""
    severity: Literal["low", "medium", "high"] = "medium"
    step: str = ""
    diagnosis: str = ""
    possible_causes: list[str] = Field(default_factory=list)
    suggested_check: str = ""
    hint: str = ""
    next_action: str = ""
    hint_level: int = 0
    image_summary: str = ""
    image_findings: list[str] = Field(default_factory=list)
    image_question: str = ""
    vision_available: bool | None = None
    question: str = ""
    answer: str = ""
    learning_points: list[str] = Field(default_factory=list)
    evidence_verified: bool = False
    evidence_feedback: str = ""
