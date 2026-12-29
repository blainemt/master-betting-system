#!/usr/bin/env python3
"""FBQ-290: Optimal Top-K slate concentration frontier under Kalshi per-market caps.

Read-only derived parquet inputs plus odds_hist.db opened mode=ro for FBQ-259
dispersion reconstruction. Outputs JSON metrics + Markdown report only.
"""
import json
import math
import sqlite3
import time
import zlib

import numpy as np
import pandas as pd

STUDY = "FBQ-290"
RNG_SEED = 29020261223
B_BOOT = 1000
LAM = 0.25
W_MAX = 0.10
MAX_RANK = 8
FLOOR = 0.005
FOLDS = ["F1", "F2"]
FEES = ["taker", "maker"]
FILTERS = ["full", "veto30"]
RANK_KEYS = ["edge", "sharpe"]
B_TIERS = [100.0, 1000.0, 10000.0, 25000.0]
CAPS = [50.0, 250.0, 1000.0]
POLICIES = [
    ("topk_1", "topk", 1),
    ("topk_2", "topk", 2),
    ("topk_3", "topk", 3),
    ("topk_5", "topk", 5),
    ("topk_8", "topk", 8),
    ("rank_decay", "rank_decay", None),
]
BASELINE_POLICY = "topk_5"
E0_GRID = [0.005, 0.01, 0.02, 0.03, 0.05]
C_GRID = [0.0, 0.0025, 0.005, 0.01, 0.02, 0.03, 0.05, 0.075, 0.1]
DIR = "/workspace/master-betting/research/freebuff_runs"
DB = "/workspace/master-betting/data/odds_hist.db"
VETO30_THRESHOLDS = {
    ("NBA", "F1"): 0.05206090664954329,
    ("NHL", "F1"): 0.1811855329073591,
    ("NFL", "F1"): 0.12152183478962313,
    ("NBA", "F2"): 0.037714636304462396,
    ("NHL", "F2"): 0.1784506141062426,
    ("NFL", "F2"): 0.09910475764625633,
}


def fee_taker(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0) / 100.0


def fee_maker(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(0.0175 * p * (1.0 - p) * 100.0) / 100.0


def fee_fn(name):
    return fee_taker if name == "taker" else fee_maker


def build_main_base():
    o = pd.read_parquet(f"{DIR}/fbq014_oos_selected.parquet")
    o = o[o.sport.isin(["NBA", "NFL", "NHL"])].copy()
    o["fold"] = o.season.map({"2024-25": "F1", "2024": "F1", "2025-26": "F2", "2025": "F2"})
    o = o[o.fold.notna()].copy()
    o["p"] = o["p_hat_side"].astype(float)
    o["price"] = o["a_best_side"].astype(float)
    o["hit"] = o["y_side"].astype(float)
    o["leg_id"] = "fbq014_" + o.index.astype(str)
    o_p = o[["fold", "sport", "date", "gid", "leg_id", "market", "p", "price", "hit", "player"]]

    n = pd.read_parquet(f"{DIR}/fs_parlay_scored_ncaab.parquet")
    n["fold"] = n.season.map({"2024-25": "F1", "2025-26": "F2"})
    n = n[n.fold.notna()].copy()
    n["p"] = n["p_provided_model"].fillna(n["p_prior"]).astype(float)
    n["price"] = n["ask"].astype(float)
    n["hit"] = n["hit"].astype(float)
    n["leg_id"] = "ncaab_" + n["leg_id"].astype(str)
    n["player"] = n["player_key"].astype(str).str.split("|").str[-1]
    n_p = n[["fold", "sport", "date", "gid", "leg_id", "market", "p", "price", "hit", "player"]]

    df = pd.concat([o_p, n_p], ignore_index=True)
    df["date"] = df["date"].astype(str).str[:10]
    df["md"] = df["date"].str[5:]
    df = df[~df["md"].isin(["11-28", "11-29"])].copy()
    df["gid"] = df["gid"].astype(str)
    df["leg_id"] = df["leg_id"].astype(str)
    df["a_eff"] = df["price"] + fee_taker(df["price"])
    df["edge"] = df["p"] - df["a_eff"]
    pos = df[df["edge"] > 0].copy()
    return pos


def load_dispersion():
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    q = """select sport,event_id,book,market,player,line,over_price,under_price,snapshot_ts
           from prop_lines
           where sport in ('basketball_nba','icehockey_nhl','americanfootball_nfl')"""
    raw = pd.read_sql(q, con)
    con.close()
    a = np.asarray(raw["over_price"], float)
    b = np.asarray(raw["under_price"], float)
    po = np.where(a > 0, 100.0 / np.where(a + 100 == 0, np.nan, a + 100), (-a) / np.where((-a) + 100 == 0, np.nan, (-a) + 100))
    pu = np.where(b > 0, 100.0 / np.where(b + 100 == 0, np.nan, b + 100), (-b) / np.where((-b) + 100 == 0, np.nan, (-b) + 100))
    raw["po"] = po
    raw["pu"] = pu
    raw["or"] = po + pu - 1.0
    raw = raw[(raw["or"] > -0.05) & (raw["or"] < 0.5)].copy()
    raw["pnv"] = raw["po"] / np.maximum(raw["po"] + raw["pu"], 1e-9)
    raw = raw.sort_values("snapshot_ts").drop_duplicates(
        ["sport", "event_id", "book", "market", "player", "line"], keep="last"
    )
    g = raw.groupby(["sport", "event_id", "market", "player"], sort=False).agg(
        std_p=("pnv", lambda s: s.std(ddof=1) if len(s) > 1 else np.nan)
    ).reset_index()
    g["sport"] = g["sport"].map(
        {"basketball_nba": "NBA", "icehockey_nhl": "NHL", "americanfootball_nfl": "NFL"}
    )
    return g


def load_event_map():
    parts = []
    for fn, sp in [
        ("fs_nba_base.parquet", "NBA"),
        ("fs_nhl_contracts_features.parquet", "NHL"),
        ("fs_nfl_contracts_features.parquet", "NFL"),
    ]:
        d = pd.read_parquet(f"{DIR}/{fn}", columns=["gid", "event_id"]).astype(str).copy()
        d["sport"] = sp
        parts.append(d)
    return pd.concat(parts, ignore_index=True).drop_duplicates(["sport", "gid"])


def add_veto(pos):
    em = load_event_map()
    disp = load_dispersion()
    x = pos.copy()
    x["player_l"] = x["player"].astype(str).str.lower().str.strip()
    x = x.merge(em, on=["sport", "gid"], how="left")
    dp = disp.copy()
    dp["player_l"] = dp["player"].astype(str).str.lower().str.strip()
    x = x.merge(dp, on=["sport", "event_id", "market", "player_l"], how="left")
    keep = np.ones(len(x), dtype=bool)
    for (sp, fo), t in VETO30_THRESHOLDS.items():
        m = ((x.sport == sp) & (x.fold == fo)).to_numpy()
        keep[m] = ~(x.loc[m, "std_p"].to_numpy() > t)
    x["veto_keep"] = keep
    coverage = {
        sp: float(x.loc[x.sport == sp, "std_p"].notna().mean()) if (x.sport == sp).any() else None
        for sp in ["NBA", "NHL", "NFL", "NCAAB"]
    }
    missing_map = {sp: int((x.loc[x.sport == sp, "event_id"].isna()).sum()) for sp in ["NBA", "NHL", "NFL", "NCAAB"]}
    return x, {"std_p_coverage_by_sport": coverage, "missing_event_id_by_sport": missing_map}


def build_proxy_panel():
    nba_cols = ["date_et", "season", "gid", "player", "market"]
    for side, kmax in [("yes", 6), ("no", 8)]:
        for k in range(1, kmax + 1):
            nba_cols += [f"prior_hit_{side}_{k}", f"hit_{side}_{k}", f"p_implied_{side}_{k}"]
    b = pd.read_parquet(f"{DIR}/fs_nba_base.parquet", columns=nba_cols)
    x = b[b.season == "2023-24"].copy()
    parts = []
    for side, kmax in [("yes", 6), ("no", 8)]:
        for k in range(1, kmax + 1):
            t = pd.DataFrame({
                "fold": "PROXY",
                "sport": "NBA",
                "date": x["date_et"].astype(str).str[:10].to_numpy(),
                "gid": x["gid"].astype(str).to_numpy(),
                "leg_id": ("proxy_nba_" + x.index.astype(str) + f"_{side}_{k}").to_numpy(),
                "market": x["market"].astype(str).to_numpy(),
                "player": x["player"].astype(str).to_numpy(),
                "p": x[f"prior_hit_{side}_{k}"].astype(float).to_numpy(),
                "price": x[f"p_implied_{side}_{k}"].astype(float).to_numpy(),
                "hit": x[f"hit_{side}_{k}"].astype(float).to_numpy(),
            })
            t = t[np.isfinite(t["p"]) & np.isfinite(t["price"]) & np.isfinite(t["hit"])]
            parts.append(t)
    for fn, sp in [("fs_parlay_scored_nhl.parquet", "NHL"), ("fs_parlay_scored_nfl.parquet", "NFL")]:
        d = pd.read_parquet(
            f"{DIR}/{fn}",
            columns=["leg_id", "season", "date", "gid", "market", "player_key", "ask", "hit", "p_prior"],
        )
        d = d[d.season == "2023-24"].copy()
        t = pd.DataFrame({
            "fold": "PROXY",
            "sport": sp,
            "date": d["date"].astype(str).str[:10].to_numpy(),
            "gid": d["gid"].astype(str).to_numpy(),
            "leg_id": "proxy_" + sp.lower() + "_" + d["leg_id"].astype(str).to_numpy(),
            "market": d["market"].astype(str).to_numpy(),
            "player": d["player_key"].astype(str).to_numpy(),
            "p": d["p_prior"].astype(float).to_numpy(),
            "price": d["ask"].astype(float).to_numpy(),
            "hit": d["hit"].astype(float).to_numpy(),
        })
        t = t[np.isfinite(t["p"]) & np.isfinite(t["price"]) & np.isfinite(t["hit"])]
        parts.append(t)
    out = pd.concat(parts, ignore_index=True)
    out["veto_keep"] = True
    return out


def build_f3_panel():
    f = pd.read_parquet(f"{DIR}/fs_parlay_forward_legs.parquet")
    x = f[(f["season"] == "2026-27-Dec") & f["f_p_model"].notna()].copy()
    out = pd.DataFrame({
        "fold": "F3",
        "sport": x["sport"].astype(str).to_numpy(),
        "date": x["date"].astype(str).str[:10].to_numpy(),
        "gid": x["gid"].astype(str).to_numpy(),
        "leg_id": "f3_" + x.index.astype(str) + "_" + x["side"].astype(str).to_numpy(),
        "market": x["market"].astype(str).to_numpy(),
        "player": x["player_key"].astype(str).to_numpy(),
        "p": x["f_p_model"].astype(float).to_numpy(),
        "price": x["ask"].astype(float).to_numpy(),
        "hit": x["hit"].astype(float).to_numpy(),
    })
    out["veto_keep"] = True
    return out


def prep_fee(df, fee):
    x = df.copy()
    ff = fee_fn(fee)
    x["a_eff"] = x["price"].astype(float) + ff(x["price"])
    x["edge"] = x["p"].astype(float) - x["a_eff"]
    x["f"] = np.maximum(
        0.0,
        (x["p"].astype(float) - x["a_eff"]) / np.maximum(1.0 - x["a_eff"], 1e-6),
    )
    x["ret"] = x["hit"].astype(float) / x["a_eff"] - 1.0
    return x


def make_view(prep, fold, filt, rank_key, floor=FLOOR):
    d = prep[(prep["fold"] == fold) & (prep["edge"] >= floor)].copy()
    if filt == "veto30":
        d = d[d["veto_keep"].fillna(True).astype(bool)].copy()
    if len(d) == 0:
        return {
            "fold": fold, "filter": filt, "rank_key": rank_key,
            "dates": [], "days": [], "n_base_rows": 0, "n_capped_rows": 0,
        }
    if rank_key == "sharpe":
        denom = np.sqrt(np.maximum(d["p"].to_numpy(float) * (1.0 - d["p"].to_numpy(float)), 1e-9))
        d["_rank"] = d["edge"].to_numpy(float) / denom
    else:
        d["_rank"] = d["edge"].to_numpy(float)
    d = d.sort_values(
        ["date", "_rank", "edge", "leg_id"],
        ascending=[True, False, False, True],
    )
    capped = d.groupby("date", sort=False).head(MAX_RANK)
    dates = sorted(d["date"].unique().tolist())
    daymap = {dt: gd for dt, gd in capped.groupby("date", sort=False)}
    days = []
    for dt in dates:
        gd = daymap[dt]
        days.append({
            "date": dt,
            "gid": gd["gid"].to_numpy(dtype=object),
            "f": gd["f"].to_numpy(float),
            "ret": gd["ret"].to_numpy(float),
            "edge": gd["edge"].to_numpy(float),
        })
    return {
        "fold": fold, "filter": filt, "rank_key": rank_key,
        "dates": dates, "days": days,
        "n_base_rows": int(len(d)), "n_capped_rows": int(len(capped)),
    }


def _weights(bw):
    cs = np.cumsum(bw)
    prev = np.concatenate(([0.0], cs[:-1]))
    return np.minimum(bw, np.maximum(W_MAX - prev, 0.0))


def eval_policy(view, B, C, policy_type, K=None, e0=None, c=None, need_gid=False):
    D = len(view["days"])
    wcap = C / B
    daily = np.zeros(D, dtype=float)
    gid_list = [] if need_gid else None
    n_legs = 0
    n_days_active = 0
    sum_w = 0.0
    sum_wret = 0.0
    for j, day in enumerate(view["days"]):
        n = len(day["f"])
        if n == 0:
            if need_gid:
                gid_list.append((day["date"], np.array([], dtype=object), np.array([], dtype=float)))
            continue
        if policy_type == "topk":
            m = min(int(K), n)
            idx = np.arange(m)
        else:
            thr = float(e0) + float(c) * np.arange(n, dtype=float)
            idx = np.nonzero(day["edge"] >= thr)[0]
        if len(idx) == 0:
            if need_gid:
                gid_list.append((day["date"], np.array([], dtype=object), np.array([], dtype=float)))
            continue
        f = day["f"][idx]
        ret = day["ret"][idx]
        gid = day["gid"][idx]
        bw = np.minimum(wcap, LAM * f)
        w = _weights(bw)
        pnl_leg = w * ret
        pnl = float(pnl_leg.sum())
        daily[j] = math.log1p(max(pnl, -0.999999))
        active = w > 0.0
        if active.any():
            n_legs += int(active.sum())
            n_days_active += 1
            sum_w += float(w.sum())
            sum_wret += float((w * ret).sum())
        if need_gid:
            if active.any():
                dct = {}
                for gg, vv in zip(gid[active], pnl_leg[active]):
                    dct[gg] = dct.get(gg, 0.0) + float(vv)
                ug = np.array(list(dct.keys()), dtype=object)
                pv = np.array([dct[k] for k in dct], dtype=float)
            else:
                ug = np.array([], dtype=object)
                pv = np.array([], dtype=float)
            gid_list.append((day["date"], ug, pv))
    return {
        "daily": daily,
        "gid_list": gid_list,
        "n_legs": n_legs,
        "n_days_active": n_days_active,
        "sum_w": sum_w,
        "sum_wret": sum_wret,
    }


def perf_metrics(daily, n_legs, n_days_active, sum_w, sum_wret):
    total = float(np.sum(daily)) if len(daily) else 0.0
    mean = float(np.mean(daily)) if len(daily) else 0.0
    sd = float(np.std(daily, ddof=1)) if len(daily) > 1 else 0.0
    if len(daily):
        eq = np.exp(np.cumsum(daily))
        peak = np.maximum.accumulate(np.concatenate(([1.0], eq)))[1:]
        dd = float(np.max(1.0 - eq / peak))
    else:
        dd = 0.0
    return {
        "n_days": int(len(daily)),
        "n_days_active": int(n_days_active),
        "n_legs_selected": int(n_legs),
        "mean_daily_log": mean,
        "total_log": total,
        "annualized_multiple": float(np.exp(total)),
        "sharpe": float(mean / sd * math.sqrt(252)) if sd > 0 else 0.0,
        "max_drawdown": dd,
        "sum_weight": float(sum_w),
        "weighted_roi": float(sum_wret / sum_w) if sum_w > 0 else None,
    }


def _seed_int(*parts):
    txt = "|".join(str(p) for p in parts)
    return int(zlib.crc32(txt.encode("utf-8")) & 0xFFFFFFFF)


def _boot_summary(draws):
    b = len(draws)
    return {
        "boot_mean": float(np.mean(draws)),
        "ci95": [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
        "p_gt0": float((int(np.sum(draws <= 0.0)) + 1) / (b + 1)),
    }


class Boot:
    def __init__(self, seed, B=B_BOOT):
        self.seed = int(seed)
        self.B = int(B)
        self.date_cache = {}
        self.game_cache = {}

    def date_counts(self, fold, D):
        key = (fold, int(D))
        arr = self.date_cache.get(key)
        if arr is None:
            ss = np.random.SeedSequence([self.seed % (2 ** 32), _seed_int("date", fold, D)])
            gen = np.random.default_rng(ss)
            arr = gen.multinomial(int(D), np.full(int(D), 1.0 / int(D)), size=self.B).astype(np.uint16)
            self.date_cache[key] = arr
        return arr

    def game_counts(self, fold, day, ng):
        key = (fold, str(day), int(ng))
        arr = self.game_cache.get(key)
        if arr is None:
            ss = np.random.SeedSequence([self.seed % (2 ** 32), _seed_int("game", fold, day, ng)])
            gen = np.random.default_rng(ss)
            arr = gen.multinomial(int(ng), np.full(int(ng), 1.0 / int(ng)), size=self.B).astype(np.uint8)
            self.game_cache[key] = arr
        return arr

    def abs_boot(self, daily, gid_list, fold, dates):
        D = len(dates)
        if D == 0:
            empty = {"boot_mean": 0.0, "ci95": [0.0, 0.0], "p_gt0": 1.0}
            return {"date": dict(empty), "game": dict(empty)}
        dc = self.date_counts(fold, D)
        date_draws = (dc @ daily) / D
        mat = np.zeros((self.B, D), dtype=float)
        for j, (dt, gids, pnls) in enumerate(gid_list):
            ng = len(gids)
            if ng == 0:
                continue
            cnt = self.game_counts(fold, dt, ng)
            mat[:, j] = cnt @ pnls
        mat = np.maximum(mat, -0.999999)
        game_draws = np.log1p(mat).mean(axis=1)
        return {"date": _boot_summary(date_draws), "game": _boot_summary(game_draws)}

    def diff_boot(self, p_daily, p_gid_list, b_daily, b_gid_list, fold, dates):
        D = len(dates)
        if D == 0:
            empty = {"boot_mean": 0.0, "ci95": [0.0, 0.0], "p_gt0": 1.0}
            return {"date": dict(empty), "game": dict(empty)}
        dc = self.date_counts(fold, D)
        date_draws = (dc @ (p_daily - b_daily)) / D
        matp = np.zeros((self.B, D), dtype=float)
        matb = np.zeros((self.B, D), dtype=float)
        for j, ((pt, pg, pp), (bt, bg, bp)) in enumerate(zip(p_gid_list, b_gid_list)):
            if len(pg) == 0 and len(bg) == 0:
                continue
            if len(pg) == 0:
                ng = len(bg)
                cnt = self.game_counts(fold, pt, ng)
                matb[:, j] = cnt @ bp
            elif len(bg) == 0:
                ng = len(pg)
                cnt = self.game_counts(fold, pt, ng)
                matp[:, j] = cnt @ pp
            else:
                union = sorted(set(pg.tolist()) | set(bg.tolist()))
                idx = {g: i for i, g in enumerate(union)}
                pv = np.zeros(len(union), dtype=float)
                bv = np.zeros(len(union), dtype=float)
                for g, v in zip(pg, pp):
                    pv[idx[g]] += v
                for g, v in zip(bg, bp):
                    bv[idx[g]] += v
                cnt = self.game_counts(fold, pt, len(union))
                matp[:, j] = cnt @ pv
                matb[:, j] = cnt @ bv
        matp = np.maximum(matp, -0.999999)
        matb = np.maximum(matb, -0.999999)
        game_draws = (np.log1p(matp) - np.log1p(matb)).mean(axis=1)
        return {"date": _boot_summary(date_draws), "game": _boot_summary(game_draws)}


def tune_rank_decay(view, B, C):
    best = None
    for e0 in E0_GRID:
        for c in C_GRID:
            res = eval_policy(view, B, C, "rank_decay", e0=e0, c=c, need_gid=False)
            score = float(np.mean(res["daily"])) if len(res["daily"]) else 0.0
            if best is None or score > best["tune_mean_daily_log"] + 1e-15:
                best = {
                    "e0": float(e0),
                    "c": float(c),
                    "tune_mean_daily_log": score,
                }
    return best


def bh_holm(pvals):
    n = len(pvals)
    if n == 0:
        return [], []
    ps = np.asarray(pvals, dtype=float)
    order = np.argsort(ps, kind="mergesort")
    sp = ps[order]
    bh = np.empty(n, dtype=float)
    prev = 1.0
    for i in range(n - 1, -1, -1):
        prev = min(prev, sp[i] * n / (i + 1))
        bh[i] = min(1.0, prev)
    holm = np.empty(n, dtype=float)
    cm = 0.0
    for i in range(n):
        cm = max(cm, min(1.0, sp[i] * (n - i)))
        holm[i] = cm
    out_bh = np.empty(n, dtype=float)
    out_holm = np.empty(n, dtype=float)
    out_bh[order] = bh
    out_holm[order] = holm
    return out_bh.tolist(), out_holm.tolist()


def attach_multiplicity(cells, label):
    n = len(cells)
    p_date = [c["abs_p_date"] for c in cells]
    p_game = [c["abs_p_game"] for c in cells]
    bd, hd = bh_holm(p_date)
    bg, hg = bh_holm(p_game)
    bc, hc = bh_holm(p_date + p_game)
    for i, c in enumerate(cells):
        c["abs_q_bh_date"] = bd[i]
        c["abs_q_holm_date"] = hd[i]
        c["abs_q_bh_game"] = bg[i]
        c["abs_q_holm_game"] = hg[i]
        c["abs_q_bh_combined_date"] = bc[i]
        c["abs_q_holm_combined_date"] = hc[i]
        c["abs_q_bh_combined_game"] = bc[n + i]
        c["abs_q_holm_combined_game"] = hc[n + i]
    nonbase = [c for c in cells if not c["is_baseline"]]
    for c in nonbase:
        c.setdefault("p_date", None)
    if nonbase:
        pd_ = [c["p_date"] for c in nonbase]
        pg_ = [c["p_game"] for c in nonbase]
        dbd, dhd = bh_holm(pd_)
        dbg, dhg = bh_holm(pg_)
        dbc, dhc = bh_holm(pd_ + pg_)
        for i, c in enumerate(nonbase):
            c["q_bh_date"] = dbd[i]
            c["q_holm_date"] = dhd[i]
            c["q_bh_game"] = dbg[i]
            c["q_holm_game"] = dhg[i]
            c["q_bh_combined_date"] = dbc[i]
            c["q_holm_combined_date"] = dhc[i]
            c["q_bh_combined_game"] = dbc[len(nonbase) + i]
            c["q_holm_combined_game"] = dhc[len(nonbase) + i]
    for c in cells:
        if c["is_baseline"]:
            c["p_date"] = 1.0
            c["p_game"] = 1.0
            c["q_bh_date"] = 1.0
            c["q_holm_date"] = 1.0
            c["q_bh_game"] = 1.0
            c["q_holm_game"] = 1.0
            c["q_bh_combined_date"] = 1.0
            c["q_holm_combined_date"] = 1.0
            c["q_bh_combined_game"] = 1.0
            c["q_holm_combined_game"] = 1.0
    mult = {
        "label": label,
        "n_cells": n,
        "n_abs_tests_date": n,
        "n_abs_tests_game": n,
        "n_abs_tests_combined": 2 * n,
        "n_diff_tests_per_cluster": len(nonbase),
        "n_diff_tests_combined": 2 * len(nonbase),
        "abs_bh_q_le_0.05_date": int(sum(1 for x in bd if x <= 0.05)),
        "abs_holm_q_le_0.05_date": int(sum(1 for x in hd if x <= 0.05)),
        "abs_bh_q_le_0.05_game": int(sum(1 for x in bg if x <= 0.05)),
        "abs_holm_q_le_0.05_game": int(sum(1 for x in hg if x <= 0.05)),
        "abs_min_p_date": float(min(p_date)) if p_date else None,
        "abs_min_bh_q_date": float(min(bd)) if bd else None,
        "abs_min_p_game": float(min(p_game)) if p_game else None,
        "abs_min_bh_q_game": float(min(bg)) if bg else None,
        "diff_bh_q_le_0.05_date": int(sum(1 for c in nonbase if c["q_bh_date"] <= 0.05)),
        "diff_holm_q_le_0.05_date": int(sum(1 for c in nonbase if c["q_holm_date"] <= 0.05)),
        "diff_bh_q_le_0.05_game": int(sum(1 for c in nonbase if c["q_bh_game"] <= 0.05)),
        "diff_holm_q_le_0.05_game": int(sum(1 for c in nonbase if c["q_holm_game"] <= 0.05)),
        "diff_min_p_date": float(min((c["p_date"] for c in nonbase), default=None)) if nonbase else None,
        "diff_min_bh_q_date": float(min((c["q_bh_date"] for c in nonbase), default=None)) if nonbase else None,
        "diff_min_p_game": float(min((c["p_game"] for c in nonbase), default=None)) if nonbase else None,
        "diff_min_bh_q_game": float(min((c["q_bh_game"] for c in nonbase), default=None)) if nonbase else None,
    }
    return mult


def _make_cell(fold, fee, filt, rk, B, C, policy, ptype, K, e0, c, is_baseline,
               perf, abs_b, diff_mean, diff_b, base_perf):
    rec = {
        "fold": fold, "fee": fee, "filter": filt, "rank_key": rk,
        "B": float(B), "C_max": float(C),
        "policy": policy, "policy_type": ptype, "K": K,
        "e0": e0, "c": c, "is_baseline": bool(is_baseline),
    }
    rec.update(perf)
    rec.update({
        "mean_ci95_date": abs_b["date"]["ci95"],
        "mean_ci95_game": abs_b["game"]["ci95"],
        "abs_p_date": abs_b["date"]["p_gt0"],
        "abs_p_game": abs_b["game"]["p_gt0"],
        "baseline_mean_daily_log": base_perf["mean_daily_log"],
        "baseline_total_log": base_perf["total_log"],
        "baseline_sharpe": base_perf["sharpe"],
        "baseline_max_drawdown": base_perf["max_drawdown"],
        "diff_mean_daily_log": float(diff_mean),
        "diff_ci95_date": diff_b["date"]["ci95"],
        "diff_ci95_game": diff_b["game"]["ci95"],
        "p_date": diff_b["date"]["p_gt0"],
        "p_game": diff_b["game"]["p_gt0"],
    })
    return rec


def run_grid(cells_label, view_builder, tune_params, boot, fold_list, fee_list, filters, rank_keys):
    cells = []
    baselines = []
    for fold in fold_list:
        for fee in fee_list:
            for filt in filters:
                for rk in rank_keys:
                    view = view_builder(fold, fee, filt, rk)
                    dates = view["dates"]
                    for B in B_TIERS:
                        for C in CAPS:
                            base_res = eval_policy(view, B, C, "topk", K=5, need_gid=True)
                            base_abs = boot.abs_boot(base_res["daily"], base_res["gid_list"], fold, dates)
                            base_perf = perf_metrics(
                                base_res["daily"], base_res["n_legs"],
                                base_res["n_days_active"], base_res["sum_w"], base_res["sum_wret"],
                            )
                            zero_boot = {
                                "date": {"boot_mean": 0.0, "ci95": [0.0, 0.0], "p_gt0": 1.0},
                                "game": {"boot_mean": 0.0, "ci95": [0.0, 0.0], "p_gt0": 1.0},
                            }
                            base_rec = _make_cell(
                                fold, fee, filt, rk, B, C, BASELINE_POLICY, "topk", 5,
                                None, None, True, base_perf, base_abs, 0.0, zero_boot, base_perf,
                            )
                            baselines.append(dict(base_rec))
                            for pol_name, pol_type, K in POLICIES:
                                if pol_name == BASELINE_POLICY:
                                    cells.append(dict(base_rec))
                                    continue
                                e0_val = None
                                c_val = None
                                if pol_type == "topk":
                                    res = eval_policy(view, B, C, "topk", K=K, need_gid=True)
                                else:
                                    tune_fold = "F2" if fold == "F3" else fold
                                    tp = tune_params[(tune_fold, fee, filt, rk, B, C)]
                                    e0_val = tp["e0"]
                                    c_val = tp["c"]
                                    res = eval_policy(view, B, C, "rank_decay", e0=e0_val, c=c_val, need_gid=True)
                                perf = perf_metrics(
                                    res["daily"], res["n_legs"], res["n_days_active"],
                                    res["sum_w"], res["sum_wret"],
                                )
                                abs_b = boot.abs_boot(res["daily"], res["gid_list"], fold, dates)
                                diff_b = boot.diff_boot(
                                    res["daily"], res["gid_list"],
                                    base_res["daily"], base_res["gid_list"], fold, dates,
                                )
                                diff_mean = (
                                    float(np.mean(res["daily"] - base_res["daily"]))
                                    if len(dates) else 0.0
                                )
                                rec = _make_cell(
                                    fold, fee, filt, rk, B, C, pol_name, pol_type, K,
                                    e0_val, c_val, False, perf, abs_b, diff_mean, diff_b, base_perf,
                                )
                                cells.append(rec)
    return cells, baselines


def _pair_brief(c):
    keys = [
        "fold", "fee", "filter", "rank_key", "B", "C_max", "policy", "e0", "c",
        "mean_daily_log", "mean_ci95_date", "mean_ci95_game",
        "baseline_mean_daily_log", "diff_mean_daily_log",
        "diff_ci95_date", "diff_ci95_game",
        "p_date", "p_game", "q_bh_date", "q_bh_game",
        "q_holm_date", "q_holm_game",
        "abs_q_bh_date", "abs_q_bh_game",
    ]
    return {k: c.get(k) for k in keys}


def evaluate_gates(cells):
    by_key = {}
    for c in cells:
        key = (c["fee"], c["filter"], c["rank_key"], c["B"], c["C_max"], c["policy"])
        by_key.setdefault(key, {})[c["fold"]] = c
    edge_ci_pass = []
    edge_q_pass = []
    rel_ci_pass = []
    rel_q_bh_pass = []
    rel_q_holm_pass = []
    for key, d in by_key.items():
        if "F1" not in d or "F2" not in d:
            continue
        f1 = d["F1"]
        f2 = d["F2"]
        abs_pos = f1["mean_daily_log"] > 0 and f2["mean_daily_log"] > 0
        abs_ci = (
            abs_pos
            and f1["mean_ci95_date"][0] > 0 and f1["mean_ci95_game"][0] > 0
            and f2["mean_ci95_date"][0] > 0 and f2["mean_ci95_game"][0] > 0
        )
        if abs_ci:
            edge_ci_pass.append(_pair_brief(f1) | {"fold2": _pair_brief(f2)})
        if abs_ci:
            abs_q_ok = all(
                x[k] <= 0.05
                for x in (f1, f2)
                for k in [
                    "abs_q_bh_date", "abs_q_holm_date",
                    "abs_q_bh_game", "abs_q_holm_game",
                    "abs_q_bh_combined_date", "abs_q_bh_combined_game",
                ]
            )
            if abs_q_ok:
                edge_q_pass.append(_pair_brief(f1) | {"fold2": _pair_brief(f2)})
        if f1["policy"] == BASELINE_POLICY:
            continue
        rel_pos = f1["diff_mean_daily_log"] > 0 and f2["diff_mean_daily_log"] > 0
        rel_ci = (
            rel_pos
            and f1["diff_ci95_date"][0] > 0 and f1["diff_ci95_game"][0] > 0
            and f2["diff_ci95_date"][0] > 0 and f2["diff_ci95_game"][0] > 0
        )
        if rel_ci:
            rel_ci_pass.append(_pair_brief(f1) | {"fold2": _pair_brief(f2)})
        if rel_ci:
            bh_ok = all(
                x[k] <= 0.05
                for x in (f1, f2)
                for k in ["q_bh_date", "q_bh_game", "q_bh_combined_date", "q_bh_combined_game"]
            )
            if bh_ok:
                rel_q_bh_pass.append(_pair_brief(f1) | {"fold2": _pair_brief(f2)})
            holm_ok = all(
                x[k] <= 0.05
                for x in (f1, f2)
                for k in ["q_holm_date", "q_holm_game", "q_holm_combined_date", "q_holm_combined_game"]
            )
            if holm_ok:
                rel_q_holm_pass.append(_pair_brief(f1) | {"fold2": _pair_brief(f2)})
    edge_gate = len(edge_q_pass) > 0
    deployable_bh = len(rel_q_bh_pass) > 0
    deployable_holm = len(rel_q_holm_pass) > 0
    if deployable_bh:
        verdict = "DEPLOYABLE FIX"
    elif edge_gate:
        verdict = "EDGE"
    else:
        verdict = "NO EDGE"
    return {
        "verdict": verdict,
        "edge_gate": bool(edge_gate),
        "deployable_fix_gate": bool(deployable_bh),
        "deployable_fix_holm_gate": bool(deployable_holm),
        "edge_ci_only_pass_count": len(edge_ci_pass),
        "edge_gate_pass_count": len(edge_q_pass),
        "deployable_fix_ci_only_pass_count": len(rel_ci_pass),
        "deployable_fix_bh_pass_count": len(rel_q_bh_pass),
        "deployable_fix_holm_pass_count": len(rel_q_holm_pass),
        "edge_gate_pass_examples": edge_q_pass[:10],
        "deployable_fix_bh_pass_examples": rel_q_bh_pass[:10],
        "deployable_fix_ci_only_examples": rel_ci_pass[:10],
        "criteria": {
            "edge": "same policy/config positive mean_daily_log in F1 and F2; date and game 95% bootstrap CIs lower > 0; BH q<=0.05 for absolute mean>0 in date, game, combined families in both folds",
            "deployable_fix": "non-baseline policy beats paired topk_5 baseline in F1 and F2: diff_mean>0; date and game 95% paired bootstrap CI lower > 0; BH q<=0.05 for policy>baseline in date, game, combined families in both folds; Holm variant reported separately",
        },
    }


def policy_fold_summary(cells):
    out = {}
    for fold in FOLDS:
        for pol_name, _, _ in POLICIES:
            sub = [c for c in cells if c["fold"] == fold and c["policy"] == pol_name]
            if not sub:
                continue
            means = [c["mean_daily_log"] for c in sub]
            diffs = [c["diff_mean_daily_log"] for c in sub]
            key = f"{fold}|{pol_name}"
            out[key] = {
                "n_configs": len(sub),
                "n_negative_mean_cells": int(sum(1 for m in means if m < 0)),
                "best_mean_daily_log": float(max(means)),
                "median_mean_daily_log": float(np.median(means)),
                "worst_mean_daily_log": float(min(means)),
                "n_diff_positive": int(sum(1 for d in diffs if d > 0)),
                "best_diff_mean_daily_log": float(max(diffs)),
                "n_diff_ci_date_positive": int(sum(1 for c in sub if c["diff_ci95_date"][0] > 0)),
                "n_diff_ci_date_and_game_positive": int(sum(
                    1 for c in sub if c["diff_ci95_date"][0] > 0 and c["diff_ci95_game"][0] > 0
                )),
                "n_q_bh_date_le_0.05": int(sum(1 for c in sub if c["q_bh_date"] <= 0.05)),
                "n_q_bh_game_le_0.05": int(sum(1 for c in sub if c["q_bh_game"] <= 0.05)),
            }
    return out


def main():
    t0 = time.time()
    print(f"{STUDY} start", flush=True)
    pos = build_main_base()
    main_by_fs = {f"{k[0]}|{k[1]}": int(v) for k, v in pos.groupby(["fold", "sport"]).size().items()}
    n_dates_by_fold = {str(k): int(v) for k, v in pos.groupby("fold")["date"].nunique().items()}
    rank_diag = {}
    base_rank = pos[pos["edge"] >= FLOOR].copy()
    for fold in FOLDS:
        x = base_rank[base_rank["fold"] == fold].sort_values(
            ["date", "edge", "leg_id"], ascending=[True, False, True]
        )
        x["_rank"] = x.groupby("date").cumcount() + 1
        d = {}
        for r in range(1, MAX_RANK + 1):
            s = x[x["_rank"] == r]
            d[str(r)] = {
                "n": int(len(s)),
                "roi": float((s["hit"] / s["a_eff"] - 1.0).mean()) if len(s) else None,
            }
        rank_diag[fold] = d
    f1g = set(pos[pos.fold == "F1"].gid)
    f2g = set(pos[pos.fold == "F2"].gid)
    veto_df, veto_audit = add_veto(pos)
    veto_counts = {
        f"{k[0]}|{k[1]}": {"n": int(len(g)), "keep": int(g["veto_keep"].sum())}
        for k, g in veto_df.groupby(["fold", "sport"])
    }
    print(f"panel positives={len(pos)} veto_keep={int(veto_df['veto_keep'].sum())} elapsed={time.time()-t0:.1f}s", flush=True)

    proxy = build_proxy_panel()
    f3 = build_f3_panel()
    feeprep = {}
    for fee in FEES:
        feeprep[fee] = prep_fee(veto_df, fee)
    proxy_prep = {fee: prep_fee(proxy, fee) for fee in FEES}
    f3_prep = prep_fee(f3, "taker")

    proxy_audit = {
        "rows_by_sport": {k: int(v) for k, v in proxy.groupby("sport").size().items()},
        "dates_by_sport": {k: int(v) for k, v in proxy.groupby("sport")["date"].nunique().items()},
        "positive_edge_taker": {
            k: int(v) for k, v in proxy_prep["taker"][proxy_prep["taker"].edge > 0].groupby("sport").size().items()
        },
        "edge_ge_floor_taker": {
            k: int(v) for k, v in proxy_prep["taker"][proxy_prep["taker"].edge >= FLOOR].groupby("sport").size().items()
        },
        "note": "2023-24 prior-model proxy for F1 rank-decay tuning (NBA fs_nba_base prior_hit/p_implied alt lines; NHL/NFL fs_parlay_scored p_prior/ask; NCAAB and VETO30 unavailable in proxy)",
    }
    f3_audit = {
        "n_rows_dec2026_f_p_model": int(len(f3)),
        "n_dates": int(f3.date.nunique()),
        "rows_by_sport": {k: int(v) for k, v in f3.groupby("sport").size().items()},
        "positive_edge_taker": {
            k: int(v) for k, v in f3_prep[f3_prep.edge > 0].groupby("sport").size().items()
        },
        "positive_edge_taker_total": int((f3_prep.edge > 0).sum()),
        "edge_ge_floor_taker_total": int((f3_prep.edge >= FLOOR).sum()),
        "edge_ge_floor_taker_by_sport": {
            k: int(v) for k, v in f3_prep[f3_prep.edge >= FLOOR].groupby("sport").size().items()
        },
    }

    views = {}
    for fold in FOLDS:
        for fee in FEES:
            for filt in FILTERS:
                for rk in RANK_KEYS:
                    views[(fold, fee, filt, rk)] = make_view(feeprep[fee], fold, filt, rk)
    proxy_views = {}
    for fee in FEES:
        for rk in RANK_KEYS:
            proxy_views[(fee, rk)] = make_view(proxy_prep[fee], "PROXY", "full", rk)
    f3_views = {}
    for rk in RANK_KEYS:
        f3_views[rk] = make_view(f3_prep, "F3", "full", rk)
    print(f"views built elapsed={time.time()-t0:.1f}s", flush=True)

    tune_cache = {}
    tune_params = {}
    for fold in FOLDS:
        for fee in FEES:
            for filt in FILTERS:
                for rk in RANK_KEYS:
                    for B in B_TIERS:
                        for C in CAPS:
                            if fold == "F1":
                                tkey = ("PROXY", fee, rk, B, C)
                                tview = proxy_views[(fee, rk)]
                            else:
                                tkey = ("F1", fee, filt, rk, B, C)
                                tview = views[("F1", fee, filt, rk)]
                            if tkey not in tune_cache:
                                tune_cache[tkey] = tune_rank_decay(tview, B, C)
                            tune_params[(fold, fee, filt, rk, B, C)] = dict(tune_cache[tkey])
    print(f"tuning done n_configs={len(tune_params)} elapsed={time.time()-t0:.1f}s", flush=True)

    boot = Boot(RNG_SEED, B_BOOT)
    cells_main, baselines_main = run_grid(
        "F1F2", lambda f, fe, fi, rk: views[(f, fe, fi, rk)],
        tune_params, boot, FOLDS, FEES, FILTERS, RANK_KEYS,
    )
    print(f"main grid done cells={len(cells_main)} baselines={len(baselines_main)} elapsed={time.time()-t0:.1f}s", flush=True)
    mult_main = attach_multiplicity(cells_main, "F1F2")
    baselines_main = [c for c in cells_main if c["is_baseline"]]

    f3_cells, f3_baselines = run_grid(
        "F3", lambda f, fe, fi, rk: f3_views[rk],
        tune_params, boot, ["F3"], ["taker"], ["full"], RANK_KEYS,
    )
    print(f"F3 grid done cells={len(f3_cells)} baselines={len(f3_baselines)} elapsed={time.time()-t0:.1f}s", flush=True)
    mult_f3 = attach_multiplicity(f3_cells, "F3")
    f3_baselines = [c for c in f3_cells if c["is_baseline"]]

    gates = evaluate_gates(cells_main)
    tuning_records = []
    for (fold, fee, filt, rk, B, C), v in sorted(tune_params.items()):
        tuning_records.append({
            "fold": fold, "fee": fee, "filter": filt, "rank_key": rk,
            "B": float(B), "C_max": float(C),
            "e0": v["e0"], "c": v["c"],
            "tune_mean_daily_log": v["tune_mean_daily_log"],
        })
    tuning_summary = {}
    for fold in FOLDS:
        sub = [r for r in tuning_records if r["fold"] == fold]
        counts = {}
        for r in sub:
            k = (r["e0"], r["c"])
            counts[k] = counts.get(k, 0) + 1
        top = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:10]
        tuning_summary[fold] = {
            "n_configs": len(sub),
            "top_pairs": [{"e0": e0, "c": c, "n": n} for (e0, c), n in top],
            "mean_tune_mean_daily_log": float(np.mean([r["tune_mean_daily_log"] for r in sub])) if sub else None,
        }
    tuning_params_by_config = [
        {
            "fold": r["fold"], "fee": r["fee"], "filter": r["filter"], "rank_key": r["rank_key"],
            "B": r["B"], "C_max": r["C_max"], "e0": r["e0"], "c": r["c"],
        }
        for r in tuning_records
    ]
    all_main_means = [c["mean_daily_log"] for c in cells_main]
    f3_means = [c["mean_daily_log"] for c in f3_cells]
    result = {
        "study": STUDY,
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "verdict": gates["verdict"],
        "edge": bool(gates["edge_gate"]),
        "deployable_fix": bool(gates["deployable_fix_gate"]),
        "gates": gates,
        "seed": RNG_SEED,
        "B_boot": B_BOOT,
        "design": {
            "folds": FOLDS,
            "fee_variants": FEES,
            "filters": FILTERS,
            "rank_keys": RANK_KEYS,
            "bankrolls": B_TIERS,
            "caps": CAPS,
            "policies": [{"name": p, "type": t, "K": k} for p, t, k in POLICIES],
            "baseline_policy": BASELINE_POLICY,
            "E0_GRID": E0_GRID,
            "C_GRID": C_GRID,
            "MAX_RANK": MAX_RANK,
            "FLOOR": FLOOR,
            "kelly_lambda": LAM,
            "W_max": W_MAX,
            "fee_taker": "ceil(0.07*p*(1-p)*100)/100",
            "fee_maker": "ceil(0.0175*p*(1-p)*100)/100",
            "rank_sharpe_score": "edge/sqrt(max(p*(1-p),1e-9))",
            "rank_decay_floor": "e_min(r)=e0+c*(r-1), r=1..MAX_RANK after base edge>=FLOOR filter",
            "n_main_cells": len(cells_main),
            "n_main_baselines": len(baselines_main),
            "n_f3_cells": len(f3_cells),
            "n_f3_baselines": len(f3_baselines),
            "n_tuning_configs": len(tuning_params_by_config),
        },
        "audit": {
            "panel_positive_edge_legs": int(len(pos)),
            "panel_by_fold_sport": main_by_fs,
            "n_dates_by_fold": n_dates_by_fold,
            "excluded_dates": ["11-28", "11-29"],
            "gid_overlap_F1_F2": int(len(f1g & f2g)),
            "veto30_kept": int(veto_df["veto_keep"].sum()),
            "veto30_by_fold_sport": veto_counts,
            "veto30_thresholds": {f"{k[0]}|{k[1]}": v for k, v in VETO30_THRESHOLDS.items()},
            "veto30_details": veto_audit,
            "rank_roi_taker_full_edge_floor005_equal_weight": rank_diag,
            "maker_panel_note": "maker fee stress recomputes a_eff/edge on the same taker-positive leg panel (FBQ-265 convention)",
            "proxy": proxy_audit,
            "f3": f3_audit,
            "sources": [
                "fbq014_oos_selected.parquet",
                "fs_parlay_scored_ncaab.parquet",
                "fs_nba_base.parquet",
                "fs_nhl_contracts_features.parquet",
                "fs_nfl_contracts_features.parquet",
                "fs_parlay_scored_nhl.parquet",
                "fs_parlay_scored_nfl.parquet",
                "fs_parlay_forward_legs.parquet",
                "odds_hist.db prop_lines (sqlite mode=ro only)",
                "fbq259_dispersion_risk_veto_and_stake_haircut.json thresholds",
            ],
        },
        "tuning": {
            "summary": tuning_summary,
            "note": "F1 tuned on 2023-24 prior-model proxy (full, no VETO30 available); F2 tuned on F1 actual panel with matching filter; F3 uses F2 (taker/full) tuned pairs zero-refit",
            "params_by_config": tuning_params_by_config,
        },
        "multiplicity": {"F1F2": mult_main, "F3": mult_f3},
        "policy_fold_summary": policy_fold_summary(cells_main),
        "mean_daily_log_bounds": {
            "main_min": float(min(all_main_means)),
            "main_max": float(max(all_main_means)),
            "main_n_positive": int(sum(1 for m in all_main_means if m > 0)),
            "f3_min": float(min(f3_means)),
            "f3_max": float(max(f3_means)),
            "f3_n_positive": int(sum(1 for m in f3_means if m > 0)),
        },
        "cells": cells_main,
        "baselines": baselines_main,
        "f3_cells": f3_cells,
        "f3_baselines": f3_baselines,
        "elapsed_sec": float(time.time() - t0),
    }
    with open(f"{DIR}/fbq290_optimal_topk_concentration_frontier_under_kalshi_caps.json", "w") as fh:
        json.dump(result, fh, indent=2, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    print(f"wrote JSON verdict={gates['verdict']} edge={gates['edge_gate']} deployable_fix={gates['deployable_fix_gate']} elapsed={time.time()-t0:.1f}s", flush=True)
    print(json.dumps({
        "audit_panel": len(pos),
        "main_cells": len(cells_main),
        "main_max_mean": max(all_main_means),
        "main_min_mean": min(all_main_means),
        "f3_cells": len(f3_cells),
        "f3_max_mean": max(f3_means),
        "gates_counts": {
            "edge_ci": gates["edge_ci_only_pass_count"],
            "edge_q": gates["edge_gate_pass_count"],
            "rel_ci": gates["deployable_fix_ci_only_pass_count"],
            "rel_bh": gates["deployable_fix_bh_pass_count"],
            "rel_holm": gates["deployable_fix_holm_pass_count"],
        },
        "mult": mult_main,
    }, indent=2), flush=True)
    return result


if __name__ == "__main__":
    main()

