"""在受控环境里执行学生提交的代码，产出可核验的实验证据。

隔离等级（会写进返回结果，评审现场可以如实说明）：

- ``process``（默认）：独立临时目录 + 独立进程 + 超时强制结束 + 最小环境变量 +
  输出截断 + 输入文件白名单。适合课程内网与本地演示，**不是强隔离**。
- ``container``：设置 ``EXEC_BACKEND=docker`` 时在容器内执行
  （``--network none --memory 256m --cpus 1 --pids-limit 64``）。
  生产环境应使用这一级，或接入 judge0 等专用沙箱。

选择解释器：``EXEC_PYTHON`` 优先；否则复用仓库内 ``demo/.venv``（含 numpy/opencv）；
最后回落到当前后端解释器。
"""

from __future__ import annotations

import base64
import hashlib
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

ALLOWED_SUFFIXES = {".py", ".txt", ".json", ".csv", ".png", ".jpg", ".jpeg", ".webp", ".md", ".log"}
MAX_CODE_BYTES = 64_000
MAX_FILE_BYTES = 5_000_000
MAX_ARTIFACT_BYTES = 20_000_000
MAX_PREVIEW_BYTES = 900_000
MAX_ARTIFACTS = 20
STDOUT_LIMIT = 8_000
STDERR_LIMIT = 4_000
MAX_TIMEOUT = 20
MIN_TIMEOUT = 1
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}


@dataclass
class CheckResult:
    name: str
    ok: bool
    detail: str = ""
    # 面向学生的验收标准描述；为空时前端回落到 name
    label: str = ""


@dataclass
class ArtifactInfo:
    name: str
    size: int
    sha256: str
    kind: str
    width: int | None = None
    height: int | None = None
    # 图片产物的 data URL 预览（小图才内联）
    preview: str = ""


@dataclass
class RunResult:
    passed: bool
    exit_code: int
    timed_out: bool
    duration_ms: int
    isolation: str
    note: str = ""
    stdout: str = ""
    stderr: str = ""
    checks: list[CheckResult] = field(default_factory=list)
    artifacts: list[ArtifactInfo] = field(default_factory=list)


class ExecutionError(Exception):
    """请求本身不合法（例如文件类型不允许），不是学生代码运行失败。"""


def resolve_python() -> str:
    configured = os.getenv("EXEC_PYTHON", "").strip()
    if configured and Path(configured).is_file():
        return configured
    project_dir = Path(__file__).resolve().parents[3]
    for candidate in (
        project_dir / "demo" / ".venv" / "Scripts" / "python.exe",
        project_dir / "demo" / ".venv" / "bin" / "python",
    ):
        if candidate.is_file():
            return str(candidate)
    return sys.executable


def _resolve_backend() -> str:
    requested = os.getenv("EXEC_BACKEND", "process").strip().lower()
    return "container" if requested == "docker" else "process"


def work_root() -> Path:
    """执行工作目录的父目录：优先 EXEC_WORKDIR，否则用仓库内的 .labpilot-exec。

    生产环境应指向独立卷（例如 /var/lib/labpilot/exec），便于配额与清理。
    """
    configured = os.getenv("EXEC_WORKDIR", "").strip()
    root = Path(configured) if configured else Path(__file__).resolve().parents[3] / ".labpilot-exec"
    try:
        root.mkdir(parents=True, exist_ok=True)
        probe = root / ".write-probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        return root
    except OSError:
        fallback = Path(tempfile.gettempdir()) / "labpilot-exec"
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback


def _safe_name(name: str) -> str:
    cleaned = Path(name).name
    if not cleaned or cleaned in {".", ".."}:
        raise ExecutionError("文件名不合法。")
    if Path(cleaned).suffix.lower() not in ALLOWED_SUFFIXES:
        raise ExecutionError(f"不支持的文件类型：{cleaned}")
    return cleaned


def _png_size(data: bytes) -> tuple[int, int] | None:
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    width, height = struct.unpack(">II", data[16:24])
    return int(width), int(height)


def _jpeg_size(data: bytes) -> tuple[int, int] | None:
    if len(data) < 4 or data[:2] != b"\xff\xd8":
        return None
    index = 2
    total = len(data)
    while index + 9 < total:
        if data[index] != 0xFF:
            index += 1
            continue
        marker = data[index + 1]
        index += 2
        if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
            continue
        if index + 2 > total:
            return None
        segment_length = struct.unpack(">H", data[index:index + 2])[0]
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            if index + 7 > total:
                return None
            height, width = struct.unpack(">HH", data[index + 3:index + 7])
            return int(width), int(height)
        index += segment_length
    return None


def image_size(data: bytes) -> tuple[int, int] | None:
    return _png_size(data) or _jpeg_size(data)


def _describe_artifact(path: Path) -> ArtifactInfo:
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()[:16]
    kind = "image" if path.suffix.lower() in IMAGE_SUFFIXES else "text" if path.suffix.lower() in {".txt", ".log", ".md", ".json", ".csv"} else "other"
    width = height = None
    preview = ""
    if kind == "image":
        size = image_size(data)
        if size:
            width, height = size
        # 小图直接内联成 data URL，前端可以立刻展示"本次运行的真实产物"
        if len(data) <= MAX_PREVIEW_BYTES and width and height:
            media = "image/png" if path.suffix.lower() == ".png" else "image/jpeg" if path.suffix.lower() in {".jpg", ".jpeg"} else "image/webp"
            preview = f"data:{media};base64,{base64.b64encode(data).decode('ascii')}"
    return ArtifactInfo(name=path.name, size=len(data), sha256=digest, kind=kind, width=width, height=height, preview=preview)


def _check_environment() -> str:
    return "process"


def _clean_env(workdir: Path) -> dict[str, str]:
    keep = {"SYSTEMROOT", "WINDIR", "TEMP", "TMP", "PATH", "PATHEXT", "COMSPEC", "HOME", "USERPROFILE"}
    env = {key: value for key, value in os.environ.items() if key.upper() in keep}
    env.update({
        "PYTHONIOENCODING": "utf-8",
        "PYTHONUNBUFFERED": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
        "MPLBACKEND": "Agg",
        "OPENCV_LOG_LEVEL": "SILENT",
        "TMPDIR": str(workdir),
        "TEMP": str(workdir),
        "TMP": str(workdir),
    })
    return env


def _kill_tree(process: subprocess.Popen) -> None:
    try:
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(process.pid)],
                capture_output=True,
                timeout=5,
                check=False,
            )
        else:
            process.kill()
    except Exception:
        try:
            process.kill()
        except Exception:
            pass


def _decode(raw: bytes, limit: int) -> str:
    text = raw.decode("utf-8", errors="replace")
    if len(text) > limit:
        return text[:limit] + f"\n…（已截断，原长 {len(text)} 字符）"
    return text


def run_python(
    code: str,
    *,
    files: list[tuple[str, bytes]] | None = None,
    assets: list[Path] | None = None,
    timeout_seconds: int = 8,
) -> RunResult:
    """执行一段 Python 代码并收集证据。调用方负责断言与判定。"""
    if not code.strip():
        raise ExecutionError("代码内容为空。")
    if len(code.encode("utf-8")) > MAX_CODE_BYTES:
        raise ExecutionError(f"代码超过 {MAX_CODE_BYTES // 1000} KB，请精简到与当前步骤相关的部分。")
    timeout = max(MIN_TIMEOUT, min(MAX_TIMEOUT, timeout_seconds))
    backend = _resolve_backend()
    isolation = "container" if backend == "container" else _check_environment()
    note = "" if isolation == "container" else "当前使用进程级沙箱（课程内网/开发环境）；生产部署建议启用容器沙箱。"

    workdir = work_root() / f"run-{uuid.uuid4().hex[:12]}"
    workdir.mkdir(parents=True, exist_ok=False)
    input_names: set[str] = {"main.py"}
    try:
        (workdir / "main.py").write_text(code, encoding="utf-8")
        for name, data in files or []:
            safe = _safe_name(name)
            if len(data) > MAX_FILE_BYTES:
                raise ExecutionError(f"文件 {safe} 超过 {MAX_FILE_BYTES // 1_000_000} MB。")
            (workdir / safe).write_bytes(data)
            input_names.add(safe)
        for asset in assets or []:
            safe = _safe_name(asset.name)
            (workdir / safe).write_bytes(asset.read_bytes())
            input_names.add(safe)

        interpreter = resolve_python()
        if backend == "container":
            command = [
                "docker", "run", "--rm", "--network", "none",
                "--memory", "256m", "--cpus", "1", "--pids-limit", "64",
                "-v", f"{workdir}:/work", "-w", "/work",
                os.getenv("EXEC_IMAGE", "python:3.12-slim"),
                "python", "-E", "-s", "main.py",
            ]
            env = {"PATH": os.environ.get("PATH", ""), "SYSTEMROOT": os.environ.get("SYSTEMROOT", "")}
        else:
            command = [interpreter, "-E", "-s", "main.py"]
            env = _clean_env(workdir)

        started = time.perf_counter()
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
        process = subprocess.Popen(
            command,
            cwd=str(workdir),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            stdin=subprocess.DEVNULL,
            creationflags=creationflags,
        )
        timed_out = False
        try:
            raw_out, raw_err = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            _kill_tree(process)
            try:
                raw_out, raw_err = process.communicate(timeout=5)
            except subprocess.TimeoutExpired:
                raw_out, raw_err = b"", b""
        duration_ms = int((time.perf_counter() - started) * 1000)
        exit_code = -1 if timed_out else int(process.returncode if process.returncode is not None else -1)

        artifacts: list[ArtifactInfo] = []
        for path in sorted(workdir.iterdir()):
            if not path.is_file() or path.name in input_names or path.name.startswith("."):
                continue
            if path.stat().st_size > MAX_ARTIFACT_BYTES:
                continue
            artifacts.append(_describe_artifact(path))
            if len(artifacts) >= MAX_ARTIFACTS:
                break

        return RunResult(
            passed=False,
            exit_code=exit_code,
            timed_out=timed_out,
            duration_ms=duration_ms,
            isolation=isolation,
            note=note,
            stdout=_decode(raw_out, STDOUT_LIMIT),
            stderr=_decode(raw_err, STDERR_LIMIT),
            checks=[],
            artifacts=artifacts,
        )
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def evaluate(result: RunResult, assertions: list[dict]) -> RunResult:
    """按断言判定证据是否成立；断言来自指导书的验收标准。"""
    checks: list[CheckResult] = []

    if result.timed_out:
        checks.append(CheckResult(name="运行时间", ok=False, detail=f"超过时限被强制结束"))
    else:
        checks.append(CheckResult(name="运行时间", ok=True, detail=f"{result.duration_ms} ms"))

    checks.append(CheckResult(
        name="退出码",
        ok=result.exit_code == 0,
        detail=f"exit code = {result.exit_code}" if result.exit_code == 0 else f"exit code = {result.exit_code}，程序未正常结束",
    ))

    stdout = result.stdout
    for assertion in assertions:
        kind = assertion.get("type", "")
        value = str(assertion.get("value", ""))
        if kind == "stdout_contains":
            checks.append(CheckResult(
                name=f"输出包含「{value}」",
                ok=value in stdout,
                detail="已出现" if value in stdout else "运行输出中没有出现该内容",
            ))
        elif kind == "stdout_absent":
            checks.append(CheckResult(
                name=f"输出不包含「{value}」",
                ok=value not in stdout,
                detail="未出现" if value not in stdout else "运行输出中出现了不应出现的内容",
            ))
        elif kind == "stdout_regex":
            try:
                matched = re.search(value, stdout) is not None
            except re.error:
                matched = False
            checks.append(CheckResult(
                name=f"输出匹配 /{value}/",
                ok=matched,
                detail="匹配成功" if matched else "运行输出中没有匹配到该模式",
            ))
        elif kind == "artifact_exists":
            found = any(item.name == value for item in result.artifacts)
            checks.append(CheckResult(
                name=f"生成产物 {value}",
                ok=found,
                detail="已生成" if found else "运行目录中没有找到该产物",
            ))
        elif kind == "artifact_size":
            artifact = next((item for item in result.artifacts if item.name == value), None)
            expected_w = assertion.get("width")
            expected_h = assertion.get("height")
            tolerance = int(assertion.get("tolerance", 2) or 0)
            if artifact is None:
                checks.append(CheckResult(name=f"{value} 尺寸", ok=False, detail="没有找到产物文件"))
            elif artifact.width is None or artifact.height is None:
                checks.append(CheckResult(name=f"{value} 尺寸", ok=False, detail="无法从产物中读出图像尺寸"))
            else:
                ok_w = expected_w is None or abs(artifact.width - int(expected_w)) <= tolerance
                ok_h = expected_h is None or abs(artifact.height - int(expected_h)) <= tolerance
                checks.append(CheckResult(
                    name=f"{value} 尺寸",
                    ok=ok_w and ok_h,
                    detail=f"实际 {artifact.width}×{artifact.height}，期望 {expected_w}×{expected_h}",
                ))
        elif kind == "artifact_bytes_gt":
            artifact = next((item for item in result.artifacts if item.name == value), None)
            minimum = int(assertion.get("value") or 0)
            checks.append(CheckResult(
                name=f"{value} 非空",
                ok=bool(artifact and artifact.size > minimum),
                detail=f"{artifact.size} bytes" if artifact else "没有找到产物文件",
            ))

    # 断言自带的用户可读标签：checks[0:2] 是运行时间与退出码，其后与断言一一对应
    for check, assertion in zip(checks[2:], assertions):
        label = str(assertion.get("label") or "").strip()
        if label:
            check.label = label

    result.checks = checks
    result.passed = all(check.ok for check in checks)
    return result
