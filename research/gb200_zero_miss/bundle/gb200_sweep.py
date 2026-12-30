#!/usr/bin/env python3
"""GB-200 zero-miss research sweep (research only).

One job = one (theme, sport, wave). Sports are never pooled. Inputs are derived research extracts
(no .db files). Holdout (slates >= 2026-12-28) is excluded from every input at extract time.
Walk-forward: discovery split -> confirmation split (later dates). Every evaluated cell is written to a
multiple-testing ledger; a cell is a CANDIDATE only if it passes discovery AND confirmation with a
game/date-clustered test and survives Benjamini-Hochberg within the job.

Themes:
  T1 near-lock legs (hist multi-season + real Kalshi legs + Kalshi 85-95 universe)
  T2 legs-vs-payout frontier for P(zero misses)
  T3 correlated same-game / same-player combos
  T4 live near-lock from game state
  T5 inefficient sub-markets
  T6 minutes/role, rest, back-to-back, blowout
  T7 per-sport calibration upgrades
"""
import argparse, gzip, itertools, json, math, os, sys, time
from pathlib import Path
import numpy as np
import pandas as pd

T0 = time.time()
HERE = Path(os.environ.get("AGENT37_INPUT_DIR") or Path(__file__).resolve().parent)
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR") or os.environ.get("GB200_OUT") or (HERE / "outputs"))
INP = next((p for p in [HERE / "inputs", HERE.parent / "inputs", HERE] if (p / "fs_parlay_legs.parquet").exists()), HERE)
HOLDOUT_START = "2026-12-28"


def wilson_low(k, n, z=1.96):
    if n == 0:
        return float("nan")
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - m) / d


def binom_sf(k, n, p):
    """P(X >= k) for X~Bin(n,p), normal approx with continuity correction for large n."""
    if n == 0:
        return 1.0
    if n <= 2000:
        from scipy.stats import binom
        return float(binom.sf(k - 1, n, p))
    mu = n * p
    sd = math.sqrt(max(n * p * (1 - p), 1e-12))
    z = (k - 0.5 - mu) / sd
    return 0.5 * math.erfc(z / math.sqrt(2))


def bh(pvals, q=0.10):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    if n == 0:
        return np.array([], dtype=bool)
    order = np.argsort(p)
    thresh = q * (np.arange(1, n + 1) / n)
    passed = p[order] <= thresh
    k = np.max(np.where(passed)[0]) + 1 if passed.any() else 0
    out = np.zeros(n, dtype=bool)
    out[order[:k]] = True
    return out


def cluster_boot_diff(df, val_col, ref_col, cluster, B, rng):
    """Bootstrap mean(val - ref) resampling clusters."""
    g = df.groupby(cluster).agg(s=(val_col, "sum"), r=(ref_col, "sum"), n=(val_col, "size"))
    s, r, n = g.s.values.astype(float), g.r.values.astype(float), g.n.values.astype(float)
    m = len(g)
    if m < 3:
        return float("nan"), float("nan"), 1.0
    idx = rng.integers(0, m, size=(B, m))
    bs = (s[idx].sum(1) - r[idx].sum(1)) / np.maximum(n[idx].sum(1), 1)
    point = (s.sum() - r.sum()) / max(n.sum(), 1)
    lo = float(np.quantile(bs, 0.025))
    p_le0 = float((bs <= 0).mean())
    return float(point), lo, p_le0


# ----------------------------------------------------------------------------- data loaders
SPORT_REAL = {"NBA": "nba", "NHL": "nhl", "NCAAB": "cbb", "NFL": "nfl", "NCAAF": "ncaaf"}


def load_hist(sport):
    df = pd.read_parquet(INP / "fs_parlay_legs.parquet")
    df = df[df.sport == sport].copy()
    if df.empty:
        return df
    df["game"] = df.gid.astype(str)
    df["price"] = df.ask.astype(float)
    df["hit"] = df.hit.astype(int)
    seasons = sorted(df.season.unique())
    df["split"] = np.where(df.season == seasons[-1], "conf", "disc")
    if len(seasons) == 1:
        cut = df.date.quantile(0.6)
        df["split"] = np.where(df.date <= cut, "disc", "conf")
    df["src"] = "hist"
    return df


def load_real(sport):
    rows = [json.loads(l) for l in open(INP / "real_legs_preholdout.jsonl")]
    df = pd.DataFrame(rows)
    df = df[(df.sport == SPORT_REAL.get(sport, sport.lower())) & (df.result.isin(["hit", "miss"]))].copy()
    if df.empty:
        return df
    df = df[df.slate_date < HOLDOUT_START]
    df["hit"] = (df.result == "hit").astype(int)
    df["price"] = pd.to_numeric(df.ask, errors="coerce")
    df = df[df.price.notna()]
    df["game"] = df.ticker.str.split("-").str[1]
    df["date"] = df.slate_date
    df["mp"] = pd.to_numeric(df.cal_p, errors="coerce")
    df["mp"] = df.mp.fillna(pd.to_numeric(df.model_p, errors="coerce"))
    df["live"] = df.get("placed_in_game", False).fillna(False).astype(bool) if "placed_in_game" in df else False
    df["mtype"] = df.market.astype(str)
    # dedupe distinct legs
    df = df.sort_values("placed").drop_duplicates(["ticker", "side"], keep="first") if "placed" in df else df.drop_duplicates(["ticker", "side"])
    dates = sorted(df.date.unique())
    cut = dates[int(len(dates) * 0.6)] if dates else None
    df["split"] = np.where(df.date < cut, "disc", "conf")
    df["src"] = "real"
    return df


def load_kalshi(sport):
    df = pd.read_csv(INP / "kalshi_legs_85_95.csv.gz")
    df = df[(df.sport == sport) & (df.date < HOLDOUT_START)].copy()
    if df.empty:
        return df
    df["hit"] = df.outcome_hit.astype(int)
    df["price"] = df.ask.astype(float)
    df["game"] = df.game.astype(str)
    df["spread_w"] = (df.ask - df.bid).astype(float)
    dates = sorted(df.date.unique())
    cut = dates[int(len(dates) * 0.6)]
    df["split"] = np.where(df.date < cut, "disc", "conf")
    df["src"] = "kalshi"
    return df


# ----------------------------------------------------------------------------- feature bins
def add_hist_bins(df, sport):
    b = {}
    b["side"] = df.side.astype(str)
    b["market"] = df.market.astype(str)
    p = df.price
    b["pband"] = pd.cut(p, [0, 0.8, 0.85, 0.9, 0.93, 0.95, 0.97, 0.98, 0.99, 1.01], right=False).astype(str)
    ad = df.alt_dist.fillna(0)
    b["altbin"] = pd.cut(ad, [-1e9, 0.01, 1.5, 3.5, 6.5, 1e9]).astype(str)
    if "f_b2b" in df:
        b["b2b"] = df.f_b2b.map({0.0: "no_b2b", 1.0: "b2b"}).fillna("unk")
    if "f_rest_days" in df:
        b["rest"] = pd.cut(df.f_rest_days, [-1, 0, 1, 2, 100]).astype(str)
    if sport == "NBA":
        b["min_mean"] = pd.cut(df.f_min_mean, [0, 20, 25, 30, 34, 60]).astype(str)
        b["min_sd"] = pd.qcut(df.f_min_sd, 3, duplicates="drop").astype(str)
        b["pct_min24"] = pd.cut(df.f_pct_min24, [-0.01, 0.5, 0.8, 1.01]).astype(str)
        b["blowout"] = pd.cut(df.f_blowout, [-0.01, 6, 10, 14, 100]).astype(str)
        b["n_prior"] = pd.cut(df.f_n_prior, [-1, 5, 15, 100]).astype(str)
        b["prior_miss"] = pd.cut(df.f_prior_miss, [-0.01, 0.1, 0.25, 1.01]).astype(str)
    if sport == "NHL":
        b["backup"] = df.f_backup.map({0.0: "starter", 1.0: "backup"}).fillna("unk")
        b["toi"] = pd.qcut(df.f_toi, 3, duplicates="drop").astype(str)
        b["close_ml"] = pd.cut(df.f_close_ml, [0, 0.4, 0.5, 0.6, 1.0]).astype(str)
    if sport == "NFL":
        pos = np.select([df.f_is_qb == 1, df.f_is_rb == 1, df.f_is_wr == 1, df.f_is_te == 1], ["QB", "RB", "WR", "TE"], "other")
        b["pos"] = pd.Series(pos, index=df.index)
        b["abs_spread"] = pd.cut(df.f_abs_spread, [0, 3, 7, 10, 100]).astype(str)
    if sport == "NCAAB":
        b["conf"] = df.f_is_conf.map({0.0: "nonconf", 1.0: "conf"}).fillna("unk")
        b["early"] = df.f_early.map({0.0: "later", 1.0: "early"}).fillna("unk")
        b["neutral"] = df.f_neutral.map({0.0: "home_away", 1.0: "neutral"}).fillna("unk")
    for k, v in b.items():
        df["b_" + k] = v.values
    return df, ["b_" + k for k in b]


def wave_shift(wave):
    return (wave - 1) % 4


# ----------------------------------------------------------------------------- T1 near locks
def theme_T1(sport, wave, rng, B):
    ledger = []
    base_floor = [0.90, 0.93, 0.95, 0.96, 0.97, 0.98][wave_shift(wave) % 6]
    # ---- historical multi-season
    h = load_hist(sport)
    if not h.empty:
        h, bcols = add_hist_bins(h, sport)
        h = h[h.price >= base_floor - 0.05]
        combos = [()] + [(c,) for c in bcols] + [c for c in itertools.combinations([c for c in bcols if c not in ("b_pband",)], 2)]
        for combo in combos:
            keys = ["b_pband"] + list(combo)
            for kv, g in h.groupby(keys, observed=True):
                d, c = g[g.split == "disc"], g[g.split == "conf"]
                row = {"theme": "T1", "src": "hist", "sport": sport, "wave": wave,
                       "cell": "|".join(f"{k[2:]}={v}" for k, v in zip(keys, kv if isinstance(kv, tuple) else (kv,))),
                       "n_disc": len(d), "hit_disc": d.hit.mean() if len(d) else np.nan, "price_disc": d.price.mean() if len(d) else np.nan,
                       "n_conf": len(c), "hit_conf": c.hit.mean() if len(c) else np.nan, "price_conf": c.price.mean() if len(c) else np.nan,
                       "games_conf": c.game.nunique()}
                ok_n = len(d) >= 150 and len(c) >= 80
                row["disc_pass"] = bool(ok_n and row["hit_disc"] >= 0.97 and wilson_low(d.hit.sum(), len(d)) >= 0.95)
                if row["disc_pass"]:
                    pt, lo, p = cluster_boot_diff(c.assign(ref=0.97), "hit", "ref", "game", B, rng)
                    row.update(conf_lo95_vs_97=lo, p_conf=p, conf_wilson_low=wilson_low(c.hit.sum(), len(c)))
                ledger.append(row)
    # ---- real Kalshi ticket legs with model probability
    r = load_real(sport)
    if not r.empty:
        r["gap"] = r.mp - r.price
        for floor in [0.85, 0.90, 0.93, 0.95]:
            for gap in [-1.0, 0.0, 0.02, 0.04]:
                for live in ["all", "pregame", "live"]:
                    x = r[(r.price >= floor)]
                    if gap > -1:
                        x = x[x.gap >= gap]
                    if live == "pregame":
                        x = x[~x.live]
                    elif live == "live":
                        x = x[x.live]
                    for mt, g in list(x.groupby("mtype")) + [("__all__", x)]:
                        d, c = g[g.split == "disc"], g[g.split == "conf"]
                        row = {"theme": "T1", "src": "real", "sport": sport, "wave": wave,
                               "cell": f"mtype={mt}|price>={floor}|model_minus_price>={'any' if gap < -1 else gap}|{live}",
                               "n_disc": len(d), "hit_disc": d.hit.mean() if len(d) else np.nan, "price_disc": d.price.mean() if len(d) else np.nan,
                               "model_disc": d.mp.mean() if len(d) else np.nan,
                               "n_conf": len(c), "hit_conf": c.hit.mean() if len(c) else np.nan, "price_conf": c.price.mean() if len(c) else np.nan,
                               "model_conf": c.mp.mean() if len(c) else np.nan, "games_conf": c.game.nunique()}
                        ok_n = len(d) >= 40 and len(c) >= 25
                        row["disc_pass"] = bool(ok_n and row["hit_disc"] >= max(0.95, row["price_disc"]) and row["hit_disc"] - row["price_disc"] >= 0.0)
                        if row["disc_pass"]:
                            pt, lo, p = cluster_boot_diff(c, "hit", "price", "date", B, rng)
                            row.update(conf_edge=pt, conf_lo95_edge=lo, p_conf=p, conf_wilson_low=wilson_low(c.hit.sum(), len(c)))
                        ledger.append(row)
    # ---- Kalshi 85-95 universe
    k = load_kalshi(sport)
    if not k.empty:
        k["b_band"] = pd.cut(k.price, [0.85, 0.88, 0.91, 0.93, 0.951], right=False).astype(str)
        k["b_time"] = pd.cut(k.quote_minutes_before_start, [-1, 30, 90, 240, 1e9]).astype(str)
        k["b_width"] = pd.cut(k.spread_w, [-0.01, 0.01, 0.02, 0.05, 1]).astype(str)
        dims = ["stat_family", "leg_type", "side", "b_band", "b_time", "b_width"]
        combos = [(c,) for c in dims] + list(itertools.combinations(dims, 2))
        for combo in combos:
            for kv, g in k.groupby(list(combo), observed=True):
                d, c = g[g.split == "disc"], g[g.split == "conf"]
                row = {"theme": "T1", "src": "kalshi85_95", "sport": sport, "wave": wave,
                       "cell": "|".join(f"{kk.replace('b_','')}={v}" for kk, v in zip(combo, kv if isinstance(kv, tuple) else (kv,))),
                       "n_disc": len(d), "hit_disc": d.hit.mean() if len(d) else np.nan, "price_disc": d.price.mean() if len(d) else np.nan,
                       "n_conf": len(c), "hit_conf": c.hit.mean() if len(c) else np.nan, "price_conf": c.price.mean() if len(c) else np.nan,
                       "games_conf": c.game.nunique()}
                ok_n = len(d) >= 100 and len(c) >= 60
                row["disc_pass"] = bool(ok_n and row["hit_disc"] >= 0.95 and row["hit_disc"] - row["price_disc"] >= 0.02)
                if row["disc_pass"]:
                    pt, lo, p = cluster_boot_diff(c, "hit", "price", "date", B, rng)
                    row.update(conf_edge=pt, conf_lo95_edge=lo, p_conf=p, conf_wilson_low=wilson_low(c.hit.sum(), len(c)))
                ledger.append(row)
    return pd.DataFrame(ledger)


# ----------------------------------------------------------------------------- T2 frontier
def build_tickets(pool, k, rank_col):
    """One ticket per slate date: take top-k legs by rank_col, max one leg per game."""
    out = []
    for date, g in pool.groupby("date"):
        g = g.sort_values(rank_col, ascending=False).drop_duplicates("game")
        if len(g) < k:
            continue
        t = g.head(k)
        out.append({"date": date, "k": k, "all_hit": int(t.hit.min() == 1), "misses": int((1 - t.hit).sum()),
                    "payout_indep": float(np.prod(1.0 / t.price.clip(0.01, 0.999))),
                    "p_indep": float(np.prod(t.price.clip(0.01, 0.999))), "n_avail": len(g)})
    return pd.DataFrame(out)


def theme_T2(sport, wave, rng, B):
    ledger = []
    frames = []
    h = load_hist(sport)
    if not h.empty:
        h = h.assign(rank=h.price)
        frames.append(("hist", h))
    r = load_real(sport)
    if not r.empty:
        r = r.assign(rank=r.mp.fillna(r.price))
        frames.append(("real", r[~r.live]))
    kk = load_kalshi(sport)
    if not kk.empty:
        kk = kk.assign(rank=kk.price)
        frames.append(("kalshi85_95", kk))
    floors = [0.80, 0.85, 0.88, 0.90, 0.92, 0.94, 0.95, 0.96, 0.97, 0.98]
    ks = [1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 25, 30, 40, 50, 60, 80]
    shift = wave_shift(wave) * 0.005
    for src, df in frames:
        for floor in floors:
            fl = min(floor + shift, 0.985)
            pool = df[df.price >= fl]
            if pool.empty:
                continue
            for rank_col in (["price", "rank"] if src == "real" else ["price"]):
                for k in ks:
                    t = build_tickets(pool, k, rank_col)
                    if t.empty:
                        continue
                    row = {"theme": "T2", "src": src, "sport": sport, "wave": wave,
                           "cell": f"floor={fl:.3f}|k={k}|rank={rank_col}", "tickets": len(t),
                           "p_zero_miss": t.all_hit.mean(), "p_zero_miss_wilson_low": wilson_low(t.all_hit.sum(), len(t)),
                           "median_misses": t.misses.median(), "median_payout_indep": t.payout_indep.median(),
                           "mean_p_indep": t.p_indep.mean(), "mean_legs_avail": t.n_avail.mean(),
                           "ev_per_dollar_indep_pricing": float((t.all_hit * t.payout_indep).mean() - 1)}
                    row["disc_pass"] = False
                    ledger.append(row)
    return pd.DataFrame(ledger)


# ----------------------------------------------------------------------------- T3 correlation
def theme_T3(sport, wave, rng, B):
    ledger = []
    h = load_hist(sport)
    if h.empty:
        return pd.DataFrame()
    floor = [0.80, 0.85, 0.90, 0.70][wave_shift(wave)]
    h = h[h.price >= floor].copy()
    h["player"] = h.player_key.astype(str)
    pairs = []
    for gid, g in h.groupby("game"):
        if len(g) < 2:
            continue
        g = g.sort_values("price", ascending=False).head(40)
        recs = g[["player", "market", "side", "price", "hit", "split", "date", "season"]].to_dict("records")
        for a, b in itertools.combinations(range(len(recs)), 2):
            x, y = recs[a], recs[b]
            if x["player"] == y["player"] and x["market"] == y["market"]:
                continue  # same contract ladder / opposite sides
            rel = "same_player" if x["player"] == y["player"] else "same_game"
            pairs.append((gid, x["split"], rel, f'{x["market"]}_{x["side"]}', f'{y["market"]}_{y["side"]}',
                          x["side"] == y["side"], x["hit"] * y["hit"], x["hit"], y["hit"], x["price"] * y["price"]))
    if not pairs:
        return pd.DataFrame()
    P = pd.DataFrame(pairs, columns=["game", "split", "rel", "m1", "m2", "same_side", "both", "h1", "h2", "pp"])
    P["mt"] = ["+".join(sorted([a, b])) for a, b in zip(P.m1, P.m2)]
    for (rel, mt, ss), g in list(P.groupby(["rel", "mt", "same_side"])) + [(("all", "__all__", "all"), P)]:
        d, c = g[g.split == "disc"], g[g.split == "conf"]
        def lift(x):
            if len(x) == 0:
                return np.nan, np.nan
            indep = x.h1.mean() * x.h2.mean()
            return x.both.mean() - indep, x.both.mean() - x.pp.mean()
        ld, ed = lift(d)
        lc, ec = lift(c)
        row = {"theme": "T3", "src": "hist", "sport": sport, "wave": wave, "cell": f"floor={floor}|rel={rel}|types={mt}|same_side={ss}",
               "n_disc": len(d), "both_disc": d.both.mean() if len(d) else np.nan, "lift_vs_indep_disc": ld, "edge_vs_price_prod_disc": ed,
               "n_conf": len(c), "both_conf": c.both.mean() if len(c) else np.nan, "lift_vs_indep_conf": lc, "edge_vs_price_prod_conf": ec,
               "games_conf": c.game.nunique()}
        row["disc_pass"] = bool(len(d) >= 200 and len(c) >= 100 and ed > 0.01 and ec == ec)
        if row["disc_pass"]:
            pt, lo, p = cluster_boot_diff(c, "both", "pp", "game", B, rng)
            row.update(conf_edge=pt, conf_lo95_edge=lo, p_conf=p)
        ledger.append(row)
    return pd.DataFrame(ledger)


# ----------------------------------------------------------------------------- T4 live
def theme_T4(sport, wave, rng, B):
    lg = {"NCAAB": "ncaab"}.get(sport, sport.lower())
    lp = INP / "live_states_preholdout.jsonl"
    if lp.exists():
        rows = [json.loads(l) for l in open(lp)]
    else:
        rows = [json.loads(l) for l in gzip.open(INP / "live_states_preholdout.jsonl.gz", "rt")]
    df = pd.DataFrame(rows)
    df = df[df.league == lg].copy()
    if df.empty:
        return pd.DataFrame()
    df = df.sort_values("fetched_at")
    finals = df[df.status == "post"].groupby("event_id").tail(1).set_index("event_id")
    live = df[df.status == "in"].copy()
    live = live[live.event_id.isin(finals.index)]
    if live.empty:
        return pd.DataFrame()
    live["fh"] = live.event_id.map(finals.home_score)
    live["fa"] = live.event_id.map(finals.away_score)
    live = live[live.fh.notna() & live.fa.notna() & (live.fh != live.fa)]
    live["leader_home"] = live.margin_home > 0
    live["leader_won"] = np.where(live.leader_home, live.fh > live.fa, live.fa > live.fh).astype(int)
    live = live[live.margin_home != 0]
    live["lead"] = live.margin_home.abs()
    # one observation per game x state bucket to limit within-game dependence
    dates = sorted(live.date.unique())
    cut = dates[int(len(dates) * 0.6)]
    live["split"] = np.where(live.date < cut, "disc", "conf")
    if lg in ("nhl",):
        sec_edges = [0, 300, 600, 1200, 1800, 2400, 3600]
    elif lg == "nfl":
        sec_edges = [0, 120, 300, 600, 900, 1800, 2700, 3600]
    else:
        sec_edges = [0, 60, 120, 300, 600, 1200, 1800, 2400, 3000]
    lead_edges = [0, 3, 6, 9, 12, 15, 20, 25, 30, 40, 100] if lg != "nhl" else [0, 1, 2, 3, 4, 6]
    if lg == "nfl":
        lead_edges = [0, 3, 7, 10, 14, 17, 21, 28, 100]
    s = wave_shift(wave)
    live["b_sec"] = pd.cut(live.sec_remaining, sec_edges, right=True).astype(str)
    live["b_lead"] = pd.cut(live.lead, [e + (0.0 if s % 2 == 0 else 0.5) for e in lead_edges]).astype(str)
    live["b_period"] = live.period.astype(str)
    obs = live.sort_values("fetched_at").drop_duplicates(["event_id", "b_sec", "b_lead"])
    ledger = []
    for keys in [["b_sec", "b_lead"], ["b_period", "b_lead"], ["b_sec"]]:
        for kv, g in obs.groupby(keys, observed=True):
            d, c = g[g.split == "disc"], g[g.split == "conf"]
            row = {"theme": "T4", "src": "live_state", "sport": sport, "wave": wave,
                   "cell": "|".join(f"{k[2:]}={v}" for k, v in zip(keys, kv if isinstance(kv, tuple) else (kv,))),
                   "n_disc": len(d), "hit_disc": d.leader_won.mean() if len(d) else np.nan,
                   "n_conf": len(c), "hit_conf": c.leader_won.mean() if len(c) else np.nan, "games_conf": c.event_id.nunique(),
                   "espn_wp_leader_conf": float(np.where(c.leader_home, c.espn_wp_home, 1 - c.espn_wp_home).astype(float).mean()) if len(c) and c.espn_wp_home.notna().any() else np.nan}
            row["disc_pass"] = bool(len(d) >= 25 and len(c) >= 15 and row["hit_disc"] >= 0.97)
            if row["disc_pass"]:
                row["p_conf"] = binom_sf(int(c.leader_won.sum()), len(c), 0.95)
                row["conf_wilson_low"] = wilson_low(c.leader_won.sum(), len(c))
            ledger.append(row)
    return pd.DataFrame(ledger)


# ----------------------------------------------------------------------------- T5 submarkets
def theme_T5(sport, wave, rng, B):
    ledger = []
    k = load_kalshi(sport)
    if not k.empty:
        k["b_band"] = pd.cut(k.price, [0.85, 0.88, 0.91, 0.93, 0.951], right=False).astype(str)
        k["b_time"] = pd.cut(k.quote_minutes_before_start, [-1, 15, 60, 180, 720, 1e9]).astype(str)
        k["b_width"] = pd.cut(k.spread_w, [-0.01, 0.01, 0.02, 0.04, 1]).astype(str)
        k["month"] = k.date.str[:7]
        dims = ["leg_type", "stat_family", "side", "b_band", "b_time", "b_width", "month"]
        combos = [(a,) for a in dims] + list(itertools.combinations(dims, 2)) + list(itertools.combinations(["stat_family", "side", "b_band", "b_time"], 3))
        for combo in combos:
            for kv, g in k.groupby(list(combo), observed=True):
                d, c = g[g.split == "disc"], g[g.split == "conf"]
                row = {"theme": "T5", "src": "kalshi85_95", "sport": sport, "wave": wave,
                       "cell": "|".join(f"{kk.replace('b_','')}={v}" for kk, v in zip(combo, kv if isinstance(kv, tuple) else (kv,))),
                       "n_disc": len(d), "hit_disc": d.hit.mean() if len(d) else np.nan, "price_disc": d.price.mean() if len(d) else np.nan,
                       "n_conf": len(c), "hit_conf": c.hit.mean() if len(c) else np.nan, "price_conf": c.price.mean() if len(c) else np.nan,
                       "games_conf": c.game.nunique()}
                row["disc_pass"] = bool(len(d) >= 80 and len(c) >= 50 and (row["hit_disc"] - row["price_disc"]) >= 0.015)
                if row["disc_pass"]:
                    pt, lo, p = cluster_boot_diff(c, "hit", "price", "date", B, rng)
                    row.update(conf_edge=pt, conf_lo95_edge=lo, p_conf=p)
                ledger.append(row)
    r = load_real(sport)
    if not r.empty:
        r["prot"] = r.get("protected", pd.Series(index=r.index, dtype=object)).map({True: "prot", False: "unprot"}).fillna("unk") if "protected" in r else "unk"
        r["b_lead"] = pd.cut(pd.to_numeric(r.lead_h, errors="coerce"), [-1, 1, 3, 8, 24, 1e9]).astype(str) if "lead_h" in r else "unk"
        r["live_s"] = np.where(r.live, "live", "pregame")
        for combo in itertools.combinations(["market", "side", "prot", "b_lead", "live_s"], 2):
            for kv, g in r.groupby(list(combo), observed=True):
                d, c = g[g.split == "disc"], g[g.split == "conf"]
                row = {"theme": "T5", "src": "real", "sport": sport, "wave": wave,
                       "cell": "|".join(f"{kk.replace('b_','')}={v}" for kk, v in zip(combo, kv if isinstance(kv, tuple) else (kv,))),
                       "n_disc": len(d), "hit_disc": d.hit.mean() if len(d) else np.nan, "price_disc": d.price.mean() if len(d) else np.nan,
                       "n_conf": len(c), "hit_conf": c.hit.mean() if len(c) else np.nan, "price_conf": c.price.mean() if len(c) else np.nan,
                       "games_conf": c.game.nunique()}
                row["disc_pass"] = bool(len(d) >= 40 and len(c) >= 25 and (row["hit_disc"] - row["price_disc"]) >= 0.02)
                if row["disc_pass"]:
                    pt, lo, p = cluster_boot_diff(c, "hit", "price", "date", B, rng)
                    row.update(conf_edge=pt, conf_lo95_edge=lo, p_conf=p)
                ledger.append(row)
    return pd.DataFrame(ledger)


# ----------------------------------------------------------------------------- T6 minutes/rest/b2b/blowout
def theme_T6(sport, wave, rng, B):
    ledger = []
    h = load_hist(sport)
    if not h.empty:
        h, bcols = add_hist_bins(h, sport)
        sit = [c for c in bcols if c in ("b_b2b", "b_rest", "b_min_mean", "b_min_sd", "b_pct_min24", "b_blowout", "b_backup", "b_toi", "b_close_ml", "b_abs_spread", "b_n_prior", "b_prior_miss")]
        for floor in [0.85, 0.90, 0.95]:
            x = h[h.price >= floor]
            for s in sit:
                for combo in [(s,), (s, "b_side"), (s, "b_market"), (s, "b_side", "b_market")]:
                    for kv, g in x.groupby(list(combo), observed=True):
                        d, c = g[g.split == "disc"], g[g.split == "conf"]
                        row = {"theme": "T6", "src": "hist", "sport": sport, "wave": wave,
                               "cell": f"floor={floor}|" + "|".join(f"{k[2:]}={v}" for k, v in zip(combo, kv if isinstance(kv, tuple) else (kv,))),
                               "n_disc": len(d), "hit_disc": d.hit.mean() if len(d) else np.nan, "price_disc": d.price.mean() if len(d) else np.nan,
                               "n_conf": len(c), "hit_conf": c.hit.mean() if len(c) else np.nan, "price_conf": c.price.mean() if len(c) else np.nan,
                               "games_conf": c.game.nunique()}
                        row["resid_disc"] = row["hit_disc"] - row["price_disc"] if len(d) else np.nan
                        row["resid_conf"] = row["hit_conf"] - row["price_conf"] if len(c) else np.nan
                        row["disc_pass"] = bool(len(d) >= 150 and len(c) >= 80 and abs(row["resid_disc"]) >= 0.015)
                        if row["disc_pass"]:
                            cc = c.assign(resid=c.hit - c.price)
                            pt, lo, p = cluster_boot_diff(cc, "hit", "price", "game", B, rng)
                            # two-sided: sign must match discovery
                            same = np.sign(pt) == np.sign(row["resid_disc"])
                            row.update(conf_edge=pt, conf_lo95_edge=lo, p_conf=(p if pt > 0 else 1 - p) if same else 1.0)
                        ledger.append(row)
    r = load_real(sport)
    if not r.empty and sport in ("NBA", "NHL"):
        r["b_l5min"] = pd.cut(pd.to_numeric(r.get("l5_min"), errors="coerce"), [0, 15, 20, 25, 30, 34, 60]).astype(str) if "l5_min" in r else "unk"
        r["b_starter"] = r.get("starter", pd.Series(index=r.index)).map({True: "starter", False: "bench", 1: "starter", 0: "bench"}).fillna("unk") if "starter" in r else "unk"
        r["b_margin"] = pd.cut(pd.to_numeric(r.get("game_margin_abs"), errors="coerce"), [-1, 5, 10, 15, 20, 100]).astype(str) if "game_margin_abs" in r else "unk"
        for floor in [0.85, 0.90]:
            x = r[(r.price >= floor) & (~r.live)]
            for combo in [("b_l5min",), ("b_starter",), ("b_l5min", "side"), ("b_starter", "side"), ("b_l5min", "b_starter")]:
                for kv, g in x.groupby(list(combo), observed=True):
                    d, c = g[g.split == "disc"], g[g.split == "conf"]
                    row = {"theme": "T6", "src": "real", "sport": sport, "wave": wave,
                           "cell": f"floor={floor}|" + "|".join(f"{k[2:]}={v}" for k, v in zip(combo, kv if isinstance(kv, tuple) else (kv,))),
                           "n_disc": len(d), "hit_disc": d.hit.mean() if len(d) else np.nan, "price_disc": d.price.mean() if len(d) else np.nan,
                           "n_conf": len(c), "hit_conf": c.hit.mean() if len(c) else np.nan, "price_conf": c.price.mean() if len(c) else np.nan,
                           "games_conf": c.game.nunique(), "note": "starter/margin are post-game descriptors; l5_min is pregame"}
                    row["disc_pass"] = bool(len(d) >= 40 and len(c) >= 25 and (row["hit_disc"] - row["price_disc"]) <= -0.03)
                    if row["disc_pass"]:
                        pt, lo, p = cluster_boot_diff(c, "hit", "price", "date", B, rng)
                        row.update(conf_edge=pt, conf_lo95_edge=lo, p_conf=1 - p)
                    ledger.append(row)
    return pd.DataFrame(ledger)


# ----------------------------------------------------------------------------- T7 calibration
def theme_T7(sport, wave, rng, B):
    from sklearn.isotonic import IsotonicRegression
    from sklearn.linear_model import LogisticRegression
    ledger = []
    datasets = []
    h = load_hist(sport)
    if not h.empty:
        datasets.append(("hist", h.assign(p0=h.price), "price"))
    r = load_real(sport)
    if not r.empty:
        datasets.append(("real_price", r.assign(p0=r.price), "price"))
        rm = r[r.mp.notna()]
        if len(rm) > 200:
            datasets.append(("real_model", rm.assign(p0=rm.mp.clip(0.01, 0.99)), "model"))
    k = load_kalshi(sport)
    if not k.empty:
        datasets.append(("kalshi85_95", k.assign(p0=k.price), "price"))
    def logit(p):
        p = np.clip(p, 1e-4, 1 - 1e-4)
        return np.log(p / (1 - p))
    for name, df, kind in datasets:
        d, c = df[df.split == "disc"], df[df.split == "conf"]
        if len(d) < 200 or len(c) < 100:
            continue
        groups = [("all", d, c)]
        mcol = "market" if "market" in df else ("stat_family" if "stat_family" in df else None)
        if mcol:
            for m in df[mcol].dropna().unique():
                groups.append((f"{mcol}={m}", d[d[mcol] == m], c[c[mcol] == m]))
        for gname, gd, gc in groups:
            if len(gd) < 200 or len(gc) < 100:
                continue
            preds = {"raw": gc.p0.values}
            try:
                iso = IsotonicRegression(out_of_bounds="clip", y_min=0.001, y_max=0.999).fit(gd.p0.values, gd.hit.values)
                preds["isotonic"] = iso.predict(gc.p0.values)
            except Exception:
                pass
            try:
                lr = LogisticRegression(C=1e3).fit(logit(gd.p0.values).reshape(-1, 1), gd.hit.values)
                preds["platt"] = lr.predict_proba(logit(gc.p0.values).reshape(-1, 1))[:, 1]
            except Exception:
                pass
            # beta calibration
            try:
                X = np.c_[np.log(np.clip(gd.p0.values, 1e-4, 1)), -np.log(np.clip(1 - gd.p0.values, 1e-4, 1))]
                lb = LogisticRegression(C=1e3).fit(X, gd.hit.values)
                Xc = np.c_[np.log(np.clip(gc.p0.values, 1e-4, 1)), -np.log(np.clip(1 - gc.p0.values, 1e-4, 1))]
                preds["beta"] = lb.predict_proba(Xc)[:, 1]
            except Exception:
                pass
            # shrink toward base rate
            base = gd.hit.mean()
            for w in [0.1, 0.25, 0.5]:
                preds[f"shrink{w}"] = (1 - w) * gc.p0.values + w * base
            y = gc.hit.values
            b_raw = float(np.mean((preds["raw"] - y) ** 2))
            for mname, pr in preds.items():
                pr = np.clip(pr, 0.001, 0.999)
                brier = float(np.mean((pr - y) ** 2))
                ll = float(-np.mean(y * np.log(pr) + (1 - y) * np.log(1 - pr)))
                hi = pr >= 0.9
                row = {"theme": "T7", "src": name, "sport": sport, "wave": wave, "cell": f"{gname}|method={mname}",
                       "n_disc": len(gd), "n_conf": len(gc), "brier_conf": brier, "logloss_conf": ll, "brier_raw_conf": b_raw,
                       "brier_gain_vs_raw": b_raw - brier,
                       "n_conf_pred90": int(hi.sum()), "hit_pred90": float(y[hi].mean()) if hi.any() else np.nan,
                       "pred_pred90": float(pr[hi].mean()) if hi.any() else np.nan}
                if mname != "raw" and kind == "model" and "price" in gc:
                    row["brier_price_conf"] = float(np.mean((gc.price.values - y) ** 2))
                row["disc_pass"] = bool(mname != "raw" and row["brier_gain_vs_raw"] > 0)
                if row["disc_pass"]:
                    tmp = gc.assign(dl=(preds["raw"] - y) ** 2 - (pr - y) ** 2)
                    cl = "game" if "game" in gc else "date"
                    g = tmp.groupby(cl).dl.agg(["sum", "size"])
                    m = len(g)
                    idx = rng.integers(0, m, size=(B, m))
                    bs = g["sum"].values[idx].sum(1) / g["size"].values[idx].sum(1)
                    row["p_conf"] = float((bs <= 0).mean())
                    row["conf_lo95_edge"] = float(np.quantile(bs, 0.025))
                ledger.append(row)
    return pd.DataFrame(ledger)


THEMES = {"T1": theme_T1, "T2": theme_T2, "T3": theme_T3, "T4": theme_T4, "T5": theme_T5, "T6": theme_T6, "T7": theme_T7}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--theme", required=True)
    ap.add_argument("--sport", required=True)
    ap.add_argument("--wave", type=int, default=1)
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--out-dir", default=None)
    a = ap.parse_args()
    out = Path(a.out_dir) if a.out_dir else OUT
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(1000 * a.wave + sum(map(ord, a.theme + a.sport)))
    L = THEMES[a.theme](a.sport, a.wave, rng, a.boot)
    tag = f"{a.theme}_{a.sport}_w{a.wave}"
    summary = {"study": "gb200_zero_miss", "theme": a.theme, "sport": a.sport, "wave": a.wave, "research_only": True,
               "holdout": "slates >= 2026-12-28 excluded", "variants_tested": int(len(L))}
    if len(L):
        L["disc_pass"] = L["disc_pass"].fillna(False).astype(bool)
        tested = L[L.disc_pass & L.get("p_conf", pd.Series(np.nan, index=L.index)).notna()].copy()
        L["bh_pass"] = False
        L["candidate"] = False
        if len(tested):
            tested["bh"] = bh(tested.p_conf.values, q=0.10)
            L.loc[tested.index, "bh_pass"] = tested.bh.values
            if a.theme == "T4":
                conf_ok = L.hit_conf >= 0.97
            elif a.theme == "T7":
                conf_ok = L.brier_gain_vs_raw > 0
            elif a.theme == "T6":
                conf_ok = np.sign(L.get("conf_edge", np.nan)) == np.sign(L.get("resid_disc", L.get("conf_edge", np.nan)))
            elif a.theme == "T1":
                conf_ok = (L.hit_conf >= 0.95)
            else:
                conf_ok = L.get("conf_edge", pd.Series(np.nan, index=L.index)) > 0
            L["candidate"] = L.bh_pass & conf_ok.fillna(False)
        L.to_csv(out / f"ledger_{tag}.csv", index=False)
        summary.update(variants_disc_pass=int(L.disc_pass.sum()), variants_bh_pass=int(L.bh_pass.sum()),
                       candidates=int(L.candidate.sum()))
        cand = L[L.candidate]
        if len(cand):
            sort_col = "hit_conf" if "hit_conf" in cand else "brier_gain_vs_raw"
            cand.sort_values(sort_col, ascending=False).head(40).to_csv(out / f"candidates_{tag}.csv", index=False)
        if a.theme == "T2":
            L.sort_values(["src", "cell"]).to_csv(out / f"frontier_{tag}.csv", index=False)
    summary["seconds"] = round(time.time() - T0, 1)
    (out / f"summary_{tag}.json").write_text(json.dumps(summary, indent=1, default=str))
    print(json.dumps(summary, default=str))


if __name__ == "__main__":
    main()
