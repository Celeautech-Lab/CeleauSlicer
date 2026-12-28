"""Design of experiments: which prints to make, and what their results say.

Nothing here knows about printing. Factors are coded from -1 (low) to +1 (high); a factor whose
values are names has one column less than its number of values.
"""

from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field
from functools import lru_cache
from statistics import NormalDist

import numpy as np

LETTERS = "ABCDEFGHJKLMNOPQRSTUVWXYZ"        # no I: it is the mean in the relations between columns


# ---------------------------------------------------------------- distributions
def _beta(a: float, b: float, x: float) -> float:
    """Regularized incomplete beta function, by its continued fraction (Lentz)."""
    if x <= 0 or x >= 1:
        return 0.0 if x <= 0 else 1.0
    if x > (a + 1) / (a + b + 2):
        return 1.0 - _beta(b, a, 1 - x)
    front = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log1p(-x)) / a
    tiny, c, f = 1e-300, 1.0, 1.0
    d = 1 - (a + b) * x / (a + 1)
    d = 1 / (d if abs(d) > tiny else tiny)
    f = d
    for m in range(1, 1000):
        for top in (m * (b - m) * x / ((a + 2 * m - 1) * (a + 2 * m)), -(a + m) * (a + b + m) * x / ((a + 2 * m) * (a + 2 * m + 1))):
            d = 1 + top * d
            d = 1 / (d if abs(d) > tiny else tiny)
            c = 1 + top / c
            c = c if abs(c) > tiny else tiny
            f *= c * d
        if abs(c * d - 1) < 1e-14:
            break
    return min(1.0, front * f)


def f_tail(f: float, d1: float, d2: float) -> float:
    """Chance of a ratio at least this large when nothing acts."""
    return 1.0 if f <= 0 else _beta(d2 / 2, d1 / 2, d2 / (d2 + d1 * f))


@lru_cache(maxsize=512)
def t_limit(dof: float, confidence: float = 0.95) -> float:
    """|t| not passed ``confidence`` of the time."""
    lo, hi = 0.0, 1.0
    while f_tail(hi * hi, 1, dof) > 1 - confidence:
        hi *= 2
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if f_tail(mid * mid, 1, dof) > 1 - confidence else (lo, mid)
    return (lo + hi) / 2


# ---------------------------------------------------------------- factors and designs
@dataclass
class Factor:
    name: str
    values: list                             # [low, high] or every value; names for a choice
    choice: bool = False

    @property
    def low(self) -> float:
        return float(min(self.values))

    @property
    def high(self) -> float:
        return float(max(self.values))

    def code(self, value) -> float:
        """-1..1, or the rank of a choice."""
        if self.choice:
            return float(self.values.index(value))
        return (2 * float(value) - self.high - self.low) / (self.high - self.low)

    def real(self, coded: float):
        return self.values[int(coded)] if self.choice else round(self.low + (float(coded) + 1) * (self.high - self.low) / 2, 10)


# Columns added to a full plan of the first factors, two values: the usual fractions, of the highest resolution.
FRACTIONS = {(3, 1): ("AB",), (4, 1): ("ABC",), (5, 1): ("ABCD",), (5, 2): ("AB", "AC"), (6, 1): ("ABCDE",), (6, 2): ("ABC", "BCD"), (6, 3): ("AB", "AC", "BC"),
             (7, 1): ("ABCDEF",), (7, 2): ("ABCD", "ABDE"), (7, 3): ("ABC", "BCD", "ACD"), (7, 4): ("AB", "AC", "BC", "ABC"),
             (8, 2): ("ABCD", "ABEF"), (8, 3): ("ABC", "ABD", "BCDE"), (8, 4): ("BCD", "ACD", "ABC", "ABD"), (9, 2): ("ACDFG", "BCEFG")}
_PB = {12: "++-+++---+-", 20: "++--++++-+-+----++-"}
TAGUCHI = {(2, 3, 1): "L4", (2, 7, 4): "L8", (2, 15, 11): "L16", (3, 3, 1): "L9", (3, 4, 2): "L9", (3, 13, 10): "L27", (4, 5, 3): "L16", (5, 6, 4): "L25"}
LARGEST = {2: 128, 3: 81, 4: 64, 5: 125}     # runs of a fraction
ROMAN = dict(enumerate(("III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"), 3))
UP = str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻")


# ---------------------------------------------------------------- fractions of X^n, X = 2, 3, 4 or 5 values
# The values of a factor are the numbers of a finite field; every column is a sum of multiples of the first ones.
def _times(x: int) -> np.ndarray:
    if x != 4:
        return np.array([[a * b % x for b in range(x)] for a in range(x)])
    return np.array([[0, 0, 0, 0], [0, 1, 2, 3], [0, 2, 3, 1], [0, 3, 1, 2]])


def _combine(x: int, left: np.ndarray, right: np.ndarray) -> np.ndarray:
    """Matrix product in the field."""
    t = _times(x)[left[:, :, None], right[None]]
    return np.bitwise_xor.reduce(t, axis=1) if x == 4 else t.sum(1) % x


def _opposite(x: int, m: np.ndarray) -> np.ndarray:
    return m if x in (2, 4) else -m % x


def relations(x: int, generators: np.ndarray) -> np.ndarray:
    """Defining relation: the combinations of factors that never change, one line each (multiples left out). When they are too many
    to be listed, only those that hold one or two of the last factors."""
    k, m = generators.shape
    if x ** k <= 5000:
        t = np.array(list(itertools.product(range(x), repeat=k)), int).reshape(-1, k)[1:]
        t = t[t[np.arange(len(t)), (t != 0).argmax(1)] == 1]
    else:
        one = np.eye(k, dtype=int)
        t = np.concatenate([one, *[[one[i] + c * one[j]] for i in range(k) for j in range(i + 1, k) for c in range(1, x)]])
    return np.column_stack([_opposite(x, _combine(x, t, generators)), t])


@lru_cache(maxsize=32)
def _space(x: int, m: int) -> tuple[np.ndarray, dict, np.ndarray]:
    """Every column that can be built on ``m`` factors, its rank, and the ranks of the other columns on the line through two of them."""
    points = np.array([v for v in itertools.product(range(x), repeat=m) if any(v) and next(c for c in v if c) == 1], int)
    rank = {tuple(v): i for i, v in enumerate(points)}
    times = _times(x)
    inverse = [0] + [next(b for b in range(x) if times[a, b] == 1) for a in range(1, x)]
    n = len(points)
    lines = np.zeros((n, n, x - 1), int)
    for c in range(1, x):
        other = times[c][points]
        both = points[:, None] ^ other[None] if x == 4 else (points[:, None] + other[None]) % x
        first = np.take_along_axis(both, (both != 0).argmax(2)[..., None], 2)[..., 0]
        both = times[np.array(inverse)[first][..., None], both]
        lines[:, :, c - 1] = [[rank.get(tuple(v), 0) for v in row] for row in both]
    return points, rank, lines


class _Mix:
    """Counts, for each possible column, the groups of 2 to 5 columns already there that give it."""

    def __init__(self, x: int, m: int):
        self.points, self.rank, self.lines = _space(x, m)
        self.n = np.zeros((6, len(self.points)))
        self.there = np.zeros(len(self.points), bool)

    def add(self, v: int) -> int:
        """Adds a column; returns the length of its shortest relation with the others, 9 when it is over 6."""
        length = 2 if self.there[v] else next((k + 1 for k in range(2, 6) if self.n[k, v] > 0), 9)
        for k in range(5, 1, -1):
            for q in np.nonzero(self.n[k - 1])[0]:
                if q != v:
                    np.add.at(self.n[k], self.lines[v, q], self.n[k - 1, q])
        self.n[1, v] += 1
        self.there[v] = True
        return length


def resolution(x: int, generators: np.ndarray) -> int:
    """Length of the shortest relation: III, a setting is mixed with a pair; IV, the pairs between them; V, nothing that small."""
    k, m = generators.shape
    if x ** k <= 5000:
        return int((relations(x, generators) != 0).sum(1).min())
    mix, one = _Mix(x, m), np.eye(m, dtype=int)
    return min(mix.add(mix.rank[tuple(v)]) for v in np.concatenate([one, generators]))


@lru_cache(maxsize=256)
def best_generators(x: int, n: int, k: int) -> tuple[tuple[int, ...], ...]:
    """Columns to add for the last ``k`` factors: one after the other, always the one that mixes the least."""
    m = n - k
    if x == 2 and (n, k) in FRACTIONS:
        return tuple(tuple(int(LETTERS[j] in g) for j in range(m)) for g in FRACTIONS[n, k])
    mix, chosen = _Mix(x, m), []
    if n > len(mix.points):
        raise ValueError("too many factors for this number of runs")
    for v in np.eye(m, dtype=int):
        mix.add(mix.rank[tuple(v)])
    for _ in range(k):
        cost = [(*mix.n[2:, i], -np.count_nonzero(v), *v) if not mix.there[i] else (math.inf,) for i, v in enumerate(mix.points)]
        best = min(range(len(cost)), key=cost.__getitem__)
        mix.add(best)
        chosen.append(tuple(int(c) for c in mix.points[best]))
    return tuple(chosen)


def _word(v) -> str:
    return "".join(LETTERS[j] + (str(c).translate(UP) if c > 1 else "") for j, c in enumerate(v) if c)


def write_generators(n: int, generators) -> str:
    """``D = ABC, E = AB²``"""
    return ", ".join(f"{LETTERS[n - len(generators) + j]} = {_word(g)}" for j, g in enumerate(generators))


def read_generators(x: int, n: int, k: int, text: str) -> tuple[tuple[int, ...], ...]:
    """Generators typed by hand: ``D = ABC``; with more than two values, ``D = AB2`` or ``AB²``."""
    m, found = n - k, {}
    for part in filter(None, (q.strip() for q in text.upper().replace(";", ",").translate(str.maketrans("²³⁴", "234")).split(","))):
        left, _eq, right = (q.strip() for q in part.partition("="))
        v, last = [0] * m, None
        for c in right.replace(" ", ""):
            if c.isdigit() and last is not None and 1 < int(c) < x:
                v[last] = int(c)
                last = None
            elif c in LETTERS[:m] and not v[LETTERS.index(c)]:
                last = LETTERS.index(c)
                v[last] = 1
            else:
                raise ValueError(f"“{part}” is not understood: write for example {LETTERS[m]} = {LETTERS[:m]}")
        if left not in LETTERS[m:n] or len(left) != 1 or left in found or not any(v):
            raise ValueError(f"“{part}” is not understood: write for example {LETTERS[m]} = {LETTERS[:m]}")
        found[left] = tuple(v)
    if len(found) != k:
        raise ValueError(f"give one relation for each of these factors: {', '.join(LETTERS[m:n])}")
    out = tuple(found[c] for c in LETTERS[m:n])
    if resolution(x, np.array(out, int)) < 3:
        raise ValueError("with these relations, two factors always change together: they could not be told apart")
    return out


def write_relation(x: int, generators, most: int = 7) -> str:
    """``I = ABCE = BCDF…``, the shortest words first."""
    rows = relations(x, np.array(generators, int))
    times = _times(x)                        # the first letter without a power
    back = np.array([1] + [next(b for b in range(x) if times[a, b] == 1) for a in range(1, x)])
    rows = times[back[rows[np.arange(len(rows)), (rows != 0).argmax(1)]][:, None], rows]
    found = sorted((int((r != 0).sum()), _word(r)) for r in rows)
    return "I = " + " = ".join(w for _n, w in found[:most]) + (" = …" if len(rows) > most else "")


def fraction(x: int, n: int, k: int, generators=None) -> np.ndarray:
    """X^(n-k): one line per run, the rank of the value of each factor."""
    m = n - k
    base = np.array(list(itertools.product(range(x), repeat=m)), int)[:, ::-1]
    g = np.array(generators or best_generators(x, n, k), int).reshape(k, m)
    added = _combine(x, base, g.T)
    if x == 2:                               # D = AB as it is always read: the product of -1 and +1, low being -1
        added = (added + (g != 0).sum(1) + 1) % 2
    return np.column_stack([base, added])


def power(x: int, n: int, k: int = 0) -> str:
    return f"{x}{str(n).translate(UP)}" + (f"⁻{str(k).translate(UP)}" if k else "")


@dataclass(frozen=True)
class Design:
    """A family of plans: what it can tell, for how many runs."""
    key: str
    title: str
    runs: int
    goal: str                                # screen, understand, optimize
    text: str
    resolution: int = 0


def two_levels(k: int) -> np.ndarray:
    return np.array([[1.0 if i >> j & 1 else -1.0 for j in range(k)] for i in range(2 ** k)])


def plackett_burman(n: int, k: int) -> np.ndarray:
    row = [1.0 if c == "+" else -1.0 for c in _PB[n]]
    return np.array([row[-i:] + row[:-i] if i else row for i in range(n - 1)] + [[-1.0] * (n - 1)])[:, :k]


def box_behnken(k: int) -> np.ndarray:
    out = []
    for i, j in itertools.combinations(range(k), 2):
        for a, b in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            row = [0.0] * k
            row[i], row[j] = a, b
            out.append(row)
    return np.array(out)


def composite(k: int) -> np.ndarray:
    """Corners and the middle of each face: never outside the limits given."""
    faces = np.concatenate([[s * np.eye(k)[j] for s in (-1, 1)] for j in range(k)])
    return np.concatenate([2.0 * fraction(2, 5, 1) - 1 if k == 5 else two_levels(k), faces])


def _text(r: int) -> str:
    return {3: "Each setting alone; two settings that act together can be mistaken for a third one.", 4: "Each setting alone, for sure; the pairs are mixed with each other."}.get(
        r, "Each setting and each pair.")


def available(factors: list[Factor]) -> list[Design]:
    """The plans that suit these factors, the cheapest first."""
    n, out = len(factors), []
    if not n:
        return out
    numbers = all(not f.choice for f in factors)
    sizes = [len(f.values) for f in factors]
    x = sizes[0] if len(set(sizes)) == 1 else 0
    if x in LARGEST and n > 2:
        for k in range(n - 2, 0, -1):
            m = n - k
            if n > (x ** m - 1) // (x - 1) or x ** m > LARGEST[x]:
                continue
            r = resolution(x, np.array(best_generators(x, n, k), int))
            title = f"Fraction {power(x, n, k)}, resolution {ROMAN[r]}" + (f" (Taguchi {TAGUCHI[x, n, k]})" if (x, n, k) in TAGUCHI else "")
            out.append(Design(f"fraction{k}", title, x ** m, "screen" if r < 5 else "understand", _text(r), r))
    total = math.prod(sizes)
    if n >= 2 and total <= 256:
        out.append(Design("full", f"Full {power(x, n)}" if x else "Full " + " × ".join(map(str, sizes)), total, "understand", "Each setting and everything that they do together.", 9))
    if x == 2:
        for runs in (12, 20):
            if 5 <= n <= runs - 1 and (runs == 12 or n > 11):
                out.append(Design(f"pb{runs}", "Plackett-Burman", runs, "screen", "Each setting alone; what two settings do together is spread over all the others.", 3))
    if numbers and 2 <= n <= 5:
        if n >= 3:
            out.append(Design("box", "Box-Behnken", len(box_behnken(n)), "optimize", "Curves: finds a best value inside the range. Never all the extremes at once."))
        out.append(Design("composite", "Central composite", len(composite(n)), "optimize", "Curves: finds a best value inside the range. Holds the corners, where all the settings are extreme."))
    if n >= 2:
        out.append(Design("budget", "Fixed number of runs", 0, "understand", "The most informative runs for the number that you can print (D-optimal)."))
    return sorted(out, key=lambda d: d.runs or 1e9)


def smallest(factors: list[Factor]) -> int:
    """Fewest runs of a plan with a fixed number of runs: one per unknown, and two to judge them."""
    return 1 + sum(len(f.values) - 1 if f.choice else 1 for f in factors) + 2


def build(factors: list[Factor], design: str, centers: int = 0, repeats: int = 1, budget: int = 0, seed: int = 1, generators: str = "") -> list[list]:
    """Runs in the order of the plan: the value of each factor. ``seed`` only acts on the plans with a fixed number of runs."""
    k = len(factors)
    if design == "full":
        rows = [list(v)[::-1] for v in itertools.product(*[f.values for f in factors[::-1]])]
    elif design.startswith("fraction"):
        x, p = len(factors[0].values), int(design[8:])
        if any(len(f.values) != x for f in factors) or x not in LARGEST or not 0 < p < k - 1:
            raise ValueError("a fraction needs the same number of values for every factor: 2, 3, 4 or 5")
        ranks = fraction(x, k, p, read_generators(x, k, p, generators) if generators else None)
        rows = [[f.values[i] for f, i in zip(factors, r)] for r in ranks]
    elif design == "budget":
        rows = _best_subset(factors, budget, seed)
    else:
        x = plackett_burman(int(design[2:]), k) if design.startswith("pb") else box_behnken(k) if design == "box" else composite(k)
        rows = [[f.values[int(c > 0)] if f.choice else f.real(c) for f, c in zip(factors, row)] for row in x]
    if all(not f.choice for f in factors):
        middle = [[f.real(0) for f in factors]] * centers
    else:
        middle = []
    return [list(r) for r in rows * repeats + middle]


def _best_subset(factors: list[Factor], n: int, seed: int) -> list[list]:
    """Runs that make the estimates the most precise for this number of runs: exchanges one run at a time (Fedorov)."""
    if n < smallest(factors) - 2:
        raise ValueError(f"at least {smallest(factors) - 2} runs are needed for these factors")
    levels = [f.values if f.choice or len(f.values) > 2 else [f.low, f.high] for f in factors]
    rng = np.random.default_rng(seed)
    if math.prod(len(v) for v in levels) <= 4096:
        pool = [list(v) for v in itertools.product(*levels)]
    else:
        pool = [[v[int(rng.integers(len(v)))] for v in levels] for _ in range(4096)]
    terms = [(j,) for j in range(len(factors))]
    for t in itertools.combinations(range(len(factors)), 2):          # the pairs too, when there is room for them
        if 1 + sum(_width(factors, q) for q in [*terms, t]) <= n - 2:
            terms.append(t)
    x = matrix(factors, pool, terms)
    best, found = -math.inf, None
    for _ in range(6):
        pick = list(rng.integers(len(pool), size=n))
        info = x[pick].T @ x[pick] + 1e-6 * np.eye(x.shape[1])
        for _sweep in range(30):
            changed = False
            for i in range(n):
                inv = np.linalg.inv(info)
                d = np.einsum("ij,jk,ik->i", x, inv, x)
                xi = x[pick[i]]
                cross = x @ inv @ xi
                gain = (1 + d) * (1 - d[pick[i]]) + cross ** 2
                j = int(np.argmax(gain))
                if gain[j] > 1 + 1e-9 and j != pick[i]:
                    info += np.outer(x[j], x[j]) - np.outer(xi, xi)
                    pick[i], changed = j, True
            if not changed:
                break
        value = np.linalg.slogdet(info)[1]
        if value > best + 1e-9:
            best, found = value, list(pick)
    return [pool[i] for i in sorted(found)]


# ---------------------------------------------------------------- model
def _width(factors: list[Factor], term: tuple) -> int:
    return math.prod(len(factors[j].values) - 1 if factors[j].choice else 1 for j in term)


def term_name(term: tuple) -> str:
    return "".join(LETTERS[j] + (str(n).translate(UP) if n > 1 else "") for j, n in sorted((j, term.count(j)) for j in set(term)))


@lru_cache(maxsize=512)
def _bend(codes: tuple[float, ...], n: int) -> tuple[float, ...]:
    """What to take off x³ or x⁴ so that it says nothing that x and x² already say, on the values of the plan."""
    c = np.array(codes)
    return tuple(np.linalg.lstsq(np.vander(c, n, increasing=True), c ** n, rcond=None)[0]) if n > 2 else ()


def _powers(f: Factor, column: np.ndarray, n: int) -> np.ndarray:
    off = _bend(tuple(f.code(v) for v in f.values), n)
    return column ** n - sum(a * column ** q for q, a in enumerate(off))


def matrix(factors: list[Factor], rows: list[list], terms: list[tuple]) -> np.ndarray:
    """One line per run: 1, then the columns of each term."""
    single = []
    for j, f in enumerate(factors):
        if f.choice:                         # the last value is minus the sum of the others
            at = np.array([f.values.index(r[j]) for r in rows])
            m = len(f.values)
            single.append(np.array([[1.0 if a == q else -1.0 if a == m - 1 else 0.0 for q in range(m - 1)] for a in at]).reshape(len(rows), m - 1))
        else:
            single.append(np.array([[f.code(r[j])] for r in rows]).reshape(len(rows), 1))
    out = [np.ones((len(rows), 1))]
    for t in terms:
        if len(t) > 1 and len(set(t)) == 1:
            out.append(_powers(factors[t[0]], single[t[0]], len(t)))
            continue
        c = np.ones((len(rows), 1))
        for j in t:
            c = np.einsum("ij,ik->ijk", c, single[j]).reshape(len(rows), -1)
        out.append(c)
    return np.column_stack(out)


def candidates(factors: list[Factor], rows: list[list], pairs: bool = True) -> tuple[list[tuple], dict[tuple, list[tuple]]]:
    """Terms that these runs can tell apart, and for each one those mixed with it."""
    k = len(factors)
    every = [(j,) for j in range(k)]
    if pairs:
        every += list(itertools.combinations(range(k), 2))
    # Curves need a value between the ends, for this factor alone.
    for j, f in enumerate(factors):
        if not f.choice:
            steps = min(len({round(f.code(r[j]), 6) for r in rows}), max(3, len(f.values)))
            every += [(j,) * n for n in range(2, min(steps, 5))]
    kept, mixed = [], {}
    x = matrix(factors, rows, [])
    for t in every:
        c = matrix(factors, rows, [t])[:, 1:]
        joined = np.column_stack([x, c])
        if np.linalg.matrix_rank(joined, tol=1e-7) == joined.shape[1]:
            kept.append(t)
            x = joined
        else:                                # the same column as another term, up to the sign
            for other in kept:
                o = matrix(factors, rows, [other])[:, 1:]
                if o.shape[1] == c.shape[1] == 1 and abs(abs(_cos(o[:, 0], c[:, 0])) - 1) < 1e-9:
                    mixed.setdefault(other, []).append(t)
    return kept, mixed


def _cos(a: np.ndarray, b: np.ndarray) -> float:
    a, b = a - a.mean(), b - b.mean()
    n = np.linalg.norm(a) * np.linalg.norm(b)
    return float(a @ b / n) if n > 1e-12 else 0.0


@dataclass
class Line:
    """A term of the model, tested."""
    term: tuple
    effect: float                            # change of the result from low to high; for a choice: between its best and its worst value
    ss: float
    dof: int
    f: float | None = None
    p: float | None = None


@dataclass
class Fit:
    factors: list[Factor]
    terms: list[tuple]
    beta: np.ndarray
    n: int
    dof: int                                 # what is left to measure the noise
    s: float | None                          # standard deviation of the noise
    r2: float
    r2_adjusted: float | None
    r2_predicted: float | None
    lines: list[Line]
    fitted: np.ndarray
    residuals: np.ndarray
    leverage: np.ndarray
    p_model: float | None = None
    p_lack: float | None = None              # chance of such a gap between the model and the repeated runs if it is right
    inverse: np.ndarray = field(default_factory=lambda: np.zeros((0, 0)))

    def predict(self, row: list, confidence: float = 0.95, runs: int = 1) -> tuple[float, float | None]:
        """Result expected with these values, and the interval in which the mean of ``runs`` new prints should fall."""
        x = matrix(self.factors, [row], self.terms)[0]
        value = float(x @ self.beta)
        if self.s is None or not self.dof:
            return value, None
        return value, t_limit(self.dof, confidence) * self.s * math.sqrt(1 / runs + float(x @ self.inverse @ x))


def fit(factors: list[Factor], rows: list[list], y: list[float], terms: list[tuple]) -> Fit:
    """Least squares on the coded factors, with the test of each term (what is lost without it)."""
    y = np.array(y, float)
    x = matrix(factors, rows, terms)
    n, p = x.shape
    if n < p or np.linalg.matrix_rank(x, tol=1e-7) < p:
        raise ValueError("not enough results for this model: enter more, or remove terms")
    inv = np.linalg.inv(x.T @ x)
    beta = inv @ x.T @ y
    fitted = x @ beta
    res = y - fitted
    total, sse, dof = float(((y - y.mean()) ** 2).sum()), float((res ** 2).sum()), n - p
    if sse < 1e-18 * max(1.0, float((y ** 2).sum())):
        sse = 0.0
    s2 = sse / dof if dof else None
    lever = np.einsum("ij,jk,ik->i", x, inv, x)
    lines, at = [], 1
    for t in terms:
        w = _width(factors, t)
        b, block = beta[at:at + w], inv[at:at + w, at:at + w]
        ss = float(b @ np.linalg.solve(block, b))
        line = Line(t, _effect(factors, t, b), ss, w)
        if s2:
            line.f = ss / w / s2
            line.p = f_tail(line.f, w, dof)
        lines.append(line)
        at += w
    out = Fit(factors, list(terms), beta, n, dof, math.sqrt(s2) if s2 is not None else None, 1 - sse / total if total > 0 else 0.0, None, None, lines, fitted, res, lever, inverse=inv)
    if dof and total > 0:
        out.r2_adjusted = 1 - s2 / (total / (n - 1))
        if (lever < 1 - 1e-9).all():
            out.r2_predicted = 1 - float(((res / (1 - lever)) ** 2).sum()) / total
        if p > 1 and s2:
            out.p_model = f_tail((total - sse) / (p - 1) / s2, p - 1, dof)
        out.p_lack = _lack(rows, y, sse, dof)
    return out


def _effect(factors: list[Factor], term: tuple, b: np.ndarray) -> float:
    if all(not factors[j].choice for j in term):
        if len(set(term)) == len(term):
            return float(2 * b[0])
        f = factors[term[0]]                 # a curve: how far it bends the result between two values of the plan
        bend = _powers(f, np.array(sorted({-1.0, 0.0, 1.0} if len(f.values) < 3 else {f.code(v) for v in f.values})), len(term))
        return float(b[0] * np.ptp(bend))
    if len(term) == 1:                       # between the best and the worst value
        means = [*b, -b.sum()]
        return float(max(means) - min(means))
    return float(2 * np.abs(b).max())


def _lack(rows: list[list], y: np.ndarray, sse: float, dof: int) -> float | None:
    groups: dict[tuple, list[float]] = {}
    for r, v in zip(rows, y):
        groups.setdefault(tuple(map(str, r)), []).append(float(v))
    pure = sum(sum((v - sum(g) / len(g)) ** 2 for v in g) for g in groups.values())
    d_pure = sum(len(g) - 1 for g in groups.values())
    d_lack = dof - d_pure
    if d_pure < 1 or d_lack < 1 or pure <= 0:
        return None
    return f_tail(max(0.0, sse - pure) / d_lack / (pure / d_pure), d_lack, d_pure)


def lenth(effects: list[float], confidence: float = 0.95) -> float | None:
    """Without anything to measure the noise: the size that an effect must pass, the small effects giving the noise (Lenth, 1989)."""
    a = sorted(abs(e) for e in effects)
    if len(a) < 3:
        return None
    s0 = 1.5 * float(np.median(a))
    small = [e for e in a if e < 2.5 * s0] or a
    return t_limit(len(a) / 3, confidence) * 1.5 * float(np.median(small))


@dataclass
class Analysis:
    full: Fit                                # every term that the runs can tell apart
    kept: Fit                                # only those that act
    mixed: dict[tuple, list[tuple]]
    limit: float | None                      # effect that chance does not explain, on the full model
    by_chance: bool = False                  # limit from the small effects (Lenth): nothing was repeated


def parents(term: tuple) -> list[tuple]:
    """A pair or a curve makes no sense without its settings alone, x³ without x²."""
    if len(term) > 1 and len(set(term)) == 1:
        return [term[:n] for n in range(1, len(term))]
    return [(j,) for j in sorted(set(term))] if len(term) > 1 else []


def _with_parents(terms, known: list[tuple]) -> list[tuple]:
    wanted = {q for t in terms for q in (t, *parents(t))}
    return [t for t in known if t in wanted]


def analyse(factors: list[Factor], rows: list[list], y: list[float], pairs: bool = True, terms: list[tuple] | None = None) -> Analysis:
    """Fits every term, then keeps those that act. ``terms``: chosen by hand. ``pairs``: False when a pair is spread over the other
    settings (Plackett-Burman, small fractions with three values or more)."""
    if len(y) < 2 or len(factors) < 1:
        raise ValueError("enter at least two results")
    known, mixed = candidates(factors, rows, pairs)
    # With a noise that was not repeated, a model with as many terms as runs says nothing by itself: see lenth.
    full = fit(factors, rows, y, known)
    limit, by_chance = None, False
    if full.dof and full.s:
        se = {line.term: line for line in full.lines if line.f}
        t = t_limit(full.dof)
        ones = [abs(line.effect) / math.sqrt(line.f) for line in se.values() if line.dof == 1]
        limit = t * float(np.median(ones)) if ones else None
    elif not full.dof and all(line.dof == 1 for line in full.lines):
        limit, by_chance = lenth([line.effect for line in full.lines]), True
    if terms is not None:
        kept = _with_parents([t for t in terms if t in known], known)
    elif by_chance and limit:
        kept = _with_parents([line.term for line in full.lines if abs(line.effect) > limit], known)
    elif full.dof:
        kept = _backward(factors, rows, y, known)
    else:
        kept = known
    return Analysis(full, fit(factors, rows, y, kept), mixed, limit, by_chance)


def _backward(factors: list[Factor], rows: list[list], y: list[float], terms: list[tuple], level: float = 0.1) -> list[tuple]:
    """Removes the least useful term, one at a time, as long as chance explains it."""
    terms = list(terms)
    while terms:
        needed = {q for t in terms for q in parents(t)}
        weak = [line for line in fit(factors, rows, y, terms).lines if line.term not in needed and (line.p is not None and line.p > level)]
        if not weak:
            break
        terms.remove(max(weak, key=lambda line: line.p).term)
    return terms


# ---------------------------------------------------------------- best settings
@dataclass
class Goal:
    """What is wanted from a result. ``low`` and ``high``: where it goes from worthless to perfect (or the other way)."""
    kind: str                                # max, min, target
    low: float
    high: float
    target: float = 0.0
    weight: float = 1.0

    def desirability(self, v: np.ndarray) -> np.ndarray:
        span = max(self.high - self.low, 1e-12)
        if self.kind == "max":
            return np.clip((v - self.low) / span, 0, 1)
        if self.kind == "min":
            return np.clip((self.high - v) / span, 0, 1)
        up, down = max(self.target - self.low, 1e-12), max(self.high - self.target, 1e-12)
        return np.where(v <= self.target, np.clip((v - self.low) / up, 0, 1), np.clip((self.high - v) / down, 0, 1))


@dataclass
class Best:
    row: list
    score: float                             # 0..1
    values: list[tuple[float, float | None]]           # one per result: expected, more or less


def _score(fits: list[Fit], goals: list[Goal], rows: list[list]) -> tuple[np.ndarray, np.ndarray]:
    """Common score, and a finer one to choose between runs that are all perfect or all worthless."""
    total, fine, weights = np.zeros(len(rows)), np.zeros(len(rows)), sum(g.weight for g in goals)
    for f, g in zip(fits, goals):
        v = matrix(f.factors, rows, f.terms) @ f.beta
        d = g.desirability(v)
        total += g.weight * np.log(np.maximum(d, 1e-9))
        span = max(g.high - g.low, 1e-12)
        fine += g.weight * (v if g.kind == "max" else -v if g.kind == "min" else -np.abs(v - g.target)) / span
    return np.exp(total / weights), fine / weights


def optimize(factors: list[Factor], fits: list[Fit], goals: list[Goal], seed: int = 1, confirm: int = 1) -> Best:
    """Best values inside the ranges tested: many points, then closer and closer around the best ones."""
    rng = np.random.default_rng(seed)
    names = [f.values if f.choice else [None] for f in factors]
    combos = list(itertools.product(*names))[:4096]
    free = [j for j, f in enumerate(factors) if not f.choice]
    corners = np.array(list(itertools.product((-1.0, 0.0, 1.0), repeat=len(free))))[:2000] if free else np.zeros((1, 0))
    found = None
    for combo in combos:
        def rows(u, combo=combo):
            return [[combo[j] if f.choice else f.real(p[free.index(j)]) for j, f in enumerate(factors)] for p in u]

        def rank(u):
            s, fine = _score(fits, goals, rows(u))
            return s + 1e-4 * fine
        points = np.concatenate([corners, rng.uniform(-1, 1, (400 if len(combos) < 20 else 60, len(free)))]) if free else corners
        r = rank(points)
        order = np.argsort(-r)[:6]
        centres, width = points[order], 0.5
        while free and width > 1e-3:
            around = np.clip(np.concatenate([centres, *[c + rng.normal(0, width, (40, len(free))) for c in centres]]), -1, 1)
            r = rank(around)
            order = np.argsort(-r)[:6]
            centres, width = around[order], width * 0.6
        top = centres[:1]
        value = float(rank(top)[0])
        if found is None or value > found[0] + 1e-12:
            found = value, rows(top)[0]
    row = found[1]
    return Best(row, float(_score(fits, goals, [row])[0][0]), [f.predict(row, runs=confirm) for f in fits])


def normal_scores(n: int) -> list[float]:
    """Where n ordered values of a normal law are expected."""
    return [NormalDist().inv_cdf((i + 0.625) / (n + 0.25)) for i in range(n)]
