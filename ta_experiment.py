"""Command-line entry point of the TA experiment.

    python ta_experiment.py --participant P01 --age 25 --sex F --level expert
"""

import argparse


def main():
    ap = argparse.ArgumentParser(description="Temporal asynchrony (simultaneity judgment) experiment")
    ap.add_argument("--participant", required=True, help="participant identifier (used in file names)")
    ap.add_argument("--age", required=True)
    ap.add_argument("--sex", required=True)
    ap.add_argument("--level", required=True, help="expertise level, saved in every row")
    ap.add_argument("--design", choices=["adaptive", "fixed"], default="adaptive",
                    help="adaptive: staircase on the 30 non-zero trials (default); "
                         "fixed: shuffled trials (60 with 6 levels, 50 with 5)")
    ap.add_argument("--n-down", type=int, default=1,
                    help="adaptive: consecutive 'not simultaneous' answers needed to make the task "
                         "harder (1 = 1-up/1-down, 2, 3); one 'simultaneous' always makes it easier")
    ap.add_argument("--tracks", type=int, choices=[1, 2], default=2,
                    help="adaptive: 1 staircase, or 2 interleaved (start at the top level or 50, and at 10)")
    ap.add_argument("--levels", default="10,20,30,40,50,100",
                    help="non-zero asynchrony levels to use, comma separated "
                         "(e.g. 10,20,30,40,50 to drop 100); must include 30 and 50 (practice)")
    ap.add_argument("--start-block", choices=["audio", "video", "audiovisual"],
                    help="run this block first; the others stay in random order")
    ap.add_argument("--av-last", action="store_true",
                    help="always run the audiovisual block last")
    ap.add_argument("--swap-keys", action="store_true",
                    help="1 = not simultaneous, 2 = simultaneous (counterbalancing)")
    ap.add_argument("--seed", type=int, help="makes block and trial order reproducible")
    a = ap.parse_args()

    import design
    if a.levels != "10,20,30,40,50,100":
        design.set_levels([x for x in a.levels.split(",") if x.strip()])
    elif not design.INCLUDE_100:
        design.set_levels([x for x in design.DEFAULT_LEVELS if x != 100])
        
    from experiment_core import Experiment   # imported late so --help works without pygame
    Experiment(a.participant, a.age, a.sex, a.level, design_mode=a.design, seed=a.seed,
               start_block=a.start_block, av_last=a.av_last, swap_keys=a.swap_keys,
               n_down=a.n_down, tracks=a.tracks).run()


if __name__ == "__main__":
    main()
