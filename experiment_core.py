"""Synch x Modality experiment engine (two-alternative forced choice).

Each trial plays two clips one after the other (first / second) and the participant says which
one has the better synchronisation between the maximal knee flexion and the maximal vertical
position of the racket head. One block per modality (Audio, Video, Audiovisual).
Stimuli: media/<Audio|Video|AV>/<id>_<top|bottom>.<wav|mp4>  (see design.py for the rules).
"""
import csv
import os
import queue
import random
import re
import subprocess
import tempfile
import threading
import time
import wave
from collections import namedtuple, defaultdict
from datetime import datetime
from itertools import combinations
from pathlib import Path

import design
import intro_texts as T
from appdir import app_dir, find_ffmpeg, probe_video, has_audio_stream, run_quiet, popen_quiet

try:
    os.environ.setdefault("SDL_RENDER_SCALE_QUALITY", "linear")
    import pygame
except ImportError:
    raise SystemExit("Missing package: pygame. Install with:\n  pip install pygame")

# ---------------- configuration ----------------
HERE = app_dir()
MEDIA_ROOT = HERE / "media"
VOLUME_ROOT = MEDIA_ROOT / "Volume"
BEEP_FILE = VOLUME_ROOT / "bip.wav"
RESULTS_DIR = HERE / "Responses"

USE_PRACTICE = True
PRACTICE_MIN = 5                 # practice trials before the participant may skip to the test
PRACTICE_N = design.PRACTICE_N   # practice trials drawn per block
ALLOW_MISSING_AUDIO = False      # True = play clips without an audio track silently (testing only)

# key -> (display name, media sub-folder, playback mode, extension)
BLOCKS = {
    "audio":       ("Audio",       "Audio", "audio", ".wav"),
    "video":       ("Video",       "Video", "video", ".mp4"),
    "audiovisual": ("Audiovisual", "AV",    "both",  ".mp4"),
}

ITI_MS = 500                     # fixation before each trial
CUE_MS = 500                     # "1" / "2" cue before each clip
ISI_MS = 1000                    # pause between the two clips

CANVAS = (1920, 1080)
MAX_PLAY_FPS = 60
QUEUE_FRAMES = 60
PREBUFFER_FRAMES = 15
MIXER_FREQ = 44100               # set to your wav files' sample rate (44100 or 48000)
MIXER_BUFFER = 512

RESULT_COLUMNS = ["participant", "age", "sex",
                  "block", "phase", "first", "second", "pair", "response", "chosen", "status",
                  "block_order_pos", "trial_in_block", "trial_global",
                  "rt_after_playback_s", "timestamp",
                  "first_id", "second_id", "chosen_id", "chosen_role",
                  "mini_block", "delta", "direction"]
DESIGN_COLUMNS = ["participant", "age", "sex",
                  "block_order_pos", "block", "phase", "trial_in_block", "first", "second",
                  "first_id", "second_id", "mini_block", "delta", "direction"]

Item = namedtuple("Item", "id role direction path")      # role: "experimental" or "practice"


class Abort(Exception):
    pass


# ---------------- stimuli ----------------
_PAT = re.compile(rf"^(\d+)_(Top|Bottom)$", re.IGNORECASE)


def find_media(folder, ext, required_ids):
    """{(id, 'top'|'bottom'): Path}. Both directions are required for `required_ids`;
    other ids (e.g. the extra practice id) are used only if present."""
    folder = Path(folder)
    if not folder.is_dir():
        raise SystemExit(f"Folder not found: {folder}")
    found = {}
    for p in sorted(folder.iterdir()):
        if not p.is_file() or p.suffix.lower() != ext or p.name.startswith("."):
            continue
        m = _PAT.match(p.stem)
        if not m:
            continue
        key = (int(m.group(1)), m.group(2).lower())
        if key in found:
            raise SystemExit(f"{folder}: two files match {key[0]}_{key[1]}{ext}: "
                             f"{found[key].name} and {p.name}")
        found[key] = p
    
    missing = [f"{i}_{d}{ext}" for i in required_ids for d in (design.TOP, design.BOTTOM)
               if (i, d.lower()) not in found]
    if missing:
        raise SystemExit(f"{folder}: missing file(s): {', '.join(missing)}")
    return found


def required_ids():
    return sorted({v for p in design.SYNCH_PAIRS for v in p})


def build_practice_trials(found, rng):
    """Practice trials from non-test pairs (unordered), preferring the extra practice ids.
    Both clips of a trial share a direction (random among those available for both)."""
    exp_ids = set(required_ids())
    dirs_of = defaultdict(set)
    
    for (i, d) in found:
        dirs_of[i].add(d)
    test_set = {frozenset(p) for p in design.SYNCH_PAIRS}
    extra = set(design.PRACTICE_EXTRA_IDS)
    pool = []
    for a, b in combinations(sorted(dirs_of), 2):
        if frozenset((a, b)) in test_set:
            continue
        common = sorted(dirs_of[a] & dirs_of[b])
        if common:
            pool.append((a, b, common))
            
    preferred = [x for x in pool if x[0] in extra or x[1] in extra]
    others = [x for x in pool if not (x[0] in extra or x[1] in extra)]
    rng.shuffle(preferred)
    rng.shuffle(others)
    chosen = (preferred + others)[:PRACTICE_N]
    rng.shuffle(chosen)
    trials = []
    for a, b, common in chosen:
        d = rng.choice(common)
        if rng.random() < 0.5:
            a, b = b, a
        trials.append((Item(a, "experimental" if a in exp_ids else "practice", d.lower(), found[(a, d.lower())]),
                       Item(b, "experimental" if b in exp_ids else "practice", d.lower(), found[(b, d.lower())])))
    return trials


def pair_label(a, b):
    return " vs ".join(sorted([a.path.stem, b.path.stem]))


def append_row_safely(path, row):
    with open(path, "a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow(row)
        f.flush()
        os.fsync(f.fileno())


def wav_is_usable_directly(path):
    if path.suffix.lower() != ".wav":
        return False
    try:
        with wave.open(str(path), "rb") as w:
            return w.getsampwidth() == 2 and w.getframerate() == MIXER_FREQ
    except Exception:
        return False


def frame_reader(proc, frame_bytes, q, stop, done):
    try:
        while not stop.is_set():
            d = proc.stdout.read(frame_bytes)
            if len(d) < frame_bytes:
                break
            while not stop.is_set():
                try:
                    q.put(d, timeout=0.05)
                    break
                except queue.Full:
                    continue
    finally:
        done.set()


class Experiment:
    def __init__(self, participant, age, sex, seed=None, start_block=None):
        self.ffmpeg = find_ffmpeg()
        if not self.ffmpeg:
            raise SystemExit("ffmpeg not found. Run: pip install imageio-ffmpeg "
                             "(or place ffmpeg in a 'bin' folder next to the app).")
        self.beep_path = next((p for p in (BEEP_FILE, HERE / BEEP_FILE.name) if p.is_file()), None)
        if self.beep_path is None:
            raise SystemExit(f"Sound file not found: {BEEP_FILE}\nPut your bip.wav in: {VOLUME_ROOT}")

        self.participant = participant
        self.age = age
        self.sex = sex
        self.rng = random.Random(seed)
        self.start_block = start_block.lower() if start_block else None

        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        prefix = f"pairwise_{participant}_{stamp}"
        self.out_path = RESULTS_DIR / f"{prefix}.csv"
        self.design_path = RESULTS_DIR / f"{prefix}_design.csv"
        self.sense_path = RESULTS_DIR / f"{prefix}_sense.csv"

        self.plan = self._make_plan()          # checks the media before any window opens
        self._write_design()
        append_row_safely(self.out_path, RESULT_COLUMNS)

        self.trial_global = 0
        self.cur = None
        self.block = None
        self.trial_open = False
        self.sounds = {}
        self.video_info = {}
        self.tmpdir = tempfile.TemporaryDirectory()

        pygame.mixer.pre_init(MIXER_FREQ, -16, 2, MIXER_BUFFER)
        pygame.init()
        pygame.mixer.set_num_channels(2)
        flags = pygame.SCALED | pygame.FULLSCREEN
        try:
            self.screen = pygame.display.set_mode(CANVAS, flags, vsync=1)
        except pygame.error:
            try:
                self.screen = pygame.display.set_mode(CANVAS, flags)
            except pygame.error:
                self.screen = pygame.display.set_mode(CANVAS)
        pygame.display.set_caption("Experiment")
        pygame.mouse.set_visible(False)
        self.W, self.H = CANVAS
        self.font = pygame.font.SysFont("helveticaneue,helvetica,arial", 40)
        self.big_font = pygame.font.SysFont("helveticaneue,helvetica,arial", 160)
        self.clock = pygame.time.Clock()

    # ---------- planning ----------
    def _make_plan(self):
        keys = list(BLOCKS)                      # Audio, Video, Audiovisual: fully random order
        self.rng.shuffle(keys)
        if self.start_block:
            if self.start_block not in BLOCKS:
                raise SystemExit(f"--start-block must be one of: {', '.join(BLOCKS)}")
            keys.remove(self.start_block)
            keys.insert(0, self.start_block)

        plan = []
        for pos, key in enumerate(keys, 1):
            name, folder, mode, ext = BLOCKS[key]
            found = find_media(MEDIA_ROOT / folder, ext, required_ids())
            seq = design.make_test_sequence(design.SYNCH_PAIRS, self.rng)
            design.validate_test_sequence(seq, design.SYNCH_PAIRS)
            trials = [
                (   Item(a, "experimental", d, found[(a, d.lower())]),
                    Item(b, "experimental", d, found[(b, d.lower())]),
                )
                for a, b, d in seq
            ]
            plan.append({"pos": pos, "key": key, "name": name, "mode": mode, "found": found,
                         "practice": build_practice_trials(found, self.rng) if USE_PRACTICE else [],
                         "trials": trials})
        return plan

    def _write_design(self):
        append_row_safely(self.design_path, DESIGN_COLUMNS)
        for b in self.plan:
            for phase, trials in (("practice", b["practice"]), ("test", b["trials"])):
                for i, (first, second) in enumerate(trials, 1):
                    append_row_safely(self.design_path, [
                        self.participant, self.age, self.sex,
                        b["pos"], b["name"], phase, i,
                        first.path.name, second.path.name, first.id, second.id,
                        self._mini_block(phase, i), abs(first.id - second.id), first.direction])

    @staticmethod
    def _mini_block(phase, trial_in_block):
        return (trial_in_block - 1) // design.MINI_BLOCK_SIZE + 1 if phase == "test" else ""

    # ---------- screens & intro ----------
    def show_title_screen(self):
        if self.beep_path not in self.sounds:
            self.sounds[self.beep_path] = self._prepare_audio(self.beep_path)
        beep = self.sounds[self.beep_path]
        if beep is None:
            raise SystemExit(f"{self.beep_path} has no audio track.")
        self.draw_text(T.VOLUME_SCREEN)
        pygame.event.clear()
        pygame.time.wait(500)
        beep.play()
        try:
            while True:
                for e in self.pump():
                    if e.key == pygame.K_SPACE:
                        beep.stop()
                        beep.play()
                    elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                        return
                self.clock.tick(60)
        finally:
            beep.stop()

    def show_instructions(self, pages):
        for i, page in enumerate(pages):
            footer = T.SPACE_CONTINUE if i < len(pages) - 1 else T.SPACE_START
            self.wait_space(f"{page}\n\n{footer}")

    def _example_clip(self, block):
        """Prepared example for the block's introduction: a media/Volume/example_* file if present,
        else <EXAMPLE_ID>_top of the block's folder."""
        key, mode = block["key"], block["mode"]
        path = None
        stem = T.EXAMPLE_VOLUME_STEMS.get(key)
        if stem and VOLUME_ROOT.is_dir():
            ok_ext = {".wav"} if mode == "audio" else {".mp4"}
            for p in sorted(VOLUME_ROOT.iterdir()):
                if p.is_file() and p.stem.lower() == stem.lower() and p.suffix.lower() in ok_ext:
                    path = p
                    break
        if path is None:
            path = block["found"].get((T.EXAMPLE_ID, design.TOP))
        if path is None:
            return None
        if mode in ("audio", "both") and path not in self.sounds:
            self.sounds[path] = self._prepare_audio(path)
        if mode in ("video", "both") and path not in self.video_info:
            self.video_info[path] = self._prepare_video(path)
        return path

    def show_intro_presentation(self):
        n_trials = len(self.plan[0]["trials"])
        self.wait_space(f"{T.GENERAL_INTRO.format(n_blocks=len(self.plan), n_trials=n_trials)}"
                        f"\n\n{T.SPACE_CONTINUE}")
        by_key = {b["key"]: b for b in self.plan}
        for key in T.BLOCK_INTRO_ORDER:
            if key not in by_key:
                continue
            block = by_key[key]
            title, desc = T.BLOCK_TEXTS[key]
            ex = self._example_clip(block)
            self.wait_space(f"{title}\n\n{desc}\n\n{T.EXAMPLE_PROMPT}")
            while ex is not None:                      # normal speed, can be replayed
                self.play_clip(ex, block["mode"])
                self.draw_text(f"{title}\n\n{desc}\n\n{T.EXAMPLE_REPLAY}")
                pygame.event.clear()
                replay = None
                while replay is None:
                    for e in self.pump():
                        if e.key == pygame.K_SPACE:
                            replay = True
                            break
                        if e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                            replay = False
                            break
                    else:
                        self.clock.tick(60)
                if not replay:
                    break
        self.show_instructions(T.INSTRUCTIONS)

    def ask_sense_reliance(self):
        x0, x1 = int(self.W * 0.15), int(self.W * 0.85)
        y = int(self.H * 0.58)
        value, dragging = 50, False
        small = pygame.font.SysFont("helveticaneue,helvetica,arial", 32)

        def x_of(v):
            return x0 + (x1 - x0) * v / 100

        def v_of(x):
            return int(round(min(max((x - x0) / (x1 - x0), 0), 1) * 100))

        pygame.mouse.set_visible(True)
        pygame.event.clear()
        try:
            while True:
                for e in pygame.event.get():
                    if e.type == pygame.QUIT:
                        raise Abort
                    if e.type == pygame.KEYDOWN:
                        if e.key == pygame.K_ESCAPE:
                            raise Abort
                        step = 10 if e.mod & pygame.KMOD_SHIFT else 1
                        if e.key == pygame.K_LEFT:
                            value = max(0, value - step)
                        elif e.key == pygame.K_RIGHT:
                            value = min(100, value + step)
                        elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                            return value
                    elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                        if abs(e.pos[1] - y) < 40:
                            dragging = True
                            value = v_of(e.pos[0])
                    elif e.type == pygame.MOUSEBUTTONUP and e.button == 1:
                        dragging = False
                    elif e.type == pygame.MOUSEMOTION and dragging:
                        value = v_of(e.pos[0])
                self.screen.fill((0, 0, 0))
                lh = self.font.get_linesize()
                for i, ln in enumerate(T.SLIDER_QUESTION.split("\n")):
                    s = self.font.render(ln, True, (255, 255, 255))
                    self.screen.blit(s, ((self.W - s.get_width()) // 2, int(self.H * 0.15) + i * lh))
                pygame.draw.line(self.screen, (200, 200, 200), (x0, y), (x1, y), 4)
                for xt in (x0, x1):
                    pygame.draw.line(self.screen, (200, 200, 200), (xt, y - 15), (xt, y + 15), 4)
                pygame.draw.circle(self.screen, (90, 170, 255), (int(x_of(value)), y), 16)
                for text, xt in ((T.SLIDER_LEFT, x0), (T.SLIDER_RIGHT, x1)):
                    s = self.font.render(text, True, (255, 255, 255))
                    self.screen.blit(s, (xt - s.get_width() // 2, y + 40))
                hint = small.render(T.SLIDER_HINT, True, (140, 140, 140))
                self.screen.blit(hint, ((self.W - hint.get_width()) // 2, int(self.H * 0.88)))
                pygame.display.flip()
                self.clock.tick(60)
        finally:
            pygame.mouse.set_visible(False)

    def save_sense(self, value):
        if not self.sense_path.exists():
            append_row_safely(self.sense_path, ["participant", "age", "sex",
                                                "sense_reliance_0audio_100visual", "timestamp"])
        append_row_safely(self.sense_path, [self.participant, self.age, self.sex,
                                            value,
                                            datetime.now().isoformat(timespec="seconds")])

    # ---------- stimulus preparation ----------
    def _prepare_audio(self, path):
        if wav_is_usable_directly(path):
            return pygame.mixer.Sound(str(path))
        if not has_audio_stream(self.ffmpeg, path):
            if ALLOW_MISSING_AUDIO:
                return None
            raise SystemExit(f"No audio track found in: {path}\n"
                             "Re-export it with audio (needed for the audiovisual block), "
                             "or set ALLOW_MISSING_AUDIO = True to play it silently.")
        out = Path(self.tmpdir.name) / f"clip_{len(self.sounds)}.wav"
        res = run_quiet([self.ffmpeg, "-nostdin", "-y", "-loglevel", "error", "-i", str(path), "-vn",
                         "-ac", "2", "-ar", str(MIXER_FREQ), "-acodec", "pcm_s16le", str(out)],
                        capture_output=True, text=True, errors="replace", timeout=120)
        if res.returncode != 0:
            raise SystemExit(f"ffmpeg could not extract the audio of {path}:\n{res.stderr[-400:]}")
        return pygame.mixer.Sound(str(out))

    def _prepare_video(self, path):
        w, h, fps = probe_video(self.ffmpeg, path)
        scale = min(self.W / w, self.H / h)
        nw = max(2, int(w * scale) // 2 * 2)
        nh = max(2, int(h * scale) // 2 * 2)
        return {"w": nw, "h": nh, "fps": min(fps, MAX_PLAY_FPS)}

    def prepare(self):
        todo = []
        for block in self.plan:
            files = set()
            for trial in block["practice"] + block["trials"]:
                files.update(item.path for item in trial)
            todo += [(block["mode"], f) for f in sorted(files)]
        for n, (mode, f) in enumerate(todo, 1):
            self.draw_text(f"Préparation des stimuli… {n}/{len(todo)}")
            self.pump()
            if mode in ("audio", "both") and f not in self.sounds:
                self.sounds[f] = self._prepare_audio(f)
            if mode in ("video", "both") and f not in self.video_info:
                self.video_info[f] = self._prepare_video(f)

    # ---------- drawing / input ----------
    def wrap(self, text):
        words, lines, cur = text.split(" "), [], ""
        for w in words:
            test = (cur + " " + w).strip()
            if self.font.size(test)[0] <= self.W * 0.8:
                cur = test
            else:
                lines.append(cur)
                cur = w
        lines.append(cur)
        return lines

    def draw_text(self, text):
        self.screen.fill((0, 0, 0))
        lines = []
        for para in text.split("\n"):
            lines += self.wrap(para) if para else [""]
        lh = self.font.get_linesize()
        y = (self.H - lh * len(lines)) // 2
        for ln in lines:
            surf = self.font.render(ln, True, (255, 255, 255))
            self.screen.blit(surf, ((self.W - surf.get_width()) // 2, y))
            y += lh
        pygame.display.flip()

    def draw_big(self, text):
        self.screen.fill((0, 0, 0))
        surf = self.big_font.render(text, True, (255, 255, 255))
        self.screen.blit(surf, ((self.W - surf.get_width()) // 2, (self.H - surf.get_height()) // 2))
        pygame.display.flip()

    def pump(self):
        keys = []
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                raise Abort
            if e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    raise Abort
                keys.append(e)
        return keys

    def wait_space(self, text):
        self.draw_text(text)
        pygame.event.clear()
        while True:
            if any(e.key == pygame.K_SPACE for e in self.pump()):
                return
            self.clock.tick(60)

    def wait_ms(self, ms):
        end = time.perf_counter() + ms / 1000
        while time.perf_counter() < end:
            self.pump()
            self.clock.tick(120)

    # ---------- playback ----------
    def play_clip(self, file, mode, label=None):
        use_video = mode in ("video", "both")
        use_audio = mode in ("audio", "both") and self.sounds.get(file) is not None
        proc = reader = channel = None
        stop, done = threading.Event(), threading.Event()
        q = queue.Queue(maxsize=QUEUE_FRAMES)
        try:
            self.screen.fill((0, 0, 0))
            if use_video:
                info = self.video_info[file]
                fps, nw, nh = info["fps"], info["w"], info["h"]
                frame_bytes = nw * nh * 3
                pos = ((self.W - nw) // 2, (self.H - nh) // 2)
                proc = popen_quiet(
                    [self.ffmpeg, "-nostdin", "-loglevel", "error", "-i", str(file), "-an",
                     "-vf", f"fps={fps:.6f},scale={nw}:{nh}:flags=lanczos+accurate_rnd+full_chroma_int",
                     "-pix_fmt", "rgb24", "-f", "rawvideo", "-"],
                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=frame_bytes * 2)
                reader = threading.Thread(target=frame_reader, args=(proc, frame_bytes, q, stop, done),
                                          daemon=True)
                reader.start()
                t_wait = time.perf_counter()
                while q.qsize() < PREBUFFER_FRAMES and not done.is_set() and time.perf_counter() - t_wait < 3:
                    self.pump()
                    time.sleep(0.005)
                try:
                    first = q.get(timeout=2)
                except queue.Empty:
                    raise SystemExit(f"Could not decode video: {file}")
                self.screen.blit(pygame.image.frombuffer(first, (nw, nh), "RGB"), pos)
            else:
                fps = 25.0
                font = self.big_font if label else self.font
                surf = font.render(label or "+", True, (255, 255, 255))
                self.screen.blit(surf, ((self.W - surf.get_width()) // 2, (self.H - surf.get_height()) // 2))
            pygame.display.flip()

            if use_audio:
                channel = pygame.mixer.Channel(0)
                channel.play(self.sounds[file])
            t0 = time.perf_counter()
            frame_idx = 0
            video_done = not use_video
            while True:
                self.pump()
                audio_done = (channel is None) or (not channel.get_busy())
                if not video_done:
                    target = int((time.perf_counter() - t0) * fps)
                    data = None
                    while frame_idx < target:
                        try:
                            data = q.get_nowait()
                            frame_idx += 1
                        except queue.Empty:
                            break
                    if data is not None:
                        self.screen.blit(pygame.image.frombuffer(data, (nw, nh), "RGB"), pos)
                        pygame.display.flip()
                    elif done.is_set() and q.empty():
                        video_done = True
                if video_done and audio_done:
                    break
                self.clock.tick(240)
        finally:
            stop.set()
            if proc is not None:
                proc.kill()
                proc.wait()
            if reader is not None:
                reader.join(timeout=1)
            if channel is not None:
                channel.stop()

    # ---------- responses ----------
    def get_choice(self):
        self.draw_text(f"{T.QUESTION}\n\n1 = {T.CHOICE_LABELS[1]}          2 = {T.CHOICE_LABELS[2]}")
        pygame.event.clear()
        t_start = time.perf_counter()
        while True:
            for e in self.pump():
                if e.unicode in ("1", "2"):
                    return int(e.unicode), time.perf_counter() - t_start
            self.clock.tick(120)

    def ask_continue_practice(self, done):
        self.draw_text(T.PRACTICE_MORE.format(done=done))
        pygame.event.clear()
        while True:
            for e in self.pump():
                if e.key == pygame.K_SPACE:
                    return True
                if e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    return False
            self.clock.tick(60)

    # ---------- trial / main flow ----------
    def run_trial(self, trial, phase, idx):
        first, second = trial
        mode = self.block["mode"]
        if phase == "test":
            self.trial_global += 1
        self.cur = {"phase": phase, "trial": idx, "first": first, "second": second,
                    "global": self.trial_global if phase == "test" else ""}
        self.trial_open = True
        self.draw_text("+")
        self.wait_ms(ITI_MS)
        self.draw_big("1")
        self.wait_ms(CUE_MS)
        self.play_clip(first.path, mode, "1")
        self.draw_text("+")
        self.wait_ms(ISI_MS)
        self.draw_big("2")
        self.wait_ms(CUE_MS)
        self.play_clip(second.path, mode, "2")
        response, rt = self.get_choice()
        self.save(response, "completed", rt)
        self.trial_open = False

    def run(self):
        try:
            self.prepare()
            self.show_title_screen()
            self.show_intro_presentation()
            n_blocks = len(self.plan)
            for bi, block in enumerate(self.plan):
                self.block = block
                if block["practice"]:
                    self.wait_space(T.PRACTICE_START.format(i=bi + 1, n=n_blocks, min=PRACTICE_MIN))
                    n_practice = len(block["practice"])
                    for i, trial in enumerate(block["practice"], 1):
                        self.run_trial(trial, "practice", i)
                        if PRACTICE_MIN <= i < n_practice and not self.ask_continue_practice(i):
                            break
                    self.wait_space(T.PRACTICE_END)
                else:
                    self.wait_space(T.BLOCK_START.format(i=bi + 1, n=n_blocks))
                for i, trial in enumerate(block["trials"], 1):
                    self.run_trial(trial, "test", i)
                if bi < n_blocks - 1:
                    self.wait_space(T.BLOCK_END.format(i=bi + 1, n=n_blocks))
                else:
                    self.save_sense(self.ask_sense_reliance())
            self.wait_space(T.THE_END)
        except Abort:
            pass
        finally:
            self.shutdown()

    # ---------- saving / shutdown ----------
    def save(self, response, status, rt=None):
        c = self.cur
        first, second = c["first"], c["second"]
        chosen = first if response == 1 else second if response == 2 else None
        append_row_safely(self.out_path, [
            self.participant, self.age, self.sex,
            self.block["name"], c["phase"], first.path.name, second.path.name,
            pair_label(first, second), response, chosen.path.name if chosen else "", status,
            self.block["pos"], c["trial"], c["global"],
            "" if rt is None else f"{rt:.3f}",
            datetime.now().isoformat(timespec="seconds"),
            first.id, second.id,
            chosen.id if chosen else "", chosen.role if chosen else "",
            self._mini_block(c["phase"], c["trial"]), abs(first.id - second.id), first.direction])

    def shutdown(self):
        try:
            if self.trial_open and self.cur is not None:
                self.save("", "aborted")
                self.trial_open = False
        except Exception:
            pass
        try:
            pygame.mixer.stop()
            pygame.quit()
        except Exception:
            pass
        try:
            self.tmpdir.cleanup()
        except Exception:
            pass
