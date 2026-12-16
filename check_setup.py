"""Checks the installation and the media folders. Run:  python check_setup.py"""
import sys

bad = False


def ok(msg):
    print(f"[OK]   {msg}")


def fail(msg, hint=""):
    global bad
    bad = True
    print(f"[FAIL] {msg}" + (f"\n       -> {hint}" if hint else ""))


v = sys.version_info
(ok if v[:2] >= (3, 9) else lambda m: fail(m, "use Python 3.12"))(f"Python {v.major}.{v.minor}.{v.micro}")
try:
    import pygame
    ok(f"pygame {pygame.version.ver}")
except ImportError:
    fail("pygame not installed", "pip install pygame")

from appdir import find_ffmpeg
ff = find_ffmpeg()
ok(f"ffmpeg: {ff}") if ff else fail("ffmpeg not found", "pip install imageio-ffmpeg")
try:
    import tkinter  # noqa: F401
    ok("tkinter (launcher)")
except ImportError:
    print("[WARN] tkinter missing: the launcher will not open; use `python app.py --participant ...`")

import design
from experiment_core import BLOCKS, MEDIA_ROOT, BEEP_FILE, find_media, required_ids
ok(f"{BEEP_FILE}") if BEEP_FILE.is_file() else fail(f"missing {BEEP_FILE}", "put your bip.wav in media/Volume/")
for key, (name, folder, mode, ext) in BLOCKS.items():
    try:
        found = find_media(MEDIA_ROOT / folder, ext, required_ids())
        ok(f"media/{folder}: {len(found)} {ext} files (need {2 * len(required_ids())}: "
           f"<id>_top / _bottom for ids {required_ids()})")
    except SystemExit as e:
        fail(str(e), "see 'Stimuli' in the README")
sys.exit(1 if bad else 0)
