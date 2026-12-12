# TA_Experiment: temporal asynchrony (simultaneity judgment)

Perceptual experiment in which the participant sees and/or hears **one clip per trial** and answers, in French, whether the stimuli were presented **simultaneously or not**. Three modalities (one block each, random order per participant): **Audio**, **Video**, **Audiovisual**.

Everything runs in one fullscreen window with on-screen text in French. Every response is written to disk immediately, so data are safe even if a session is interrupted. The code is derived from [MixSon_Experiment](https://github.com/OBrienBenjamin/MixSon_Experiment) (same engine, same folder layout, same French fullscreen workflow). The stimuli are **not** stored in this repository.

## Contents

- [Requirements](#requirements)
- [Installation (macOS and Windows)](#installation-macos-and-windows)
- [Stimuli](#stimuli)
- [Experimental design](#experimental-design)
- [Running an experiment](#running-an-experiment)
- [Output](#output)
- [Configuration](#configuration)
- [Timing validation (read before collecting data)](#timing-validation-read-before-collecting-data)
- [Troubleshooting](#troubleshooting)

## Requirements

| Requirement | Version | Notes |
| ----------- | ------- | ----- |
| Python | 3.12 | |
| pygame | 2.6.1 | installed via conda or pip |
| ffmpeg | | bundled by the `imageio-ffmpeg` package; an ffmpeg on your PATH also works (ffprobe is not needed) |
| tkinter | | only for `launcher.py` (included with most Python installs) |

Everything else is in Python's standard library.

## Installation (macOS and Windows)

Get the code (same on both systems):

```
git clone https://github.com/OBrienBenjamin/TA_Experiment.git
cd TA_Experiment
```

### Option A: conda (macOS and Windows)

1. Install **Miniconda** from the Anaconda/Miniconda website.
2. Open **Terminal** (macOS) or **Anaconda Prompt** (Windows), then:

```
conda env create -f environment.yaml
conda activate ta_experiment
```

### Option B: pip + venv, no conda

macOS:

```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Windows (PowerShell):

```
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

If PowerShell refuses to run the activation script, run `Set-ExecutionPolicy -Scope Process Bypass` first, or use `.venv\Scripts\activate.bat` in `cmd`.

### Check the installation

```
python check_setup.py
```

It verifies Python, pygame, ffmpeg and the media folder, and prints `[OK]` or `[FAIL]` with a hint for each.

### Before each session

Close other applications, set the system volume to the level you want (a volume-adjustment screen plays `media/Volume/bip.wav` at the start of each session), use the same headphones/speakers for all participants. macOS: set the Dock to auto-hide. Windows: turn off notifications (Focus assist) and plug the laptop in.

## Stimuli

Not stored in this repository. Put them in a `media/` folder next to the code (it is in `.gitignore`):

```
TA_Experiment/
  media/
    Audio/   0_Top.wav   10_Top.wav   10_Bottom.wav   20_Top.wav ...
    Video/   0_Top.mp4   10_Top.mp4   10_Bottom.mp4   ...
    AV/      0_Top.mp4   10_Top.mp4   10_Bottom.mp4   ...
    Volume/  bip.wav        (sound used on the volume-adjustment screen)
```

Files are found **by name**: `<n>_<Top|Bottom>.<ext>` (capitalization does not matter). In **each** folder the following must exist:

- `0_Top`
- `<n>_Top` **and** `<n>_Bottom` for n = 10, 20, 30, 40, 50, 100 (or only the levels given with `--levels`)

`0_Bottom` is not needed (at 0 there is no Top/Bottom difference). Other files in the folders are ignored. Audio files are `.wav` (16-bit; set `MIXER_FREQ` to their sample rate, 44100 by default). Video and AV files are `.mp4`; AV clips need an audio track.

## Experimental design

One **block** per modality (Audio, Video, Audiovisual), in fully random order for every participant (any block can come first; the position is saved in `block_order_pos`, use it as a covariate). Each block has 4 practice trials and 60 test trials.

**Practice (before each block)**: 4 trials in random order: two with asynchrony 0, one with 30, one with 50 (Top or Bottom random for 30 and 50). Logged with `phase = practice`. Set `FEEDBACK_IN_PRACTICE = True` to show "Correct"/"Incorrect".

**Test trials (per block)**

- Levels 10, 20, 30, 40, 50, 100: **5 presentations each = 30 trials**. Each level is shown 2 Top + 3 Bottom or 3 Top + 2 Bottom. Three randomly chosen levels get the first split and three the second, so the block has exactly **15 Top and 15 Bottom**.
- Level 0: **30 trials** (always `0_Top`).
- Total: **60 test trials**. No more than 3 consecutive trials of the same level (fixed design) or of the same kind, zero vs non-zero (adaptive design).
- A short pause is offered after trial 30 (`BREAK_AFTER`).

**A trial**: fixation cross (500 to 1000 ms, random) -> clip -> question *"Les stimuli ont-ils été présentés simultanément ou non ?"* -> answer **1** or **2** (default: 1 = OUI, simultanément; 2 = NON, pas simultanément; `--swap-keys` reverses this for counterbalancing).

### `--design adaptive` (default)

The 30 non-zero trials of each block are chosen by staircases; the 30 zero trials are interleaved at random and **never move a staircase**.

- A detection ("not simultaneous" on a non-zero trial) makes the next trial on that track harder (next smaller asynchrony) once `--n-down` detections in a row have occurred; one "simultaneous" answer makes it easier (next larger asynchrony).
- `--n-down 1` (default) is 1-up/1-down and converges on about **50 %** detection; `--n-down 2` converges on about 70.7 %, `--n-down 3` on about 79.4 % (Levitt, 1971). Smaller values move across the levels more and therefore spread the trials over more of them.
- `--tracks 2` (default) runs **two interleaved staircases** (15 trials each, random order): one starts at 100, the other at 10, both with the same rule. This guarantees that both ends of the range are sampled. `--tracks 1` runs a single staircase starting at 100.
- The levels are the six discrete values 10, 20, 30, 40, 50, 100; a move beyond 10 or 100 is ignored. Staircases are reset for every block. The Top/Bottom balance (15/15) holds over the 30 adaptive trials.

The number of presentations per level is **not fixed**: it follows each participant. Analyse the data with a model fitted to all trials (e.g. a logistic mixed model of `detected` on asynchrony, modality and their interaction, with participant as random effect) rather than per-level proportion tests, which are biased with adaptive data. The 30 zero trials give the false-alarm rate. If you need an identical number of trials at every level, use `--design fixed`.

### `--design fixed`

The 60 trials (30 + 30 above) are generated up front and shuffled, 5 per level. Use this to fit psychometric functions.

## Running an experiment

Activate the environment first, then:

```
python ta_experiment.py --participant P01 --age 25 --sex F --level expert
```

or open the small form (macOS and Windows):

```
python launcher.py
```

| Flag | Meaning |
| ---- | ------- |
| `--participant ID` | required: identifier used in the output file names |
| `--age`, `--sex`, `--level` | required: participant details (`level` = expertise), saved in every row |
| `--design {adaptive,fixed}` | optional, default `adaptive` |
| `--levels L1,L2,...` | non-zero levels to use, default `10,20,30,40,50,100`; e.g. `--levels 10,20,30,40,50` drops 100 (its files are then not required). Must include 30 and 50 (practice). With 5 levels the fixed design has 25 non-zero trials (+30 zeros = 55); the adaptive design stays at 30 + 30 |
| `--n-down N` | adaptive only: detections in a row before the task gets harder (default 1) |
| `--tracks {1,2}` | adaptive only: one staircase, or two interleaved (default 2) |
| `--start-block NAME` | optional: `audio`, `video` or `audiovisual` first; the other blocks stay random |
| `--av-last` | optional: always run the audiovisual block last |
| `--swap-keys` | optional: 1 = not simultaneous, 2 = simultaneous |
| `--seed N` | optional: makes block and trial order reproducible |

### During the session

- **SPACE**: continue (instructions, breaks, start of a block)
- **1** or **2**: answer after each clip
- **ENTER**: leave the volume screen
- **ESC**: quit at any time; the interrupted trial is logged as `aborted`

## Output

Written to `Responses/TA/` (not tracked by git).

| File | Content |
| ---- | ------- |
| `ta_<participant>_<timestamp>.csv` | one row per trial |
| `ta_<participant>_<timestamp>_design.csv` | the planned session: practice and test slots per block (in the adaptive design the level of non-zero slots is only known at run time, so it is blank here; the results file has what was shown) |

Columns of the results file:

| Column | Meaning |
| ------ | ------- |
| `participant`, `age`, `sex`, `level` | participant details (`level` = expertise) |
| `design`, `n_down`, `tracks`, `levels`, `swap_keys` | `adaptive`/`fixed`; staircase settings (adaptive only); 1 if the keys were swapped |
| `block`, `block_order_pos` | Audio / Video / Audiovisual, and its position in the session |
| `phase` | `practice` or `test` |
| `trial_in_block`, `trial_global` | trial number in the block; test-trial number over the session |
| `asynchrony` | value of the clip (0, 10, ..., 100: the number in the file name) |
| `position`, `track`, `file` | Top/Bottom; staircase track (0 or 1, adaptive non-zero trials); the file played |
| `key`, `response` | key pressed, `simultaneous` or `not_simultaneous` |
| `detected` | 1 if answered `not_simultaneous` |
| `correct` | 1 if `detected` matches the truth (`asynchrony > 0`) |
| `status` | `completed` or `aborted` |
| `rt_after_playback_s` | reaction time from the moment the question appears |
| `next_stair_level` | adaptive design, non-zero test trials: the level that trial's staircase track will use next |
| `timestamp` | time of the response |

For analysis keep `phase == test` and `status == completed`. P(`detected`) per `asynchrony` and `block` gives the detection curve; level 0 gives the false-alarm rate.

## Configuration

Constants at the top of `experiment_core.py`: `USE_PRACTICE`, `FEEDBACK_IN_PRACTICE`, `BREAK_AFTER`, `ITI_MIN_MS`/`ITI_MAX_MS`, `AV_OFFSET_MS`, `CANVAS`, `MIXER_FREQ`, `MIXER_BUFFER`. Design constants (`LEVELS`, `N_ADAPTIVE`, `REPS_PER_LEVEL`, `N_CATCH`, `PRACTICE_LEVELS`, `N_DOWN`, `START_LEVEL`) are in `design.py`; French texts are in `intro_texts.py`; folders and extensions are in `media.py`.

## Timing validation (read before collecting data)

The asynchrony is built into the files, but during playback the video frames (decoded by ffmpeg, drawn against a clock) and the audio (pygame mixer) are started by software, so the screen and sound card add their own latency. With asynchronies as small as 10 ms this can matter. Before collecting data, **measure the real audio-video offset on each computer** you will use, for example by playing `0_Top.mp4` in the AV block while recording the screen with a photodiode and the sound with a microphone or line-in on the same recorder. If the sound is systematically early or late, set `AV_OFFSET_MS` (positive delays the audio, negative delays the video) and measure again. Use the same machine, display, audio output and volume for all participants. The audio and video blocks are not affected by this offset.

Also check that the sync of the AV files themselves survives encoding: AAC audio in mp4 can carry an encoder delay.

## Troubleshooting

- **`ffmpeg not found`**: activate the environment, or run `pip install imageio-ffmpeg`.
- **`missing file(s): ...`**: the named files are not in the folder; check the names (see Stimuli).
- **`two files match ...`**: two files in a folder have the same level and position (differing only in capitalization); keep one.
- **`Sound file not found: .../bip.wav`**: put your `bip.wav` in `media/Volume/`.
- **`Folder not found`**: `media/` or one of its subfolders is missing or is not next to the code.
- **`No audio track found in ...`**: re-export that clip with its audio track.
- **No sound / wrong pitch**: set `MIXER_FREQ` to your files' sample rate (44100 or 48000).
- **Choppy video**: re-encode clips to H.264, 720p or 1080p, 25 to 30 fps, or lower `CANVAS`.
- **Dock/menu bar visible (macOS)**: set the Dock to auto-hide.
- **Windows: window does not stay on top**: close other apps, turn off notifications.
