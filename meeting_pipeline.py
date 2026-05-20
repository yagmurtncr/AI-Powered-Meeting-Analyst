from dataclasses import dataclass
from collections import defaultdict

import torch
import whisper
from pyannote.audio import Pipeline

from audio_preprocessor import apply_time_offset, prepare_audio_for_analysis
from sentiment_analyzer import analyze_sentiment, load_sentiment_model


@dataclass
class PipelineConfig:
    hf_token: str | None = None
    whisper_model_name: str = "medium"
    language: str = "tr"
    diarization_model_name: str = "pyannote/speaker-diarization-3.1"
    preprocess_audio: bool = True
    preprocessed_dir: str = "preprocessed_audio"
    max_analysis_duration_seconds: int = 180
    preprocess_seed: int | None = None
    filter_low_confidence_segments: bool = True
    max_no_speech_prob: float = 0.65
    min_avg_logprob: float = -1.2


class MeetingAnalysisPipeline:
    def __init__(self, config):
        self.config = config
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.whisper_model = None
        self.diarization_pipeline = None
        self.sentiment_model = None
        self.last_preprocess_result = None

    def load(self):
        print(f"Kullanılan donanım: {self.device}")
        print(
            "-> Whisper (Speech-to-Text) yükleniyor "
            f"({self.config.whisper_model_name} model)..."
        )
        self.whisper_model = whisper.load_model(
            self.config.whisper_model_name,
            device=self.device,
        )

        print("-> Pyannote (Speaker Diarization) yükleniyor...")
        self.diarization_pipeline = Pipeline.from_pretrained(
            self.config.diarization_model_name,
            use_auth_token=self.config.hf_token,
        )
        self.diarization_pipeline.to(self.device)

        self.sentiment_model = load_sentiment_model()
        return self

    def analyze_audio(self, audio_path):
        if not self.whisper_model or not self.diarization_pipeline:
            self.load()

        analysis_path = audio_path
        offset_seconds = 0.0
        self.last_preprocess_result = None
        if self.config.preprocess_audio:
            print("-> Ses normalize ediliyor ve konuşma ağırlıklı aralık seçiliyor...")
            self.last_preprocess_result = prepare_audio_for_analysis(
                audio_path,
                output_dir=self.config.preprocessed_dir,
                max_duration_seconds=self.config.max_analysis_duration_seconds,
                seed=self.config.preprocess_seed,
            )
            analysis_path = self.last_preprocess_result.analysis_path
            offset_seconds = self.last_preprocess_result.analysis_start

        print("-> Konuşmacılar analiz ediliyor (Diarization)...")
        diarization_result = self.diarization_pipeline(analysis_path)

        print("-> Metne dökülüyor (Transcription)...")
        transcription_result = self.whisper_model.transcribe(
            analysis_path,
            language=self.config.language,
        )

        transcription_segments = transcription_result["segments"]
        if self.config.filter_low_confidence_segments:
            transcription_segments = filter_transcription_segments(
                transcription_segments,
                max_no_speech_prob=self.config.max_no_speech_prob,
                min_avg_logprob=self.config.min_avg_logprob,
            )

        segments = align_transcript_with_speakers(
            transcription_segments,
            diarization_result,
            self.sentiment_model,
        )
        return apply_time_offset(segments, offset_seconds)


def align_transcript_with_speakers(transcription_segments, diarization_result, sentiment_model):
    analyzed_segments = []
    speaker_texts = defaultdict(list)

    for segment in transcription_segments:
        start_time = segment["start"]
        end_time = segment["end"]
        text = segment["text"].strip()
        speaker = find_best_speaker(start_time, end_time, diarization_result)
        speaker_texts[speaker].append(text)

        analyzed_segments.append(
            {
                "start": round(start_time, 2),
                "end": round(end_time, 2),
                "speaker": speaker,
                "sentiment": "N/A",
                "text": text,
            }
        )

    speaker_sentiments = analyze_speaker_sentiments(speaker_texts, sentiment_model)
    for segment in analyzed_segments:
        segment["sentiment"] = speaker_sentiments.get(segment["speaker"], "N/A")

    return analyzed_segments


def analyze_speaker_sentiments(speaker_texts, sentiment_model):
    sentiments = {}
    for speaker, texts in speaker_texts.items():
        merged_text = " ".join(texts)
        sentiments[speaker] = analyze_sentiment(merged_text, sentiment_model)
    return sentiments


def find_best_speaker(start_time, end_time, diarization_result):
    speaker = "Bilinmeyen"
    max_intersection = 0

    for turn, _, speaker_label in diarization_result.itertracks(yield_label=True):
        intersection = max(0, min(end_time, turn.end) - max(start_time, turn.start))
        if intersection > max_intersection:
            max_intersection = intersection
            speaker = speaker_label

    return speaker


def filter_transcription_segments(
    transcription_segments,
    max_no_speech_prob=0.65,
    min_avg_logprob=-1.2,
):
    filtered = []
    for segment in transcription_segments:
        text = segment.get("text", "").strip()
        if not text:
            continue
        if segment.get("no_speech_prob", 0) > max_no_speech_prob:
            continue
        if segment.get("avg_logprob", 0) < min_avg_logprob:
            continue
        if _looks_like_hallucination(text):
            continue
        filtered.append(segment)
    return filtered


def _looks_like_hallucination(text):
    if len(text) <= 2:
        return True
    if any(_is_unexpected_script(char) for char in text):
        return True
    letters = [char for char in text if char.isalpha()]
    if not letters:
        return True
    latin_letters = [char for char in letters if ("a" <= char.lower() <= "z") or char.lower() in "çğıöşü"]
    latin_ratio = len(latin_letters) / max(len(letters), 1)
    return latin_ratio < 0.75


def _is_unexpected_script(char):
    code = ord(char)
    return (
        0x0400 <= code <= 0x04FF  # Cyrillic
        or 0x0600 <= code <= 0x06FF  # Arabic
        or 0x3040 <= code <= 0x30FF  # Japanese
        or 0x3400 <= code <= 0x9FFF  # CJK
        or 0xAC00 <= code <= 0xD7AF  # Korean
    )
