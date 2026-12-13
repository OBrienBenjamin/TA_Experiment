"""Trial design for the temporal-asynchrony (TA) experiment. No pygame / no media here."""

INCLUDE_100 = True                   # Set False to drop 100 ms (25 asynch + 25 synch in fixed & adaptive)
DEFAULT_LEVELS = [10, 20, 30, 40, 50, 100]
LEVELS = list(DEFAULT_LEVELS)        # modified in place by set_levels
N_ADAPTIVE = 30                      # non-zero trials per block when 6 levels are used (25 when 5 levels)
CATCH_LEVEL = 0
REPS_PER_LEVEL = 5
N_CATCH = 30                         # synchronous (0 ms) trials per block (25 when 5 levels)
PRACTICE_LEVELS = [0, 0, 30, 50]
N_DOWN = 1
START_LEVEL = 100
MAX_RUN = 3
LOW_BIAS = True                      # bias two-track staircase toward lower SOAs

TOP, BOTTOM = "Top", "Bottom"


def sync_trial_counts(levels=LEVELS):
    """Keep trial counts matched to the number of non-zero levels (30+30 for 6 levels; 25+25 for 5)."""
    n_non_zero = len(levels) * REPS_PER_LEVEL
    globals()["N_ADAPTIVE"] = n_non_zero
    globals()["N_CATCH"] = n_non_zero


def set_levels(levels, sync_counts=True):
    """Restrict the non-zero asynchrony levels (e.g. [10, 20, 30, 40, 50] to drop 100).

    Modifies LEVELS in place so every module that imported it sees the change.
    """
    levels = sorted(set(int(x) for x in levels))
    if not levels or levels[0] <= CATCH_LEVEL:
        raise SystemExit("--levels must be positive numbers, e.g. 10,20,30,40,50")
    missing = [p for p in PRACTICE_LEVELS if p != CATCH_LEVEL and p not in levels]
    if missing:
        raise SystemExit(
            f"--levels must include the practice levels {sorted(set(PRACTICE_LEVELS) - {0})} "
            f"(missing {missing}); or edit PRACTICE_LEVELS in design.py"
        )
    LEVELS[:] = levels
    if sync_counts:
        sync_trial_counts(LEVELS)


def _runs_ok(seq, key, max_run):
    run = 1
    for a, b in zip(seq, seq[1:]):
        run = run + 1 if key(a) == key(b) else 1
        if run > max_run:
            return False
    return True


def shuffle_max_run(items, key, rng, max_run=MAX_RUN, tries=5000):
    """Shuffle `items` so that no more than `max_run` consecutive items share the same key."""
    items = list(items)
    for _ in range(tries):
        rng.shuffle(items)
        if _runs_ok(items, key, max_run):
            return items
    return items


def balanced_positions_per_level(rng, levels=LEVELS, reps=REPS_PER_LEVEL):
    """{level: [positions]}: each level 2T/3B or 3T/2B; overall balanced Top/Bottom."""
    shuffled = list(levels)
    rng.shuffle(shuffled)
    k = len(levels) // 2 + (rng.random() < 0.5 if len(levels) % 2 else 0)
    more_top = set(shuffled[:k])
    out = {}
    for lv in levels:
        n_top = reps // 2 + 1 if lv in more_top else reps // 2
        pos = [TOP] * n_top + [BOTTOM] * (reps - n_top)
        rng.shuffle(pos)
        out[lv] = pos
    return out


def balanced_position_sequence(rng, n):
    """n positions, half Top and half Bottom (within 1 if odd), shuffled."""
    seq = [TOP] * (n // 2) + [BOTTOM] * (n - n // 2)
    rng.shuffle(seq)
    return seq


def fixed_trials(rng):
    """List of (level, position) for the fixed design (60 trials with 100; 50 without 100)."""
    per_level = balanced_positions_per_level(rng, levels=LEVELS, reps=REPS_PER_LEVEL)
    trials = [(lv, p) for lv, ps in per_level.items() for p in ps]
    trials += [(CATCH_LEVEL, TOP)] * N_CATCH
    return shuffle_max_run(trials, key=lambda t: t[0], rng=rng)


def adaptive_slots(rng, n_tracks=2):
    """Slot list for the adaptive design (30 stair + 30 catch with 100; 25 stair + 25 catch without)."""
    n_stair = N_ADAPTIVE
    kinds = ["stair"] * n_stair + ["catch"] * N_CATCH
    kinds = shuffle_max_run(kinds, key=lambda k: k, rng=rng)
    positions = balanced_position_sequence(rng, n_stair)
    tracks = [i % n_tracks for i in range(n_stair)]
    rng.shuffle(tracks)
    slots, it, it_t = [], iter(positions), iter(tracks)
    for k in kinds:
        if k == "catch":
            slots.append({"kind": k, "position": TOP, "track": ""})
        else:
            slots.append({"kind": k, "position": next(it), "track": next(it_t)})
    return slots


def make_staircases(n_tracks=2, n_down=N_DOWN, bias_low=LOW_BIAS):
    """Create staircase tracks using the active `LEVELS`, biased toward lower SOAs when `bias_low=True`."""
    if n_tracks == 1:
        start = LEVELS[-2] if (bias_low and len(LEVELS) >= 2 and LEVELS[-1] == 100) else LEVELS[-1]
        return [Staircase(levels=LEVELS, start=start, n_down=1 if bias_low else n_down)]

    # Track 0 starts below 100 when biased low (e.g. 50) and steps down after 1 detection;
    # Track 1 starts at the lowest SOA (e.g. 10) to keep sampling lower levels.
    high_start = LEVELS[-2] if (bias_low and len(LEVELS) >= 2 and LEVELS[-1] == 100) else LEVELS[-1]
    low_start = LEVELS[0]
    t0_down = 1 if bias_low else n_down
    return [
        Staircase(levels=LEVELS, start=high_start, n_down=t0_down),
        Staircase(levels=LEVELS, start=low_start, n_down=n_down),
    ][:n_tracks]


def practice_trials(rng):
    """4 practice trials (levels 0, 0, 30, 50), random order; Top/Bottom random for 30 and 50."""
    levels = list(PRACTICE_LEVELS)
    rng.shuffle(levels)
    return [(lv, TOP if lv == CATCH_LEVEL else rng.choice([TOP, BOTTOM])) for lv in levels]


N_UP = 2   # misses in a row before stepping up when LOW_BIAS (converges at ~29% detection)

class Staircase:
    def __init__(self, levels=None, start=START_LEVEL, n_down=N_DOWN, n_up=1):
        self.levels = list(LEVELS if levels is None else levels)
        self.idx = self.levels.index(start) if start in self.levels else len(self.levels) - 1
        self.n_down, self.n_up = n_down, n_up
        self.run_det = 0
        self.run_miss = 0
        self.last_dir = None
        self.reversals = []

    def update(self, detected):
        if detected:
            self.run_miss = 0
            self.run_det += 1
            if self.run_det >= self.n_down:
                self.run_det = 0
                self._move(-1)
        else:
            self.run_det = 0
            self.run_miss += 1
            if self.run_miss >= self.n_up:
                self.run_miss = 0
                self._move(+1)

    def make_staircases(n_tracks=2, n_down=N_DOWN, bias_low=LOW_BIAS):
        n_up = N_UP if bias_low else 1
        high = LEVELS[-2] if (bias_low and len(LEVELS) >= 2 and LEVELS[-1] == 100) else LEVELS[-1]
        starts = [high, LEVELS[0]][:n_tracks]
        return [Staircase(levels=LEVELS, start=s, n_down=n_down, n_up=n_up) for s in starts]
        @property
        def level(self):
            return self.levels[self.idx]

        def _move(self, d):
            new = min(max(self.idx + d, 0), len(self.levels) - 1)
            if new == self.idx:
                return
            if self.last_dir is not None and d != self.last_dir:
                self.reversals.append(self.levels[self.idx])
            self.last_dir = d
            self.idx = new