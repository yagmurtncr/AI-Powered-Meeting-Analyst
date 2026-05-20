import re
import subprocess
from pathlib import Path

from ffmpeg_utils import configure_local_ffmpeg


DEFAULT_SAMPLE_DIR = Path("speaker_samples")


def extract_speaker_samples(report, output_dir=DEFAULT_SAMPLE_DIR, max_seconds=60):
    audio_path = Path(report["audio_path"])
    if not audio_path.exists():
        raise FileNotFoundError(f"Ses dosyası bulunamadı: {audio_path}")

    configure_local_ffmpeg(Path(__file__).resolve().parent)
    meeting_id = audio_path.stem
    meeting_dir = Path(output_dir) / meeting_id
    meeting_dir.mkdir(parents=True, exist_ok=True)

    segments_by_speaker = _collect_segments(report.get("transcript", []), max_seconds)
    outputs = {}

    for speaker, segments in segments_by_speaker.items():
        if not segments:
            continue

        output_path = meeting_dir / f"{_safe_name(speaker)}.wav"
        _extract_with_ffmpeg(audio_path, segments, output_path)
        outputs[speaker] = output_path

    return outputs


def _collect_segments(segments, max_seconds):
    grouped = {}
    durations = {}

    for segment in segments:
        duration = max(0, segment["end"] - segment["start"])
        if duration < 0.5:
            continue

        speaker = segment["speaker"]
        current_duration = durations.get(speaker, 0)
        if current_duration >= max_seconds:
            continue

        allowed_duration = min(duration, max_seconds - current_duration)
        grouped.setdefault(speaker, []).append(
            {
                "start": segment["start"],
                "end": segment["start"] + allowed_duration,
            }
        )
        durations[speaker] = current_duration + allowed_duration

    return grouped


def _extract_with_ffmpeg(audio_path, segments, output_path):
    filters = []
    labels = []
    for index, segment in enumerate(segments):
        label = f"s{index}"
        labels.append(f"[{label}]")
        filters.append(
            "[0:a]"
            f"atrim=start={segment['start']}:end={segment['end']},"
            f"asetpts=PTS-STARTPTS[{label}]"
        )

    concat_filter = "".join(labels) + f"concat=n={len(labels)}:v=0:a=1[out]"
    filter_complex = ";".join(filters + [concat_filter])

    command = [
        "ffmpeg",
        "-y",
        "-i",
        str(audio_path),
        "-filter_complex",
        filter_complex,
        "-map",
        "[out]",
        "-ac",
        "1",
        "-ar",
        "16000",
        str(output_path),
    ]
    subprocess.run(command, check=True, capture_output=True)


def _safe_name(value):
    return re.sub(r"[^a-zA-Z0-9_-]+", "_", value)
