import argparse
import math
from pathlib import Path

import torch
import torchaudio

from meeting_reports import load_reports
from meeting_store import (
    clear_identity_suggestions,
    get_or_create_identity,
    get_speaker_aliases,
    list_named_speaker_embeddings,
    save_identity_suggestion,
    save_speaker_embedding,
)
from speaker_audio import extract_speaker_samples


SPEECHBRAIN_MODEL = "speechbrain/spkrec-ecapa-voxceleb"
RESEMBLYZER_MODEL = "resemblyzer"
DEFAULT_MODEL = RESEMBLYZER_MODEL

_resemblyzer_encoder = None
_speechbrain_classifier = None


def process_report(report, model_name=DEFAULT_MODEL):
    meeting_id = Path(report["audio_path"]).stem
    sample_paths = extract_speaker_samples(report)
    aliases = get_speaker_aliases(meeting_id)

    results = []
    for speaker, sample_path in sample_paths.items():
        embedding = extract_embedding(sample_path, model_name=model_name)
        identity_id = _identity_for_alias(aliases.get(speaker))
        clear_identity_suggestions(meeting_id, speaker)
        save_speaker_embedding(
            meeting_id,
            speaker,
            model_name,
            embedding,
            identity_id=identity_id,
        )
        suggestions = suggest_identity(
            embedding,
            meeting_id=meeting_id,
            speaker_label=speaker,
            model_name=model_name,
        )
        results.append(
            {
                "speaker": speaker,
                "sample_path": str(sample_path),
                "identity_id": identity_id,
                "embedding_dim": len(embedding),
                "suggestions": suggestions,
            }
        )

    return results


def extract_embedding(wav_path, model_name=DEFAULT_MODEL):
    if model_name == RESEMBLYZER_MODEL:
        return _extract_resemblyzer_embedding(wav_path)
    if model_name == SPEECHBRAIN_MODEL:
        return _extract_speechbrain_embedding(wav_path)

    raise ValueError(f"Desteklenmeyen speaker embedding modeli: {model_name}")


def _extract_resemblyzer_embedding(wav_path):
    from resemblyzer import preprocess_wav

    encoder = _get_resemblyzer_encoder()
    wav = preprocess_wav(str(wav_path))
    embedding = encoder.embed_utterance(wav)
    vector = embedding / max(float(math.sqrt(float((embedding * embedding).sum()))), 1e-9)
    return [round(float(value), 8) for value in vector.tolist()]


def _extract_speechbrain_embedding(wav_path):
    classifier = _get_speechbrain_classifier()
    waveform, sample_rate = torchaudio.load(str(wav_path))
    if sample_rate != 16000:
        waveform = torchaudio.functional.resample(waveform, sample_rate, 16000)

    if waveform.shape[0] > 1:
        waveform = waveform.mean(dim=0, keepdim=True)

    with torch.no_grad():
        embedding = classifier.encode_batch(waveform)

    vector = embedding.squeeze().detach().cpu().float()
    vector = vector / vector.norm().clamp(min=1e-9)
    return [round(float(value), 8) for value in vector.tolist()]


def suggest_identity(embedding, meeting_id, speaker_label, model_name=DEFAULT_MODEL):
    candidates = list_named_speaker_embeddings(model_name)
    suggestions = []

    for candidate in candidates:
        if candidate["meeting_id"] == meeting_id and candidate["speaker_label"] == speaker_label:
            continue

        score = cosine_similarity(embedding, candidate["embedding"])
        if score < 0.75:
            continue

        suggestion_id = save_identity_suggestion(
            meeting_id,
            speaker_label,
            candidate["identity_id"],
            candidate["display_name"],
            score,
        )
        suggestions.append(
            {
                "id": suggestion_id,
                "identity_id": candidate["identity_id"],
                "display_name": candidate["display_name"],
                "score": round(score, 4),
                "strength": "strong" if score >= 0.85 else "weak",
            }
        )

    return sorted(suggestions, key=lambda item: item["score"], reverse=True)


def cosine_similarity(left, right):
    numerator = sum(a * b for a, b in zip(left, right))
    left_norm = math.sqrt(sum(a * a for a in left))
    right_norm = math.sqrt(sum(b * b for b in right))
    if not left_norm or not right_norm:
        return 0.0
    return numerator / (left_norm * right_norm)


def _get_resemblyzer_encoder():
    global _resemblyzer_encoder
    if _resemblyzer_encoder is not None:
        return _resemblyzer_encoder

    from resemblyzer import VoiceEncoder

    _resemblyzer_encoder = VoiceEncoder(
        device="cuda" if torch.cuda.is_available() else "cpu"
    )
    return _resemblyzer_encoder


def _get_speechbrain_classifier():
    global _speechbrain_classifier
    if _speechbrain_classifier is not None:
        return _speechbrain_classifier

    from speechbrain.inference.speaker import EncoderClassifier
    from speechbrain.utils.fetching import LocalStrategy

    _speechbrain_classifier = EncoderClassifier.from_hparams(
        source=SPEECHBRAIN_MODEL,
        savedir=str(Path("pretrained_models") / "spkrec-ecapa-voxceleb"),
        run_opts={"device": "cuda" if torch.cuda.is_available() else "cpu"},
        local_strategy=LocalStrategy.COPY,
    )
    return _speechbrain_classifier


def _identity_for_alias(alias):
    if not alias or alias.upper().startswith("SPEAKER_"):
        return None
    return get_or_create_identity(alias)


def _load_report(meeting_id):
    for report in load_reports("outputs"):
        if Path(report.get("audio_path", "")).stem == meeting_id:
            return report
    raise FileNotFoundError(f"Rapor bulunamadı: {meeting_id}")


def main():
    parser = argparse.ArgumentParser(description="Speaker identity embedding prototipi")
    parser.add_argument("meeting_id")
    parser.add_argument(
        "--model",
        choices=[RESEMBLYZER_MODEL, SPEECHBRAIN_MODEL],
        default=DEFAULT_MODEL,
        help="Speaker embedding backend",
    )
    args = parser.parse_args()

    report = _load_report(args.meeting_id)
    results = process_report(report, model_name=args.model)
    for result in results:
        print(
            f"{result['speaker']} -> {result['sample_path']} "
            f"({result['embedding_dim']} dim), suggestions={result['suggestions']}"
        )


if __name__ == "__main__":
    main()
