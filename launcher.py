"""Small form to start a session without typing the command line (Windows, macOS, Linux).

    python launcher.py
"""

import subprocess
import sys
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

HERE = Path(__file__).resolve().parent


def start():
    vals = {k: v.get().strip() for k, v in fields.items()}
    if not all(vals[k] for k in ("participant", "age", "sex", "level")):
        messagebox.showerror("Missing information", "Please fill in participant, age, sex and level.")
        return

    cmd = [
        sys.executable, str(HERE / "ta_experiment.py"),
        "--participant", vals["participant"],
        "--age", vals["age"],
        "--sex", vals["sex"],
        "--level", vals["level"],
        "--design", design_mode.get(),
    ]
    if remove_100.get():
        cmd += ["--levels", "10,20,30,40,50"]
    if start_block.get() != "random":
        cmd += ["--start-block", start_block.get()]
    if av_last.get():
        cmd.append("--av-last")

    root.withdraw()
    subprocess.run(cmd, cwd=str(HERE))
    root.destroy()


root = tk.Tk()
root.title("TA experiment")
frm = ttk.Frame(root, padding=16)
frm.grid()

fields = {}
for r, (key, label) in enumerate([
    ("participant", "Participant ID"),
    ("age", "Age"),
    ("sex", "Sex"),
    ("level", "Level"),
]):
    ttk.Label(frm, text=label).grid(row=r, column=0, sticky="w", pady=3)
    fields[key] = tk.StringVar()
    ttk.Entry(frm, textvariable=fields[key], width=22).grid(row=r, column=1, pady=3)

design_mode = tk.StringVar(value="adaptive")
start_block = tk.StringVar(value="random")
remove_100 = tk.BooleanVar(value=False)
av_last = tk.BooleanVar(value=False)

ttk.Label(frm, text="Design").grid(row=4, column=0, sticky="w", pady=3)
ttk.Combobox(
    frm, textvariable=design_mode, values=["adaptive", "fixed"], state="readonly", width=19
).grid(row=4, column=1, pady=3)

ttk.Label(frm, text="First block").grid(row=5, column=0, sticky="w", pady=3)
ttk.Combobox(
    frm, textvariable=start_block, values=["random", "audio", "video", "audiovisual"],
    state="readonly", width=19
).grid(row=5, column=1, pady=3)

ttk.Checkbutton(frm, text="Remove 100 ms", variable=remove_100).grid(
    row=6, columnspan=2, sticky="w", pady=2
)
ttk.Checkbutton(frm, text="Audiovisual block last", variable=av_last).grid(
    row=7, columnspan=2, sticky="w", pady=2
)

ttk.Button(frm, text="Start", command=start).grid(row=8, columnspan=2, pady=10)
root.mainloop()