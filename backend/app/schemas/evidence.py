from typing import Any, Literal

from pydantic import BaseModel, Field


class EvidenceFile(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    data_base64: str = ""


class Assertion(BaseModel):
    type: Literal[
        "exit_code",
        "stdout_contains",
        "stdout_absent",
        "stdout_regex",
        "artifact_exists",
        "artifact_size",
        "artifact_bytes_gt",
    ]
    value: str = ""
    width: int | None = None
    height: int | None = None
    tolerance: int = 2
    # 面向学生的验收标准描述（前端优先展示），留空则回落到自动生成的 name
    label: str = ""


class EvidenceRequest(BaseModel):
    code: str = Field(min_length=1, max_length=65_536)
    step_id: int = Field(default=1, ge=1, le=50)
    experiment_code: str = Field(default="", max_length=64)
    files: list[EvidenceFile] = Field(default_factory=list)
    assets: list[str] = Field(default_factory=list, max_length=10)
    assertions: list[Assertion] = Field(default_factory=list, max_length=20)
    timeout_seconds: int = Field(default=8, ge=1, le=20)


class CheckResult(BaseModel):
    name: str
    ok: bool
    detail: str = ""
    label: str = ""


class ArtifactInfo(BaseModel):
    name: str
    size: int
    sha256: str
    kind: str
    width: int | None = None
    height: int | None = None
    preview: str = ""


class EvidenceResult(BaseModel):
    passed: bool
    exit_code: int
    timed_out: bool
    duration_ms: int
    isolation: str
    note: str = ""
    stdout: str = ""
    stderr: str = ""
    checks: list[CheckResult] = Field(default_factory=list)
    artifacts: list[ArtifactInfo] = Field(default_factory=list)
    used_assertions: list[dict[str, Any]] = Field(default_factory=list)
