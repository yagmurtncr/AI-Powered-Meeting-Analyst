import csv
import shutil
import subprocess
from datetime import date
from pathlib import Path

from ffmpeg_utils import configure_local_ffmpeg


PROJECT_ROOT = Path(__file__).resolve().parent
TARGET_DIR = PROJECT_ROOT / "dataset" / "local_external" / "youtube"
DEFAULT_SECTION = "*00:02:00-00:05:00"
URLS = [
    "https://www.youtube.com/live/jwHi-sK92Z4?si=ibDazrHJsgcPDaGC",
    "https://www.youtube.com/watch?v=ae0ZRnmt3v0",
    "https://www.youtube.com/watch?v=YTlNNMgJvS8",
    "https://www.youtube.com/watch?v=_z0vnPbSTdE",
]


def find_yt_dlp():
    executable = shutil.which("yt-dlp")
    if executable:
        return executable
    candidate = (
        Path.home()
        / "AppData"
        / "Local"
        / "Programs"
        / "Python"
        / "Python311"
        / "Scripts"
        / "yt-dlp.exe"
    )
    if candidate.exists():
        return str(candidate)
    raise RuntimeError("yt-dlp bulunamadi. Once yt-dlp kurulumu gerekiyor.")


def ffmpeg_location():
    ffmpeg_bin = configure_local_ffmpeg(PROJECT_ROOT)
    if not shutil.which("ffmpeg"):
        raise RuntimeError("ffmpeg bulunamadi. Local ffmpeg_temp klasoru kontrol edilmeli.")
    return str(ffmpeg_bin) if ffmpeg_bin else None


def fetch_metadata(yt_dlp, urls):
    command = [
        yt_dlp,
        "--skip-download",
        "--no-playlist",
        "--print",
        "%(id)s\t%(duration_string)s\t%(title)s\t%(webpage_url)s",
        *urls,
    ]
    result = subprocess.run(command, check=True, capture_output=True, text=True, encoding="utf-8")
    rows = []
    for line in result.stdout.splitlines():
        parts = line.split("\t", 3)
        if len(parts) == 4:
            rows.append(parts)
    return rows


def download_sections(yt_dlp, urls, section=DEFAULT_SECTION):
    TARGET_DIR.mkdir(parents=True, exist_ok=True)
    ffmpeg_bin = ffmpeg_location()
    failures = []
    for url in urls:
        command = [
            yt_dlp,
            "--no-playlist",
            "--download-sections",
            section,
            "--force-keyframes-at-cuts",
            "-x",
            "--audio-format",
            "wav",
            "--audio-quality",
            "0",
            "-o",
            str(TARGET_DIR / "%(id)s.%(ext)s"),
        ]
        if ffmpeg_bin:
            command.extend(["--ffmpeg-location", ffmpeg_bin])
        command.append(url)
        try:
            subprocess.run(command, check=True)
        except subprocess.CalledProcessError as exc:
            failures.append((url, exc.returncode))
    return failures


def write_sources(rows, section=DEFAULT_SECTION):
    TARGET_DIR.mkdir(parents=True, exist_ok=True)
    sources_path = TARGET_DIR / "sources.tsv"
    with sources_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t")
        writer.writerow(["youtube_id", "duration", "title", "url", "section", "downloaded_at", "usage"])
        for youtube_id, duration, title, url in rows:
            writer.writerow(
                [
                    youtube_id,
                    duration,
                    title,
                    url,
                    section,
                    date.today().isoformat(),
                    "local-only evaluation; do not redistribute",
                ]
            )
            notes_path = TARGET_DIR / f"{youtube_id}.notes.md"
            notes_path.write_text(
                f"# {youtube_id}\n\n"
                f"Kaynak: {url}\n"
                "Lisans / izin: Local test icin kullanildi; dagitilmaz.\n"
                f"Video basligi: {title}\n"
                f"Indirilen kesit: {section}\n"
                "Konusmaci sayisi: Pipeline sonucuna gore kontrol edilecek.\n"
                "Beklenen konu: Manuel dinleme sonrasi doldurulacak.\n"
                "Beklenen to-do: Varsa manuel not edilecek.\n"
                "Notlar: Telif/lisans nedeniyle projeye veri olarak gomulmez.\n",
                encoding="utf-8",
            )
    return sources_path


def main():
    yt_dlp = find_yt_dlp()
    metadata = fetch_metadata(yt_dlp, URLS)
    sources_path = write_sources(metadata)
    failures = download_sections(yt_dlp, URLS)
    print(f"Downloaded local-only YouTube sections to: {TARGET_DIR}")
    print(f"Sources manifest: {sources_path}")
    if failures:
        print("Some downloads failed:")
        for url, code in failures:
            print(f"- {url} (exit {code})")


if __name__ == "__main__":
    main()
