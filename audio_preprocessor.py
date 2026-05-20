import json
import math
import random
import shutil
import subprocess
import wave
from dataclasses import asdict, dataclass
from pathlib import Path

from ffmpeg_utils import configure_local_ffmpeg


@dataclass
class PreprocessResult:
    original_path: str
    normalized_path: str
    analysis_path: str
    original_duration: float
    analysis_start: float
    analysis_duration: float
    sample_rate: int
    channels: int
    speech_ratio: float
    rms_threshold: float
    filters: str


DEFAULT_FILTERS = "highpass=f=80,lowpass=f=7600,afftdn=nf=-25,dynaudnorm=f=150:g=15"


def prepare_audio_for_analysis(
    audio_path,
    output_dir="preprocessed_audio",
    max_duration_seconds=180,
    window_seconds=1.0,
    seed=None,
):
    """Normalize incoming audio and select a speech-heavy analysis window."""
    source_path = Path(audio_path)
    if not source_path.exists():
        raise FileNotFoundError(f"Audio file not found: {source_path}")

    configure_local_ffmpeg(Path(__file__).resolve().parent)
    if not shutil.which("ffmpeg"):
        raise RuntimeError("ffmpeg bulunamadı; audio preprocessing yapılamıyor.")

    target_dir = Path(output_dir)
    target_dir.mkdir(parents=True, exist_ok=True)

    safe_stem = source_path.stem
    normalized_path = target_dir / f"{safe_stem}_normalized.wav"
    analysis_path = target_dir / f"{safe_stem}_analysis.wav"

    _run_ffmpeg(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(source_path),
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-af",
            DEFAULT_FILTERS,
            str(normalized_path),
        ]
    )

    duration = _wave_duration(normalized_path)
    start, analysis_duration, speech_ratio, threshold = _select_speech_window(
        normalized_path,
        max_duration_seconds=max_duration_seconds,
        window_seconds=window_seconds,
        seed=seed,
    )

    if start <= 0.01 and abs(analysis_duration - duration) <= 0.5:
        shutil.copy2(normalized_path, analysis_path)
    else:
        _run_ffmpeg(
            [
                "ffmpeg",
                "-y",
                "-ss",
                f"{start:.3f}",
                "-t",
                f"{analysis_duration:.3f}",
                "-i",
                str(normalized_path),
                "-ac",
                "1",
                "-ar",
                "16000",
                str(analysis_path),
            ]
        )

    result = PreprocessResult(
        original_path=str(source_path),
        normalized_path=str(normalized_path),
        analysis_path=str(analysis_path),
        original_duration=round(duration, 3),
        analysis_start=round(start, 3),
        analysis_duration=round(analysis_duration, 3),
        sample_rate=16000,
        channels=1,
        speech_ratio=round(speech_ratio, 3),
        rms_threshold=round(threshold, 3),
        filters=DEFAULT_FILTERS,
    )
    metadata_path = target_dir / f"{safe_stem}_preprocess.json"
    metadata_path.write_text(
        json.dumps(asdict(result), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return result


def apply_time_offset(segments, offset_seconds):
    if not offset_seconds:
        return segments
    adjusted = []
    for segment in segments:
        item = dict(segment)
        item["start"] = round(float(item["start"]) + offset_seconds, 2)
        item["end"] = round(float(item["end"]) + offset_seconds, 2)
        adjusted.append(item)
    return adjusted


def _run_ffmpeg(command):
    subprocess.run(command, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def _wave_duration(path):
    with wave.open(str(path), "rb") as handle:
        return handle.getnframes() / float(handle.getframerate())


def _select_speech_window(path, max_duration_seconds, window_seconds, seed):
    frames = _read_rms_frames(path, window_seconds)
    if not frames:
        return 0.0, _wave_duration(path), 0.0, 0.0

    duration = frames[-1]["end"]
    if duration <= max_duration_seconds:
        threshold = _rms_threshold([frame["rms"] for frame in frames])
        speech_ratio = _speech_ratio(frames, threshold)
        return 0.0, duration, speech_ratio, threshold

    threshold = _rms_threshold([frame["rms"] for frame in frames])
    window_size = max(1, int(max_duration_seconds / window_seconds))
    candidates = []
    for start_index in range(0, max(1, len(frames) - window_size + 1)):
        window = frames[start_index : start_index + window_size]
        ratio = _speech_ratio(window, threshold)
        avg_rms = sum(frame["rms"] for frame in window) / len(window)
        score = (ratio * 0.75) + (min(avg_rms / max(threshold, 1), 3.0) / 3.0 * 0.25)
        candidates.append((score, ratio, window[0]["start"], window[-1]["end"]))

    candidates.sort(reverse=True, key=lambda item: item[0])
    pool = candidates[: min(6, len(candidates))]
    if seed is not None:
        random.seed(seed)
    selected = random.choice(pool) if pool else candidates[0]
    _, ratio, start, end = selected
    return start, end - start, ratio, threshold


def _read_rms_frames(path, window_seconds):
    frames = []
    with wave.open(str(path), "rb") as handle:
        sample_rate = handle.getframerate()
        sample_width = handle.getsampwidth()
        channels = handle.getnchannels()
        if sample_width != 2 or channels != 1:
            raise ValueError("Preprocessed WAV must be mono 16-bit PCM.")

        frame_size = max(1, int(sample_rate * window_seconds))
        index = 0
        while True:
            data = handle.readframes(frame_size)
            if not data:
                break
            rms = _pcm16_rms(data)
            start = index * window_seconds
            actual_duration = (len(data) / sample_width) / sample_rate
            frames.append(
                {
                    "start": start,
                    "end": start + actual_duration,
                    "rms": rms,
                }
            )
            index += 1
    return frames


def _pcm16_rms(data):
    if not data:
        return 0.0
    count = len(data) // 2
    total = 0
    for index in range(0, len(data), 2):
        sample = int.from_bytes(data[index : index + 2], "little", signed=True)
        total += sample * sample
    return math.sqrt(total / max(count, 1))


def _rms_threshold(values):
    ordered = sorted(values)
    if not ordered:
        return 0.0
    p25 = ordered[int(len(ordered) * 0.25)]
    p75 = ordered[int(len(ordered) * 0.75)]
    return max(5.0, min(p25 * 1.25, p75 * 0.5))


def _speech_ratio(frames, threshold):
    if not frames:
        return 0.0
    speech_frames = sum(1 for frame in frames if frame["rms"] >= threshold)
    return speech_frames / len(frames)
