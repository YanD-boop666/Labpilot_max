import asyncio
import json
import os
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

from app.schemas.agent import AgentRequest
from app.services.agent import AgentService


class _ProviderHandler(BaseHTTPRequestHandler):
    received = None
    response_content = "{}"

    def do_POST(self):  # noqa: N802
        type(self).received = {
            "authorization": self.headers.get("Authorization"),
            "body": json.loads(self.rfile.read(int(self.headers["Content-Length"]))),
        }
        payload = json.dumps({"choices": [{"message": {"content": type(self).response_content}}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *_args):
        return


class AgentServiceTests(unittest.TestCase):
    def test_openai_compatible_http_call_returns_structured_response(self):
        _ProviderHandler.received = None
        _ProviderHandler.response_content = json.dumps({
            "problem_type": "point_order",
            "severity": "medium",
            "step": "算法实现",
            "diagnosis": "目标点顺序可能与源点不一致。",
            "possible_causes": ["src 与 dst 点位索引不匹配"],
            "suggested_check": "核对两组点的索引对应关系。",
            "hint": "逐项对照四个角点。",
            "next_action": "修正顺序后重新运行。",
        }, ensure_ascii=False)
        server = ThreadingHTTPServer(("127.0.0.1", 0), _ProviderHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with patch.dict(os.environ, {
                "AI_BASE_URL": f"http://127.0.0.1:{server.server_port}/v1",
                "AI_API_KEY": "test-secret",
                "AI_TEXT_MODEL": "test-model",
            }, clear=False):
                response = asyncio.run(AgentService().run(AgentRequest(
                    action="diagnose_error",
                    experiment={"name": "OpenCV 透视变换"},
                    current_step={"id": 3, "title": "算法实现"},
                    experiment_requirements={"acceptance_criteria": ["角点顺序一致"]},
                    student_input="dst 的点位顺序似乎不对",
                    previous_errors=["上次遗漏右下角点"],
                    progress={"completed_steps": 2, "total_steps": 5},
                )))
            self.assertEqual(response.source, "model")
            self.assertEqual(response.problem_type, "point_order")
            self.assertEqual(response.severity, "medium")
            self.assertEqual(response.possible_causes, ["src 与 dst 点位索引不匹配"])
            self.assertEqual(response.suggested_check, "核对两组点的索引对应关系。")
            self.assertEqual(_ProviderHandler.received["authorization"], "Bearer test-secret")
            request_context = json.loads(_ProviderHandler.received["body"]["messages"][1]["content"])
            self.assertIn("current_step", request_context)
            self.assertIn("experiment_requirements", request_context)
            self.assertIn("previous_errors", request_context)
            self.assertIn("progress", request_context)
        finally:
            server.shutdown()
            server.server_close()

    def test_missing_credentials_uses_fallback(self):
        with patch.dict(os.environ, {}, clear=True):
            response = asyncio.run(AgentService().run(AgentRequest(
                action="generate_hint", current_step={"title": "算法实现"}, hint_level=2,
            )))
        self.assertEqual(response.source, "fallback")
        self.assertEqual(response.action, "generate_hint")
        self.assertTrue(response.hint)
        self.assertTrue(response.next_action)

    def test_diagnosis_fallback_contains_card_fields(self):
        with patch.dict(os.environ, {}, clear=True):
            response = asyncio.run(AgentService().run(AgentRequest(
                action="diagnose_error",
                current_step={"id": 3, "title": "算法实现"},
                student_input="dst 角点顺序错误导致结果翻折",
            )))
        self.assertEqual(response.source, "fallback")
        self.assertEqual(response.severity, "medium")
        self.assertTrue(response.step)
        self.assertTrue(response.possible_causes)
        self.assertTrue(response.suggested_check)
        self.assertTrue(response.next_action)

    def test_general_question_fallback_returns_learning_answer(self):
        with patch.dict(os.environ, {}, clear=True):
            response = asyncio.run(AgentService().run(AgentRequest(
                action="ask_question", current_step={"id": 2, "title": "图像读取"},
                question="为什么要检查 image.shape？",
            )))
        self.assertEqual(response.action, "ask_question")
        self.assertTrue(response.answer)
        self.assertTrue(response.learning_points)
        self.assertTrue(response.suggested_check)

    def test_packaged_demo_step_one_and_two_have_evidence_rules(self):
        with patch.dict(os.environ, {"LABPILOT_DEMO_MODE": "1"}, clear=True):
            service = AgentService()
            step_one = asyncio.run(service.run(AgentRequest(
                action="diagnose_error", current_step={"id": 1, "title": "环境准备"},
                student_input="# LABPILOT_DEMO_V1 import cv2 import numpy as np",
            )))
            step_two = asyncio.run(service.run(AgentRequest(
                action="diagnose_error", current_step={"id": 2, "title": "图像读取"},
                student_input="# LABPILOT_DEMO_V1 image=cv2.imread('demo_input.png'); print(image.shape)",
            )))
        self.assertEqual(step_one.problem_type, "demo_step1_ready")
        self.assertEqual(step_two.problem_type, "demo_step2_ready")
        self.assertTrue(step_one.suggested_check)
        self.assertTrue(step_two.suggested_check)

    def test_packaged_demo_step_four_and_five_have_evidence_rules(self):
        with patch.dict(os.environ, {"LABPILOT_DEMO_MODE": "1"}, clear=True):
            service = AgentService()
            step_four = asyncio.run(service.run(AgentRequest(
                action="diagnose_error", current_step={"id": 4, "title": "运行验证"},
                student_input="# LABPILOT_DEMO_V1 output_shape=(320, 480, 3) content_check=True",
            )))
            step_five = asyncio.run(service.run(AgentRequest(
                action="diagnose_error", current_step={"id": 5, "title": "结果整理"},
                student_input="# LABPILOT_DEMO_V1 deliverables_ready=True report source_code result_image reflection",
            )))
        self.assertEqual(step_four.problem_type, "demo_step4_ready")
        self.assertEqual(step_five.problem_type, "demo_step5_ready")
        self.assertTrue(step_four.next_action)
        self.assertTrue(step_five.next_action)

    def test_malformed_model_json_uses_fallback(self):
        _ProviderHandler.response_content = "not-json"
        server = ThreadingHTTPServer(("127.0.0.1", 0), _ProviderHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with patch.dict(os.environ, {
                "AI_BASE_URL": f"http://127.0.0.1:{server.server_port}/v1",
                "AI_API_KEY": "test-secret",
                "AI_TEXT_MODEL": "test-model",
                "AI_TIMEOUT_SECONDS": "2",
            }, clear=False):
                response = asyncio.run(AgentService().run(AgentRequest(
                    action="diagnose_error", student_input="Traceback Error", current_step={"title": "算法实现"},
                )))
            self.assertEqual(response.source, "fallback")
            self.assertTrue(response.next_action)
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
