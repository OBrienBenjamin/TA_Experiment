"""Stimulus discovery. Files are found by name: <n>_<Top|Bottom>.<ext> (case-insensitive).

    media/Audio/<n>_Top.wav        media/Video/<n>_Top.mp4        media/AV/<n>_Top.mp4

Required in every folder: 0_Top, and <n>_Top + <n>_Bottom for n = 10, 20, 30, 40, 50, 100.
(0_Bottom is not needed and is ignored: at 0 there is no Top/Bottom difference.)
"""

import re
from pathlib import Path

from appdir import app_dir
from design import LEVELS, CATCH_LEVEL

MEDIA_ROOT = app_dir() / "media"

# key -> (display name, sub-folder, mode, extension)
BLOCKS = {
    "audio":       ("Audio",       "Audio", "audio", ".wav"),
    "video":       ("Video",       "Video", "video", ".mp4"),
    "audiovisual": ("Audiovisual", "AV",    "both",  ".mp4"),
}

_PAT = re.compile(r"^(\d+)_(top|bottom)$", re.IGNORECASE)


def required_keys():
    keys = [(CATCH_LEVEL, "top")]
    for lv in LEVELS:
        keys += [(lv, "top"), (lv, "bottom")]
    return keys


def find_media(folder, ext, root=None):
    """Return {(level, 'top'|'bottom'): Path}. Exits with a clear message if anything is missing."""
    folder = Path(folder)
    if not folder.is_dir():
        raise SystemExit(f"Folder not found: {folder}")
    need = set(required_keys())
    found = {}
    for p in sorted(folder.iterdir()):
        if not p.is_file() or p.suffix.lower() != ext or p.name.startswith("."):
            continue
        m = _PAT.match(p.stem)
        if not m:
            continue
        key = (int(m.group(1)), m.group(2).lower())
        if key not in need:
            continue
        if key in found:
            raise SystemExit(f"{folder}: two files match {key[0]}_{key[1]}{ext}: "
                             f"{found[key].name} and {p.name}")
        found[key] = p
    missing = [f"{lv}_{pos.capitalize()}{ext}" for lv, pos in required_keys() if (lv, pos) not in found]
    if missing:
        raise SystemExit(f"{folder}: missing file(s): {', '.join(missing)}")
    return found
