import csv
import shutil
import subprocess
from pathlib import Path

from ffmpeg_utils import configure_local_ffmpeg


PROJECT_ROOT = Path(__file__).resolve().parent
CV_ROOT = PROJECT_ROOT / "dataset" / "raw" / "cv-corpus-25.0-2026-03-09" / "tr"
CLIPS_DIR = CV_ROOT / "clips"
VALIDATED_TSV = CV_ROOT / "validated.tsv"
SAMPLES_DIR = PROJECT_ROOT / "dataset" / "test_audio" / "common_voice_samples"
SYNTHETIC_DIR = PROJECT_ROOT / "dataset" / "test_audio" / "common_voice_synthetic"


def select_unique_speaker_clips(limit=12):
    if not VALIDATED_TSV.exists():
        raise FileNotFoundError(f"Common Voice metadata not found: {VALIDATED_TSV}")
    if not CLIPS_DIR.exists():
        raise FileNotFoundError(f"Common Voice clips folder not found: {CLIPS_DIR}")

    selected = []
    seen_clients = set()
    with VALIDATED_TSV.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        for row in reader:
            client_id = row.get("client_id", "")
            path = row.get("path", "")
            sentence = row.get("sentence", "")
            clip_path = CLIPS_DIR / path
            if not client_id or not path or not clip_path.exists():
                continue
            if client_id in seen_clients:
                continue
            seen_clients.add(client_id)
            selected.append(
                {
                    "source_path": clip_path,
                    "filename": path,
                    "sentence": sentence,
                    "client_hash": f"cv_speaker_{len(selected) + 1:02d}",
                }
            )
            if len(selected) >= limit:
                break
    return selected


def copy_samples(selected):
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    manifest_path = SAMPLES_DIR / "manifest.tsv"
    with manifest_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t")
        writer.writerow(["sample_file", "speaker_label", "sentence", "source_file"])
        for index, item in enumerate(selected, start=1):
            target_name = f"cv_sample_{index:02d}.mp3"
            target_path = SAMPLES_DIR / target_name
            shutil.copy2(item["source_path"], target_path)
            writer.writerow(
                [
                    target_name,
                    item["client_hash"],
                    item["sentence"],
                    item["filename"],
                ]
            )
    return manifest_path


def build_synthetic_meeting(selected, clip_count=9):
    ffmpeg_bin = configure_local_ffmpeg(PROJECT_ROOT)
    if not shutil.which("ffmpeg"):
        raise RuntimeError("ffmpeg bulunamadi; synthetic mix uretilemedi.")

    SYNTHETIC_DIR.mkdir(parents=True, exist_ok=True)
    concat_file = SYNTHETIC_DIR / "cv_synthetic_concat.txt"
    output_wav = SYNTHETIC_DIR / "cv_synthetic_3speaker_mix.wav"
    notes_path = SYNTHETIC_DIR / "cv_synthetic_3speaker_mix.notes.md"

    chosen = selected[:clip_count]
    with concat_file.open("w", encoding="utf-8") as handle:
        for item in chosen:
            safe_path = str(item["source_path"]).replace("\\", "/").replace("'", "'\\''")
            handle.write(f"file '{safe_path}'\n")

    command = [
        "ffmpeg",
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(concat_file),
        "-ac",
        "1",
        "-ar",
        "16000",
        str(output_wav),
    ]
    subprocess.run(command, check=True)

    ffmpeg_note = f"\nffmpeg bin: {ffmpeg_bin}\n" if ffmpeg_bin else ""
    notes_path.write_text(
        "# cv_synthetic_3speaker_mix\n\n"
        "Kaynak: Mozilla Common Voice Turkish 25.0, local subset\n"
        "Lisans / izin: Common Voice lisans kosullarina gore sadece test amacli\n"
        "Konusmaci sayisi: Sentetik olarak coklu konusmaci benzeri sirali clip\n"
        "Beklenen konu: Bagimsiz okuma cumleleri, gercek toplanti degil\n"
        "Beklenen to-do: Yok\n"
        "Beklenen karar: Yok\n"
        "Notlar: Diarization gecis testi icindir; meeting summary kalitesi icin uygun degil.\n"
        f"{ffmpeg_note}",
        encoding="utf-8",
    )
    return output_wav, notes_path


def main():
    selected = select_unique_speaker_clips(limit=12)
    if not selected:
        raise RuntimeError("Common Voice icinden kullanilabilir clip secilemedi.")

    manifest_path = copy_samples(selected)
    output_wav, notes_path = build_synthetic_meeting(selected)

    print(f"Selected clips: {len(selected)}")
    print(f"Manifest: {manifest_path}")
    print(f"Synthetic WAV: {output_wav}")
    print(f"Notes: {notes_path}")


if __name__ == "__main__":
    main()
