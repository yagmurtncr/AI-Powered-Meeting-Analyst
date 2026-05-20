import os
import shutil
from pathlib import Path


def configure_local_ffmpeg(project_root=None):
    if shutil.which("ffmpeg"):
        return None

    root = Path(project_root) if project_root else Path(__file__).resolve().parent
    ffmpeg_candidates = list((root / "ffmpeg_temp").rglob("ffmpeg.exe"))
    if not ffmpeg_candidates:
        return None

    ffmpeg_bin = ffmpeg_candidates[0].parent
    os.environ["PATH"] = f"{ffmpeg_bin}{os.pathsep}{os.environ.get('PATH', '')}"
    return ffmpeg_bin
