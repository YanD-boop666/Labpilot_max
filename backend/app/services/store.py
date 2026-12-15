"""轻量事件存储（SQLite，无 ORM）。

设计取舍：
- 只留"过程留痕"，不存学生代码正文 —— 只记 sha256 前缀与长度，避免把作业内容落库；
- 单文件 SQLite + WAL，够课程规模（一门课数百人、每次实验数十条事件）；
- 表结构刻意扁平，便于后续迁移到 PostgreSQL（见 README 路线图）。
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_LOCK = threading.Lock()
_BACKEND_DIR = Path(__file__).resolve().parents[2]


def _db_path() -> Path:
    configured = os.getenv("LABPILOT_DB", "").strip()
    path = Path(configured) if configured else _BACKEND_DIR / "data" / "labpilot.db"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _connect() -> sqlite3.Connection:
    connection = sqlite3.connect(_db_path(), timeout=5)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA journal_mode=WAL")
    return connection


_SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    first_seen TEXT NOT NULL,
    last_seen TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    experiment_code TEXT DEFAULT '',
    step_id INTEGER,
    step_title TEXT DEFAULT '',
    passed INTEGER,
    detail TEXT DEFAULT '',
    payload TEXT DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_events_session ON events(session_id, id);
CREATE INDEX IF NOT EXISTS idx_events_kind ON events(kind);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def init_db() -> None:
    with _LOCK, _connect() as connection:
        connection.executescript(_SCHEMA)


def record(
    session_id: str,
    kind: str,
    *,
    experiment_code: str = "",
    step_id: int | None = None,
    step_title: str = "",
    passed: bool | None = None,
    detail: str = "",
    code: str = "",
    payload: dict[str, Any] | None = None,
) -> None:
    """记录一条过程事件。code 只用于生成指纹，不落库。"""
    if not session_id:
        session_id = "anonymous"
    snapshot: dict[str, Any] = dict(payload or {})
    if code:
        snapshot["code_sha"] = hashlib.sha256(code.encode("utf-8")).hexdigest()[:16]
        snapshot["code_bytes"] = len(code.encode("utf-8"))
    timestamp = _now()
    with _LOCK, _connect() as connection:
        connection.executescript(_SCHEMA)
        connection.execute(
            "INSERT INTO sessions(id, first_seen, last_seen) VALUES(?,?,?) "
            "ON CONFLICT(id) DO UPDATE SET last_seen=excluded.last_seen",
            (session_id, timestamp, timestamp),
        )
        connection.execute(
            "INSERT INTO events(session_id, kind, experiment_code, step_id, step_title, passed, detail, payload, created_at) "
            "VALUES(?,?,?,?,?,?,?,?,?)",
            (
                session_id,
                kind,
                experiment_code,
                step_id,
                step_title,
                None if passed is None else int(bool(passed)),
                detail[:300],
                json.dumps(snapshot, ensure_ascii=False)[:2000],
                timestamp,
            ),
        )


def teacher_overview(limit: int = 20) -> dict[str, Any]:
    """教师端概览：班级整体情况 + 需要干预的会话。"""
    with _LOCK, _connect() as connection:
        connection.executescript(_SCHEMA)
        sessions = connection.execute("SELECT COUNT(*) AS n FROM sessions").fetchone()["n"]
        events = connection.execute("SELECT COUNT(*) AS n FROM events").fetchone()["n"]
        evidence = connection.execute(
            "SELECT COUNT(*) AS total, COALESCE(SUM(passed), 0) AS passed FROM events WHERE kind='evidence'"
        ).fetchone()
        diagnoses = connection.execute(
            "SELECT COUNT(*) AS n FROM events WHERE kind='diagnose_error'"
        ).fetchone()["n"]
        hints = connection.execute(
            "SELECT COUNT(*) AS n FROM events WHERE kind='generate_hint'"
        ).fetchone()["n"]
        problem_rows = connection.execute(
            "SELECT detail, COUNT(*) AS n FROM events WHERE kind='diagnose_error' AND detail <> '' "
            "GROUP BY detail ORDER BY n DESC LIMIT 5"
        ).fetchall()
        recent_rows = connection.execute(
            "SELECT session_id, MAX(created_at) AS last_seen, COUNT(*) AS events "
            "FROM events GROUP BY session_id ORDER BY last_seen DESC LIMIT ?",
            (limit,),
        ).fetchall()

    total_evidence = int(evidence["total"] or 0)
    return {
        "sessions": int(sessions),
        "events": int(events),
        "evidence_runs": total_evidence,
        "evidence_passed": int(evidence["passed"] or 0),
        "evidence_pass_rate": round((evidence["passed"] or 0) / total_evidence * 100) if total_evidence else 0,
        "diagnoses": int(diagnoses),
        "hints": int(hints),
        "top_problems": [{"problem": row["detail"], "count": int(row["n"])} for row in problem_rows],
        "recent_sessions": [
            {
                "session_id": row["session_id"],
                "last_seen": row["last_seen"],
                "events": int(row["events"]),
                "summary": session_summary(row["session_id"]),
            }
            for row in recent_rows
        ],
    }


def session_summary(session_id: str) -> dict[str, Any]:
    """单个会话的关键指标：做到第几步、证据通过情况、诊断/提示次数。"""
    with _LOCK, _connect() as connection:
        connection.executescript(_SCHEMA)
        steps = connection.execute(
            "SELECT DISTINCT step_id FROM events WHERE session_id=? AND kind='evidence' AND passed=1 AND step_id IS NOT NULL",
            (session_id,),
        ).fetchall()
        evidence = connection.execute(
            "SELECT COUNT(*) AS total, COALESCE(SUM(passed), 0) AS passed FROM events "
            "WHERE session_id=? AND kind='evidence'",
            (session_id,),
        ).fetchone()
        diagnoses = connection.execute(
            "SELECT COUNT(*) AS n FROM events WHERE session_id=? AND kind='diagnose_error'",
            (session_id,),
        ).fetchone()["n"]
        hints = connection.execute(
            "SELECT COUNT(*) AS n FROM events WHERE session_id=? AND kind='generate_hint'",
            (session_id,),
        ).fetchone()["n"]
        last = connection.execute(
            "SELECT kind, detail, created_at FROM events WHERE session_id=? ORDER BY id DESC LIMIT 1",
            (session_id,),
        ).fetchone()

    total = int(evidence["total"] or 0)
    return {
        "verified_steps": sorted(int(row["step_id"]) for row in steps),
        "evidence_runs": total,
        "evidence_pass_rate": round((evidence["passed"] or 0) / total * 100) if total else 0,
        "diagnoses": int(diagnoses),
        "hints": int(hints),
        "last_action": (last["kind"] if last else ""),
        "last_detail": (last["detail"] if last else ""),
        "last_at": (last["created_at"] if last else ""),
    }


def session_events(session_id: str, limit: int = 100) -> list[dict[str, Any]]:
    with _LOCK, _connect() as connection:
        connection.executescript(_SCHEMA)
        rows = connection.execute(
            "SELECT kind, step_id, step_title, passed, detail, payload, created_at FROM events "
            "WHERE session_id=? ORDER BY id DESC LIMIT ?",
            (session_id, limit),
        ).fetchall()
    return [
        {
            "kind": row["kind"],
            "step_id": row["step_id"],
            "step_title": row["step_title"],
            "passed": None if row["passed"] is None else bool(row["passed"]),
            "detail": row["detail"],
            "payload": json.loads(row["payload"]) if row["payload"] else {},
            "at": row["created_at"],
        }
        for row in rows
    ]
