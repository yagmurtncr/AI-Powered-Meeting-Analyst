import json
from datetime import datetime, timezone
from pathlib import Path

from meeting_nlp import format_time


def load_reports(outputs_dir="outputs"):
    reports = []
    for path in sorted(Path(outputs_dir).glob("*_analysis.json")):
        reports.append(json.loads(path.read_text(encoding="utf-8")))
    return reports


def iter_segment_documents(outputs_dir="outputs"):
    for report in load_reports(outputs_dir):
        yield from build_segment_documents(report)


def iter_report_documents(outputs_dir="outputs"):
    for report in load_reports(outputs_dir):
        yield build_report_document(report)


def build_segment_documents(report):
    meeting_id = Path(report.get("audio_path", "unknown")).stem
    todo_by_time = _todos_by_time(report)
    indexed_at = _now_iso()
    for segment_index, segment in enumerate(report.get("transcript", [])):
        time_label = format_time(segment["start"])
        todos = todo_by_time.get(time_label, [])
        yield {
            "id": f"{meeting_id}-{segment_index:05d}",
            "meeting_id": meeting_id,
            "meeting": report.get("audio_path", "unknown"),
            "segment_index": segment_index,
            "start": segment["start"],
            "end": segment["end"],
            "time": time_label,
            "speaker": segment["speaker"],
            "sentiment": segment.get("sentiment", "N/A"),
            "text": segment["text"],
            "keywords": report.get("keywords", []),
            "has_todo": bool(todos),
            "todo_ids": [todo.get("id") for todo in todos],
            "todo_statuses": [todo.get("status", "open") for todo in todos],
            "todo_priorities": [todo.get("priority", "normal") for todo in todos],
            "indexed_at": indexed_at,
        }


def build_report_document(report):
    meeting_id = Path(report.get("audio_path", "unknown")).stem
    todos = report.get("todo_list", [])
    return {
        "id": meeting_id,
        "meeting_id": meeting_id,
        "meeting": report.get("audio_path", "unknown"),
        "keywords": report.get("keywords", []),
        "speaker_sentiments": report.get("speaker_sentiments", {}),
        "model_summary": report.get("model_summary"),
        "model_summary_status": report.get("model_summary_status"),
        "model_summary_error": report.get("model_summary_error"),
        "executive_summary": report.get("executive_summary", []),
        "topic_timeline": report.get("topic_timeline", []),
        "action_items": report.get("action_items", []),
        "todo_list": todos,
        "todo_count": len(todos),
        "todo_statuses": sorted({todo.get("status", "open") for todo in todos}),
        "meeting_health": report.get("meeting_health", {}),
        "interaction_network": report.get("interaction_network", {}),
        "indexed_at": _now_iso(),
    }


def _todos_by_time(report):
    todos = {}
    for todo in report.get("todo_list", []):
        created_at = todo.get("created_at")
        if not created_at:
            continue
        todos.setdefault(created_at, []).append(todo)
    return todos


def _now_iso():
    return datetime.now(timezone.utc).isoformat()
