import os
from dataclasses import asdict
from pathlib import Path
from uuid import uuid4

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, Query, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from elastic_meeting_memory import (
    answer_from_elastic,
    create_client,
    index_outputs,
    index_report_document,
    index_segment_document,
)
from ffmpeg_utils import configure_local_ffmpeg
from llm_summary import generate_llm_summary
from meeting_memory import answer_from_memory, build_memory_index
from meeting_nlp import build_meeting_report, save_report
from meeting_reports import build_report_document, build_segment_documents, load_reports
from meeting_store import (
    accept_identity_suggestion,
    get_report_from_db,
    get_speaker_aliases,
    list_identity_suggestions,
    list_meetings,
    save_report_to_db,
    set_speaker_alias,
    update_todo_status,
)
from realtime_session import RealtimeMeetingSession
from summary_model import try_generate_model_summary


load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"
OUTPUT_DIR = BASE_DIR / "outputs"
STATIC_DIR = BASE_DIR / "static"

UPLOAD_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

app = FastAPI(title="AI-Powered Meeting Analyst")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

_pipeline = None
_realtime_sessions = {}


@app.get("/")
def ui():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
def health():
    elastic_status = "unavailable"
    elastic_error = None
    try:
        create_client()
        elastic_status = "ok"
    except RuntimeError as exc:
        elastic_error = str(exc)

    return {
        "status": "ok",
        "elastic_url": os.getenv("ELASTICSEARCH_URL", "http://localhost:9200"),
        "elastic_status": elastic_status,
        "elastic_error": elastic_error,
        "ollama_url": os.getenv("OLLAMA_URL", "http://localhost:11434"),
        "ollama_model": os.getenv("OLLAMA_MODEL", "llama3.1:8b"),
        "summary_model": os.getenv(
            "SUMMARY_MODEL_NAME",
            "TURKCELL/roberta-base-turkish-uncased",
        ),
        "llm_fallback": os.getenv("ENABLE_LLM_FALLBACK", "false"),
    }


@app.get("/api/reports")
def list_reports():
    rows = list_meetings()
    if rows:
        return [
            {
                "meeting": row["audio_path"],
                "meeting_id": row["meeting_id"],
                "speaker_count": row["speaker_count"] or 0,
                "health_score": row["health_score"] or 0,
                "todo_count": row["todo_count"] or 0,
                "topic_count": row["topic_count"] or 0,
            }
            for row in rows
        ]

    return _list_reports_from_json()


@app.get("/api/reports/{meeting_id}")
def get_report(meeting_id: str):
    report = get_report_from_db(meeting_id)
    if report:
        return report

    for report in load_reports(OUTPUT_DIR):
        if Path(report.get("audio_path", "")).stem == meeting_id:
            return report
    raise HTTPException(status_code=404, detail="Rapor bulunamadı.")


@app.get("/api/reports/{meeting_id}/export/{export_format}")
def export_report(meeting_id: str, export_format: str):
    if export_format not in {"json", "md"}:
        raise HTTPException(status_code=400, detail="Desteklenmeyen export formatı.")

    suffix = "analysis.json" if export_format == "json" else "report.md"
    report = _find_report(meeting_id)
    save_report(report, OUTPUT_DIR)
    path = OUTPUT_DIR / f"{meeting_id}_{suffix}"

    if not path.exists():
        raise HTTPException(status_code=404, detail="Export dosyası bulunamadı.")

    media_type = "application/json" if export_format == "json" else "text/markdown"
    filename = f"{meeting_id}.{export_format}"
    return FileResponse(path, media_type=media_type, filename=filename)


@app.post("/api/analyze")
async def analyze_upload(file: UploadFile = File(...)):
    if not file.filename:
        raise HTTPException(status_code=400, detail="Dosya adı boş olamaz.")

    suffix = Path(file.filename).suffix or ".wav"
    upload_path = UPLOAD_DIR / f"{uuid4().hex}{suffix}"
    upload_path.write_bytes(await file.read())

    ffmpeg_bin = configure_local_ffmpeg(BASE_DIR)
    pipeline = _get_pipeline()
    segments = pipeline.analyze_audio(str(upload_path))
    report = build_meeting_report(str(upload_path), segments)
    if pipeline.last_preprocess_result:
        report["preprocessing"] = asdict(pipeline.last_preprocess_result)
    _attach_auto_model_summary(report)
    json_path, md_path = save_report(report, OUTPUT_DIR)
    meeting_id = save_report_to_db(report)
    identity_status = _try_process_speaker_identity(report)
    elastic_indexed = _try_index_report(report)
    report["speaker_identity_suggestions"] = list_identity_suggestions(meeting_id)

    return {
        "report": report,
        "json_path": str(json_path),
        "markdown_path": str(md_path),
        "meeting_id": meeting_id,
        "ffmpeg_bin": str(ffmpeg_bin) if ffmpeg_bin else None,
        "elastic_indexed": elastic_indexed,
        "speaker_identity": identity_status,
    }


@app.post("/api/reports/{meeting_id}/todos/{todo_id}/status")
def set_todo_status(meeting_id: str, todo_id: str, payload: dict):
    status = str(payload.get("status", "open"))
    if status not in {"open", "done", "ignored"}:
        raise HTTPException(status_code=400, detail="Geçersiz todo durumu.")

    updated = update_todo_status(meeting_id, todo_id, status)
    if not updated:
        raise HTTPException(status_code=404, detail="Todo bulunamadı.")

    report = get_report_from_db(meeting_id)
    if report:
        for todo in report.get("todo_list", []):
            if todo["id"] == todo_id:
                todo["status"] = status
        save_report_to_db(report)
        save_report(report, OUTPUT_DIR)

    return {"meeting_id": meeting_id, "todo_id": todo_id, "status": status}


@app.post("/api/reports/{meeting_id}/speakers/{speaker_label}/alias")
def set_alias(meeting_id: str, speaker_label: str, payload: dict):
    display_name = str(payload.get("display_name", "")).strip()
    if not display_name:
        raise HTTPException(status_code=400, detail="display_name boş olamaz.")

    updated = set_speaker_alias(meeting_id, speaker_label, display_name)
    if not updated:
        raise HTTPException(status_code=500, detail="Speaker alias kaydedilemedi.")

    report = get_report_from_db(meeting_id)
    if report:
        report["speaker_aliases"] = get_speaker_aliases(meeting_id)
        report["speaker_identity_suggestions"] = list_identity_suggestions(meeting_id)
        save_report(report, OUTPUT_DIR)

    return {
        "meeting_id": meeting_id,
        "speaker_label": speaker_label,
        "display_name": display_name,
    }


@app.post("/api/reports/{meeting_id}/speaker-identity/process")
def process_speaker_identity(meeting_id: str):
    report = _find_report(meeting_id)
    identity_status = _try_process_speaker_identity(report)
    updated_report = _find_report(meeting_id)
    updated_report["speaker_identity_suggestions"] = list_identity_suggestions(meeting_id)
    return {
        "meeting_id": meeting_id,
        "speaker_identity": identity_status,
        "report": updated_report,
    }


@app.post("/api/reports/{meeting_id}/speaker-identity/suggestions/{suggestion_id}/accept")
def accept_speaker_identity(meeting_id: str, suggestion_id: int):
    accepted = accept_identity_suggestion(meeting_id, suggestion_id)
    if not accepted:
        raise HTTPException(status_code=404, detail="Speaker identity önerisi bulunamadı.")

    report = _find_report(meeting_id)
    report["speaker_aliases"] = get_speaker_aliases(meeting_id)
    report["speaker_identity_suggestions"] = list_identity_suggestions(meeting_id)
    save_report(report, OUTPUT_DIR)
    _try_index_report(report)
    return {
        "meeting_id": meeting_id,
        "accepted": accepted,
        "report": report,
    }


@app.post("/api/reports/{meeting_id}/llm-summary")
def summarize_report(meeting_id: str):
    report = _find_report(meeting_id)
    try:
        summary = generate_llm_summary(report)
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"LLM özeti üretilemedi: {exc}") from exc

    report["model_summary"] = summary
    save_report(report, OUTPUT_DIR)
    _try_index_report(report)
    return {"meeting_id": meeting_id, "model_summary": summary}


@app.post("/api/index/local")
def index_local():
    index_path, count = build_memory_index(outputs_dir=OUTPUT_DIR)
    return {"index_path": str(index_path), "segment_count": count}


@app.post("/api/index/elastic")
def index_elastic():
    try:
        report_count, segment_count = index_outputs(outputs_dir=OUTPUT_DIR)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    return {"report_count": report_count, "segment_count": segment_count}


@app.get("/api/search")
def search(
    q: str = Query(..., min_length=2),
    backend: str = Query("local", pattern="^(local|elastic)$"),
    top_k: int = Query(5, ge=1, le=20),
    meeting_id: str | None = None,
    speaker: str | None = None,
    todo_status: str | None = Query(None, pattern="^(open|done|ignored)$"),
    date_from: str | None = None,
    date_to: str | None = None,
):
    if backend == "elastic":
        try:
            return answer_from_elastic(
                q,
                top_k=top_k,
                meeting_id=meeting_id,
                speaker=speaker,
                todo_status=todo_status,
                date_from=date_from,
                date_to=date_to,
            )
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    return answer_from_memory(
        q,
        top_k=top_k,
        meeting_id=meeting_id,
        speaker=speaker,
        todo_status=todo_status,
        date_from=date_from,
        date_to=date_to,
    )


@app.post("/api/realtime/{meeting_id}/segment")
def add_realtime_segment(meeting_id: str, payload: dict):
    required = {"start", "end", "speaker", "text"}
    missing = required - set(payload)
    if missing:
        raise HTTPException(status_code=400, detail=f"Eksik alanlar: {sorted(missing)}")

    session = _realtime_sessions.setdefault(meeting_id, RealtimeMeetingSession(meeting_id))
    result = session.add_segment(
        float(payload["start"]),
        float(payload["end"]),
        str(payload["speaker"]),
        str(payload["text"]),
        str(payload.get("sentiment", "N/A")),
    )
    result["elastic_indexed"] = _try_index_realtime_segment(meeting_id, result["segment"])
    return result


@app.get("/api/realtime/{meeting_id}")
def get_realtime_snapshot(meeting_id: str):
    session = _realtime_sessions.get(meeting_id)
    if not session:
        raise HTTPException(status_code=404, detail="Canlı oturum bulunamadı.")
    return session.build_live_snapshot()


@app.websocket("/ws/realtime/{meeting_id}")
async def realtime_socket(websocket: WebSocket, meeting_id: str):
    await websocket.accept()
    session = _realtime_sessions.setdefault(meeting_id, RealtimeMeetingSession(meeting_id))
    try:
        while True:
            payload = await websocket.receive_json()
            result = session.add_segment(
                float(payload["start"]),
                float(payload["end"]),
                str(payload["speaker"]),
                str(payload["text"]),
                str(payload.get("sentiment", "N/A")),
            )
            _try_index_realtime_segment(meeting_id, result["segment"])
            await websocket.send_json(result)
    except WebSocketDisconnect:
        return


def _get_pipeline():
    global _pipeline
    if _pipeline is None:
        from meeting_pipeline import MeetingAnalysisPipeline, PipelineConfig

        _pipeline = MeetingAnalysisPipeline(
            PipelineConfig(
                hf_token=os.getenv("HF_TOKEN"),
                whisper_model_name=os.getenv("WHISPER_MODEL_NAME", "medium"),
                max_analysis_duration_seconds=int(
                    os.getenv("MAX_ANALYSIS_DURATION_SECONDS", "180")
                ),
            )
        ).load()
    return _pipeline


def _attach_auto_model_summary(report):
    result = try_generate_model_summary(report)
    report["model_summary"] = result["summary"]
    report["model_summary_status"] = result["status"]
    report["model_summary_error"] = result["error"]
    report["model_summary_model"] = result["model"]
    report["model_summary_backend"] = result.get("backend")


def _try_process_speaker_identity(report):
    try:
        from speaker_identity import DEFAULT_MODEL, process_report

        results = process_report(report, model_name=DEFAULT_MODEL)
        return {
            "status": "ok",
            "model": DEFAULT_MODEL,
            "speakers": results,
        }
    except Exception as exc:
        return {
            "status": "unavailable",
            "model": "resemblyzer",
            "error": str(exc),
        }


def _find_report(meeting_id):
    report = get_report_from_db(meeting_id)
    if report:
        return report

    for report in load_reports(OUTPUT_DIR):
        if Path(report.get("audio_path", "")).stem == meeting_id:
            return report
    raise HTTPException(status_code=404, detail="Rapor bulunamadı.")


def _try_index_report(report):
    try:
        index_report_document(build_report_document(report))
        for document in build_segment_documents(report):
            index_segment_document(document)
        return True
    except RuntimeError:
        return False


def _try_index_realtime_segment(meeting_id, segment):
    document = {
        "id": f"{meeting_id}-{len(_realtime_sessions[meeting_id].segments) - 1:05d}",
        "meeting_id": meeting_id,
        "meeting": meeting_id,
        "segment_index": len(_realtime_sessions[meeting_id].segments) - 1,
        "start": segment["start"],
        "end": segment["end"],
        "time": f"{int(segment['start']//60):02d}:{int(segment['start']%60):02d}",
        "speaker": segment["speaker"],
        "sentiment": segment.get("sentiment", "N/A"),
        "text": segment["text"],
        "keywords": [],
    }
    try:
        index_segment_document(document)
        return True
    except RuntimeError:
        return False


def _list_reports_from_json():
    reports = load_reports(OUTPUT_DIR)
    return [
        {
            "meeting": report.get("audio_path"),
            "meeting_id": Path(report.get("audio_path", "")).stem,
            "speaker_count": report.get("meeting_health", {}).get("speaker_count", 0),
            "health_score": report.get("meeting_health", {}).get("health_score", 0),
            "todo_count": len(report.get("todo_list", [])),
            "topic_count": len(report.get("topic_timeline", [])),
        }
        for report in reports
    ]
