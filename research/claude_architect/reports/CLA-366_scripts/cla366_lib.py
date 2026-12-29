"""CLA-366 shared helpers: loading, ticker parsing, dominant-side tagging, clustered statistics.

Research only. Reads one JSONL export of public Kalshi quotes. No network, no database, no trading calls.
Run with:  python3 -I <script> <path-to-jsonl>
"""
import hashlib
import json
import math
import re
from collections import defaultdict

EXPECTED_SHA256 = "0aaaa2255c3690f79c6c16532ac9a31a708ecd2f4f4fcf311c0bf557d96398c0"
EXPECTED_ROWS = 50022
FEE_RATE = 0.07
TRAIN_END = "2026-09-30"
TEST_END = "2026-11-30"
HOLDOUT_END = "2026-12-26"
SPLITS = ("train", "test", "holdout")
TIGHT_WIDTH = 0.05  # dollars; a quote is "tight" when ask - bid <= 5c (plus float tolerance)
EPS = 1e-9

_SUFFIX_RE = re.compile(r"^([A-Z]+)(\d+)$")


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_rows(path, check_hash=True):
    """Load the export. Stops (SystemExit) when the hash or the row count does not match."""
    if check_hash:
        got = sha256_of(path)
        if got != EXPECTED_SHA256:
            raise SystemExit("STOP: SHA-256 mismatch: got %s" % got)
    rows = [json.loads(line) for line in open(path) if line.strip()]
    if check_hash and len(rows) != EXPECTED_ROWS:
        raise SystemExit("STOP: row count %d != %d" % (len(rows), EXPECTED_ROWS))
    return rows


def split_of(date):
    if date <= TRAIN_END:
        return "train"
    if date <= TEST_END:
        return "test"
    if date <= HOLDOUT_END:
        return "holdout"
    return "after"


def fee(ask):
    return FEE_RATE * ask * (1.0 - ask)


def profit(hit, ask):
    """Profit per $1 contract bought at the ask, after the taker fee."""
    return hit - ask - fee(ask)


def band_of(ask):
    """Ask band: 'lo' = 0.85-0.89, 'hi' = 0.90-0.95 (prices are whole cents)."""
    c = int(round(ask * 100))
    if 85 <= c <= 89:
        return "lo"
    if 90 <= c <= 95:
        return "hi"
    return None


def width_of(row):
    if row.get("bid") is None:
        return None
    return row["ask"] - row["bid"]


def is_tight(row):
    w = width_of(row)
    return w is not None and w <= TIGHT_WIDTH + EPS


def teams_string(game):
    """'NCAAB:25NOV03AMERWAKE' -> 'AMERWAKE' (7-character date token removed)."""
    code = game.split(":", 1)[1]
    return code[7:]


def other_team(teams, t):
    """Given the concatenated away+home string and one team code, return the other code (or None)."""
    cands = set()
    if teams.startswith(t) and len(teams) > len(t):
        cands.add(teams[len(t):])
    if teams.endswith(t) and len(teams) > len(t):
        cands.add(teams[: -len(t)])
    if len(cands) == 1:
        return cands.pop()
    return None


def ticker_suffix(ticker):
    return ticker.rsplit("-", 1)[1]


def spread_ticker_team(ticker, teams):
    """'KXNBASPREAD-26DEC21DENLAC-DEN32' -> ('DEN', 32). Returns (None, None) when it cannot be resolved."""
    suf = ticker_suffix(ticker)
    m = _SUFFIX_RE.match(suf)
    if not m:
        return None, None
    t, n = m.group(1), int(m.group(2))
    if other_team(teams, t) is None:
        return None, None
    return t, n


def backed_team_ml(row, teams):
    """Team an ML leg backs: YES on T backs T; NO on T backs the opponent."""
    t = ticker_suffix(row["kalshi_ticker"])
    o = other_team(teams, t)
    if o is None:
        return None
    return t if row["side"] == "yes" else o


def dominant_asof(ml_rows, teams, q_leg, tight_only=True, yes_only=False):
    """Dominant team for a leg quoted q_leg minutes before the start.

    Only ML rows quoted at or before the leg's own quote time are used (ML minutes-before-start >= leg
    minutes-before-start), so a later ML quote never labels an earlier leg quote.
    Every row in the export has ask 0.85-0.95, so an ML YES row on T (or an ML NO row on T's opponent)
    means T is the team with the highest ML ask. Returns (team, ml_ask) or (None, None); conflicting
    rows return ('CONFLICT', None).
    """
    best = {}
    for r in ml_rows:
        if r["quote_minutes_before_start"] + EPS < q_leg:
            continue
        if tight_only and not is_tight(r):
            continue
        if yes_only and r["side"] != "yes":
            continue
        t = backed_team_ml(r, teams)
        if t is None:
            continue
        if t not in best or r["ask"] > best[t]:
            best[t] = r["ask"]
    if not best:
        return None, None
    if len(best) > 1:
        return "CONFLICT", None
    t = next(iter(best))
    return t, best[t]


def group_games(rows):
    g = defaultdict(lambda: {"ML": [], "Spread": [], "Total": []})
    for r in rows:
        if r["leg_type"] in ("game_team", "game_total") and r["stat_family"] in ("ML", "Spread", "Total"):
            g[r["game"]][r["stat_family"]].append(r)
    return g


# ---------- clustered statistics ----------

def _cluster_var(psi, keys):
    """Sum over clusters of (sum of influence values)^2 with the G/(G-1) correction."""
    s = defaultdict(float)
    for p, k in zip(psi, keys):
        s[k] += p
    g = len(s)
    if g < 2:
        return float("nan"), g
    return g / (g - 1.0) * sum(v * v for v in s.values()), g


def mean_stats(recs, ykey="y"):
    """recs: list of dicts with y, game, date. Returns n, mean, SEs clustered by game and by date, t on the larger."""
    n = len(recs)
    if n == 0:
        return {"n": 0}
    ys = [r[ykey] for r in recs]
    m = sum(ys) / n
    psi = [(y - m) / n for y in ys]
    vg, gg = _cluster_var(psi, [r["game"] for r in recs])
    vd, gd = _cluster_var(psi, [r["date"] for r in recs])
    seg = math.sqrt(vg) if vg == vg else float("nan")
    sed = math.sqrt(vd) if vd == vd else float("nan")
    ses = [s for s in (seg, sed) if s == s]
    se = max(ses) if ses else float("nan")
    t = m / se if se == se and se > 0 else float("nan")
    return {"n": n, "mean": m, "se_game": seg, "se_date": sed, "se": se, "t": t,
            "n_games": gg, "n_dates": gd,
            "which": "game" if se == seg else "date"}


def diff_stats(a, b, ykey="y"):
    """Difference of means mean(a) - mean(b); clusters may hold rows of both groups."""
    na, nb = len(a), len(b)
    if na == 0 or nb == 0:
        return {"n": na + nb, "na": na, "nb": nb}
    ma = sum(r[ykey] for r in a) / na
    mb = sum(r[ykey] for r in b) / nb
    psi = [(r[ykey] - ma) / na for r in a] + [-(r[ykey] - mb) / nb for r in b]
    both = list(a) + list(b)
    vg, gg = _cluster_var(psi, [r["game"] for r in both])
    vd, gd = _cluster_var(psi, [r["date"] for r in both])
    seg = math.sqrt(vg) if vg == vg else float("nan")
    sed = math.sqrt(vd) if vd == vd else float("nan")
    ses = [s for s in (seg, sed) if s == s]
    se = max(ses) if ses else float("nan")
    d = ma - mb
    t = d / se if se == se and se > 0 else float("nan")
    return {"n": na + nb, "na": na, "nb": nb, "mean": d, "mean_a": ma, "mean_b": mb,
            "se_game": seg, "se_date": sed, "se": se, "t": t, "n_games": gg, "n_dates": gd,
            "which": "game" if se == seg else "date"}
