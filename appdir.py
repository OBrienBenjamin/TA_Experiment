"""Small helpers: app folder, ffmpeg discovery, probing clips, quiet subprocesses.

Works on macOS, Windows and Linux, from source or from a frozen (PyInstaller) app.
No ffprobe is needed: clips are probed by parsing the output of `ffmpeg -i`.
"""

import re
import shutil
import subprocess
import sys
from pathlib import Path


def app_dir():
    """Folder that holds `media/` and receives `Responses/`."""
    if getattr(sys, "frozen", False):
        exe = Path(sys.executable).resolve()
        # macOS .app bundle: <dir>/TA_Experiment.app/Contents/MacOS/TA_Experiment -> <dir>
        if exe.parent.name == "MacOS" and len(exe.parents) >= 3 and exe.parents[1].name == "Contents":
            return exe.parents[2].parent
        return exe.parent
    return Path(__file__).resolve().parent


def find_ffmpeg():
    """Local ./bin/ffmpeg first, else imageio-ffmpeg's bundled binary, else PATH."""
    for name in ("ffmpeg.exe", "ffmpeg"):
        local = app_dir() / "bin" / name
        if local.is_file():
            return str(local)
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and Path(exe).is_file():
            return exe
    except Exception:
        pass
    return shutil.which("ffmpeg")


def _no_window_kwargs():
    if sys.platform == "win32":
        return {"creationflags": subprocess.CREATE_NO_WINDOW}
    return {}


def run_quiet(*args, **kwargs):
    kwargs.setdefault("stdin", subprocess.DEVNULL)
    kwargs.update(_no_window_kwargs())
    return subprocess.run(*args, **kwargs)


def popen_quiet(*args, **kwargs):
    kwargs.setdefault("stdin", subprocess.DEVNULL)
    kwargs.update(_no_window_kwargs())
    return subprocess.Popen(*args, **kwargs)


def _info(ffmpeg, path):
    res = run_quiet([ffmpeg, "-nostdin", "-hide_banner", "-i", str(path)],
                    capture_output=True, text=True, errors="replace", timeout=60)
    return res.stderr or ""


def has_audio_stream(ffmpeg, path):
    return re.search(r"Stream #\d+:\d+.*Audio:", _info(ffmpeg, path)) is not None


def probe_video(ffmpeg, path):
    """Return (width, height, fps) of the first video stream."""
    info = _info(ffmpeg, path)
    line = next((ln for ln in info.splitlines() if "Video:" in ln), None)
    if line is None:
        raise SystemExit(f"No video stream found in: {path}")
    m = re.search(r"[\s,](\d{2,5})x(\d{2,5})(?=[\s,\[]|$)", line)
    if not m:
        raise SystemExit(f"Could not read the video size of: {path}")
    w, h = int(m.group(1)), int(m.group(2))
    f = re.search(r"([\d.]+)\s*fps", line) or re.search(r"([\d.]+)\s*tbr", line)
    fps = float(f.group(1)) if f else 25.0
    return w, h, fps