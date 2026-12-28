"""Entry point of the TA experiment (Synch x Modality).

    python app.py                                           opens the launcher form
    python app.py --participant P01 --age 25 --sex F        runs directly

The PC and Mac apps built by GitHub Actions / PyInstaller use this file as their entry point.
"""
import argparse
import sys
import tkinter as tk
import traceback
import types
from tkinter import messagebox, ttk

from appdir import app_dir


def _error_file():
    return app_dir() / "Responses" / "last_error.txt"


def _launcher_log():
    return app_dir() / "Responses" / "launcher.log"


def _write_error(text):
    try:
        f = _error_file()
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding="utf-8")
    except Exception:
        pass


def _write_launcher_log(text):
    try:
        log = _launcher_log()
        log.parent.mkdir(parents=True, exist_ok=True)
        with open(log, "a", encoding="utf-8") as f:
            f.write(text + "\n")
    except Exception:
        pass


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

    pending = {}

    def start():
        vals = {k: v.get().strip() for k, v in fields.items()}
        if not all(vals.values()):
            messagebox.showerror("Missing information", "Please fill in participant, age, and sex.")
            return

        for f in (_error_file(),):
            try:
                f.unlink()
            except FileNotFoundError:
                pass

        pending["args"] = types.SimpleNamespace(
            participant=vals["participant"],
            age=vals["age"],
            sex=vals["sex"],
            start_block=None if start_block.get() == "random" else start_block.get(),
            seed=None,
        )
        root.quit()
        root.destroy()

    ttk.Button(frm, text="Start", command=start).grid(row=4, columnspan=2, pady=10)
    root.mainloop()

    if "args" not in pending:
        return

    try:
        run_experiment(pending["args"])
    except SystemExit as e:
        if e.code not in (None, 0):
            msg = str(e.code)
            _write_launcher_log(f"SystemExit: {msg}")
            _show_fatal_error(msg)
            raise
    except Exception:
        tb = traceback.format_exc()
        _write_launcher_log(tb)
        _show_fatal_error(tb[-1500:])
        raise


def _show_fatal_error(msg):
    try:
        err_root = tk.Tk()
        err_root.withdraw()
        messagebox.showerror("The experiment stopped", msg)
        err_root.destroy()
    except Exception:
        pass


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