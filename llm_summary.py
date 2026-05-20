import os

import requests

from meeting_nlp import build_transcript_text


DEFAULT_OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
DEFAULT_OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.1:8b")
DEFAULT_TIMEOUT_SECONDS = int(os.getenv("OLLAMA_TIMEOUT_SECONDS", "60"))


def generate_llm_summary(
    report,
    url=DEFAULT_OLLAMA_URL,
    model=DEFAULT_OLLAMA_MODEL,
    timeout=DEFAULT_TIMEOUT_SECONDS,
):
    transcript = build_transcript_text(report.get("transcript", []))
    if not transcript.strip():
        return "Özet üretmek için döküm bulunamadı."

    prompt = f"""
Sen Türkçe konuşan bir toplantı analisti asistanısın.
Aşağıdaki toplantı dökümünden kısa ama işlevsel bir rapor çıkar.

Format:
1. Yönetici Özeti
2. Alınan Kararlar
3. Aksiyon Maddeleri
4. Riskler / Belirsizlikler
5. Takip Soruları

Döküm:
{transcript[:12000]}
""".strip()

    response = requests.post(
        f"{url.rstrip('/')}/api/generate",
        json={
            "model": model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0.2},
        },
        timeout=timeout,
    )
    response.raise_for_status()
    return response.json().get("response", "").strip()


def try_generate_llm_summary(report):
    try:
        summary = generate_llm_summary(report)
    except Exception as exc:
        return {
            "summary": None,
            "status": "unavailable",
            "error": str(exc),
            "model": DEFAULT_OLLAMA_MODEL,
            "url": DEFAULT_OLLAMA_URL,
        }

    return {
        "summary": summary,
        "status": "ok",
        "error": None,
        "model": DEFAULT_OLLAMA_MODEL,
        "url": DEFAULT_OLLAMA_URL,
    }
