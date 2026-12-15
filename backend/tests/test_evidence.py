import base64
import json
import os
import unittest
from unittest.mock import patch

import isolation  # noqa: F401  必须早于 app.main，避免读取本机 .env 的本地模型配置
from app.main import app
from app.services.executor import ExecutionError, evaluate, image_size, run_python
from app.services.experiment_assertions import assertions_for, resolve_asset


async def request(method: str, path: str, payload: dict | None = None):
    body = json.dumps(payload or {}).encode()
    messages = []
    delivered = False

    async def receive():
        nonlocal delivered
        if not delivered:
            delivered = True
            return {"type": "http.request", "body": body, "more_body": False}
        return {"type": "http.disconnect"}

    async def send(message):
        messages.append(message)

    scope = {
        "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
        "method": method, "scheme": "http", "path": path, "raw_path": path.encode(),
        "query_string": b"", "root_path": "", "client": ("127.0.0.1", 0),
        "server": ("127.0.0.1", 8000),
        "headers": [(b"content-type", b"application/json")],
    }
    await app(scope, receive, send)
    status = next(message["status"] for message in messages if message["type"] == "http.response.start")
    response_body = b"".join(message.get("body", b"") for message in messages if message["type"] == "http.response.body")
    return status, json.loads(response_body)


def png_header(width: int, height: int) -> bytes:
    return (
        b"\x89PNG\r\n\x1a\n"
        + (13).to_bytes(4, "big")
        + b"IHDR"
        + width.to_bytes(4, "big")
        + height.to_bytes(4, "big")
        + b"\x08\x02\x00\x00\x00"
    )


class ExecutorTests(unittest.TestCase):
    def test_stdout_and_exit_code(self):
        result = run_python("print('output_shape=', (320, 480, 3))")
        evaluated = evaluate(result, [{"type": "stdout_contains", "value": "output_shape"}])
        self.assertTrue(evaluated.passed)
        self.assertEqual(evaluated.exit_code, 0)
        self.assertIn("320, 480, 3", evaluated.stdout)
        self.assertEqual(evaluated.isolation, "process")

    def test_missing_artifact_is_reported(self):
        result = run_python("print('done')")
        evaluated = evaluate(result, [{"type": "artifact_exists", "value": "demo_result_fixed.png"}])
        self.assertFalse(evaluated.passed)
        failed = [check for check in evaluated.checks if not check.ok]
        self.assertEqual(len(failed), 1)
        self.assertIn("demo_result_fixed.png", failed[0].name)

    def test_failing_script_reports_exit_code(self):
        result = run_python("raise SystemExit(3)")
        evaluated = evaluate(result, [])
        self.assertFalse(evaluated.passed)
        self.assertEqual(evaluated.exit_code, 3)

    def test_timeout_is_enforced(self):
        result = run_python("import time\ntime.sleep(30)", timeout_seconds=1)
        evaluated = evaluate(result, [])
        self.assertTrue(evaluated.timed_out)
        self.assertFalse(evaluated.passed)

    def test_artifact_size_check(self):
        code = (
            "import struct\n"
            "data = b'\\x89PNG\\r\\n\\x1a\\n' + (13).to_bytes(4,'big') + b'IHDR' + (480).to_bytes(4,'big') + (320).to_bytes(4,'big') + b'\\x08\\x02\\x00\\x00\\x00'\n"
            "open('demo_result_fixed.png','wb').write(data)\n"
            "print('written')\n"
        )
        result = run_python(code)
        evaluated = evaluate(result, [{"type": "artifact_size", "value": "demo_result_fixed.png", "width": 480, "height": 320}])
        self.assertTrue(evaluated.passed, [check.detail for check in evaluated.checks])
        self.assertEqual(evaluated.artifacts[0].width, 480)
        self.assertEqual(evaluated.artifacts[0].height, 320)

    def test_wrong_size_artifact_is_rejected(self):
        code = (
            "data = b'\\x89PNG\\r\\n\\x1a\\n' + (13).to_bytes(4,'big') + b'IHDR' + (320).to_bytes(4,'big') + (480).to_bytes(4,'big') + b'\\x08\\x02\\x00\\x00\\x00'\n"
            "open('demo_result_fixed.png','wb').write(data)\n"
        )
        result = run_python(code)
        evaluated = evaluate(result, [{"type": "artifact_size", "value": "demo_result_fixed.png", "width": 480, "height": 320}])
        self.assertFalse(evaluated.passed)
        detail = next(check.detail for check in evaluated.checks if not check.ok)
        self.assertIn("320×480", detail)
        self.assertIn("480×320", detail)

    def test_image_size_parser(self):
        self.assertEqual(image_size(png_header(480, 320)), (480, 320))
        self.assertIsNone(image_size(b"not an image"))

    def test_asset_traversal_is_blocked(self):
        with self.assertRaises(ExecutionError):
            resolve_asset("../../requirements.txt")

    def test_unknown_asset_is_rejected(self):
        with self.assertRaises(ExecutionError):
            resolve_asset("nope.png")


    def test_image_artifact_carries_preview(self):
        code = (
            "data = b'\\x89PNG\\r\\n\\x1a\\n' + (13).to_bytes(4,'big') + b'IHDR' + (480).to_bytes(4,'big') + (320).to_bytes(4,'big') + b'\\x08\\x02\\x00\\x00\\x00'\n"
            "open('out.png','wb').write(data)\n"
        )
        result = run_python(code)
        artifact = next(item for item in result.artifacts if item.name == "out.png")
        self.assertTrue(artifact.preview.startswith("data:image/png;base64,"), "图片产物应带可预览的 data URL")


class OpenCVDemoEvidenceTests(unittest.TestCase):
    """内置示例实验的真实执行链路：需要执行解释器里装有 numpy/opencv。"""

    @classmethod
    def setUpClass(cls):
        probe = run_python("import cv2, numpy\nprint(cv2.__version__)", timeout_seconds=20)
        if probe.exit_code != 0:
            raise unittest.SkipTest("执行解释器缺少 numpy/opencv（设置 EXEC_PYTHON 指向 demo/.venv）")

    def test_corrected_step3_code_passes(self):
        code = (
            "import cv2\n"
            "import numpy as np\n"
            "image = cv2.imread('demo_input.png')\n"
            "assert image is not None\n"
            "src = np.float32([[42,28],[318,42],[300,236],[58,220]])\n"
            "dst = np.float32([[0,0],[480,0],[480,320],[0,320]])\n"
            "matrix = cv2.getPerspectiveTransform(src, dst)\n"
            "result = cv2.warpPerspective(image, matrix, (480, 320))\n"
            "cv2.imwrite('demo_result_fixed.png', result)\n"
            "print('output_shape=', result.shape)\n"
        )
        result = run_python(code, assets=[resolve_asset("demo_input.png")], timeout_seconds=20)
        evaluated = evaluate(result, assertions_for("CV-LAB-03", 3))
        self.assertTrue(evaluated.passed, [f"{c.name}: {c.detail}" for c in evaluated.checks if not c.ok])
        artifact = next(item for item in evaluated.artifacts if item.name == "demo_result_fixed.png")
        self.assertEqual((artifact.width, artifact.height), (480, 320))

    def test_swapped_corner_order_is_caught_by_assertions(self):
        code = (
            "import cv2\n"
            "import numpy as np\n"
            "image = cv2.imread('demo_input.png')\n"
            "assert image is not None\n"
            "src = np.float32([[42,28],[318,42],[300,236],[58,220]])\n"
            "dst = np.float32([[0,0],[480,0],[0,320],[480,320]])\n"
            "matrix = cv2.getPerspectiveTransform(src, dst)\n"
            "result = cv2.warpPerspective(image, matrix, (480, 320))\n"
            "cv2.imwrite('demo_result_bad.png', result)\n"
            "print('output_size=480x320; point_order=TL,TR,BL,BR')\n"
        )
        result = run_python(code, assets=[resolve_asset("demo_input.png")], timeout_seconds=20)
        evaluated = evaluate(result, assertions_for("CV-LAB-03", 3))
        self.assertFalse(evaluated.passed)
        failed_names = [check.name for check in evaluated.checks if not check.ok]
        self.assertTrue(any("demo_result_fixed.png" in name for name in failed_names))
        self.assertTrue(any("不包含" in name for name in failed_names))


class EvidenceApiTests(unittest.IsolatedAsyncioTestCase):
    async def test_evidence_endpoint_runs_code(self):
        status, body = await request("POST", "/api/v1/evidence/run", {"code": "print('hello evidence')", "step_id": 1})
        self.assertEqual(status, 200)
        self.assertTrue(body["passed"])
        self.assertIn("hello evidence", body["stdout"])

    async def test_evidence_endpoint_rejects_unknown_asset(self):
        status, body = await request("POST", "/api/v1/evidence/run", {
            "code": "print(1)", "assets": ["missing.png"], "step_id": 1,
        })
        self.assertEqual(status, 400)
        self.assertIn("素材", body["detail"])

    async def test_verify_evidence_uses_execution_result(self):
        payload = {
            "action": "verify_evidence",
            "student_input": "我跑过了，一切正常，没有问题。",
            "experiment": {},
            "current_step": {"id": 3, "title": "算法实现"},
            "evidence": {
                "passed": False,
                "exit_code": 0,
                "timed_out": False,
                "duration_ms": 120,
                "checks": [{"name": "demo_result_fixed.png 尺寸", "ok": False, "detail": "实际 320×480，期望 480×320"}],
                "artifacts": [],
            },
        }
        # 强制走本地兜底分支，保证测试不访问真实模型
        with patch.dict(os.environ, {"AI_API_KEY": ""}):
            status, body = await request("POST", "/api/v1/agent/run", payload)
        self.assertEqual(status, 200)
        self.assertFalse(body["evidence_verified"])
        self.assertIn("320×480", body["evidence_feedback"])

    async def test_verify_evidence_accepts_passed_execution(self):
        payload = {
            "action": "verify_evidence",
            "student_input": "ok",
            "experiment": {},
            "current_step": {"id": 3, "title": "算法实现"},
            "evidence": {
                "passed": True,
                "exit_code": 0,
                "timed_out": False,
                "duration_ms": 210,
                "checks": [{"name": "demo_result_fixed.png 尺寸", "ok": True, "detail": "实际 480×320，期望 480×320"}],
                "artifacts": [],
            },
        }
        with patch.dict(os.environ, {"AI_API_KEY": ""}):
            status, body = await request("POST", "/api/v1/agent/run", payload)
        self.assertEqual(status, 200)
        self.assertTrue(body["evidence_verified"])
        self.assertEqual(body["problem_type"], "evidence_ok")


if __name__ == "__main__":
    unittest.main()
