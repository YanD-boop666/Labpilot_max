import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import isolation  # noqa: F401,E402  先隔离环境，再导入会读 .env 的模块
from app.services import store  # noqa: E402


class StoreTests(unittest.TestCase):
    def setUp(self):
        # 每个用例一个干净的库文件（放在工作区，避免系统临时目录不可写；每次运行前清空以保证可重复）
        db_dir = Path(__file__).resolve().parents[2] / ".labpilot-exec" / "test-db"
        db_dir.mkdir(parents=True, exist_ok=True)
        db_path = db_dir / f"{self._testMethodName}.db"
        for suffix in ("", "-wal", "-shm"):
            Path(str(db_path) + suffix).unlink(missing_ok=True)
        os.environ["LABPILOT_DB"] = str(db_path)

    def test_records_events_and_aggregates_overview(self):
        store.record("s1", "diagnose_error", step_id=3, step_title="算法实现", detail="point_order", code="print(1)")
        store.record("s1", "generate_hint", step_id=3, detail="progressive_hint")
        store.record("s1", "evidence", step_id=3, passed=False, detail="结果图尺寸为 480×320", code="x=1")
        store.record("s2", "evidence", step_id=3, passed=True, detail="全部断言通过", code="y=2")

        overview = store.teacher_overview()
        self.assertEqual(overview["sessions"], 2)
        self.assertEqual(overview["events"], 4)
        self.assertEqual(overview["evidence_runs"], 2)
        self.assertEqual(overview["evidence_passed"], 1)
        self.assertEqual(overview["evidence_pass_rate"], 50)
        self.assertEqual(overview["diagnoses"], 1)
        self.assertEqual(overview["hints"], 1)
        self.assertEqual(overview["top_problems"][0]["problem"], "point_order")
        self.assertEqual(len(overview["recent_sessions"]), 2)

    def test_session_summary_tracks_verified_steps(self):
        store.record("s1", "evidence", step_id=1, passed=True)
        store.record("s1", "evidence", step_id=2, passed=False)
        store.record("s1", "diagnose_error", step_id=2, detail="runtime_error")
        summary = store.session_summary("s1")
        self.assertEqual(summary["verified_steps"], [1])
        self.assertEqual(summary["evidence_runs"], 2)
        self.assertEqual(summary["evidence_pass_rate"], 50)
        self.assertEqual(summary["diagnoses"], 1)

    def test_code_body_is_not_stored(self):
        secret = "print('this is student code body')"
        store.record("s1", "evidence", code=secret, passed=True)
        events = store.session_events("s1")
        dumped = str(events)
        self.assertNotIn("student code body", dumped)
        self.assertIn("code_sha", dumped)

    def test_empty_session_falls_back_to_anonymous(self):
        store.record("", "diagnose_error", detail="unknown")
        self.assertEqual(store.session_summary("anonymous")["diagnoses"], 1)

    def test_event_timeline_is_newest_first(self):
        store.record("s1", "diagnose_error", detail="first")
        store.record("s1", "evidence", passed=True, detail="second")
        events = store.session_events("s1")
        self.assertEqual(events[0]["detail"], "second")
        self.assertEqual(events[1]["detail"], "first")


if __name__ == "__main__":
    unittest.main()
