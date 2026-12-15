"""内置实验的验收断言库。

断言是对"运行证据"的机器可判定要求，来自指导书的验收标准。当前内置 OpenCV 透视变换
示例实验；生产版本应由 Agent 在解析指导书时同时生成断言（见 README 的路线图）。

断言类型：
    exit_code / stdout_contains / stdout_absent / stdout_regex
    artifact_exists / artifact_size / artifact_bytes_gt
"""

from __future__ import annotations

from pathlib import Path

from app.services.executor import ExecutionError

DEMO_EXPERIMENT_CODE = "CV-LAB-03"

STEP_ASSERTIONS: dict[tuple[str, int], list[dict]] = {
    (DEMO_EXPERIMENT_CODE, 1): [
        {"type": "stdout_regex", "value": r"\d+\.\d+", "label": "运行输出里能看到依赖版本号"},
    ],
    (DEMO_EXPERIMENT_CODE, 2): [
        # 真的读到了内置图片：输出里应出现原图尺寸 260×360
        {"type": "stdout_regex", "value": r"260\s*,\s*360", "label": "读到内置图像并打印出原图尺寸 260×360"},
    ],
    (DEMO_EXPERIMENT_CODE, 3): [
        # 配套的错误版本写的是 demo_result_bad.png，且会打印错误的角点顺序
        {"type": "artifact_exists", "value": "demo_result_fixed.png", "label": "生成校正结果图 demo_result_fixed.png"},
        {"type": "artifact_size", "value": "demo_result_fixed.png", "width": 480, "height": 320, "label": "结果图尺寸为 480×320"},
        {"type": "stdout_absent", "value": "point_order=TL,TR,BL,BR", "label": "角点顺序不是左上→右上→左下→右下"},
    ],
    (DEMO_EXPERIMENT_CODE, 4): [
        {"type": "artifact_size", "value": "demo_result_fixed.png", "width": 480, "height": 320, "label": "输出图像尺寸与目标尺寸一致（480×320）"},
        {"type": "stdout_contains", "value": "output_shape", "label": "运行日志打印了输出尺寸"},
    ],
    (DEMO_EXPERIMENT_CODE, 5): [
        {"type": "stdout_contains", "value": "deliverables_ready", "label": "提交物清单检查通过"},
    ],
}

_PROJECT_DIR = Path(__file__).resolve().parents[3]


def _asset_roots() -> list[Path]:
    return [
        _PROJECT_DIR / "frontend" / "public" / "demo",
        _PROJECT_DIR / "backend" / "app" / "assets",
    ]


def resolve_asset(name: str) -> Path:
    """只允许取内置示例素材，杜绝路径穿越。"""
    candidate_name = Path(name).name
    if candidate_name != name or not candidate_name:
        raise ExecutionError("素材文件名不合法。")
    for root in _asset_roots():
        candidate = (root / candidate_name).resolve()
        if candidate.is_file() and root.resolve() in candidate.parents:
            return candidate
    raise ExecutionError(f"未知的内置素材：{name}")


def assertions_for(experiment_code: str, step_id: int) -> list[dict]:
    return list(STEP_ASSERTIONS.get((experiment_code, step_id), []))
