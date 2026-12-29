"""CLA-367 library: role-locked player floors on Kalshi 85-95c pregame props.

Pure functions, no network, no database. Input is the public-market JSONL export only.
"""
import bisect
import collections
import hashlib
import json
import math

import numpy as np

DATA = ("/workspace/master-betting/research/daex_cloud/exports/"
        "kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.jsonl")
SHA256 = "0aaaa2255c3690f79c6c16532ac9a31a708ecd2f4f4fcf311c0bf557d96398c0"
N_ROWS = 50022


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load(path=DATA, check=True):
    if check:
        got = sha256_of(path)
        if got != SHA256:
            raise SystemExit("STOP: SHA-256 mismatch: %s" % got)
    rows = [json.loads(l) for l in open(path)]
    if check and len(rows) != N_ROWS:
        raise SystemExit("STOP: row count %d != %d" % (len(rows), N_ROWS))
    return rows


def fee(p):
    """Kalshi taker fee per contract in dollars, unrounded, as the brief specifies."""
    return 0.07 * p * (1.0 - p)


def profit(hit, ask):
    return hit - ask - fee(ask)


def split_of(d):
    if d <= "2026-09-30":
        return "train"
    if d <= "2026-11-30":
        return "test"
    return "holdout"


def band2(ask):
    return "0.85-0.89" if ask < 0.895 else "0.90-0.95"


def band3(ask):
    if ask < 0.875:
        return "0.85-0.87"
    if ask < 0.915:
        return "0.88-0.91"
    return "0.92-0.95"


def game_teams(game, known):
    """Split a game code such as NFL:26OCT25DENARI into its two teams using a known team set.

    Returns a tuple of teams (possibly empty when the code cannot be split into two known teams).
    """
    code = game.split(":", 1)[1]
    t = code[7:]
    out = []
    for k in known:
        if t.startswith(k) and t[len(k):] in known:
            out.append((k, t[len(k):]))
    if len(out) == 1:
        return out[0]
    if len(out) > 1:
        # ambiguous: keep every team named in any valid split
        s = set()
        for a, b in out:
            s.add(a)
            s.add(b)
        return tuple(sorted(s))
    return ()


def build_calendars(rows, known_teams=None):
    """Return (team_dates, sport_dates, own_dates, parse_stats).

    known_teams: optional static dictionary sport -> set of team codes used only to split game codes.
    When omitted it is taken from the team column of the player legs in `rows`.

    sport_dates[sport]  : sorted dates with at least one player leg for that sport (player coverage).
    team_dates[(sport, team)] : sorted dates, inside sport coverage, on which the team has a game in the file
                               (any row, game legs included) or a player leg.
    own_dates[(sport, player)] : sorted dates on which the player has any player leg.
    """
    pl = [r for r in rows if r["leg_type"].startswith("player")]
    sport_dates = collections.defaultdict(set)
    known = collections.defaultdict(set)
    own = collections.defaultdict(set)
    team_dates = collections.defaultdict(set)
    for r in pl:
        sport_dates[r["sport"]].add(r["date"])
        known[r["sport"]].add(r["team"])
        own[(r["sport"], r["player"])].add(r["date"])
        team_dates[(r["sport"], r["team"])].add(r["date"])
    if known_teams is not None:
        known = known_teams
    stats = collections.Counter()
    seen = set()
    for r in rows:
        s = r["sport"]
        if s not in sport_dates or r["date"] not in sport_dates[s]:
            continue
        key = (s, r["game"], r["date"])
        if key in seen:
            continue
        seen.add(key)
        teams = game_teams(r["game"], known[s])
        stats[(s, len(teams))] += 1
        for t in teams:
            team_dates[(s, t)].add(r["date"])
    return ({k: sorted(v) for k, v in team_dates.items()},
            {k: sorted(v) for k, v in sport_dates.items()},
            {k: sorted(v) for k, v in own.items()},
            dict(stats))


def prev_k(sorted_dates, d, k):
    """The k latest dates strictly earlier than d."""
    i = bisect.bisect_left(sorted_dates, d)
    return sorted_dates[max(0, i - k):i]


def team_codes(rows):
    """Static team-code dictionary (sport -> set of codes) from the team column of player legs."""
    known = collections.defaultdict(set)
    for r in rows:
        if r["leg_type"].startswith("player"):
            known[r["sport"]].add(r["team"])
    return known


def add_flags(rows, known_teams=None):
    """Return the player legs with role-lock features added. Uses strictly earlier dates only."""
    team_dates, sport_dates, own_dates, stats = build_calendars(rows, known_teams)
    pl = [dict(r) for r in rows if r["leg_type"].startswith("player")]
    fam_any = collections.defaultdict(set)   # (sport, player, family) -> dates
    fam_typ = collections.defaultdict(set)   # (sport, player, family, leg_type) -> dates
    for r in pl:
        fam_any[(r["sport"], r["player"], r["stat_family"])].add(r["date"])
        fam_typ[(r["sport"], r["player"], r["stat_family"], r["leg_type"])].add(r["date"])
    for r in pl:
        s, p, f, d = r["sport"], r["player"], r["stat_family"], r["date"]
        ha = fam_any[(s, p, f)]
        ht = fam_typ[(s, p, f, r["leg_type"])]
        tprev = prev_k(team_dates[(s, r["team"])], d, 5)
        sprev = prev_k(sport_dates[s], d, 5)
        oprev = prev_k(own_dates[(s, p)], d, 5)
        r["n_team_prev"] = len(prev_k(team_dates[(s, r["team"])], d, 10 ** 6))
        r["win_team"] = len(tprev)
        r["cnt_team_any"] = sum(1 for x in tprev if x in ha)
        r["cnt_team_typ"] = sum(1 for x in tprev if x in ht)
        r["cnt_team3_any"] = sum(1 for x in tprev[-3:] if x in ha)
        r["win_team3"] = len(tprev[-3:])
        r["cnt_sport_any"] = sum(1 for x in sprev if x in ha)
        r["cnt_own_any"] = sum(1 for x in oprev if x in ha)
        r["split"] = split_of(d)
        r["profit"] = profit(r["outcome_hit"], r["ask"])
        r["gap"] = r["outcome_hit"] - r["ask"]
        r["band2"] = band2(r["ask"])
        r["band3"] = band3(r["ask"])
        r["spread"] = round(r["ask"] - r["bid"], 4)
        r["D1"] = int(r["cnt_team_any"] >= 3)
        r["D2"] = int(r["cnt_team_typ"] >= 3)
        r["D3"] = int(r["cnt_team_any"] >= 2)
        r["D4"] = int(r["cnt_team_any"] >= 4)
        r["D5"] = int(r["cnt_team_any"] >= 5)
        r["D6"] = int(r["cnt_team3_any"] >= 3)
        r["D7"] = int(r["cnt_own_any"] >= 3)
        r["D8"] = int(r["cnt_sport_any"] >= 3)
    return pl, stats


def ols_cluster(X, y, clusters):
    """OLS with CR1 cluster-robust covariance. Returns (beta, se, G)."""
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    n, k = X.shape
    xtx_inv = np.linalg.pinv(X.T @ X)
    beta = xtx_inv @ X.T @ y
    resid = y - X @ beta
    idx = collections.defaultdict(list)
    for i, c in enumerate(clusters):
        idx[c].append(i)
    G = len(idx)
    if G < 2 or n <= k:
        return beta, np.full(k, float("nan")), G
    meat = np.zeros((k, k))
    for ii in idx.values():
        s = X[ii].T @ resid[ii]
        meat += np.outer(s, s)
    c = G / (G - 1.0) * (n - 1.0) / (n - k)
    V = c * xtx_inv @ meat @ xtx_inv
    return beta, np.sqrt(np.maximum(np.diag(V), 0.0)), G


def mean_t(vals, games, dates):
    """Mean with the larger of game- and date-clustered SE. Returns dict."""
    n = len(vals)
    if n == 0:
        return {"n": 0, "mean": float("nan"), "se": float("nan"), "t": float("nan"),
                "se_game": float("nan"), "se_date": float("nan"), "G_game": 0, "G_date": 0}
    X = np.ones((n, 1))
    b, sg, Gg = ols_cluster(X, vals, games)
    _, sd, Gd = ols_cluster(X, vals, dates)
    se = _larger(sg[0], sd[0])
    return {"n": n, "mean": float(b[0]), "se": se, "t": _t(float(b[0]), se),
            "se_game": float(sg[0]), "se_date": float(sd[0]), "G_game": Gg, "G_date": Gd}


def diff_t(vals, flag, games, dates):
    """Locked-minus-not difference in means with the larger clustered SE."""
    n = len(vals)
    n1 = int(sum(flag))
    if n1 == 0 or n1 == n:
        return {"n": n, "mean": float("nan"), "se": float("nan"), "t": float("nan"),
                "se_game": float("nan"), "se_date": float("nan")}
    X = np.column_stack([np.ones(n), np.asarray(flag, dtype=float)])
    b, sg, _ = ols_cluster(X, vals, games)
    _, sd, _ = ols_cluster(X, vals, dates)
    se = _larger(sg[1], sd[1])
    return {"n": n, "mean": float(b[1]), "se": se, "t": _t(float(b[1]), se),
            "se_game": float(sg[1]), "se_date": float(sd[1])}


def _larger(a, b):
    a = float(a)
    b = float(b)
    if math.isnan(a):
        return b
    if math.isnan(b):
        return a
    return max(a, b)


def _t(est, se):
    if se is None or math.isnan(se) or se <= 0:
        return float("nan")
    return est / se
