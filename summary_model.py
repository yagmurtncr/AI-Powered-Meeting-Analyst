import os
import re

import torch
import torch.nn.functional as F
from transformers import AutoModel, AutoTokenizer

from llm_summary import try_generate_llm_summary


DEFAULT_SUMMARY_MODEL = os.getenv(
    "SUMMARY_MODEL_NAME",
    "TURKCELL/roberta-base-turkish-uncased",
)
SUMMARY_SENTENCE_COUNT = int(os.getenv("SUMMARY_SENTENCE_COUNT", "5"))
ENABLE_LLM_FALLBACK = os.getenv("ENABLE_LLM_FALLBACK", "false").lower() == "true"

_encoder = None
_tokenizer = None


def try_generate_model_summary(report):
    try:
        summary = generate_model_summary(report)
    except Exception as exc:
        if ENABLE_LLM_FALLBACK:
            fallback = try_generate_llm_summary(report)
            if fallback["status"] == "ok":
                fallback["status"] = "ok_llm_fallback"
                fallback["backend"] = "ollama"
                return fallback

        return {
            "summary": None,
            "status": "unavailable",
            "error": str(exc),
            "model": DEFAULT_SUMMARY_MODEL,
            "backend": "extractive_transformer",
        }

    return {
        "summary": summary,
        "status": "ok",
        "error": None,
        "model": DEFAULT_SUMMARY_MODEL,
        "backend": "extractive_transformer",
    }


def generate_model_summary(report):
    candidates = _build_candidate_sentences(report)
    if not candidates:
        return "Özet üretmek için yeterli metin bulunamadı."

    embeddings = _embed_texts([item["text"] for item in candidates])
    centroid = embeddings.mean(dim=0, keepdim=True)
    semantic_scores = F.cosine_similarity(embeddings, centroid, dim=1)

    scored = []
    for index, item in enumerate(candidates):
        score = float(semantic_scores[index])
        score += _importance_bonus(item["text"])
        scored.append((score, item))

    selected = sorted(scored, key=lambda item: item[0], reverse=True)[
        :SUMMARY_SENTENCE_COUNT
    ]
    selected_items = sorted(selected, key=lambda item: item[1]["start"])

    return "\n".join(
        f"- [{item['time']}] {item['speaker']}: {item['text']}"
        for _, item in selected_items
    )


def _build_candidate_sentences(report):
    candidates = []
    for segment in report.get("transcript", []):
        for sentence in _split_sentences(segment.get("text", "")):
            if len(sentence.split()) < 4:
                continue
            candidates.append(
                {
                    "start": segment["start"],
                    "time": _format_time(segment["start"]),
                    "speaker": segment["speaker"],
                    "text": sentence,
                }
            )
    return candidates


def _embed_texts(texts):
    return embed_texts(texts)


def embed_texts(texts):
    tokenizer, encoder = _get_encoder()
    encoded = tokenizer(
        texts,
        padding=True,
        truncation=True,
        max_length=256,
        return_tensors="pt",
    )

    device = next(encoder.parameters()).device
    encoded = {key: value.to(device) for key, value in encoded.items()}

    with torch.no_grad():
        output = encoder(**encoded)

    token_embeddings = output.last_hidden_state
    attention_mask = encoded["attention_mask"].unsqueeze(-1)
    masked_embeddings = token_embeddings * attention_mask
    summed = masked_embeddings.sum(dim=1)
    counts = attention_mask.sum(dim=1).clamp(min=1)
    return summed / counts


def _get_encoder():
    global _encoder, _tokenizer
    if _encoder is not None and _tokenizer is not None:
        return _tokenizer, _encoder

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    _tokenizer = AutoTokenizer.from_pretrained(DEFAULT_SUMMARY_MODEL)
    _encoder = AutoModel.from_pretrained(DEFAULT_SUMMARY_MODEL).to(device)
    _encoder.eval()
    return _tokenizer, _encoder


def _split_sentences(text):
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [part.strip(" -") for part in parts if part.strip(" -")]


def _importance_bonus(text):
    lower_text = text.lower()
    bonus = 0.0
    important_cues = (
        "karar", "netleştirdik", "onay", "gerekiyor", "yapacak", "hazırlayacak",
        "gönderecek", "kontrol edecek", "risk", "sorun", "şikayet", "müdahale",
    )
    for cue in important_cues:
        if cue in lower_text:
            bonus += 0.08
    return min(bonus, 0.25)


def _format_time(seconds):
    return f"{int(seconds // 60):02d}:{int(seconds % 60):02d}"
