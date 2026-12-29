#!/usr/bin/env python3
"""CLA-280 -- Implementation prototype, topic A "Modeling & Features" (SHADOW ONLY).

Implements the four modeling gaps listed under "A. Modeling & Features" in
research/discovery/external_models_gap_audit_2026-12-23.md as features a parlay
builder, the Dabble 16-leg builder and the pre-bet audit can read:

  F1  per-stat split half-lives (DARKO idea): minutes and per-minute rates decay at
      their own rates; half-lives chosen walk-forward on earlier slate dates only.
  F2  team minutes budget (Dimers idea): own projected minutes of a team's listed,
      active players reconciled to a 240-minute budget (production forecasts sum to
      ~276 minutes per team; CLA-189).
  F3  NB2 leg probability from the F1/F2 mean with a walk-forward dispersion, then a
      walk-forward Platt calibration and a one-parameter tilt of the market mid.
  F4  NHL starting-goalie probability (MoneyPuck idea): walk-forward logistic model of
      "the rolling No.1 goalie starts" from schedule and usage inputs.
  (F5 shooting-talent xG is not built: no shot-level data on disk; see report.)

It never touches a database, network, credentials or production code. Inputs are
jq/JSON extracts already in research/claude_architect/reports/ and (for the shadow
run) the prewarm pool JSON, read-only. Outputs go beside this file.

Usage (run from the repository root):
  python3 research/claude_architect/reports/CLA-280_scripts/cla280_modeling_features.py selftest
  python3 research/claude_architect/reports/CLA-280_scripts/cla280_modeling_features.py backtest
  python3 research/claude_architect/reports/CLA-280_scripts/cla280_modeling_features.py shadow \
      --pool data/prewarm_pool/latest_pool.json
"""
import argparse
import datetime as dt
import json
import math
import os
import re
import sys
import unittest
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
REPORTS = os.path.dirname(HERE)
OUT = os.path.join(HERE, "out")

BOX = os.path.join(REPORTS, "CLA-053_scripts", "box_rows.jsonl")
FC = os.path.join(REPORTS, "CLA-053_scripts", "fc_rows.jsonl")
LEGS = os.path.join(REPORTS, "CLA-053_scripts", "nba_panel_box.jsonl")
DABBLE = os.path.join(REPORTS, "CLA-088_scripts", "legs_u.jsonl")
NHL_TG = os.path.join(REPORTS, "CLA-110_scripts", "tg.jsonl")

SCHEMA_LEG = "cla280.modeling_features.leg.v1"
SCHEMA_GOALIE = "cla280.modeling_features.nhl_goalie.v1"
SCHEMA_RUN = "cla280.modeling_features.run.v1"

STATS = ("p", "r", "a", "t")              # points, rebounds, assists, threes
BOX_COL = {"p": "pts", "r": "reb", "a": "ast", "t": "tpm"}
MARKET_STAT = {"player_points": "p", "player_rebounds": "r",
               "player_assists": "a", "player_threes": "t",
               "player_points_rebounds_assists": "pra"}
SERIES_STAT = [("PRA", "pra"), ("3PT", "t"), ("PTS", "p"), ("REB", "r"), ("AST", "a")]
HM_GRID = (2, 3, 5)                       # minutes half-life grid (games)
HR_GRID = (10, 20, 40, 1e9)               # per-minute rate half-life grid (1e9 = flat)
MAX_PRIOR = 60
MIN_PRIOR = 5
TEAM_MINUTES = 241.0                      # 240 + expected overtime share
BUDGET_CLIP = (0.80, 1.15)
TIGHT_WIDTH = 0.055                       # CLA-125 quote-width trap: tight quotes only
ALPHA_FLOOR = 0.01
# Flag thresholds (fixed before the holdout; see report section 5)
DISSENT_GRID = (0.04, 0.06, 0.08, 0.10, 0.12)
CROWDED_C = 0.85
MINUTES_DROP = 4.0
NHL_BACKUP_P = 0.30
NHL_UNSURE_P = (0.30, 0.70)


# ----------------------------------------------------------------------------- utils
def name_key(name):
    """Letters-only lowercase key; drops a trailing generational suffix."""
    toks = re.sub(r"[^a-z ]", "", (name or "").lower().replace(".", "")).split()
    if toks and toks[-1] in ("jr", "sr", "ii", "iii", "iv"):
        toks = toks[:-1]
    return "".join(toks)


def parse_utc(s):
    """Parse '2026-10-20T19:00Z', '...+00:00', '...-08:00' or naive (treated UTC)."""
    s = s.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    d = dt.datetime.fromisoformat(s)
    if d.tzinfo is None:
        d = d.replace(tzinfo=dt.timezone.utc)
    return d.astimezone(dt.timezone.utc)


def slate_date(utc):
    """Slate date = tip minus 8 hours (Pacific), as in CLA-189."""
    return (utc - dt.timedelta(hours=8)).date().isoformat()


def logit(p):
    p = min(max(p, 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p))


def sigmoid(x):
    if x >= 0:
        return 1 / (1 + math.exp(-x))
    e = math.exp(x)
    return e / (1 + e)


def read_jsonl(path):
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)


def write_jsonl(path, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        for r in rows:
            f.write(json.dumps(r, sort_keys=False) + "\n")
    os.replace(tmp, path)


# ----------------------------------------------------------------- F1 split half-life
def ew_mean(values, weights):
    sw = sum(weights)
    return sum(v * w for v, w in zip(values, weights)) / sw if sw > 0 else None


def hl_weights(n, h):
    return [0.5 ** (i / h) for i in range(n)]


def split_projection(prior, hm, hr):
    """prior: list of dicts (most recent first) with 'min' and stat columns.

    Minutes = EW mean of minutes at half-life hm; per-minute rate of each stat = EW
    sum(stat) / EW sum(minutes) at half-life hr. Returns dict or None."""
    prior = [g for g in prior if g["min"] > 0][:MAX_PRIOR]
    if not prior:
        return None
    wm = hl_weights(len(prior), hm)
    wr = hl_weights(len(prior), hr)
    mins = ew_mean([g["min"] for g in prior], wm)
    smin = sum(w * g["min"] for w, g in zip(wr, prior))
    rate = {s: sum(w * g[BOX_COL[s]] for w, g in zip(wr, prior)) / smin for s in STATS}
    return {"min": mins, "rate": rate, "n": len(prior)}


def mean_for(stat, proj, minutes=None):
    m = proj["min"] if minutes is None else minutes
    if stat == "pra":
        return m * (proj["rate"]["p"] + proj["rate"]["r"] + proj["rate"]["a"])
    return m * proj["rate"][stat]


# ------------------------------------------------------------------ F3 NB2 tail prob
def nb2_sf(k, mu, alpha):
    """P(X >= k) for NB2 with mean mu and Var = mu + alpha*mu^2 (alpha->0: Poisson)."""
    if k <= 0:
        return 1.0
    mu = max(mu, 1e-6)
    if alpha < 1e-6:
        pmf = math.exp(-mu)
        cdf = pmf
        for x in range(0, k - 1):
            pmf *= mu / (x + 1)
            cdf += pmf
        return max(0.0, min(1.0, 1 - cdf))
    r = 1.0 / alpha
    p = r / (r + mu)
    logpmf = r * math.log(p)
    cdf = math.exp(logpmf)
    for x in range(0, k - 1):
        logpmf += math.log((x + r) / (x + 1)) + math.log(1 - p)
        cdf += math.exp(logpmf)
    return max(0.0, min(1.0, 1 - cdf))


def mom_alpha(pairs):
    """Method-of-moments NB2 dispersion from (mu, y) pairs: sum((y-mu)^2 - mu)/sum(mu^2)."""
    num = sum((y - m) ** 2 - m for m, y in pairs)
    den = sum(m * m for m, _ in pairs)
    return max(ALPHA_FLOOR, num / den) if den > 0 else 0.15


# ----------------------------------------------------------------- calibration fits
def fit_platt(xs, ys, ridge=1.0, iters=25):
    """Logistic y ~ a + b*x by Newton with a ridge pulling (a, b) toward (0, 1)."""
    a, b = 0.0, 1.0
    for _ in range(iters):
        ga = gb = haa = hab = hbb = 0.0
        for x, y in zip(xs, ys):
            p = sigmoid(a + b * x)
            w = p * (1 - p)
            ga += y - p
            gb += (y - p) * x
            haa += w
            hab += w * x
            hbb += w * x * x
        ga -= ridge * a
        gb -= ridge * (b - 1)
        haa += ridge
        hbb += ridge
        det = haa * hbb - hab * hab
        if det <= 1e-12:
            break
        da = (hbb * ga - hab * gb) / det
        db = (haa * gb - hab * ga) / det
        a, b = a + da, b + db
        if abs(da) + abs(db) < 1e-9:
            break
    return a, b


def fit_tilt(base, diff, ys, iters=20, ridge=1.0):
    """One-parameter tilt: logit p = base + beta*diff, ridge toward 0."""
    beta = 0.0
    for _ in range(iters):
        g = -ridge * beta
        h = ridge
        for b0, d, y in zip(base, diff, ys):
            p = sigmoid(b0 + beta * d)
            g += d * (y - p)
            h += d * d * p * (1 - p)
        step = g / h
        beta += step
        if abs(step) < 1e-10:
            break
    return beta


def clustered(rows, f):
    """Mean of f(row) with a date-clustered standard error (rows need 'd')."""
    by = defaultdict(list)
    for r in rows:
        by[r["d"]].append(f(r))
    n = sum(len(v) for v in by.values())
    if n == 0:
        return {"mean": None, "se": None, "n": 0, "dates": 0}
    m = sum(sum(v) for v in by.values()) / n
    D = len(by)
    if D < 2:
        return {"mean": m, "se": None, "n": n, "dates": D}
    ss = sum((sum(v) - len(v) * m) ** 2 for v in by.values())
    return {"mean": m, "se": math.sqrt(ss * D / (D - 1)) / n, "n": n, "dates": D}


def brier(p, y):
    return (p - y) ** 2


# --------------------------------------------------------------------- data loading
def load_box():
    hist = defaultdict(list)
    for r in read_jsonl(BOX):
        t = parse_utc(r["dte"])
        g = {"g": str(r["g"]), "utc": t, "d": slate_date(t), "tm": r["tm"],
             "min": r["min"] or 0, "pts": r["pts"] or 0, "reb": r["reb"] or 0,
             "ast": r["ast"] or 0, "tpm": r["tpm"] or 0}
        hist[name_key(r["k"])].append(g)
    for k in hist:
        hist[k].sort(key=lambda g: g["utc"])
    return hist


def prior_games(hist, key, before_slate, exclude_gid=None):
    """Games strictly from earlier slate dates, most recent first."""
    gs = hist.get(key, [])
    out = [g for g in gs if g["d"] < before_slate and g["g"] != exclude_gid]
    out.reverse()
    return out


def load_fc_budget():
    """{(event, team): [(fetch_utc, {player_key: (pm, status)})]} from production rows."""
    acc = defaultdict(dict)
    for r in read_jsonl(FC):
        f = parse_utc(r["f"])
        snap = acc[(str(r["e"]), r["tm"])].setdefault(f, {})
        snap[name_key(r["k"])] = (r.get("pm") or 0.0, r.get("st") or "")
    return {k: sorted(v.items()) for k, v in acc.items()}


def latest_snapshot(snaps, before_utc):
    best = None
    for f, s in snaps:
        if f < before_utc:
            best = (f, s)
    return best


# ---------------------------------------------------------------- walk-forward state
class HalfLifeSelector:
    """Per slate date, chooses hm (minutes) and hr[stat] from squared error on earlier
    slate dates only; also tracks NB2 dispersion alpha[stat] from earlier residuals."""

    def __init__(self, hist):
        self.rows = []       # (d, {(hm,hr): proj}, actual)
        for key, gs in hist.items():
            for i, g in enumerate(gs):
                if g["min"] <= 0:
                    continue
                pr = [x for x in gs[:i] if x["d"] < g["d"]]
                pr.reverse()
                pr = [x for x in pr if x["min"] > 0]
                if len(pr) < MIN_PRIOR:
                    continue
                projs = {(hm, hr): split_projection(pr, hm, hr) for hm in HM_GRID for hr in HR_GRID}
                self.rows.append((g["d"], projs, g))
        self.rows.sort(key=lambda r: r[0])
        self.cache = {}

    def choose(self, before):
        if before in self.cache:
            return self.cache[before]
        train = [r for r in self.rows if r[0] < before]
        if len(train) < 300:
            sel = {"hm": 3, "hr": {s: 40 for s in STATS}, "alpha": {s: 0.15 for s in STATS},
                   "alpha_pra": 0.10, "n_train": len(train), "default": True}
            self.cache[before] = sel
            return sel
        mse = {hm: sum((r[1][(hm, 1e9)]["min"] - r[2]["min"]) ** 2 for r in train) for hm in HM_GRID}
        hm = min(mse, key=mse.get)
        hr = {}
        alpha = {}
        for s in STATS:
            sse = {h: sum((mean_for(s, r[1][(hm, h)]) - r[2][BOX_COL[s]]) ** 2 for r in train)
                   for h in HR_GRID}
            hr[s] = min(sse, key=sse.get)
            alpha[s] = mom_alpha([(mean_for(s, r[1][(hm, hr[s])]), r[2][BOX_COL[s]]) for r in train])
        pra_pairs = []
        for r in train:
            mu = sum(mean_for(s, r[1][(hm, hr[s])]) for s in ("p", "r", "a"))
            pra_pairs.append((mu, r[2]["pts"] + r[2]["reb"] + r[2]["ast"]))
        sel = {"hm": hm, "hr": hr, "alpha": alpha, "alpha_pra": mom_alpha(pra_pairs),
               "n_train": len(train), "default": False}
        self.cache[before] = sel
        return sel


def leg_features(hist, sel, key, stat, thr, side, slate, gid=None, team_c=None):
    """Feature block for one player-stat-threshold-side leg, as of `slate` (exclusive)."""
    pr = prior_games(hist, key, slate, gid)
    pr = [g for g in pr if g["min"] > 0]
    if len(pr) < MIN_PRIOR:
        return None
    hm = sel["hm"]
    proj = {}
    if stat == "pra":
        parts = {s: split_projection(pr, hm, sel["hr"][s]) for s in ("p", "r", "a")}
        mins = parts["p"]["min"]
        rate = sum(parts[s]["rate"][s] for s in ("p", "r", "a"))
        alpha = sel["alpha_pra"]
        hr_used = None
    else:
        pj = split_projection(pr, hm, sel["hr"][stat])
        mins, rate = pj["min"], pj["rate"][stat]
        alpha = sel["alpha"][stat]
        hr_used = sel["hr"][stat]
    flat = split_projection(pr, 1e9, 1e9)
    min_budget = mins
    c_used = None
    if team_c is not None:
        c_used = min(max(team_c, BUDGET_CLIP[0]), BUDGET_CLIP[1])
        min_budget = mins * c_used
    mu = mins * rate
    mu_b = min_budget * rate
    p_yes = nb2_sf(int(thr), mu_b, alpha)
    p_side = p_yes if side in ("yes", "more") else 1 - p_yes
    # last-10 side share at the threshold (CLA-189 traffic light; display only)
    last = pr[:10]

    def val(g):
        if stat == "pra":
            return g["pts"] + g["reb"] + g["ast"]
        return g[BOX_COL[stat]]
    l10 = None
    if len(last) == 10:
        yes_hits = sum(1 for g in last if val(g) >= thr)
        l10 = (yes_hits if side in ("yes", "more") else 10 - yes_hits) / 10
    proj["n_prior"] = len(pr)
    proj.update({"min_hl": hm, "rate_hl": hr_used, "proj_min": mins, "proj_min_flat": flat["min"],
                 "c_budget": c_used, "proj_min_budget": min_budget, "rate_per_min": rate,
                 "mu": mu, "mu_budget": mu_b, "alpha": alpha, "p_yes_raw": p_yes,
                 "p_model_raw": p_side, "l10_side_share": l10,
                 "box_through": pr[0]["d"]})
    return proj


_BUDGET_CACHE = {}


def team_budget_c(hist, sel, snaps, event, team, tip_utc, slate):
    ck = (event, team, tip_utc, slate, sel["hm"])
    if ck not in _BUDGET_CACHE:
        _BUDGET_CACHE[ck] = _team_budget_c(hist, sel, snaps, event, team, tip_utc, slate)
    return _BUDGET_CACHE[ck]


def _team_budget_c(hist, sel, snaps, event, team, tip_utc, slate):
    """Own-minutes budget coefficient for a team from the latest production snapshot
    taken before tip: TEAM_MINUTES / sum(own projected minutes of active players)."""
    if snaps is None:
        return None, None
    snap = latest_snapshot(snaps.get((event, team), []), tip_utc)
    if snap is None:
        return None, None
    f, players = snap
    tot = 0.0
    n = 0
    prod = 0.0
    for k, (pm, st) in players.items():
        if pm <= 0 or st.lower().startswith("out"):
            continue
        n += 1
        prod += pm
        pr = [g for g in prior_games(hist, k, slate) if g["min"] > 0]
        if len(pr) >= 3:
            tot += split_projection(pr, sel["hm"], 40)["min"]
        else:
            tot += pm
    if tot <= 0:
        return None, None
    return TEAM_MINUTES / tot, {"fetch_utc": f.isoformat(), "n_active": n,
                                "own_min_sum": tot, "prod_min_sum": prod,
                                "lead_min": (tip_utc - f).total_seconds() / 60}


# ------------------------------------------------------------------ NBA leg backtest
def build_leg_panel(hist, sel_obj, snaps):
    rows = []
    for r in read_jsonl(LEGS):
        stat = MARKET_STAT.get(r["market"])
        if stat is None or r.get("hit") is None or r.get("ask") is None or r.get("bid") is None:
            continue
        tip = parse_utc(r["tip"])
        d = slate_date(tip)
        sel = sel_obj.choose(d)
        key = name_key(r["player"])
        gid = str(r["gid"])
        c, binfo = team_budget_c(hist, sel, snaps, gid, r["team"], tip, d)
        f = leg_features(hist, sel, key, stat, int(r["thr"]), r["side"], d, gid, c)
        if f is None:
            continue
        mid = (r["ask"] + r["bid"]) / 2
        rows.append({"d": d, "id": r["ticker"] + ":" + r["side"], "gid": gid, "k": key,
                     "tm": r["team"], "stat": stat, "thr": int(r["thr"]), "side": r["side"],
                     "ask": r["ask"], "bid": r["bid"], "mid": mid, "w": r["ask"] - r["bid"],
                     "cp": r.get("cp"), "prod_mean": r.get("mean"), "prod_sd": r.get("sd"),
                     "prod_pm": r.get("pm"), "y": int(r["hit"]), "f": f, "budget": binfo})
    rows.sort(key=lambda x: x["d"])
    return rows


def walk_forward_calibrate(rows, min_train_dates=5):
    """Per test date: Platt on logit(p_model_raw) and a tilt of logit(mid) toward the
    calibrated model, both fit on tight legs from strictly earlier dates."""
    dates = sorted({r["d"] for r in rows})
    fits = {}
    for i, D in enumerate(dates):
        if i < min_train_dates:
            continue
        tr = [r for r in rows if r["d"] < D and r["w"] < TIGHT_WIDTH and 0.6 <= r["mid"] <= 0.985]
        if len(tr) < 400:
            continue
        a, b = fit_platt([logit(r["f"]["p_model_raw"]) for r in tr], [r["y"] for r in tr])
        base = [logit(r["mid"]) for r in tr]
        diff = [sigmoid(a + b * logit(r["f"]["p_model_raw"])) for r in tr]
        diff = [logit(p) - b0 for p, b0 in zip(diff, base)]
        beta = fit_tilt(base, diff, [r["y"] for r in tr])
        fits[D] = {"a": a, "b": b, "beta": beta, "n_train": len(tr)}
    for r in rows:
        ft = fits.get(r["d"])
        if ft is None:
            r["p_cal"] = None
            r["p_blend"] = None
            continue
        pc = sigmoid(ft["a"] + ft["b"] * logit(r["f"]["p_model_raw"]))
        r["p_cal"] = pc
        r["p_blend"] = sigmoid(logit(r["mid"]) + ft["beta"] * (logit(pc) - logit(r["mid"])))
    return fits


def flags_for(r, dissent):
    fl = []
    if r.get("p_cal") is not None and r["p_cal"] <= r["mid"] - dissent:
        fl.append("MODEL_DISSENT")
    b = r["f"].get("c_budget")
    if b is not None and b < CROWDED_C:
        fl.append("ROTATION_CROWDED")
    if r["side"] == "yes" and r["f"]["proj_min"] < r["f"]["proj_min_flat"] - MINUTES_DROP:
        fl.append("MINUTES_DROP")
    if r["side"] == "no" and r["f"]["proj_min"] > r["f"]["proj_min_flat"] + MINUTES_DROP:
        fl.append("MINUTES_SURGE")
    return fl


def summarize_flag(rows, name):
    fl = [r for r in rows if name in r["flags"]]
    ok = [r for r in rows if name not in r["flags"]]

    def s(rs):
        if not rs:
            return {"n": 0}
        e = clustered(rs, lambda r: r["y"] - r["mid"])
        return {"n": len(rs), "hit": sum(r["y"] for r in rs) / len(rs),
                "mid": sum(r["mid"] for r in rs) / len(rs),
                "hit_minus_mid": e["mean"], "se": e["se"], "dates": e["dates"]}
    return {"flagged": s(fl), "kept": s(ok)}


def calib_table(rows, key, edges=(0.85, 0.9, 0.93, 0.96, 0.98, 1.0001)):
    out = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        rs = [r for r in rows if r.get(key) is not None and lo <= r[key] < hi]
        if rs:
            out.append({"bin": [lo, round(hi, 3)], "n": len(rs),
                        "mean_p": sum(r[key] for r in rs) / len(rs),
                        "hit": sum(r["y"] for r in rs) / len(rs)})
    return out


def score_block(rows):
    out = {"n": len(rows)}
    if not rows:
        return out
    for k in ("mid", "ask", "p_model_raw", "p_cal", "p_blend"):
        def get(r, k=k):
            return r["f"]["p_model_raw"] if k == "p_model_raw" else r[k]
        out["brier_" + k] = sum(brier(get(r), r["y"]) for r in rows) / len(rows)
        out["mean_" + k] = sum(get(r) for r in rows) / len(rows)
    out["hit"] = sum(r["y"] for r in rows) / len(rows)
    for k in ("p_cal", "p_blend", "p_model_raw"):
        def g2(r, k=k):
            p = r["f"]["p_model_raw"] if k == "p_model_raw" else r[k]
            return brier(p, r["y"]) - brier(r["mid"], r["y"])
        out["dbrier_vs_mid_" + k] = clustered(rows, g2)
    return out


def nba_backtest(report):
    hist = load_box()
    sel_obj = HalfLifeSelector(hist)
    snaps = load_fc_budget()
    rows = build_leg_panel(hist, sel_obj, snaps)
    fits = walk_forward_calibrate(rows)
    test = [r for r in rows if r.get("p_cal") is not None and r["w"] < TIGHT_WIDTH
            and 0.6 <= r["mid"] <= 0.985]
    dates = sorted({r["d"] for r in test})
    half = dates[len(dates) // 2]
    # projection accuracy (all test legs' player-games, unique per player-game-stat)
    seen = {}
    for r in rows:
        seen[(r["gid"], r["k"], r["stat"])] = r
    proj_err = defaultdict(lambda: {"n": 0, "own": 0.0, "own_b": 0.0, "prod": 0.0, "flat": 0.0})
    act = {}
    for k, gs in hist.items():
        for g in gs:
            act[(g["g"], k)] = g
    for (gid, k, s), r in seen.items():
        g = act.get((gid, k))
        if g is None or r["prod_mean"] is None or r["budget"] is None:
            continue
        y = g[BOX_COL[s]]
        e = proj_err[s]
        e["n"] += 1
        e["own"] += (r["f"]["mu"] - y) ** 2
        e["own_b"] += (r["f"]["mu_budget"] - y) ** 2
        e["prod"] += (r["prod_mean"] - y) ** 2
        flat_mu = r["f"]["proj_min_flat"] * (r["f"]["mu"] / r["f"]["proj_min"])
        e["flat"] += (flat_mu - y) ** 2
    report["projection_rmse_same_player_games"] = {
        s: {"n": e["n"], "rmse_split": math.sqrt(e["own"] / e["n"]),
            "rmse_split_budget": math.sqrt(e["own_b"] / e["n"]),
            "rmse_flat_minutes": math.sqrt(e["flat"] / e["n"]),
            "rmse_production": math.sqrt(e["prod"] / e["n"])}
        for s, e in proj_err.items() if e["n"]}
    # minutes accuracy for the budget (players with a snapshot)
    me = {"n": 0, "raw": 0.0, "budget": 0.0, "prod": 0.0}
    seen_pg = {}
    for r in rows:
        if r["budget"] is not None:
            seen_pg[(r["gid"], r["k"])] = r
    for (gid, k), r in seen_pg.items():
        g = act.get((gid, k))
        if g is None or r["prod_pm"] is None:
            continue
        me["n"] += 1
        me["raw"] += (r["f"]["proj_min"] - g["min"]) ** 2
        me["budget"] += (r["f"]["proj_min_budget"] - g["min"]) ** 2
        me["prod"] += (r["prod_pm"] - g["min"]) ** 2
    if me["n"]:
        report["minutes_rmse_leg_players"] = {"n": me["n"], "split_hl": math.sqrt(me["raw"] / me["n"]),
                                              "split_hl_budget": math.sqrt(me["budget"] / me["n"]),
                                              "production": math.sqrt(me["prod"] / me["n"])}
    report["half_life_choice_by_date"] = {d: {"hm": s["hm"], "hr": s["hr"],
                                              "alpha": {k: round(v, 4) for k, v in s["alpha"].items()},
                                              "n_train": s["n_train"], "default": s["default"]}
                                          for d, s in sorted(sel_obj.cache.items())}
    report["calibration_fits"] = fits
    report["nba_panel"] = {"legs_with_features": len(rows), "test_legs_tight": len(test),
                           "test_dates": [dates[0], dates[-1], len(dates)], "holdout_from": half}
    bands = {}
    for name, cond in [("all_0.60_0.985", lambda r: True),
                       ("mid_0.85+", lambda r: r["mid"] >= 0.85),
                       ("mid_0.90+", lambda r: r["mid"] >= 0.90),
                       ("mid_0.90+_yes", lambda r: r["mid"] >= 0.90 and r["side"] == "yes"),
                       ("mid_0.90+_no", lambda r: r["mid"] >= 0.90 and r["side"] == "no"),
                       ("mid_0.85+_holdout", lambda r: r["mid"] >= 0.85 and r["d"] >= half)]:
        bands[name] = score_block([r for r in test if cond(r)])
    report["nba_scores"] = bands
    report["nba_calibration_mid_0.85+"] = {
        k: calib_table([r for r in test if r["mid"] >= 0.85] if k != "p_model_raw" else
                       [dict(r, p_model_raw=r["f"]["p_model_raw"]) for r in test if r["mid"] >= 0.85], k)
        for k in ("mid", "p_cal", "p_blend", "p_model_raw")}
    # MODEL_DISSENT threshold: chosen on first-half dates, applied to holdout
    hi = [r for r in test if r["mid"] >= 0.85]
    first = [r for r in hi if r["d"] < half]
    best = None
    grid = {}
    for dlt in DISSENT_GRID:
        fl = [r for r in first if r["p_cal"] <= r["mid"] - dlt]
        if len(fl) < 30:
            grid[dlt] = {"n": len(fl)}
            continue
        e = clustered(fl, lambda r: r["y"] - r["mid"])
        z = e["mean"] / e["se"] if e["se"] else 0
        grid[dlt] = {"n": len(fl), "hit_minus_mid": e["mean"], "se": e["se"], "z": z}
        if best is None or z < grid[best]["z"]:
            best = dlt
    best = best if best is not None else 0.08
    report["dissent_grid_first_half"] = grid
    report["dissent_chosen"] = best
    for r in rows:
        r["flags"] = flags_for(r, best)
    sec = [r for r in hi if r["d"] >= half]
    report["flags_holdout_mid_0.85+"] = {n: summarize_flag(sec, n) for n in
                                         ("MODEL_DISSENT", "ROTATION_CROWDED", "MINUTES_DROP", "MINUTES_SURGE")}
    report["flags_all_test_mid_0.85+"] = {n: summarize_flag(hi, n) for n in
                                          ("MODEL_DISSENT", "ROTATION_CROWDED", "MINUTES_DROP", "MINUTES_SURGE")}
    # flag as veto on the 90%+ ticket universe: hit rate of what remains
    for band in (0.90,):
        u = [r for r in sec if r["mid"] >= band]
        kept = [r for r in u if "MODEL_DISSENT" not in r["flags"]]
        report["veto_effect_holdout_mid_%.2f+" % band] = {
            "all": {"n": len(u), "hit": sum(r["y"] for r in u) / max(1, len(u)),
                    "mid": sum(r["mid"] for r in u) / max(1, len(u))},
            "kept": {"n": len(kept), "hit": sum(r["y"] for r in kept) / max(1, len(kept)),
                     "mid": sum(r["mid"] for r in kept) / max(1, len(kept))}}
    write_jsonl(os.path.join(OUT, "nba_leg_panel_features.jsonl"),
                [{k: v for k, v in r.items()} for r in rows])
    return hist, sel_obj, fits, best


# ------------------------------------------------------------------- Dabble backtest
DABBLE_TOK = {"points": ["p"], "rebounds": ["r"], "assists": ["a"], "threes": ["t"],
              "3pm": ["t"], "pts": ["p"], "rebs": ["r"], "asts": ["a"]}


def dabble_stat(stat):
    toks = re.split(r"[^a-z0-9]+", stat.lower())
    out = []
    for t in toks:
        if not t:
            continue
        if t in DABBLE_TOK:
            out += DABBLE_TOK[t]
        elif t in ("pra",):
            out += ["p", "r", "a"]
        elif t in ("and", "plus", "made", "pointers", "three", "3"):
            continue
        else:
            return None
    if not out:
        return None
    if sorted(out) == ["a", "p", "r"]:
        return "pra"
    return out[0] if len(out) == 1 else None


def dabble_backtest(hist, sel_obj, report):
    rows = []
    skipped = defaultdict(int)
    for r in read_jsonl(DABBLE):
        if r.get("lg") != "nba" or r.get("period") != "full_game" or r.get("hit") is None:
            skipped["not_nba_full_game"] += 1
            continue
        stat = dabble_stat(r["stat"])
        if stat is None:
            skipped["stat_" + r["stat"]] += 1
            continue
        d = r["date"]
        sel = sel_obj.choose(d)
        side = "more" if r["side"] == "more" else "less"
        k = int(math.floor(r["line"])) + 1          # More wins on value > line (x.5 lines)
        if abs(r["line"] - math.floor(r["line"]) - 0.5) > 1e-6:
            skipped["integer_line"] += 1
            continue
        f = leg_features(hist, sel, name_key(r["player"]), stat, k, side, d)
        if f is None:
            skipped["short_history"] += 1
            continue
        rows.append({"d": d, "slip": r["slip"], "player": r["player"], "stat": stat,
                     "line": r["line"], "side": side, "y": int(r["hit"]),
                     "pm": r.get("pm"), "p_model_raw": f["p_model_raw"], "f": f})
    rows.sort(key=lambda x: x["d"])
    # walk-forward Platt for Dabble on earlier Dabble dates only
    dates = sorted({r["d"] for r in rows})
    for D in dates:
        tr = [r for r in rows if r["d"] < D]
        if len(tr) < 60:
            r_cal = None
        else:
            r_cal = fit_platt([logit(r["p_model_raw"]) for r in tr], [r["y"] for r in tr], ridge=5.0)
        for r in rows:
            if r["d"] == D:
                r["p_cal"] = sigmoid(r_cal[0] + r_cal[1] * logit(r["p_model_raw"])) if r_cal else None
    test = [r for r in rows if r.get("p_cal") is not None and r.get("pm") is not None]
    out = {"legs_scored": len(rows), "skipped": dict(skipped), "test_legs": len(test)}
    if test:
        for key in ("pm", "p_model_raw", "p_cal"):
            out["brier_" + key] = sum(brier(r[key], r["y"]) for r in test) / len(test)
            out["mean_" + key] = sum(r[key] for r in test) / len(test)
        out["hit"] = sum(r["y"] for r in test) / len(test)
        out["dbrier_p_cal_vs_manifest"] = clustered(test, lambda r: brier(r["p_cal"], r["y"]) - brier(r["pm"], r["y"]))
        # Accuracy of the legs the shadow model would keep (p_cal >= 0.60) vs dropped
        keep = [r for r in test if r["p_cal"] >= 0.60]
        drop = [r for r in test if r["p_cal"] < 0.60]
        out["keep_p_cal_0.60"] = {"n": len(keep), "hit": sum(r["y"] for r in keep) / max(1, len(keep))}
        out["drop_p_cal_0.60"] = {"n": len(drop), "hit": sum(r["y"] for r in drop) / max(1, len(drop))}
        # Dabble 16: per slip, would replacing the 4 lowest-p_cal legs have helped? We can
        # only score legs that were played, so report the hit rate of the bottom-4 legs.
        by = defaultdict(list)
        for r in test:
            by[r["slip"]].append(r)
        bot = []
        top = []
        for s, rs in by.items():
            if len(rs) >= 8:
                rs = sorted(rs, key=lambda r: r["p_cal"])
                bot += rs[:4]
                top += rs[4:]
        out["slip_bottom4_by_p_cal"] = {"n": len(bot), "hit": sum(r["y"] for r in bot) / max(1, len(bot))}
        out["slip_rest"] = {"n": len(top), "hit": sum(r["y"] for r in top) / max(1, len(top))}
    report["dabble"] = out
    write_jsonl(os.path.join(OUT, "dabble_leg_features.jsonl"), rows)


# ------------------------------------------------------------- F4 NHL starter model
NHL_FEATS = ("b2b2", "n1prev", "b2b2_x_n1prev", "n1share", "home", "rest1", "rest3p")
# NOTE: tg.jsonl also carries `stprev` (did THIS game's starter start the previous game)
# and starter-specific fields (st_*, qst). They are functions of the realised starter and
# leak the label: an earlier draft that used stprev scored Brier 0.05. Never use them.


def nhl_x(r):
    b2 = 1.0 if r.get("b2b2") else 0.0
    n1p = 1.0 if r.get("n1prev") else 0.0
    rest = r.get("rest")
    return [1.0, b2, n1p, b2 * n1p, float(r["n1share"]), 1.0 if r.get("hr") == "H" else 0.0,
            1.0 if rest == 1 else 0.0, 1.0 if (rest or 0) >= 3 else 0.0]


def fit_logit(X, y, ridge=1.0, iters=30):
    p_ = len(X[0])
    w = [0.0] * p_
    for _ in range(iters):
        g = [-ridge * wi for wi in w]
        g[0] += ridge * w[0]                     # no ridge on the intercept
        H = [[0.0] * p_ for _ in range(p_)]
        for j in range(1, p_):
            H[j][j] = ridge
        for x, t in zip(X, y):
            z = sum(a * b for a, b in zip(w, x))
            pr = sigmoid(z)
            q = pr * (1 - pr)
            for j in range(p_):
                g[j] += (t - pr) * x[j]
                xj = q * x[j]
                if xj:
                    for k in range(p_):
                        H[j][k] += xj * x[k]
        step = solve(H, g)
        w = [a + b for a, b in zip(w, step)]
        if max(abs(s) for s in step) < 1e-8:
            break
    return w


def solve(A, b):
    n = len(b)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for c in range(n):
        piv = max(range(c, n), key=lambda r: abs(M[r][c]))
        M[c], M[piv] = M[piv], M[c]
        if abs(M[c][c]) < 1e-12:
            continue
        for r in range(n):
            if r != c:
                f = M[r][c] / M[c][c]
                for k in range(c, n + 1):
                    M[r][k] -= f * M[c][k]
    return [M[i][n] / M[i][i] if abs(M[i][i]) > 1e-12 else 0.0 for i in range(n)]


def nhl_backtest(report, refit_days=7):
    rows = [r for r in read_jsonl(NHL_TG) if r.get("n1id") and r.get("n1share") is not None]
    for r in rows:
        r["y"] = 1 if r["st"] == r["n1id"] else 0
        r["x"] = nhl_x(r)
    rows.sort(key=lambda r: r["d"])
    dates = sorted({r["d"] for r in rows})
    w = None
    last_fit = None
    for D in dates:
        if last_fit is None or (dt.date.fromisoformat(D) - dt.date.fromisoformat(last_fit)).days >= refit_days:
            tr = [r for r in rows if r["d"] < D]
            if len(tr) >= 300:
                w = fit_logit([r["x"] for r in tr], [r["y"] for r in tr])
                last_fit = D
        for r in rows:
            if r["d"] == D:
                r["p"] = sigmoid(sum(a * b for a, b in zip(w, r["x"]))) if w else None
    out = {}
    for s in sorted({r["s"] for r in rows}):
        rs = [r for r in rows if r["s"] == s and r.get("p") is not None]
        if not rs:
            continue
        base = sum(r["y"] for r in rs) / len(rs)
        out[str(s)] = {"n": len(rs), "brier_model": sum(brier(r["p"], r["y"]) for r in rs) / len(rs),
                       "brier_season_base": sum(brier(base, r["y"]) for r in rs) / len(rs),
                       "start_rate": base}
    report["nhl_starter_wf"] = out
    report["nhl_starter_weights_last"] = dict(zip(("intercept",) + NHL_FEATS, w or []))
    # downstream: own goals against 5+, and game totals 10+ / 9+ by flag
    ok = [r for r in rows if r.get("p") is not None]
    for r in ok:
        r["flag"] = ("GOALIE_LIKELY_BACKUP" if r["p"] < NHL_BACKUP_P else
                     "GOALIE_START_UNCERTAIN" if r["p"] < NHL_UNSURE_P[1] else None)
    tab = {}
    for f in ("GOALIE_LIKELY_BACKUP", "GOALIE_START_UNCERTAIN", None):
        rs = [r for r in ok if r["flag"] == f]
        if rs:
            tab[str(f)] = {"n": len(rs), "ga5+": sum(1 for r in rs if (r.get("gga") or 0) >= 5) / len(rs),
                           "tot10+": sum(1 for r in rs if (r.get("tot") or 0) >= 10) / len(rs),
                           "tot9+": sum(1 for r in rs if (r.get("tot") or 0) >= 9) / len(rs),
                           "starts_n1": sum(r["y"] for r in rs) / len(rs)}
    report["nhl_flag_outcomes_team_games"] = tab
    # game-level: NO Over 9.5 (total <= 9) by number of flagged sides
    by = defaultdict(list)
    for r in ok:
        by[r["gid"]].append(r)
    gtab = defaultdict(lambda: [0, 0])
    for g, rs in by.items():
        if len(rs) != 2:
            continue
        nb = sum(1 for r in rs if r["flag"] == "GOALIE_LIKELY_BACKUP")
        gtab[nb][0] += 1
        gtab[nb][1] += 1 if (rs[0].get("tot") or 0) <= 9 else 0
    report["nhl_no_over_9.5_by_backup_sides"] = {str(k): {"games": v[0], "hit_no_over_9.5": v[1] / v[0]}
                                                 for k, v in sorted(gtab.items())}
    write_jsonl(os.path.join(OUT, "nhl_goalie_wf.jsonl"),
                [{"schema": SCHEMA_GOALIE, "shadow_only": True, "gid": r["gid"], "d": r["d"],
                  "team": r["t"], "opp": r["o"], "n1_goalie_id": r["n1id"], "p_n1_starts": r["p"],
                  "flag": r["flag"], "y_n1_started": r["y"], "gga": r.get("gga"), "tot": r.get("tot")}
                 for r in ok])
    return w


# --------------------------------------------------------------------- shadow (pool)
def series_stat(series):
    s = series.upper().replace("PROT", "")
    for tok, st in SERIES_STAT:
        if s.endswith(tok):
            return st
    return None


def shadow_from_pool(pool_path, hist, sel, fit, dissent, out_path):
    pool = json.load(open(pool_path))
    legs = pool.get("legs", pool) if isinstance(pool, dict) else pool
    built = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out = []
    counts = defaultdict(int)
    for L in legs:
        if not isinstance(L, dict) or (L.get("sport") or "").upper() != "NBA":
            counts["not_nba"] += 1
            continue
        stat = series_stat(L.get("series") or "")
        if stat is None or L.get("rung") is None or not L.get("player"):
            counts["not_player_prop"] += 1
            continue
        start = parse_utc(L["start_utc"]) if L.get("start_utc") else None
        if start is None:
            counts["no_start"] += 1
            continue
        d = slate_date(start)
        side = L.get("side", "yes")
        thr = int(round(float(L["rung"])))
        f = leg_features(hist, sel, name_key(L["player"]), stat, thr, side, d)
        ask, bid = L.get("side_ask"), L.get("side_bid")
        mid = (ask + bid) / 2 if ask is not None and bid is not None else None
        is_prot = bool(L.get("protected")) or "PROT" in (L.get("series") or "")
        rec = {"schema": SCHEMA_LEG, "shadow_only": True, "built_at": built, "venue": "kalshi",
               "sport": "nba", "slate_date": d, "leg_id": L["ticker"] + ":" + side,
               "ticker": L["ticker"], "side": side, "stat": stat, "threshold": thr,
               "player": L["player"], "player_key": name_key(L["player"]),
               "game_key": L.get("game_key"), "start_utc": start.isoformat(),
               "phase_at_build": L.get("phase"), "is_prot": is_prot,
               "prot_required": side == "yes", "prot_ok": (side != "yes") or is_prot,
               "ask": ask, "bid": bid, "mid": mid,
               "width": (ask - bid) if mid is not None else None,
               "quote_ok": mid is not None and (ask - bid) < TIGHT_WIDTH,
               "production_model_p": L.get("model_p"),
               "feat": None, "p_cal": None, "p_blend": None, "flags": [],
               "consumers": {"parlay_builder": "log_only", "dabble16": "log_only",
                             "prebet_audit": "log_only"},
               "promotion_state": "shadow", "y": None, "graded_at": None}
        if f is None:
            rec["flags"].append("NO_HISTORY")
            counts["no_history"] += 1
        else:
            rec["feat"] = f
            if fit:
                pc = sigmoid(fit["a"] + fit["b"] * logit(f["p_model_raw"]))
                rec["p_cal"] = pc
                if mid is not None:
                    rec["p_blend"] = sigmoid(logit(mid) + fit["beta"] * (logit(pc) - logit(mid)))
                    if pc <= mid - dissent:
                        rec["flags"].append("MODEL_DISSENT")
            if side == "yes" and f["proj_min"] < f["proj_min_flat"] - MINUTES_DROP:
                rec["flags"].append("MINUTES_DROP")
            if side == "no" and f["proj_min"] > f["proj_min_flat"] + MINUTES_DROP:
                rec["flags"].append("MINUTES_SURGE")
            counts["scored"] += 1
        if not rec["prot_ok"]:
            rec["flags"].append("PROT_REQUIRED_MISSING")
        if mid is not None and not rec["quote_ok"]:
            rec["flags"].append("WIDE_QUOTE")
        out.append(rec)
    write_jsonl(out_path, out)
    return dict(counts), len(out)


# ------------------------------------------------------------------------- schema
LEG_REQUIRED = {"schema": str, "shadow_only": bool, "venue": str, "sport": str,
                "leg_id": str, "side": str, "stat": str, "threshold": int,
                "player_key": str, "is_prot": bool, "prot_required": bool, "prot_ok": bool,
                "flags": list, "consumers": dict, "promotion_state": str}
ALLOWED_FLAGS = {"MODEL_DISSENT", "ROTATION_CROWDED", "MINUTES_DROP", "MINUTES_SURGE",
                 "NO_HISTORY", "PROT_REQUIRED_MISSING", "WIDE_QUOTE"}
CORE_SPORTS = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}


def validate_leg(rec):
    errs = []
    for k, t in LEG_REQUIRED.items():
        if k not in rec:
            errs.append("missing " + k)
        elif not isinstance(rec[k], t):
            errs.append("type " + k)
    if rec.get("schema") != SCHEMA_LEG:
        errs.append("schema")
    if rec.get("shadow_only") is not True:
        errs.append("shadow_only must be true")
    if rec.get("sport") not in CORE_SPORTS:
        errs.append("sport outside core six")
    for f in rec.get("flags", []):
        if f not in ALLOWED_FLAGS:
            errs.append("unknown flag " + f)
    for c, v in rec.get("consumers", {}).items():
        if v not in ("log_only", "veto", "rank"):
            errs.append("consumer mode " + c)
    if rec.get("promotion_state") == "shadow" and any(v != "log_only" for v in rec.get("consumers", {}).values()):
        errs.append("shadow record cannot drive a consumer")
    for k in ("p_cal", "p_blend", "mid"):
        v = rec.get(k)
        if v is not None and not (0 <= v <= 1):
            errs.append("range " + k)
    return errs


# ---------------------------------------------------------------------- unit tests
class T(unittest.TestCase):
    def test_name_key(self):
        self.assertEqual(name_key("Jaren Jackson Jr."), "jarenjackson")
        self.assertEqual(name_key("jaren jackson jr."), "jarenjackson")
        self.assertEqual(name_key("Trey Murphy III"), "treymurphy")
        self.assertEqual(name_key("De'Aaron Fox"), "deaaronfox")

    def test_slate_date(self):
        self.assertEqual(slate_date(parse_utc("2026-12-27T03:00Z")), "2026-12-26")
        self.assertEqual(slate_date(parse_utc("2026-12-03T19:00:00-08:00")), "2026-12-03")

    def test_nb2_poisson_limit(self):
        # P(X>=1) for Poisson(2) = 1 - e^-2
        self.assertAlmostEqual(nb2_sf(1, 2.0, 0.0), 1 - math.exp(-2), places=9)
        self.assertAlmostEqual(nb2_sf(1, 2.0, 1e-9), 1 - math.exp(-2), places=6)
        self.assertEqual(nb2_sf(0, 5.0, 0.2), 1.0)

    def test_nb2_geometric(self):
        # alpha=1 -> geometric with p = 1/(1+mu); P(X>=k) = (mu/(1+mu))^k
        for k in (1, 3, 7):
            self.assertAlmostEqual(nb2_sf(k, 3.0, 1.0), (3 / 4) ** k, places=9)

    def test_nb2_monotone(self):
        ps = [nb2_sf(k, 20.0, 0.2) for k in range(5, 40)]
        self.assertTrue(all(a >= b for a, b in zip(ps, ps[1:])))

    def test_split_projection(self):
        prior = [{"min": 30, "pts": 30, "reb": 6, "ast": 3, "tpm": 3},
                 {"min": 20, "pts": 10, "reb": 4, "ast": 2, "tpm": 1}]
        pj = split_projection(prior, 1, 1e9)
        # minutes HL 1: weights 1, 0.5 -> (30 + 10)/1.5
        self.assertAlmostEqual(pj["min"], 40 / 1.5)
        # flat rate: 40 pts / 50 min
        self.assertAlmostEqual(pj["rate"]["p"], 0.8)
        self.assertAlmostEqual(mean_for("pra", pj), pj["min"] * (40 + 10 + 5) / 50)

    def test_mom_alpha(self):
        self.assertAlmostEqual(mom_alpha([(10, 10), (10, 10)]), ALPHA_FLOOR)
        a = mom_alpha([(10, 0), (10, 20)])          # var 100 -> (100-10)/100
        self.assertAlmostEqual(a, 0.9)

    def test_platt_recovers(self):
        xs, ys = [], []
        for i in range(-30, 31):
            x = i / 10
            p = sigmoid(0.5 + 0.7 * x)
            for j in range(40):
                xs.append(x)
                ys.append(1 if (j + 0.5) / 40 < p else 0)
        a, b = fit_platt(xs, ys, ridge=0.0)
        self.assertAlmostEqual(a, 0.5, delta=0.05)
        self.assertAlmostEqual(b, 0.7, delta=0.05)

    def test_tilt_zero_when_no_info(self):
        base = [logit(0.9)] * 100
        diff = [0.3 if i % 2 else -0.3 for i in range(100)]
        ys = [0 if i % 20 in (0, 1) else 1 for i in range(100)]  # 90% hits, balanced across diff
        self.assertAlmostEqual(fit_tilt(base, diff, ys), 0.0, delta=0.05)

    def test_clustered(self):
        rows = [{"d": "a", "v": 1}, {"d": "a", "v": 1}, {"d": "b", "v": 0}, {"d": "b", "v": 0}]
        c = clustered(rows, lambda r: r["v"])
        self.assertAlmostEqual(c["mean"], 0.5)
        self.assertAlmostEqual(c["se"], math.sqrt((1 + 1) * 2 / 1) / 4)

    def test_dabble_stat(self):
        self.assertEqual(dabble_stat("points"), "p")
        self.assertEqual(dabble_stat("threes"), "t")
        self.assertEqual(dabble_stat("points + rebounds + assists"), "pra")
        self.assertIsNone(dabble_stat("points + rebounds"))
        self.assertIsNone(dabble_stat("steals"))

    def test_series_stat(self):
        self.assertEqual(series_stat("KXNBAPRAPROT"), "pra")
        self.assertEqual(series_stat("KXNBA3PT"), "t")
        self.assertEqual(series_stat("KXNBAPTSPROT"), "p")
        self.assertIsNone(series_stat("KXNHLGOAL"))

    def test_leg_features_no_lookahead(self):
        g = lambda d, m, p: {"g": d, "utc": None, "d": d, "tm": "X", "min": m, "pts": p,
                             "reb": 0, "ast": 0, "tpm": 0}
        hist = {"a": [g("2026-12-0%d" % i, 30, 20) for i in range(1, 7)] + [g("2026-12-07", 30, 99)]}
        sel = {"hm": 3, "hr": {s: 40 for s in STATS}, "alpha": {s: 0.1 for s in STATS}, "alpha_pra": 0.1}
        f = leg_features(hist, sel, "a", "p", 25, "yes", "2026-12-07")
        self.assertAlmostEqual(f["mu"], 20.0)          # the 99-point game is not seen
        self.assertEqual(f["box_through"], "2026-12-06")
        self.assertIsNone(leg_features(hist, sel, "a", "p", 25, "yes", "2026-12-05"))  # 4 prior < 5

    def test_budget_clip(self):
        g = lambda d: {"g": d, "utc": None, "d": d, "tm": "X", "min": 30, "pts": 15, "reb": 0, "ast": 0, "tpm": 0}
        hist = {"a": [g("2026-12-0%d" % i) for i in range(1, 7)]}
        sel = {"hm": 3, "hr": {s: 40 for s in STATS}, "alpha": {s: 0.1 for s in STATS}, "alpha_pra": 0.1}
        f = leg_features(hist, sel, "a", "p", 15, "yes", "2026-12-07", team_c=0.5)
        self.assertAlmostEqual(f["proj_min_budget"], 30 * BUDGET_CLIP[0])

    def test_schema(self):
        rec = {"schema": SCHEMA_LEG, "shadow_only": True, "venue": "kalshi", "sport": "nba",
               "leg_id": "X:yes", "side": "yes", "stat": "p", "threshold": 20, "player_key": "a",
               "is_prot": True, "prot_required": True, "prot_ok": True, "flags": ["MODEL_DISSENT"],
               "consumers": {"parlay_builder": "log_only", "dabble16": "log_only", "prebet_audit": "log_only"},
               "promotion_state": "shadow", "p_cal": 0.9, "mid": 0.95}
        self.assertEqual(validate_leg(rec), [])
        bad = dict(rec, sport="soccer", consumers={"parlay_builder": "veto"}, flags=["X"])
        errs = validate_leg(bad)
        self.assertIn("sport outside core six", errs)
        self.assertIn("shadow record cannot drive a consumer", errs)
        self.assertIn("unknown flag X", errs)

    def test_nhl_logit_fit(self):
        X, y = [], []
        for i in range(400):
            b2 = i % 2
            X.append([1.0, float(b2)])
            y.append(1 if (i % 10) < (8 if not b2 else 2) else 0)
        w = fit_logit(X, y, ridge=0.0)
        self.assertAlmostEqual(sigmoid(w[0]), 0.8, delta=0.01)
        self.assertAlmostEqual(sigmoid(w[0] + w[1]), 0.2, delta=0.01)


# ---------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["selftest", "backtest", "shadow"])
    ap.add_argument("--pool", default=None)
    ap.add_argument("--skip-dabble", action="store_true")
    a = ap.parse_args()
    if a.cmd == "selftest":
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(T)
        res = unittest.TextTestRunner(verbosity=2).run(suite)
        sys.exit(0 if res.wasSuccessful() else 1)
    report = {"schema": SCHEMA_RUN, "built_at": dt.datetime.now(dt.timezone.utc).isoformat(),
              "inputs": {"box": BOX, "fc": FC, "legs": LEGS, "dabble": DABBLE, "nhl": NHL_TG}}
    hist, sel_obj, fits, dissent = nba_backtest(report)
    if not a.skip_dabble:
        dabble_backtest(hist, sel_obj, report)
    nhl_backtest(report)
    if a.cmd == "shadow" and a.pool:
        last = max(fits) if fits else None
        # For a new slate the half-lives, dispersion and calibration come from every
        # graded date strictly before it (latest fold + its own date as training).
        sel_next = sel_obj.choose("9999-12-31")
        counts, n = shadow_from_pool(a.pool, hist, sel_next, fits.get(last), dissent,
                                     os.path.join(OUT, "shadow_legs_pool.jsonl"))
        bad = [validate_leg(json.loads(l)) for l in open(os.path.join(OUT, "shadow_legs_pool.jsonl"))]
        report["shadow"] = {"pool": a.pool, "counts": counts, "records": n,
                            "schema_errors": sum(1 for b in bad if b),
                            "calibration_fit_used": last, "selector": {k: v for k, v in sel_next.items()}}
    with open(os.path.join(OUT, "run_report.json"), "w") as f:
        json.dump(report, f, indent=1, default=str)
    print(json.dumps({k: report[k] for k in report if k not in ("half_life_choice_by_date", "calibration_fits")},
                     indent=1, default=str))


if __name__ == "__main__":
    main()
