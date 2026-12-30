"""TA_Experiment launcher: pygame start screen so nobody needs a terminal."""
import argparse
import re
import textwrap
import traceback
from datetime import datetime

import pygame

from appdir import app_dir

START_BLOCKS = [
    ("Random", None),
    ("Audio", "audio"),
    ("Video", "video"),
    ("Audiovisual", "audiovisual"),
]

BG, FG, DIM, ACCENT, ERR = (
    (20, 20, 20),
    (235, 235, 235),
    (140, 140, 140),
    (90, 170, 255),
    (255, 130, 130),
)


def sanitize_id(value):
    """Normalize participant IDs for safe filenames while preserving readability."""
    cleaned = re.sub(r"\s+", "_", value.strip())
    return re.sub(r"[^A-Za-z0-9_-]", "", cleaned)


def log_error(text):
    log_dir = app_dir() / "Responses"
    log_dir.mkdir(parents=True, exist_ok=True)
    path = log_dir / "error_log.txt"
    with open(path, "a", encoding="utf-8", errors="replace") as f:
        f.write(f"\n--- {datetime.now().isoformat(timespec='seconds')} ---\n{text}\n")
    return path


def draw_menu(screen, fonts, st):
    big, mid, small = fonts
    w, _ = screen.get_size()
    screen.fill(BG)

    title = big.render("TA Experiment", True, FG)
    screen.blit(title, ((w - title.get_width()) // 2, 30))

    blink = "_" if (pygame.time.get_ticks() // 500) % 2 == 0 else ""
    block_label = START_BLOCKS[st["block"]][0]

    rows = [
        ("Participant ID", st["id"] + (blink if st["field"] == 0 else "")),
        ("Age", st["age"] + (blink if st["field"] == 1 else "")),
        ("Sex", st["sex"] + (blink if st["field"] == 2 else "")),
        ("First block", f"<   {block_label}   >"),
    ]
    y = 145
    for i, (label, value) in enumerate(rows):
        screen.blit(mid.render(label, True, DIM), (70, y))
        screen.blit(mid.render(value, True, ACCENT if st["field"] == i else FG), (330, y))
        y += 68

    hint = small.render(
        "Tab / Up / Down: next field     Left / Right: change     Enter: start     Esc: quit",
        True,
        DIM,
    )
    screen.blit(hint, ((w - hint.get_width()) // 2, 86))

    if st["msg"]:
        lines = []
        for para in st["msg"].splitlines()[:8]:
            lines += textwrap.wrap(para, 80) or [""]
        y = 450
        for ln in lines[:6]:
            screen.blit(small.render(ln, True, ERR), (70, y))
            y += 26


def menu(screen, fonts, st):
    clock = pygame.time.Clock()
    field_keys = ["id", "age", "sex"]
    num_fields = 4  # id, age, sex, first block

    while True:
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                return None
            if e.type != pygame.KEYDOWN:
                continue
            if e.key == pygame.K_ESCAPE:
                return None
            if e.key in (pygame.K_TAB, pygame.K_DOWN):
                st["field"] = (st["field"] + 1) % num_fields
            elif e.key == pygame.K_UP:
                st["field"] = (st["field"] - 1) % num_fields
            elif e.key in (pygame.K_LEFT, pygame.K_RIGHT) and st["field"] == 3:
                step = -1 if e.key == pygame.K_LEFT else 1
                st["block"] = (st["block"] + step) % len(START_BLOCKS)
            elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                participant = sanitize_id(st["id"])
                age = st["age"].strip()
                sex = st["sex"].strip()
                if not participant:
                    st["msg"], st["field"] = "Please enter a valid Participant ID.", 0
                elif not age:
                    st["msg"], st["field"] = "Please enter Age.", 1
                elif not sex:
                    st["msg"], st["field"] = "Please enter Sex.", 2
                elif not (app_dir() / "media").is_dir():
                    st["msg"] = f"Media folder not found. It must be here:\n{app_dir() / 'media'}"
                else:
                    st["msg"] = ""
                    return participant, age, sex, START_BLOCKS[st["block"]][1]
            elif e.key == pygame.K_BACKSPACE and st["field"] < len(field_keys):
                key = field_keys[st["field"]]
                st[key] = st[key][:-1]
            elif (
                st["field"] < len(field_keys)
                and e.unicode
                and e.unicode.isascii()
                and (e.unicode.isalnum() or e.unicode in "_- ")
            ):
                key = field_keys[st["field"]]
                if len(st[key]) < 32:
                    st[key] += e.unicode

        draw_menu(screen, fonts, st)
        pygame.display.flip()
        clock.tick(30)


def run_experiment(participant, age, sex, start_block=None, seed=None):
    from experiment_core import Experiment

    Experiment(participant, age, sex, seed=seed, start_block=start_block).run()


def launch():
    st = {"id": "", "age": "", "sex": "", "field": 0, "block": 0, "msg": ""}

    while True:
        pygame.init()
        screen = pygame.display.set_mode((900, 620))
        pygame.display.set_caption("TA Experiment")
        fonts = (
            pygame.font.Font(None, 56),
            pygame.font.Font(None, 40),
            pygame.font.Font(None, 28),
        )
        choice = menu(screen, fonts, st)
        pygame.quit()
        if choice is None:
            return

        participant, age, sex, start_block = choice
        st["msg"] = ""
        try:
            run_experiment(participant, age, sex, start_block=start_block)
        except SystemExit as e:
            msg = str(e.code) if e.code not in (None, 0) else ""
            if msg:
                st["msg"] = msg
                log_error(msg)
        except Exception:
            path = log_error(traceback.format_exc())
            st["msg"] = f"Unexpected error. Details were saved to:\n{path}"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Synch x Modality (two-alternative forced choice)")
    ap.add_argument("--participant")
    ap.add_argument("--age")
    ap.add_argument("--sex")
    ap.add_argument(
        "--start-block",
        type=str.lower,
        choices=["audio", "video", "audiovisual"],
        help="block to run first (the others stay in random order)",
    )
    ap.add_argument("--seed", type=int, help="optional, for a reproducible order")
    a = ap.parse_args(argv)

    if a.participant is None:
        return launch()

    missing = [n for n in ("age", "sex") if getattr(a, n) is None]
    if missing:
        ap.error("missing: " + ", ".join("--" + m for m in missing))
    run_experiment(sanitize_id(a.participant), a.age, a.sex, start_block=a.start_block, seed=a.seed)


if __name__ == "__main__":
    main()