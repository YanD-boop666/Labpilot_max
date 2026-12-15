"""端到端冒烟：真实调用 /api/v1/evidence/run，验证"错误代码不通过、修正代码通过"。"""
import json
import sys
import time
import urllib.request
from pathlib import Path

BASE = "http://127.0.0.1:8000"
PROJECT_DIR = Path(__file__).resolve().parents[2]
DEMO_DIR = PROJECT_DIR / "demo"


def post(path: str, payload: dict) -> dict:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        BASE + path,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.loads(response.read().decode("utf-8"))


def wait_ready() -> None:
    for _ in range(40):
        try:
            with urllib.request.urlopen(BASE + "/api/v1/health", timeout=3) as response:
                if response.status == 200:
                    return
        except Exception:
            time.sleep(0.5)
    raise SystemExit("后端未就绪")


def main() -> None:
    wait_ready()
    report = {}

    bad = (DEMO_DIR / "step3_bad.py").read_text(encoding="utf-8")
    fixed = (DEMO_DIR / "step3_fixed.py").read_text(encoding="utf-8")

    for label, code in (("bad", bad), ("fixed", fixed)):
        result = post("/api/v1/evidence/run", {
            "code": code,
            "step_id": 3,
            "experiment_code": "CV-LAB-03",
            "assets": ["demo_input.png"],
            "timeout_seconds": 20,
        })
        report[label] = {
            "passed": result["passed"],
            "exit_code": result["exit_code"],
            "duration_ms": result["duration_ms"],
            "isolation": result["isolation"],
            "checks": [f"{'OK ' if c['ok'] else 'NG '}{c['name']} -> {c['detail']}" for c in result["checks"]],
            "artifacts": [f"{a['name']} {a['width']}×{a['height']} {a['size']}B" for a in result["artifacts"]],
            "stdout": result["stdout"].strip()[:200],
        }

    # 把真实证据交给 Agent 判定（此处可能走模型；关键是判定结果为证据驱动）
    verify = post("/api/v1/agent/run", {
        "action": "verify_evidence",
        "student_input": "我改好了，运行没问题。",
        "current_step": {"id": 3, "title": "算法实现"},
        "evidence": {
            "passed": report["bad"]["passed"],
            "exit_code": report["bad"]["exit_code"],
            "timed_out": False,
            "duration_ms": report["bad"]["duration_ms"],
            "checks": [{"name": n.split(" -> ")[0].replace("NG ", ""), "ok": False, "detail": n.split(" -> ")[1]} for n in report["bad"]["checks"] if n.startswith("NG ")],
            "artifacts": [],
        },
    })
    report["verify_with_evidence"] = {
        "evidence_verified": verify["evidence_verified"],
        "source": verify["source"],
        "problem_type": verify["problem_type"],
        "feedback": verify["evidence_feedback"][:220],
    }

    output = PROJECT_DIR / ".labpilot-exec" / "smoke.json"
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("written", output)


if __name__ == "__main__":
    main()
