"""TA experiment engine: simultaneity judgment on Audio / Video / Audiovisual clips.

One trial = fixation cross -> one clip -> French question ("simultaneous or not?").
Playback follows the MixSon engine: video frames are decoded by ffmpeg into a queue and
drawn against a perf_counter clock, audio is played by the pygame mixer.
"""

import csv
import os
import queue
import random
import subprocess
import tempfile
import threading
import time
import wave
from collections import namedtuple
from datetime import datetime
from pathlib import Path

import design
import intro_texts as T
from appdir import app_dir, find_ffmpeg, probe_video, has_audio_stream, run_quiet, popen_quiet
from media import BLOCKS, MEDIA_ROOT, find_media

try:
    os.environ.setdefault("SDL_RENDER_SCALE_QUALITY", "linear")
    import pygame
except ImportError:
    raise SystemExit("Missing package: pygame. Install with:\n  pip install pygame")

# ---------------- configuration ----------------
HERE = app_dir()
RESULTS_DIR = HERE / "Responses" / "TA"
BEEP_FILE = MEDIA_ROOT / "Volume" / "bip.wav"   # volume-adjustment sound

USE_PRACTICE = True
FEEDBACK_IN_PRACTICE = False     # True = show "Correct"/"Incorrect" after practice trials
BREAK_AFTER = 30                 # short pause inside each block after this many test trials (0 = none)
ALLOW_MISSING_AUDIO = False      # True = play clips without audio silently (testing only)

ITI_MIN_MS, ITI_MAX_MS = 500, 1000   # fixation before each clip (random in this range)
FEEDBACK_MS = 800

# Fixed audio/video offset compensation in ms, applied only in the audiovisual block.
# > 0 delays the audio start relative to the video; < 0 delays the video start.
# Measure it first (see README, "Timing validation"); leave at 0 until you have.
AV_OFFSET_MS = 0.0

CANVAS = (1920, 1080)
MAX_PLAY_FPS = 60
QUEUE_FRAMES = 60
PREBUFFER_FRAMES = 15
MIXER_FREQ = 44100               # set to your wav files' sample rate (44100 or 48000)
MIXER_BUFFER = 256               # small buffer = low audio latency

RESULT_COLUMNS = ["participant", "age", "sex", "level", "design", "n_down", "tracks", "levels", "swap_keys",
                  "block", "block_order_pos", "phase", "trial_in_block", "trial_global",
                  "asynchrony", "position", "track", "file",
                  "key", "response", "detected", "correct", "status",
                  "rt_after_playback_s", "next_stair_level", "timestamp"]

DESIGN_COLUMNS = ["participant", "design", "block_order_pos", "block", "phase",
                  "trial_in_block", "kind", "track", "asynchrony", "position", "file"]

Trial = namedtuple("Trial", "level position path")


class Abort(Exception):
    pass


# ---------------- helpers ----------------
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
    def __init__(self, participant, age, sex, level, design_mode="adaptive", seed=None,
                 start_block=None, av_last=False, swap_keys=False,
                 n_down=design.N_DOWN, tracks=2):
        if design_mode not in ("adaptive", "fixed"):
            raise ValueError("design_mode must be 'adaptive' or 'fixed'")
        self.ffmpeg = find_ffmpeg()
        if not self.ffmpeg:
            raise SystemExit("ffmpeg not found. Run: pip install imageio-ffmpeg "
                             "(or place ffmpeg in a 'bin' folder next to the app).")
        if not BEEP_FILE.is_file():
            raise SystemExit(f"Sound file not found: {BEEP_FILE}\nPut your bip.wav in: {BEEP_FILE.parent}")
        
        if not design.INCLUDE_100 and list(design.LEVELS) == design.DEFAULT_LEVELS:
            design.set_levels([x for x in design.DEFAULT_LEVELS if x != 100])
    
        self.participant, self.age, self.sex, self.level = participant, age, sex, level
        self.design = design_mode
        self.swap_keys = swap_keys
        self.n_down, self.tracks = n_down, tracks
        self.av_last = av_last
        self.start_block = start_block.lower() if start_block else None
        self.rng = random.Random(seed)

        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        prefix = f"ta_{participant}_{stamp}"
        self.out_path = RESULTS_DIR / f"{prefix}.csv"
        self.design_path = RESULTS_DIR / f"{prefix}_design.csv"

        if not design.INCLUDE_100 and list(design.LEVELS) == design.DEFAULT_LEVELS:
            design.set_levels([x for x in design.DEFAULT_LEVELS if x != 100])

        self.plan = self._make_plan()          # checks the media before any window opens
        self._write_design()
        append_row_safely(self.out_path, RESULT_COLUMNS)

        # key mapping: default 1 = simultaneous, 2 = not simultaneous
        self.keymap = ({"1": "not_simultaneous", "2": "simultaneous"} if swap_keys
                       else {"1": "simultaneous", "2": "not_simultaneous"})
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
        keys = list(BLOCKS)
        self.rng.shuffle(keys)
        if self.start_block:
            if self.start_block not in BLOCKS:
                raise SystemExit(f"--start-block must be one of: {', '.join(BLOCKS)}")
            keys.remove(self.start_block)
            keys.insert(0, self.start_block)
        if self.av_last:
            if self.start_block == "audiovisual":
                raise SystemExit("--start-block cannot be audiovisual together with --av-last.")
            keys.remove("audiovisual")
            keys.append("audiovisual")

        plan = []
        for pos, key in enumerate(keys, 1):
            name, folder, mode, ext = BLOCKS[key]
            found = find_media(MEDIA_ROOT / folder, ext)
            blk = {"pos": pos, "key": key, "name": name, "mode": mode, "found": found}
            blk["practice"] = ([self._trial(lv, p, found) for lv, p in design.practice_trials(self.rng)]
                               if USE_PRACTICE else [])
            if self.design == "fixed":
                blk["trials"] = [self._trial(lv, p, found) for lv, p in design.fixed_trials(self.rng)]
                blk["n_test"] = len(blk["trials"])
            else:
                blk["slots"] = design.adaptive_slots(self.rng, self.tracks)
                blk["n_test"] = len(blk["slots"])
            plan.append(blk)
        return plan

    @staticmethod
    def _trial(level, position, found):
        pos = "top" if level == design.CATCH_LEVEL else position.lower()
        return Trial(level, "Top" if pos == "top" else "Bottom", found[(level, pos)])

    def _write_design(self):
        append_row_safely(self.design_path, DESIGN_COLUMNS)
        for b in self.plan:
            for i, t in enumerate(b["practice"], 1):
                append_row_safely(self.design_path, [self.participant, self.design, b["pos"], b["name"],
                                                     "practice", i, "fixed", "", t.level, t.position, t.path.name])
            if self.design == "fixed":
                for i, t in enumerate(b["trials"], 1):
                    append_row_safely(self.design_path, [self.participant, self.design, b["pos"], b["name"],
                                                         "test", i, "fixed", "", t.level, t.position, t.path.name])
            else:
                for i, s in enumerate(b["slots"], 1):
                    lv = design.CATCH_LEVEL if s["kind"] == "catch" else ""
                    append_row_safely(self.design_path, [self.participant, self.design, b["pos"], b["name"],
                                                         "test", i, s["kind"], s["track"], lv, s["position"], ""])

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

    def wait_space(self, text, footer=True):
        self.draw_text(f"{text}\n\n{T.SPACE_CONTINUE}" if footer else text)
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

    # ---------- stimulus preparation ----------
    def _prepare_audio(self, path):
        if wav_is_usable_directly(path):
            return pygame.mixer.Sound(str(path))
        if not has_audio_stream(self.ffmpeg, path):
            if ALLOW_MISSING_AUDIO:
                print(f"[warning] no audio track in {path}; it will play silently")
                return None
            raise SystemExit(f"No audio track found in: {path}\n"
                             "Re-export it with audio, or set ALLOW_MISSING_AUDIO = True (testing only).")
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
        for b in self.plan:
            files = sorted(set(b["found"].values()))   # all files: the staircase may reach any level
            todo += [(b["mode"], f) for f in files]
        for n, (mode, f) in enumerate(todo, 1):
            self.draw_text(f"Préparation des stimuli… {n}/{len(todo)}")
            self.pump()
            if mode in ("audio", "both") and f not in self.sounds:
                self.sounds[f] = self._prepare_audio(f)
            if mode in ("video", "both") and f not in self.video_info:
                self.video_info[f] = self._prepare_video(f)

    # ---------- screens ----------
    def show_volume_screen(self):
        beep = self._prepare_audio(BEEP_FILE)
        if beep is None:
            raise SystemExit(f"{BEEP_FILE} has no audio track.")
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

    def show_intro(self):
        n_trials = self.plan[0]["n_test"]
        self.wait_space(T.GENERAL_INTRO.format(n_blocks=len(self.plan), n_trials=n_trials))

    # ---------- playback ----------
    def play_clip(self, file, mode):
        use_video = mode in ("video", "both")
        use_audio = mode in ("audio", "both") and self.sounds.get(file) is not None
        offset = AV_OFFSET_MS / 1000 if (use_video and use_audio) else 0.0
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
                surf = self.font.render("+", True, (255, 255, 255))
                self.screen.blit(surf, ((self.W - surf.get_width()) // 2, (self.H - surf.get_height()) // 2))
            pygame.display.flip()

            if use_audio:
                channel = pygame.mixer.Channel(0)
            t0 = time.perf_counter()
            t_audio = t0 + max(offset, 0.0)
            t_video = t0 + max(-offset, 0.0)
            audio_started = False
            frame_idx = 0
            video_done = not use_video
            while True:
                self.pump()
                now = time.perf_counter()
                if use_audio and not audio_started and now >= t_audio:
                    channel.play(self.sounds[file])
                    audio_started = True
                audio_done = (not use_audio) or (audio_started and not channel.get_busy())
                if not video_done:
                    target = int(max(now - t_video, 0.0) * fps)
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
        lab = {"simultaneous": T.ANSWER_YES, "not_simultaneous": T.ANSWER_NO}
        self.draw_text(f"{T.QUESTION}\n\n"
                       f"1 = {lab[self.keymap['1']]}        2 = {lab[self.keymap['2']]}")
        pygame.event.clear()
        t_start = time.perf_counter()
        while True:
            for e in self.pump():
                ch = e.unicode if e.unicode in ("1", "2") else (
                    "1" if e.key == pygame.K_KP1 else "2" if e.key == pygame.K_KP2 else None)
                if ch:
                    return ch, self.keymap[ch], time.perf_counter() - t_start
            self.clock.tick(120)

    def save(self, key, response, status, rt, next_stair="", track=""):
        c = self.cur
        detected = "" if response is None else int(response == "not_simultaneous")
        correct = "" if response is None else int(bool(detected) == (c["level"] > 0))
        append_row_safely(self.out_path, [
            self.participant, self.age, self.sex, self.level, self.design,
            self.n_down if self.design == "adaptive" else "", self.tracks if self.design == "adaptive" else "",
            "|".join(str(x) for x in design.LEVELS), int(self.swap_keys),
            self.block["name"], self.block["pos"], c["phase"], c["trial"], c["global"],
            c["level"], c["position"], track, c["file"],
            key or "", response or "", detected, correct, status,
            "" if rt is None else f"{rt:.4f}", next_stair,
            datetime.now().isoformat(timespec="milliseconds")])
        return detected, correct

    # ---------- trial / block flow ----------
    def run_trial(self, trial, phase, idx, stair=None, track=""):
        if phase == "test":
            self.trial_global += 1
        self.cur = {"phase": phase, "trial": idx, "level": trial.level, "position": trial.position,
                    "file": trial.path.name, "global": self.trial_global if phase == "test" else ""}
        self.trial_open = True
        self.draw_text("+")
        self.wait_ms(self.rng.randint(ITI_MIN_MS, ITI_MAX_MS))
        self.play_clip(trial.path, self.block["mode"])
        key, response, rt = self.get_choice()
        detected = int(response == "not_simultaneous")
        next_stair = ""
        if stair is not None and trial.level > design.CATCH_LEVEL:
            stair.update(bool(detected))
            next_stair = stair.level
        _, correct = self.save(key, response, "completed", rt, next_stair, track)
        self.trial_open = False
        if phase == "practice" and FEEDBACK_IN_PRACTICE:
            self.draw_text(T.FEEDBACK_OK if correct else T.FEEDBACK_KO)
            self.wait_ms(FEEDBACK_MS)

    def run_block(self, block, last):
        self.block = block
        title, desc = T.BLOCK_TEXTS[block["key"]]
        self.wait_space(f"{title}\n\n{desc}")

        if block["practice"]:
            self.wait_space(T.PRACTICE_INTRO.format(n=len(block["practice"])))
            for i, t in enumerate(block["practice"], 1):
                self.run_trial(t, "practice", i)
            self.wait_space(T.PRACTICE_END)

        total = block["n_test"]
        stairs = design.make_staircases(self.tracks, self.n_down) if self.design == "adaptive" else None
        for i in range(1, total + 1):
            if BREAK_AFTER and i == BREAK_AFTER + 1:
                self.wait_space(T.BREAK.format(done=BREAK_AFTER, total=total))
            if self.design == "fixed":
                trial = block["trials"][i - 1]
            else:
                slot = block["slots"][i - 1]
                stair = stairs[slot["track"]] if slot["kind"] == "stair" else None
                level = design.CATCH_LEVEL if stair is None else stair.level
                trial = self._trial(level, slot["position"], block["found"])
                self.run_trial(trial, "test", i, stair=stair, track=slot["track"])
                continue
            self.run_trial(trial, "test", i)
        if not last:
            self.wait_space(T.BLOCK_END.format(i=block["pos"], n=len(self.plan)))

    def run(self):
        try:
            self.show_volume_screen()
            self.prepare()
            self.show_intro()
            for i, b in enumerate(self.plan):
                self.run_block(b, last=(i == len(self.plan) - 1))
            self.wait_space(T.THE_END, footer=False)
        except Abort:
            if self.trial_open:
                self.save(None, None, "aborted", None)
        finally:
            pygame.quit()
            self.tmpdir.cleanup()
