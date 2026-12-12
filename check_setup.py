"""Checks the installation and the media folder. Run:  python check_setup.py"""

import sys


def ok(msg, hint=""):
    print(f"[OK]   {msg}")


def fail(msg, hint=""):
    print(f"[FAIL] {msg}" + (f"\n       -> {hint}" if hint else ""))
    global bad
    bad = True


bad = False
v = sys.version_info
(ok if v[:2] >= (3, 9) else fail)(f"Python {v.major}.{v.minor}.{v.micro}", "use Python 3.12 (see environment.yaml)")

try:
    import pygame
    ok(f"pygame {pygame.version.ver}")
except ImportError:
    fail("pygame not installed", "pip install pygame")

from appdir import find_ffmpeg
ff = find_ffmpeg()
(ok if ff else fail)(f"ffmpeg: {ff}" if ff else "ffmpeg not found", "pip install imageio-ffmpeg")

try:
    import tkinter  # noqa: F401
    ok("tkinter (needed only for launcher.py)")
except ImportError:
    print("[WARN] tkinter missing: launcher.py will not work, ta_experiment.py still does")

from media import BLOCKS, MEDIA_ROOT, find_media
bip = MEDIA_ROOT / 'Volume' / 'bip.wav'
(ok if bip.is_file() else fail)(f'{bip}' if bip.is_file() else f'missing {bip}', 'put your bip.wav in media/Volume/')
for key, (name, folder, mode, ext) in BLOCKS.items():
    try:
        found = find_media(MEDIA_ROOT / folder, ext)
        ok(f"media/{folder}: {len(found)} {ext} files found")
    except SystemExit as e:
        fail(str(e), "see 'Stimuli' in the README")

sys.exit(1 if bad else 0)
