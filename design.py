"""Trial design (no pygame, no media): explicit pairs, Top/Bottom directions, mini-blocks.

Pairs (25 per block, shown in both orders AB and BA = 50 test trials per block).

Directions: every clip exists in a `top` and a `bottom` version (<id>_top / _bottom).
  (1) Both clips of a trial always have the SAME direction.
  (2) The reversal of a pair has the OPPOSITE direction: 0_top -> 100_top is
      reversed as 100_bottom -> 0_bottom.
  => every stimulus value is shown exactly 5 times top and 5 times bottom (each value is in
     5 pairs; in each pair it appears once in the top trial and once in the bottom trial),
     and the block holds 25 top and 25 bottom trials.
Which of the two orders of a pair is the `top` one is balanced across pairs (per delta level).

Order: the 50 trials are cut into mini-blocks of MINI_BLOCK_SIZE (5) consecutive trials holding
5 different deltas (|a - b|), with as few repeated stimuli per mini-block as possible.
"""

MINI_BLOCK_SIZE = 5
PRACTICE_N = 10                  # practice trials drawn per block
TOP, BOTTOM = "Top", "Bottom"

SYNCH_PAIRS = [
    (0, 50), (50, 100), (150, 200), (300, 350), (400, 450),
    (0, 100), (50, 150), (250, 350), (300, 400), (350, 450),
    (0, 150), (50, 200), (100, 250), (250, 400), (300, 450),
    (0, 200), (100, 300), (150, 350), (200, 400), (250, 450),
    (0, 250), (50, 300), (100, 350), (150, 400), (200, 450),
]

for _a, _b in SYNCH_PAIRS:
    if _a == _b:
        raise ValueError(f"identical stimuli in pair ({_a}, {_b})")

PRACTICE_PAIRS = [
    (0, 450), (0, 350), (50, 400), (100, 450),      # easy
    (50, 250), (150, 300), (200, 350),               # moderate
    (100, 200), (150, 250), (100, 150),              # harder
]
PRACTICE_N = len(PRACTICE_PAIRS)

_TEST_SET = {frozenset(p) for p in SYNCH_PAIRS}
for _a, _b in PRACTICE_PAIRS:
    if frozenset((_a, _b)) in _TEST_SET:
        raise ValueError(f"practice pair ({_a}, {_b}) is also a TEST pair")

def opposite(direction):
    return BOTTOM if direction == TOP else TOP

def _delta(a, b):
    return abs(a - b)

def _same_ids(t1, t2):
    return {t1[0], t1[1]} == {t2[0], t2[1]}

def _shuffle_inside(block, prev_last, rng, tries=200):
    block = list(block)
    for _ in range(tries):
        rng.shuffle(block)
        if prev_last is None or not _same_ids(prev_last, block[0]):
            break
    return block

def delta_levels(pairs, block_size=MINI_BLOCK_SIZE):
    """Pair indices of each delta level (level 1 = smallest delta)."""
    n = len(pairs)
    if n % block_size:
        raise ValueError(f"Ordering needs a number of pairs divisible by {block_size} (got {n})")
    per_level = n // block_size
    ranked = sorted(range(n), key=lambda k: (_delta(*pairs[k]), k))
    return [ranked[i * per_level:(i + 1) * per_level] for i in range(block_size)]

def _block_cost(trials):
    counts = {}
    for a, b in trials:
        counts[a] = counts.get(a, 0) + 1
        counts[b] = counts.get(b, 0) + 1
    return sum(v * (v - 1) // 2 for v in counts.values())

def order_trials_pairs(pairs, rng, block_size=MINI_BLOCK_SIZE, restarts=40, iters=3000):
    """Order explicit pairs (both orders) into mini-blocks with distinct deltas, few repeats."""
    levels = []
    for idx in delta_levels(pairs, block_size):
        tr = []
        for k in idx:
            a, b = pairs[k]
            tr += [(a, b), (b, a)]
        levels.append(tr)
    n_blocks = len(levels[0])
    best_grid, best_cost = None, None
    for _ in range(restarts):
        grid = [rng.sample(tr, len(tr)) for tr in levels]
        cost = [_block_cost([grid[l][b] for l in range(block_size)]) for b in range(n_blocks)]
        for _ in range(iters):
            l = rng.randrange(block_size)
            b1, b2 = rng.sample(range(n_blocks), 2)
            old = cost[b1] + cost[b2]
            grid[l][b1], grid[l][b2] = grid[l][b2], grid[l][b1]
            c1 = _block_cost([grid[x][b1] for x in range(block_size)])
            c2 = _block_cost([grid[x][b2] for x in range(block_size)])
            if c1 + c2 <= old:
                cost[b1], cost[b2] = c1, c2
            else:
                grid[l][b1], grid[l][b2] = grid[l][b2], grid[l][b1]
        if best_cost is None or sum(cost) < best_cost:
            best_grid, best_cost = [row[:] for row in grid], sum(cost)
    blocks = [[best_grid[l][b] for l in range(block_size)] for b in range(n_blocks)]
    rng.shuffle(blocks)
    trials, prev = [], None
    for blk in blocks:
        blk = _shuffle_inside(blk, prev, rng)
        trials += blk
        prev = blk[-1]
    return trials

def assign_directions(pairs, rng):
    """{(first, second): direction} for both orders of every pair.

    For each pair one order is `top` and the reversal is `bottom`. Within each delta level the
    listed order (a, b) is the `top` one for about half of the pairs (3 / 2 alternating over levels).
    """
    dir_of = {}
    bias = rng.randrange(2)
    for lvl, idx in enumerate(delta_levels(pairs)):
        idx = list(idx)
        rng.shuffle(idx)
        n_top_listed = (len(idx) + 1) // 2 if (lvl + bias) % 2 == 0 else len(idx) // 2
        for j, k in enumerate(idx):
            a, b = pairs[k]
            d = TOP if j < n_top_listed else BOTTOM
            dir_of[(a, b)] = d
            dir_of[(b, a)] = opposite(d)
    return dir_of


def make_test_sequence(pairs, rng):
    """List of (first_id, second_id, direction) in presentation order (50 trials)."""
    dir_of = assign_directions(pairs, rng)
    return [(a, b, dir_of[(a, b)]) for a, b in order_trials_pairs(pairs, rng)]

def validate_test_sequence(seq, pairs):
    """Raise ValueError unless the sequence satisfies every design rule."""
    if len(seq) != 2 * len(pairs):
        raise ValueError(f"expected {2 * len(pairs)} trials, got {len(seq)}")
    shown = {(a, b): d for a, b, d in seq}
    if len(shown) != len(seq):
        raise ValueError("an ordered pair appears twice")
    for a, b in pairs:
        if (a, b) not in shown or (b, a) not in shown:
            raise ValueError(f"pair {(a, b)} is not shown in both orders")
        if shown[(a, b)] == shown[(b, a)]:
            raise ValueError(f"pair {(a, b)}: reversal must have the opposite direction")
    count = {}
    for a, b, d in seq:
        for v in (a, b):
            count[(v, d)] = count.get((v, d), 0) + 1
    values = sorted({v for p in pairs for v in p})
    per_value = {v: sum(1 for p in pairs if v in p) for v in values}
    for v in values:
        for d in (TOP, BOTTOM):
            if count.get((v, d), 0) != per_value[v]:
                raise ValueError(f"value {v}: {count.get((v, d), 0)} {d} presentations, "
                                 f"expected {per_value[v]}")
    n_top = sum(1 for _, _, d in seq if d == TOP)
    if n_top != len(seq) // 2:
        raise ValueError(f"{n_top} top trials of {len(seq)}")
    return True