"""试点数据汇总：读事件库 + 问卷 CSV，生成可贴进方案的报告。

用法（在项目根目录）：
    .\\backend\\.venv\\Scripts\\python scripts\\pilot_report.py
    .\\backend\\.venv\\Scripts\\python scripts\\pilot_report.py --questionnaire pilot/questionnaire_filled.csv --since-days 7

设计原则：
- 只统计真实记录，缺数据就写"未采集"，绝不用估算值填充；
- 指标定义与 docs/试点采集包.md 保持一致。
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import mean

PROJECT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_DIR / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.services import store  # noqa: E402

QUESTION_LABELS = {
    "q1_faster": "更快定位问题",
    "q2_hint_socratic": "提示促使自己思考",
    "q3_evidence_trust": "运行核验结果可信",
    "q4_easy": "操作足够简单",
    "q5_continue": "愿意继续使用",
}


def fmt_minutes(value: float | None) -> str:
    if value is None:
        return "未采集"
    if value < 1:
        return f"{int(round(value * 60))} 秒"
    return f"{value} 分钟"


def parse_time(value: str) -> datetime | None:
    try:
        return datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def iter_sessions() -> list[str]:
    overview = store.teacher_overview(limit=500)
    return [item["session_id"] for item in overview["recent_sessions"]]


def collect_metrics(since_days: int | None) -> dict:
    cutoff = None
    if since_days:
        cutoff = datetime.now(timezone.utc) - timedelta(days=since_days)

    sessions = iter_sessions()
    per_session = []
    durations: list[float] = []
    total_hints = 0
    total_verified = 0
    first_pass_sessions = 0

    for session_id in sessions:
        events = list(reversed(store.session_events(session_id, limit=500)))  # 时间正序
        if cutoff:
            events = [event for event in events if (parse_time(event["at"]) or cutoff) >= cutoff]
        if not events:
            continue

        hints = sum(1 for event in events if event["kind"] == "generate_hint")
        diagnoses = sum(1 for event in events if event["kind"] == "diagnose_error")
        first_evidence = next((event for event in events if event["kind"] == "evidence"), None)
        if first_evidence and first_evidence.get("passed"):
            first_pass_sessions += 1

        first_run: dict[int, datetime] = {}
        first_pass: dict[int, datetime] = {}
        for event in events:
            if event["kind"] != "evidence" or event["step_id"] is None:
                continue
            moment = parse_time(event["at"])
            if moment is None:
                continue
            step = int(event["step_id"])
            first_run.setdefault(step, moment)
            if event.get("passed"):
                first_pass.setdefault(step, moment)

        session_durations = []
        for step, passed_at in first_pass.items():
            started = first_run.get(step)
            if started:
                minutes = round((passed_at - started).total_seconds() / 60, 1)
                session_durations.append(minutes)
                durations.append(minutes)

        verified = len(first_pass)
        total_hints += hints
        total_verified += verified
        per_session.append({
            "session_id": session_id,
            "events": len(events),
            "verified_steps": sorted(first_pass.keys()),
            "verified_count": verified,
            "hints": hints,
            "diagnoses": diagnoses,
            "step_minutes": session_durations,
        })

    return {
        "sessions": len(per_session),
        "events": sum(item["events"] for item in per_session),
        "per_session": per_session,
        "avg_minutes_to_pass": round(mean(durations), 1) if durations else None,
        "median_minutes_to_pass": round(sorted(durations)[len(durations) // 2], 1) if durations else None,
        "first_pass_rate": round(first_pass_sessions / len(per_session) * 100) if per_session else None,
        "hint_per_verified_step": round(total_hints / total_verified, 2) if total_verified else None,
        "total_hints": total_hints,
        "total_verified_steps": total_verified,
    }


def read_questionnaire(path: Path | None) -> dict:
    if path is None or not path.is_file():
        return {"answered": 0, "means": {}, "avg_debugging": None, "notes": [], "skipped": True}

    rows = []
    with path.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            session_id = (row.get("session_id") or "").strip()
            if not session_id or session_id.upper().startswith("EXAMPLE"):
                continue
            rows.append(row)

    means = {}
    for key, label in QUESTION_LABELS.items():
        values = []
        for row in rows:
            raw = (row.get(key) or "").strip()
            if raw.isdigit() and 1 <= int(raw) <= 5:
                values.append(int(raw))
        means[label] = round(mean(values), 2) if values else None

    debugging = []
    for row in rows:
        raw = (row.get("minutes_debugging") or "").strip()
        if raw.isdigit():
            debugging.append(int(raw))

    notes = [(row.get("note") or "").strip() for row in rows if (row.get("note") or "").strip()]

    return {
        "answered": len(rows),
        "means": means,
        "avg_debugging": round(mean(debugging), 1) if debugging else None,
        "notes": notes[:10],
        "skipped": False,
    }


def render_markdown(metrics: dict, survey: dict, since_days: int | None) -> str:
    window = f"最近 {since_days} 天" if since_days else "全部记录"
    lines = [
        "# LabPilot 试点数据汇总",
        "",
        f"- 统计范围：{window}",
        f"- 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"- 数据来源：`backend/data/labpilot.db`（只含动作与结果指纹，不含代码正文）",
        "",
        "## 一、系统自动采集",
        "",
        "| 指标 | 数值 | 说明 |",
        "| --- | --- | --- |",
        f"| 试用人数（会话数） | {metrics['sessions']} | 有 ≥1 条记录的不同会话 |",
        f"| 事件总数 | {metrics['events']} | 诊断/提示/运行核验等 |",
        f"| 单步排错平均耗时 | {fmt_minutes(metrics['avg_minutes_to_pass'])} | 首次运行 → 首次通过验收 |",
        f"| 单步排错中位耗时 | {fmt_minutes(metrics['median_minutes_to_pass'])} | 抗极端值 |",
        f"| 首次运行即通过率 | {metrics['first_pass_rate'] if metrics['first_pass_rate'] is not None else '未采集'}% | 首次运行核验就通过的会话占比 |",
        f"| 提示依赖度 | {metrics['hint_per_verified_step'] if metrics['hint_per_verified_step'] is not None else '未采集'} | 提示次数 ÷ 已验收步骤数 |",
        "",
        "## 二、会话明细",
        "",
        "| 会话 | 事件 | 已验收步骤 | 诊断 | 提示 | 各步耗时(分钟) |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for item in metrics["per_session"]:
        steps = "/".join(str(step) for step in item["verified_steps"]) or "—"
        minutes = ", ".join(fmt_minutes(value) for value in item["step_minutes"]) or "—"
        lines.append(f"| {item['session_id']} | {item['events']} | Step {steps} | {item['diagnoses']} | {item['hints']} | {minutes} |")

    lines += ["", "## 三、主观评价（问卷）", ""]
    if survey.get("skipped"):
        lines.append("未提供问卷 CSV，本节跳过（`--questionnaire pilot/questionnaire_filled.csv`）。")
    elif survey["answered"] == 0:
        lines.append("问卷文件里没有有效记录（示例行会被忽略）。")
    else:
        lines.append(f"有效问卷：**{survey['answered']}** 份")
        lines.append("")
        lines.append("| 题目 | 均值(1–5) |")
        lines.append("| --- | --- |")
        for label, value in survey["means"].items():
            lines.append(f"| {label} | {value if value is not None else '—'} |")
        if survey["avg_debugging"] is not None:
            lines.append("")
            lines.append(f"自报排错耗时均值：**{survey['avg_debugging']} 分钟**（可与上表系统计时交叉验证）")
        if survey["notes"]:
            lines += ["", "开放题摘录："] + [f"- {note}" for note in survey["notes"]]

    lines += [
        "",
        "## 四、表述规范提醒",
        "",
        "- 样本量直接写实际人数，不写\"大规模验证\"；",
        "- 无对照组时写\"单组前后对比\"；",
        "- 所有比率都注明分母（例如\"通过率 50%（2/4）\"）。",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="汇总 LabPilot 试点数据")
    parser.add_argument("--questionnaire", type=Path, default=None, help="问卷 CSV 路径")
    parser.add_argument("--since-days", type=int, default=None, help="只统计最近 N 天")
    parser.add_argument("--out", type=Path, default=PROJECT_DIR / ".labpilot-exec" / "pilot", help="输出目录")
    args = parser.parse_args()

    metrics = collect_metrics(args.since_days)
    survey = read_questionnaire(args.questionnaire)
    args.out.mkdir(parents=True, exist_ok=True)

    report = render_markdown(metrics, survey, args.since_days)
    (args.out / "pilot_report.md").write_text(report, encoding="utf-8")

    with (args.out / "pilot_metrics.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["指标", "数值"])
        writer.writerow(["会话数", metrics["sessions"]])
        writer.writerow(["事件总数", metrics["events"]])
        writer.writerow(["单步平均耗时(分钟)", metrics["avg_minutes_to_pass"] or ""])
        writer.writerow(["单步中位耗时(分钟)", metrics["median_minutes_to_pass"] or ""])
        writer.writerow(["首次通过率(%)", metrics["first_pass_rate"] if metrics["first_pass_rate"] is not None else ""])
        writer.writerow(["提示依赖度", metrics["hint_per_verified_step"] if metrics["hint_per_verified_step"] is not None else ""])
        writer.writerow(["有效问卷", survey["answered"]])

    print(report)
    print(f"\n已写入：{args.out / 'pilot_report.md'}")
    print(f"已写入：{args.out / 'pilot_metrics.csv'}")


if __name__ == "__main__":
    main()
