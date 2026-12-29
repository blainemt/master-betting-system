"""CLA-368 library: small 3/5/8-leg tickets from public Kalshi 85-95c pregame legs.

Pure functions. No network, no database, no account data. The only input is the public-market
JSONL export named in the brief.
"""
import collections
import hashlib
import json
import math

import numpy as np

DATA = ("/workspace/master-betting/research/daex_cloud/exports/"
        "kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.jsonl")
SHA256 = "0aaaa2255c3690f79c6c16532ac9a31a708ecd2f4f4fcf311c0bf557d96398c0"
N_ROWS = 50022
SPLITS = ("train", "test", "holdout")
SEED = 368
N_TICKETS = 2000
SIZES = (3, 5, 8)
HAIRCUTS = (1.00, 0.90, 0.80)
SELECTIONS = ("RANDOM", "RANDOM_LEGW", "SAFEST")


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load(path=DATA, check=True):
    """Load the export. Stops if the SHA-256 or the row count differs from the brief."""
    if check:
        got = sha256_of(path)
        if got != SHA256:
            raise SystemExit("STOP: SHA-256 mismatch: %s" % got)
    with open(path) as f:
        rows = [json.loads(line) for line in f]
    if check and len(rows) != N_ROWS:
        raise SystemExit("STOP: row count %d != %d" % (len(rows), N_ROWS))
    return [prep_row(r, i) for i, r in enumerate(rows)]


def prep_row(r, i=0):
    r["i"] = i
    r["hit"] = float(r["outcome_hit"])
    r["width"] = round(r["ask"] - r["bid"], 4)
    return r


def split_of(d):
    if d <= "2026-09-30":
        return "train"
    if d <= "2026-11-30":
        return "test"
    return "holdout"


def fee(p):
    """Taker fee per contract in dollars, unrounded, as the brief gives it."""
    return 0.07 * p * (1.0 - p)


def leg_profit(hit, ask, with_fee=True):
    return hit - ask - (fee(ask) if with_fee else 0.0)


def width_bucket(r):
    w = r["width"]
    if w <= 0.0201:
        return "a<=2c"
    if w <= 0.0501:
        return "b<=5c"
    if w <= 0.1001:
        return "c<=10c"
    if w <= 0.3001:
        return "d<=30c"
    return "e>30c"


def event_key(r):
    """Coarse 'same underlying event' key: a moneyline ticker without its last dash-token (the
    two team markets of one game are mirrors), else the ticker itself."""
    t = r["kalshi_ticker"]
    if r["stat_family"] == "ML":
        return t.rsplit("-", 1)[0]
    return t


# --------------------------------------------------------------------------------------
# Leg pools. Every filter uses only fields known at the quote time of the leg.
# --------------------------------------------------------------------------------------

def _t5(r):
    return r["width"] <= 0.0501


POOLS = collections.OrderedDict([
    ("ALL", (lambda r: True, "every row (the brief's literal pool)")),
    ("TIGHT5", (_t5, "ask minus bid <= 5c")),
    ("TIGHT2", (lambda r: r["width"] <= 0.0201, "ask minus bid <= 2c")),
    ("GAME", (lambda r: r["leg_type"].startswith("game"), "game legs only")),
    ("GAME_T5", (lambda r: r["leg_type"].startswith("game") and _t5(r), "game legs, width <= 5c")),
    ("ML", (lambda r: r["stat_family"] == "ML", "moneyline legs only")),
    ("ML_T5", (lambda r: r["stat_family"] == "ML" and _t5(r), "moneyline legs, width <= 5c")),
    ("PLAYER", (lambda r: r["leg_type"].startswith("player"), "player legs (YES and NO)")),
    ("PL_YES", (lambda r: r["leg_type"] == "player_yes", "player YES legs")),
    ("PL_NO", (lambda r: r["leg_type"] == "player_no", "player NO legs")),
    ("ASK85_89", (lambda r: r["ask"] <= 0.8901, "ask 0.85-0.89")),
    ("ASK90_95", (lambda r: r["ask"] >= 0.8999, "ask 0.90-0.95")),
    ("NO_NCAAB", (lambda r: r["sport"] != "NCAAB", "every row except NCAAB")),
    ("NO_NCAAB_T5", (lambda r: r["sport"] != "NCAAB" and _t5(r), "no NCAAB, width <= 5c")),
])


# --------------------------------------------------------------------------------------
# Ticket construction
# --------------------------------------------------------------------------------------

def by_date_game(rows):
    """date -> game -> list of rows, in file order (deterministic)."""
    out = collections.OrderedDict()
    for r in rows:
        out.setdefault(r["date"], collections.OrderedDict()).setdefault(r["game"], []).append(r)
    return out


def date_rng(seed, date, size, tag=""):
    """A generator that depends only on (seed, date, size, tag). A date's tickets therefore do not
    change when other dates are added or removed: no later row can affect an earlier ticket."""
    h = hashlib.sha256(("%d|%s|%d|%s" % (seed, date, size, tag)).encode()).digest()
    return np.random.default_rng(int.from_bytes(h[:8], "big"))


class DateArrays(object):
    """Flat arrays for one date's pool, grouped by game."""

    def __init__(self, games):
        self.games = list(games.keys())
        self.counts = np.array([len(v) for v in games.values()], dtype=np.int64)
        self.offs = np.concatenate([[0], np.cumsum(self.counts)[:-1]]).astype(np.int64)
        legs = [r for v in games.values() for r in v]
        self.legs = legs
        self.hit = np.array([r["hit"] for r in legs], dtype=float)
        self.ask = np.array([r["ask"] for r in legs], dtype=float)
        self.askfee = self.ask + fee(self.ask)
        self.game_of = np.repeat(np.arange(len(self.games)), self.counts)
        # safest-first helpers: per game the best ask and the legs that carry it
        G = len(self.games)
        self.best = np.zeros(G)
        cands = []
        for g in range(G):
            o, c = int(self.offs[g]), int(self.counts[g])
            a = self.ask[o:o + c]
            m = a.max()
            self.best[g] = m
            cands.append(o + np.flatnonzero(a == m))
        self.ncand = np.array([len(c) for c in cands], dtype=np.int64)
        self.cand = np.zeros((G, int(self.ncand.max()) if G else 1), dtype=np.int64)
        for g, c in enumerate(cands):
            self.cand[g, :len(c)] = c


def _top_k_smallest(keys, k):
    n, G = keys.shape
    if G == k:
        return np.tile(np.arange(G), (n, 1))
    return np.argpartition(keys, k - 1, axis=1)[:, :k]


def sample_tickets(da, size, n_tickets, rng, selection="RANDOM"):
    """Return an (n_tickets, size) array of leg indices into `da`, or None when the date has
    fewer than `size` games. Every ticket has `size` distinct games (one leg per game).

    RANDOM       games uniform, then one leg uniform inside each game.
    RANDOM_LEGW  games in proportion to leg count (successive sampling without replacement via
                 exponential keys), then one leg uniform inside each game.
    SAFEST       each game's highest-ask leg (ties random), then the `size` games with the highest
                 such ask (ties at the cut-off random).
    """
    G = len(da.games)
    if G < size:
        return None
    u = rng.random((n_tickets, G))
    if selection == "RANDOM":
        gi = _top_k_smallest(u, size)
    elif selection == "RANDOM_LEGW":
        gi = _top_k_smallest(-np.log(1.0 - u) / da.counts[None, :], size)
    elif selection == "SAFEST":
        gi = _top_k_smallest(-(da.best[None, :] + 1e-6 * u), size)
    else:
        raise ValueError(selection)
    v = rng.random((n_tickets, size))
    if selection == "SAFEST":
        return da.cand[gi, np.floor(v * da.ncand[gi]).astype(np.int64)]
    return da.offs[gi] + np.floor(v * da.counts[gi]).astype(np.int64)


def ticket_arrays(da, li):
    """(win, product of asks, product of (ask + fee)) for each ticket row of `li`."""
    return da.hit[li].prod(axis=1), da.ask[li].prod(axis=1), da.askfee[li].prod(axis=1)


def ticket_returns(win, pa, pf, haircut):
    """Return per $1 staked: (no fee, per-leg fee stress).

    no fee:  payout multiple = haircut / (product of asks);  return = win * haircut / pa - 1
    per-leg: each leg costs ask + 0.07*ask*(1-ask);           return = win * haircut / pf - 1
    """
    return win * haircut / pa - 1.0, win * haircut / pf - 1.0


def combo_fee_return(win, pa):
    """Sensitivity: one taker fee charged on the combo price A = product of asks, haircut 1.00."""
    return win / (pa + fee(pa)) - 1.0


# --------------------------------------------------------------------------------------
# Clustered statistics
# --------------------------------------------------------------------------------------

def cluster_mean(vals, clusters):
    """Mean of vals with a CR1 cluster-robust standard error. Returns (mean, se, G)."""
    vals = np.asarray(vals, dtype=float)
    n = len(vals)
    if n == 0:
        return float("nan"), float("nan"), 0
    m = float(vals.mean())
    sums = collections.defaultdict(float)
    for v, c in zip(vals - m, clusters):
        sums[c] += v
    G = len(sums)
    if G < 2:
        return m, float("nan"), G
    ss = sum(s * s for s in sums.values())
    return m, math.sqrt(ss / (n * n) * (G / (G - 1.0))), G


def mean_t_two_way(vals, games, dates):
    """Mean with the LARGER of the game-clustered and date-clustered SE."""
    m, sg, Gg = cluster_mean(vals, games)
    _, sd, Gd = cluster_mean(vals, dates)
    cands = [s for s in (sg, sd) if not math.isnan(s)]
    se = max(cands) if cands else float("nan")
    return {"n": len(vals), "mean": m, "se": se, "t": tstat(m, se), "se_game": sg, "se_date": sd,
            "G_game": Gg, "G_date": Gd}


def date_cluster_from_sums(date_sum, date_n):
    """Pooled mean and date-clustered CR1 SE from per-date sums and counts. Identical to
    cluster_mean on the individual ticket rows with the date as the cluster.
    Returns (mean, se, G, N)."""
    dates = [d for d in date_n if date_n[d] > 0]
    N = float(sum(date_n[d] for d in dates))
    G = len(dates)
    if G == 0:
        return float("nan"), float("nan"), 0, 0
    m = sum(date_sum[d] for d in dates) / N
    if G < 2:
        return m, float("nan"), G, int(N)
    ss = sum((date_sum[d] - m * date_n[d]) ** 2 for d in dates)
    return m, math.sqrt(ss / (N * N) * (G / (G - 1.0))), G, int(N)


def tstat(est, se):
    if se is None or (isinstance(se, float) and math.isnan(se)) or se <= 0:
        return float("nan")
    return est / se


def exact_uniform_ev(games, size, value=lambda r: r["hit"] / r["ask"]):
    """Closed-form expectation, for one date, of the product of `value` over a RANDOM ticket
    (games uniform, leg uniform inside the game): the elementary symmetric mean of the per-game
    averages. Independent check on the sampler; also the no-noise answer for RANDOM tickets."""
    x = [sum(value(r) for r in legs) / len(legs) for legs in games.values()]
    n = len(x)
    if n < size:
        return float("nan")
    e = [1.0] + [0.0] * size
    for xi in x:
        for k in range(size, 0, -1):
            e[k] += e[k - 1] * xi
    return e[size] / math.comb(n, size)
