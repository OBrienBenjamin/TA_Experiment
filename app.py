"""Entry point of the TA experiment (Synch x Modality).

    python app.py                                           opens the launcher form
    python app.py --participant P01 --age 25 --sex F        runs directly

The PC and Mac apps built by GitHub Actions / PyInstaller use this file as their entry point.
"""
import argparse
import subprocess
import sys
import tkinter as tk
import traceback
from pathlib import Path
from tkinter import messagebox, ttk

from appdir import app_dir


def _error_file():
    return app_dir() / "Responses" / "last_error.txt"


def _write_error(text):
    try:
        f = _error_file()
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding="utf-8")
    except Exception:
        pass


def _child_cmd(args):
    if getattr(sys, "frozen", False):
        return [sys.executable] + args
    return [sys.executable, str(Path(__file__).resolve())] + args


def launch():
    root = tk.Tk()
    root.title("TA experiment")
    frm = ttk.Frame(root, padding=16)
    frm.grid()

    fields = {}
    for r, (key, label) in enumerate([
        ("participant", "Participant ID"),
        ("age", "Age"),
        ("sex", "Sex"),
    ]):
        ttk.Label(frm, text=label).grid(row=r, column=0, sticky="w", pady=3)
        fields[key] = tk.StringVar()
        ttk.Entry(frm, textvariable=fields[key], width=24).grid(row=r, column=1, pady=3)

    start_block = tk.StringVar(value="random")
    ttk.Label(frm, text="First block").grid(row=3, column=0, sticky="w", pady=3)
    ttk.Combobox(
        frm,
        textvariable=start_block,
        values=["random", "audio", "video", "audiovisual"],
        state="readonly",
        width=21,
    ).grid(row=3, column=1, pady=3)

    def start():
        vals = {k: v.get().strip() for k, v in fields.items()}
        if not all(vals.values()):
            messagebox.showerror("Missing information", "Please fill in participant, age, and sex.")
            return

        err = _error_file()
        try:
            err.unlink()
        except FileNotFoundError:
            pass

        args = [
            "--participant", vals["participant"],
            "--age", vals["age"],
            "--sex", vals["sex"],
        ]
        if start_block.get() != "random":
            args += ["--start-block", start_block.get()]

        root.withdraw()
        res = subprocess.run(
            _child_cmd(args),
            cwd=str(app_dir()),
            capture_output=True,
            text=True,
            errors="replace",
        )
        if res.returncode != 0:
            if err.exists():
                msg = err.read_text(encoding="utf-8")[-1500:]
            elif res.stderr and res.stderr.strip():
                msg = res.stderr.strip()[-1500:]
            else:
                msg = f"Exit code {res.returncode}"
            root.deiconify()
            messagebox.showerror("The experiment stopped", msg)
            return
        root.destroy()

    ttk.Button(frm, text="Start", command=start).grid(row=4, columnspan=2, pady=10)
    root.mainloop()


def run_experiment(a):
    from experiment_core import Experiment

    try:
        Experiment(a.participant, a.age, a.sex, seed=a.seed, start_block=a.start_block).run()
    except SystemExit as e:  # clear messages (missing media, ffmpeg, ...)
        if e.code not in (None, 0):
            _write_error(str(e.code))
        raise
    except Exception:
        _write_error(traceback.format_exc())
        raise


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
    run_experiment(a)


if __name__ == "__main__":
    main()