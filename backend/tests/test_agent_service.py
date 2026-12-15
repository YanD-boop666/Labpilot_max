import asyncio
import json
import os
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

import isolation  # noqa: F401  必须早于 app.main，避免读取本机 .env 的本地模型配置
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


class ResponseCoercionTests(unittest.TestCase):
    """模型返回的字段类型不规范时，不应整条结果作废（真实踩过的坑）。"""

    def test_numeric_step_and_missing_lists_are_coerced(self):
        service = AgentService()
        payload = AgentRequest(action="generate_hint", current_step={"id": 3, "title": "算法实现"})
        response = service._validated_response(payload, {
            "step": 3,                      # 模型把步骤写成数字
            "hint": 1.5,                    # 数字提示
            "next_action": "重新运行",
            "hint_level": "2",              # 字符串层数
            "severity": "HIGH",             # 大写
            "possible_causes": "顺序不一致",  # 字符串代替数组
            "learning_points": None,
        })
        self.assertEqual(response.step, "3")
        self.assertEqual(response.hint, "1.5")
        self.assertEqual(response.hint_level, 2)
        self.assertEqual(response.severity, "high")  # 大小写不敏感，规范为小写
        self.assertEqual(response.possible_causes, ["顺序不一致"])
        self.assertEqual(response.learning_points, [])

    def test_illegal_severity_falls_back(self):
        service = AgentService()
        payload = AgentRequest(action="diagnose_error")
        response = service._validated_response(payload, {"diagnosis": "顺序不对", "severity": "critical"})
        self.assertEqual(response.severity, "medium")


class VisionFallbackMessageTests(unittest.TestCase):
    """兜底文案不能把"调用失败"说成"没配置"，这会误导排查。"""

    def test_configured_but_failed_reports_failure(self):
        response = AgentService().fallback(
            AgentRequest(action="analyze_image"), "cloud 模型：provider request timed out"
        )
        self.assertIn("调用未成功", response.diagnosis)
        self.assertIn("重试", response.next_action)
        self.assertNotIn("没有配置", response.image_summary)

    def test_unconfigured_reports_missing_config(self):
        response = AgentService().fallback(AgentRequest(action="analyze_image"))
        self.assertIn("没有配置", response.image_summary)
        self.assertIn("AI_VISION_MODEL", response.diagnosis)


class StreamTraceTests(unittest.IsolatedAsyncioTestCase):
    """流式接口只负责"把过程讲清楚"，判定逻辑与 run() 完全一致。"""

    def _env(self):
        return patch.dict(os.environ, {
            "AI_PROVIDER": "cloud",
            "AI_BASE_URL": "http://127.0.0.1:9/v1",
            "AI_API_KEY": "test",
            "AI_TEXT_MODEL": "test",
        })

    async def test_stream_emits_stage_trace_and_result(self):
        service = AgentService()
        payload = AgentRequest(action="generate_hint", current_step={"id": 3, "title": "算法实现"})
        events = []
        with self._env(), patch.object(service, "_call_model", return_value={"hint": "检查角点顺序", "next_action": "重新运行"}):
            async for event in service.stream(payload):
                events.append(event)
        kinds = [event["type"] for event in events]
        self.assertEqual(kinds[0], "stage")
        self.assertIn("trace", kinds)
        self.assertEqual(kinds[-1], "result")
        self.assertEqual(events[-1]["response"]["source"], "model")
        self.assertEqual(events[-1]["response"]["hint"], "检查角点顺序")

    async def test_stream_falls_back_and_says_why(self):
        service = AgentService()
        payload = AgentRequest(action="generate_hint")
        events = []
        with self._env(), patch.object(service, "_call_model", side_effect=RuntimeError("boom")):
            async for event in service.stream(payload):
                events.append(event)
        self.assertEqual(events[-1]["type"], "result")
        self.assertEqual(events[-1]["response"]["source"], "fallback")
        failed = [event for event in events if event["type"] == "trace" and event.get("state") == "failed"]
        self.assertTrue(failed, "降级时必须给出失败轨迹")


class ChainBudgetTests(unittest.IsolatedAsyncioTestCase):
    """候选链总预算：首个模型失败后不应无止境地等下一个慢模型。"""

    async def test_budget_skips_remaining_providers(self):
        service = AgentService()
        payload = AgentRequest(action="generate_hint", current_step={"id": 3, "title": "算法实现"})
        calls = []

        def fake_call(_payload, provider):
            calls.append(provider.name)
            raise RuntimeError("boom")

        with patch.dict(os.environ, {
            "AI_PROVIDER": "cloud",
            "AI_BASE_URL": "http://127.0.0.1:9/v1",
            "AI_API_KEY": "test",
            "AI_TEXT_MODEL": "test",
            "AI_LOCAL_BASE_URL": "http://127.0.0.1:9/v1",
            "AI_LOCAL_TEXT_MODEL": "local-model",
            "AI_CHAIN_BUDGET_SECONDS": "0",
        }), patch.object(service, "_call_model", side_effect=fake_call):
            response = await service.run(payload)

        self.assertEqual(response.source, "fallback")
        self.assertEqual(len(calls), 1, "预算用尽后不应再尝试第二个候选")


if __name__ == "__main__":
    unittest.main()
