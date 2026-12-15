import json
import os
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

import isolation  # noqa: F401  必须早于 app.main，避免读取本机 .env 的本地模型配置
from docx import Document
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from app.main import app
from app.services.agent import agent_service


async def request(method: str, path: str, body: bytes = b"", content_type: str = "application/json"):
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
        "headers": [(b"content-type", content_type.encode())],
    }
    await app(scope, receive, send)
    status = next(message["status"] for message in messages if message["type"] == "http.response.start")
    response_body = b"".join(message.get("body", b"") for message in messages if message["type"] == "http.response.body")
    return status, json.loads(response_body)


def multipart_file(filename: str, content: bytes, fields: dict[str, str] | None = None):
    boundary = "labpilot-qa-boundary"
    parts = []
    for name, value in (fields or {}).items():
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())
    parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\nContent-Type: application/octet-stream\r\n\r\n'.encode() + content + b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def pdf_with_text(text: str) -> bytes:
    writer = PdfWriter()
    page = writer.add_blank_page(width=612, height=792)
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"), NameObject("/BaseFont"): NameObject("/Helvetica")})
    resources = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})})
    stream = DecodedStreamObject()
    stream.set_data(f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode("ascii"))
    page[NameObject("/Resources")] = resources
    page[NameObject("/Contents")] = writer._add_object(stream)
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


class ApiFlowTests(unittest.IsolatedAsyncioTestCase):
    async def test_packaged_competition_demo_remains_deterministic(self):
        demo = Path(__file__).resolve().parents[2] / "demo"
        guide = (demo / "LabPilot_OpenCV_透视变换_演示指导书.txt").read_bytes()
        bad = (demo / "step3_bad.py").read_text(encoding="utf-8")
        fixed = (demo / "step3_fixed.py").read_text(encoding="utf-8")
        compile(bad, "step3_bad.py", "exec")
        compile(fixed, "step3_fixed.py", "exec")
        body, content_type = multipart_file("LabPilot_OpenCV_透视变换_演示指导书.txt", guide)
        with patch.dict(os.environ, {"LABPILOT_DEMO_MODE": "1", "AI_API_KEY": "test", "AI_BASE_URL": "http://127.0.0.1:9/v1", "AI_TEXT_MODEL": "test"}):
            status, parsed = await request("POST", "/api/v1/agent/parse-upload", body, content_type)
            self.assertEqual(status, 200)
            self.assertEqual(parsed["source"], "fallback")
            self.assertEqual([step["title"] for step in parsed["steps"]], ["环境准备", "图像读取", "算法实现", "运行验证", "结果整理"])

            context = {"action": "diagnose_error", "experiment": {"name": parsed["experiment_name"]}, "current_step": {"id": 3, "title": "算法实现"}, "student_input": bad}
            status, diagnosis = await request("POST", "/api/v1/agent/run", json.dumps(context).encode())
            self.assertEqual(status, 200)
            self.assertEqual(diagnosis["problem_type"], "point_order")
            self.assertTrue(diagnosis["suggested_check"])

            context["student_input"] = fixed
            context["previous_errors"] = [{"problem_type": "point_order", "diagnosis": diagnosis["diagnosis"]}]
            status, checked = await request("POST", "/api/v1/agent/run", json.dumps(context).encode())
            self.assertEqual(status, 200)
            self.assertEqual(checked["problem_type"], "demo_rule_pass")
            self.assertEqual(checked["source"], "fallback")

    async def test_case_1_upload_txt_docx_pdf_and_repeat_upload(self):
        guide = "实验名称：OpenCV 透视变换\n实验目标：完成图像校正\n实验环境：Python、OpenCV\n1. 准备环境\n2. 读取图像\n3. 变换图像\n最终提交：代码、结果图"
        document = Document()
        document.add_paragraph(guide)
        docx = BytesIO()
        document.save(docx)
        files = [("guide.txt", guide.encode()), ("guide.docx", docx.getvalue()), ("guide.pdf", pdf_with_text("Perspective transform lab guide"))]
        with patch.dict(os.environ, {"AI_API_KEY": "", "AI_BASE_URL": "", "AI_TEXT_MODEL": ""}):
            for filename, content in files:
                body, content_type = multipart_file(filename, content)
                for _ in range(2):
                    status, result = await request("POST", "/api/v1/agent/parse-upload", body, content_type)
                    self.assertEqual(status, 200, filename)
                    self.assertEqual(result["action"], "parse_experiment")
                    self.assertTrue(result["experiment_name"])
                    self.assertTrue(result["steps"])
                    if filename.endswith((".txt", ".docx")):
                        self.assertEqual(result["steps"][1]["title"], "读取图像")

            chinese_steps = "实验名称：数据实验\n步骤一：准备 Python 环境\n步骤二：读取 CSV 文件\n步骤三：计算平均值"
            body, content_type = multipart_file("chinese-steps.txt", chinese_steps.encode())
            status, result = await request("POST", "/api/v1/agent/parse-upload", body, content_type)
            self.assertEqual(status, 200)
            self.assertEqual([step["title"] for step in result["steps"]], ["准备 Python 环境", "读取 CSV 文件", "计算平均值"])

    async def test_cases_2_and_3_code_error_and_error_text_only(self):
        cases = [
            ("dst = np.float32([[0, 0], [480, 0], [0, 320], [480, 320]])", "point_order"),
            ("Traceback (most recent call last):\n  File \"main.py\", line 3\nNameError: name 'image' is not defined", "runtime_error"),
        ]
        with patch.dict(os.environ, {"AI_API_KEY": "", "AI_BASE_URL": "", "AI_TEXT_MODEL": ""}):
            for student_input, expected_type in cases:
                payload = {"action": "diagnose_error", "current_step": {"id": 3, "title": "透视变换"}, "student_input": student_input}
                status, result = await request("POST", "/api/v1/agent/run", json.dumps(payload).encode())
                self.assertEqual(status, 200)
                self.assertEqual(result["problem_type"], expected_type)
                self.assertTrue(result["suggested_check"])
                self.assertTrue(result["next_action"])

    async def test_case_4_provider_failure_uses_fallback(self):
        payload = {"action": "diagnose_error", "current_step": {"title": "算法实现"}, "student_input": "角点顺序错误"}
        with patch.dict(os.environ, {"AI_BASE_URL": "http://127.0.0.1:9/v1", "AI_API_KEY": "test", "AI_TEXT_MODEL": "test", "AI_TIMEOUT_SECONDS": "1"}):
            status, result = await request("POST", "/api/v1/agent/run", json.dumps(payload).encode())
        self.assertEqual(status, 200)
        self.assertEqual(result["source"], "fallback")

    async def test_case_7_malformed_provider_output_uses_fallback(self):
        payload = {"action": "diagnose_error", "student_input": "角点顺序错误"}
        with patch.dict(os.environ, {"AI_BASE_URL": "http://example.invalid/v1", "AI_API_KEY": "test", "AI_TEXT_MODEL": "test"}):
            with patch.object(agent_service, "_call_model", return_value={"problem_type": "syntax"}):
                status, result = await request("POST", "/api/v1/agent/run", json.dumps(payload).encode())
        self.assertEqual(status, 200)
        self.assertEqual(result["source"], "fallback")
        self.assertTrue(result["next_action"])

    async def test_upload_empty_unsupported_large_and_invalid_context(self):
        with patch.dict(os.environ, {"AI_API_KEY": "", "AI_BASE_URL": "", "AI_TEXT_MODEL": ""}):
            cases = [
                ("empty.txt", b"", None, 422),
                ("guide.doc", b"legacy", None, 415),
                ("huge.txt", b"a" * 10_000_001, None, 413),
                ("guide.txt", b"guide", {"previous_errors": "{}"}, 422),
            ]
            for filename, content, fields, expected in cases:
                body, content_type = multipart_file(filename, content, fields)
                status, result = await request("POST", "/api/v1/agent/parse-upload", body, content_type)
                self.assertEqual(status, expected, filename)
                self.assertIsInstance(result.get("detail"), str)


if __name__ == "__main__":
    unittest.main()
