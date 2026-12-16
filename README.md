# TA_Experiment: Synch x Modality (two-alternative forced choice)

Perceptual experiment on the **temporal alignment (synchronisation)** between the maximal knee flexion and the maximal vertical position of the racket head in a tennis serve. Each trial plays **two clips one after the other** and the participant says, in French, **which one has the better synchronisation** (1 = first, 2 = second). There are three **modalities**, one block each, in fully random order for every participant: **Audio**, **Video**, **Audiovisual**.

The experiment runs in one fullscreen window with on-screen text in French. Every response is written to disk immediately. The code is derived from [MixSon_Experiment](https://github.com/OBrienBenjamin/MixSon_Experiment) (same engine, same trial structure); only the *Synch* parameter and the *modality* factor are kept (no speed parameter, no sonification strategies, no slow-motion example). The stimuli are **not** stored in this repository.

## Contents

- [Download the apps (PC and Mac)](#download-the-apps-pc-and-mac)
- [Run from source](#run-from-source)
- [Stimuli](#stimuli)
- [Experimental design](#experimental-design)
- [Output](#output)
- [Building the apps / making a release](#building-the-apps--making-a-release)
- [Troubleshooting](#troubleshooting)

## Download the apps (PC and Mac)

Go to the **Releases** page of this repository and download the file for your computer:

| File | For |
| ---- | --- |
| `TA_Experiment-Setup-windows.exe` | Windows 10/11 installer (installs to `Documents\TA_Experiment`, optional desktop shortcut) |
| `TA_Experiment-windows.zip` | Windows, no installation (unzip anywhere) |
| `TA_Experiment-macos-arm64.dmg` / `.zip` | Mac with Apple Silicon (M1 and later) |
| `TA_Experiment-macos-intel.dmg` / `.zip` | Mac with an Intel processor |

1. Windows: run the Setup.exe (or unzip the zip). macOS: open the dmg and **drag the `TA_Experiment` folder out** to Documents or the Desktop (do not run it from the disk image), or unzip the zip.
2. Copy your stimuli into the `media` folder that sits **next to the app** (see [Stimuli](#stimuli)).
3. Start `TA_Experiment.exe` (Windows) or `TA_Experiment.app` (macOS), fill in the form, press **Start**.
4. Data appear in the `Responses` folder next to the app. Uninstalling never deletes `media` or `Responses`.

First launch: the apps are not code-signed.
- **Windows:** if SmartScreen appears, click *More info* then *Run anyway*.
- **macOS:** right-click the app, choose *Open*, then *Open* again. If macOS says the app is damaged, run `xattr -dr com.apple.quarantine /path/to/TA_Experiment.app` in Terminal.

If the experiment cannot start (missing file, missing sound...), the launcher shows the reason in a message box.

## Run from source

Get the code:

```
git clone https://github.com/OBrienBenjamin/TA_Experiment.git
cd TA_Experiment
```

**Option A, conda (macOS and Windows):**

```
conda env create -f environment.yaml
conda activate ta_experiment
```

**Option B, pip + venv:**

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

Check the installation and the media, then start:

```
python check_setup.py
python app.py                       # opens the launcher form
python app.py --participant P01 --age 25 --sex F --level expert      # runs directly
```

| Flag | Meaning |
| ---- | ------- |
| `--participant`, `--age`, `--sex`, `--level` | required to run without the launcher; saved in every row (`level` = expertise) |
| `--start-block {audio,video,audiovisual}` | optional: run this block first; the other two stay random |
| `--seed N` | optional: reproducible block and trial order |

During the session: **SPACE** continues, **1** / **2** answer, **ENTER** leaves the volume screen / skips the practice, **ESC** quits (the interrupted trial is logged as `aborted`). Python 3.12, pygame 2.6.1 and ffmpeg (bundled by `imageio-ffmpeg`) are required; `tkinter` is only needed for the launcher.

## Stimuli

Not in the repository. Put them in `media/` next to the code (or next to the app):

```
media/
  Audio/    0_Top.wav   0_Bottom.wav   50_Top.wav   ...
  Video/    0_Top.mp4   0_Bottom.mp4   ...
  AV/       0_Top.mp4   0_Bottom.mp4   ...
  Volume/   bip.wav
```

- Names are `<value>_<Top|Bottom>.<ext>` (capitalization does not matter).
- Values: **0, 50, 100, 150, 200, 250, 300, 350, 400, 450**, each in `_Top` and `_Bottom` = 20 files per folder.
- Optional extra practice value **75** (used in practice trials if present, in whichever directions exist).
- Audio is `.wav` (16-bit; set `MIXER_FREQ` in `experiment_core.py` to your sample rate, 44100 by default); Video and AV are `.mp4` (AV needs an audio track).
- `media/Volume/bip.wav` is the sound of the volume-adjustment screen.
- Optional intro examples: `media/Volume/example_audio.wav`, `example_video.mp4`, `example_audiovisual.mp4`. If absent, `0_Top` of the block's folder is played (`EXAMPLE_ID` in `intro_texts.py`), at normal speed.

## Experimental design

**Per block (one modality): 50 test trials**, preceded by practice.

- The 25 pairs of `SYNCH_PAIRS` (in `design.py`) are each shown in both orders (AB and BA) = 50 trials.
- **Direction rule.** Both clips of a trial always have the same direction (`_Top` or `_Bottom`), and the reversal of a pair has the opposite direction. Example: `0_Top` then `100_Top`; its reversal is `100_Bottom` then `0_Bottom`.
- **Balance.** Every value is in 5 pairs, and in each pair it appears once in the Top trial and once in the Bottom trial, so **every value is shown exactly 5 times Top and 5 times Bottom** per block (25 Top and 25 Bottom trials in total). Which order of a pair is the Top one is balanced within each delta level. The design is checked by code (`validate_test_sequence`) every time a session is planned.
- **Order.** The 50 trials are cut into mini-blocks of 5 consecutive trials that hold 5 different deltas (|a - b|), with as few repeated stimuli per mini-block as possible; the same pair never starts two mini-blocks in a row.
- **Practice (before each block).** Up to 10 trials from non-test pairs, preferring the extra value 75; after 5 trials the participant may continue practising (SPACE) or start the test (ENTER). Practice is logged with `phase = practice`.
- **A trial.** Fixation (500 ms), cue "1", clip 1, pause (1 s), cue "2", clip 2, then the question (*"Quel service présente, selon vous, la meilleure synchronisation entre la flexion maximale du genou et la position verticale maximale de la tête de raquette ?"*) answered with 1 or 2.
- **Session.** Volume screen, general introduction, one introduction per modality with an example clip (normal speed, replayable), instructions, then the three blocks with a pause between blocks. At the end the participant rates which sense they relied on (slider, 0 = audio, 100 = visual).

## Output

Written to `Responses/` (not tracked by git).

| File | Content |
| ---- | ------- |
| `pairwise_<participant>_<timestamp>.csv` | one row per trial |
| `..._design.csv` | the planned practice and test trials of the session |
| `..._sense.csv` | the sense-reliance rating |

Columns of the results file: `participant, age, sex, level, parameter` (always `synch`), `block` (Audio / Video / Audiovisual), `phase` (`practice` / `test`), `first`, `second` (file names), `pair`, `response` (1 / 2), `chosen`, `status` (`completed` / `aborted`), `block_order_pos`, `trial_in_block`, `trial_global`, `rt_after_playback_s`, `timestamp`, `first_id`, `second_id`, `chosen_id`, `chosen_role`, `mini_block`, `delta`, and **`direction`** (`Top` / `Bottom`: the direction of both clips of the trial).

## Building the apps / making a release

`.github/workflows/build.yml` builds the Windows app and both macOS apps with PyInstaller on GitHub's runners, makes the Windows Setup.exe (Inno Setup) and the macOS disk images, and attaches everything to a release.

```
installer/
  TA_Experiment.spec     PyInstaller spec (all systems; bundles ffmpeg; icon; macOS .app bundle)
  TA_Experiment.iss      Inno Setup script -> TA_Experiment-Setup-windows.exe
  make_dmg.sh            hdiutil script -> TA_Experiment-macos-*.dmg
  icon.png / icon.ico / icon.icns     app icon (placeholder: replace with your own)
```

1. Commit and push everything, including the hidden `.github/` folder (`git add -A`).
2. In **Settings > Actions > General**, set workflow permissions to *Read and write*.
3. Run the workflow once by hand (**Actions** tab) and check that the three jobs pass; the files are then available as artifacts.
4. Create and push a version tag: `git tag v1.0.0 && git push origin v1.0.0`. The files are attached to the release `v1.0.0`.

**Replacing the icon:** make a 1024 x 1024 PNG, then convert it to `installer/icon.ico` (Windows) and `installer/icon.icns` (macOS), for example with Pillow: `Image.open("icon.png").save("icon.ico", sizes=[(16,16),(32,32),(48,48),(64,64),(128,128),(256,256)])` and `Image.open("icon.png").save("icon.icns")`. Keep the file names.

Local build for testing: `pip install pyinstaller` then `pyinstaller --noconfirm --clean installer/TA_Experiment.spec` (output in `dist/`). On Windows, `iscc installer\TA_Experiment.iss` then makes the installer (Inno Setup 6 required); on macOS, `bash installer/make_dmg.sh <folder containing TA_Experiment> out.dmg`.

## Troubleshooting

- **`ffmpeg not found`**: `pip install imageio-ffmpeg`.
- **`Sound file not found: .../bip.wav`**: put `bip.wav` in `media/Volume/`.
- **`missing file(s): ...`**: a stimulus is missing in that folder; run `python check_setup.py`.
- **`No audio track found in ...`**: re-export that AV clip with its audio.
- **No sound / wrong pitch**: set `MIXER_FREQ` to the sample rate of your wav files.
- **Choppy video**: re-encode to H.264, 720p or 1080p, 25 to 30 fps.
- **App starts but nothing happens (macOS)**: see the first-launch note above.
