#!/usr/bin/env python3
"""IDEA-250 paper audit + feasibility. Read-only on sources. Writes JSON/tables here only."""
from __future__ import annotations
import json, math, re, sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "nfl_alt_dispersion_2026-12-04"))
import lib  # frozen MR-29 scout-NB helpers

PT_LABEL = "America/Los_Angeles"
SEED = 20261204
B = 2000
FAMILIES = ("player_receptions", "player_reception_yds", "player_rush_yds")
MARKET_MAP = {
    "KXNFLREC": "receptions (1+ catch floors)",
    "KXNFLRECYDS": "receiving yards",
    "KXNFLRSHYDS": "rushing yards",
    "KXNFLPASSYDS": "passing yards",
    "KXNFLTD": "anytime TD",
    "KXNFLPASSTDS": "passing TDs",
    "KXNFLRRYDS": "rush+rec yards",
    "KXNFLSPREAD": "spread / alt spread",
    "KXNFLTOTAL": "total / alt total",
    "KXNFLGAME": "moneyline",
}


def load_legs_file(path):
    if not path:
        return None
    p = Path(path)
    if not p.is_absolute():
        p = ROOT / path
    if not p.exists():
        return None
    data = json.loads(p.read_text())
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for k in ("legs", "selected", "picks"):
            if isinstance(data.get(k), list):
                return data[k]
    return None


def ticker_of(lg):
    return str(lg.get("ticker") or lg.get("market_ticker") or lg.get("t") or "")


def is_nfl(lg):
    t = ticker_of(lg)
    if "KXNFL" in t:
        return True
    sport = str(lg.get("sport") or lg.get("league") or lg.get("lg") or "").lower()
    return sport == "nfl" or str(lg.get("market") or "").startswith("KXNFL")


def market_of(lg):
    t = ticker_of(lg)
    if "KXNFL" in t:
        return t.split("-")[0]
    m = str(lg.get("market") or lg.get("series") or lg.get("ser") or "")
    if m.startswith("KX"):
        return m.split("-")[0]
    return m or "unknown"


def tid(d):
    return (
        d.get("market_ticker")
        or d.get("ticker")
        or d.get("id")
        or d.get("order_id")
        or d.get("rfq_id")
        or f"{d.get('placed_at')}|{d.get('legs_file')}"
    )


def classify(lg, ticket_source=None):
    src = lg.get("probability_source") or ""
    cal = str(lg.get("calibration") or "")
    msrc = lg.get("model_source") or ""
    pmethod = lg.get("p_method") or ""
    fields = {
        k: lg[k]
        for k in ("model_p", "p", "paper_model_p", "model", "calibrated", "cal_p", "raw_p", "model_raw")
        if k in lg and lg[k] is not None
    }
    series = market_of(lg)

    if series in ("KXNFLSPREAD", "KXNFLTOTAL", "KXNFLGAME") and ticket_source in ("b29_place", "c1_place", "c3_place"):
        return {
            "path_id": "b29_gameline",
            "path": "b29/score.py NormalDist / book-implied ML (not daily_plan)",
            "code": "research/live_snipe/b29/score.py (also c1/c3)",
            "daily_plan": False,
            "haircut_applies": False,
            "has_p": bool(fields),
        }
    if series == "KXNFLREC" and ticket_source in ("b29_place", "c1_place", "c3_place"):
        return {
            "path_id": "daily_plan_receptions",
            "path": "daily_plan list_a reception floors (floor_cal r=8 + Platt; Book-NB none) via b29_A",
            "code": "scripts/daily_plan.py:list_a → engine/floor_cal.py:probability + scripts/fit_nfl_floor_diagnostic.py:reception_mean; loaded in research/live_snipe/b29/score.py from /tmp/b29_A.json",
            "daily_plan": True,
            "haircut_applies": True,  # today's haircut would, if this path were rerun now
            "has_p": bool(fields),
        }
    if "production nfl-p0-cv-selected exact pmf + cal_blend_v1 Platt" in src:
        return {
            "path_id": "pmf_cal_blend",
            "path": "nfl-p0-cv-selected PMF + engine.cal_blend Platt (no price input)",
            "code": "research/live_snipe/nov22_nfl/score.py (siblings nov22_big) → data/predictions/nfl_*.json PMF + engine/cal_blend.py:cal_prob",
            "daily_plan": False,
            "haircut_applies": False,
            "has_p": True,
        }
    if "official nfl-p0-cv-selected exact dist + tail_runtime.adjust" in src:
        return {
            "path_id": "pmf_tail_runtime",
            "path": "nfl-p0-cv-selected dist + engine.tail_runtime.adjust (no price input)",
            "code": "research/live_snipe/nov28_altparlay/score.py (nov28_safe47) → models/v2 + engine/tail_runtime.py:adjust",
            "daily_plan": False,
            "haircut_applies": False,
            "has_p": True,
        }
    if "UNCALIBRATED" in cal or "paper_model_p" in fields:
        return {
            "path_id": "forecast_quantiles_uncalibrated",
            "path": "uncalibrated paper_model_p from forecast quantiles / PMF (ranking only)",
            "code": "research/live_snipe/nov28_scan/nfl1000x/cands.py (and nov29_live500x/build.py) → data/predictions/nfl_*_v4.json quantiles",
            "daily_plan": False,
            "haircut_applies": False,
            "has_p": bool(fields),
        }
    if pmethod == "raw-uncalibrated" or (pmethod and "raw" in pmethod and "p" in fields):
        return {
            "path_id": "pmf_raw_uncalibrated",
            "path": "forecast PMF raw (p_method=raw-uncalibrated); no Platt / no daily_plan",
            "code": "research/live_snipe/nov25_altparlay and nov27_altparlay score.py → data/predictions/nfl_*.json PMF (p stored equal to raw_p)",
            "daily_plan": False,
            "haircut_applies": False,
            "has_p": True,
        }
    if "model_p" in fields and ticket_source in (
        "nov28_big_cross_sport_alt_parlay",
        "nov28_alt_game_lines_800",
        "nov28_eve",
        "nov29_live500x_blaine_live_games",
        "nov29_live40plus_blaine_live_games",
    ):
        if ticket_source.startswith("nov28"):
            return {
                "path_id": "pmf_tail_or_raw_slimmed",
                "path": "forecast PMF (ticket slimmed to model_p; builder scored via tail_runtime or raw p)",
                "code": "research/live_snipe/nov28_big/score.py + pool.py; nov28_eve/place_combo.py sets model_p=round(c['p'],4)",
                "daily_plan": False,
                "haircut_applies": False,
                "has_p": True,
            }
        return {
            "path_id": "forecast_quantiles_uncalibrated",
            "path": "uncalibrated forecast quantile/PMF model_p (live-games builder)",
            "code": "research/live_snipe/nov29_live500x/build.py → data/predictions/nfl_2026-11-29_v4.json quantiles",
            "daily_plan": False,
            "haircut_applies": False,
            "has_p": True,
        }
    if fields:
        return {
            "path_id": "other_with_p",
            "path": "has a p field but no source stamp",
            "code": "unknown",
            "daily_plan": False,
            "haircut_applies": False,
            "has_p": True,
        }
    return {
        "path_id": "no_model_p",
        "path": "no model p on the receipt (manual / API-only legs file)",
        "code": "data/real_bets/* (Blaine manual or stripped receipts)",
        "daily_plan": False,
        "haircut_applies": False,
        "has_p": False,
    }


def audit_tickets():
    combos = [json.loads(l) for l in (ROOT / "data/real_kalshi_combos.jsonl").open()]
    best = {}
    for d in combos:
        k = tid(d)
        score = 0
        if d.get("legs_file"):
            score += 10
        if isinstance(d.get("legs"), list) and d["legs"]:
            score += 5
        if d.get("placed_at"):
            score += 1
        if d.get("source") and d["source"] != "api_backfill_20261201":
            score += 2
        if k not in best or score > best[k][0]:
            best[k] = (score, d)

    tickets, rows = [], []
    for k, (_, d) in best.items():
        legs, used = [], None
        if d.get("legs_file"):
            L = load_legs_file(d["legs_file"])
            if L:
                legs, used = L, "file"
        if not legs and isinstance(d.get("legs"), list):
            legs, used = d["legs"], "inline"
        nfl = [lg for lg in legs if isinstance(lg, dict) and is_nfl(lg)]
        if not nfl:
            continue
        tickets.append(dict(id=k, placed_at=d.get("placed_at"), source=d.get("source"),
                            legs_file=d.get("legs_file"), used=used, n_nfl=len(nfl)))
        for lg in nfl:
            c = classify(lg, d.get("source"))
            rows.append(dict(
                ticket=k, placed=(d.get("placed_at") or "")[:19], source=d.get("source"),
                legs_file=d.get("legs_file"), market=market_of(lg), ticker=ticker_of(lg),
                side=str(lg.get("side") or lg.get("selection") or "").lower(),
                **c,
            ))
    return tickets, rows


def boot_ci(df, col_p, ycol="y", gcol="event_id", B=B, seed=SEED):
    """Game-clustered bootstrap of (hit-p) and Brier. Returns dict with n, games, means, CIs."""
    if df.empty:
        return None
    y = df[ycol].to_numpy(float)
    p = df[col_p].to_numpy(float)
    ok = np.isfinite(y) & np.isfinite(p)
    y, p = y[ok], p[ok]
    g = df[gcol].astype(str).to_numpy()[ok]
    n = len(y)
    games, idx = np.unique(g, return_inverse=True)
    ng = len(games)
    hit = float(y.mean())
    mp = float(p.mean())
    gap = hit - mp
    brier = float(((p - y) ** 2).mean())
    rng = np.random.default_rng(seed)
    # pre-split indices by game
    buckets = [np.where(idx == i)[0] for i in range(ng)]
    gaps = np.empty(B)
    briers = np.empty(B)
    for b in range(B):
        choose = rng.integers(0, ng, size=ng)
        ix = np.concatenate([buckets[i] for i in choose])
        yy, pp = y[ix], p[ix]
        gaps[b] = yy.mean() - pp.mean()
        briers[b] = ((pp - yy) ** 2).mean()
    def ci(a):
        lo, hi = np.quantile(a, [0.025, 0.975])
        return float(lo), float(hi)
    glo, ghi = ci(gaps)
    blo, bhi = ci(briers)
    return dict(
        n=int(n), n_games=int(ng), n_days=int(df["day"].nunique()) if "day" in df.columns else None,
        mean_p=mp, hit=hit, gap=gap, gap_lo=glo, gap_hi=ghi,
        brier=brier, brier_lo=blo, brier_hi=bhi,
        underpowered=True,
    )


def fmt_pp(x):
    return None if x is None else round(100 * x, 2)


def feasibility():
    K = pd.read_parquet(ROOT / "research/mass_search/data/k_legs.parquet")
    A = pd.read_pickle(ROOT / "research/model_continuous/nfl_alt_dispersion_2026-12-04/holdout_anchors.pkl")
    fits = json.loads((ROOT / "research/model_continuous/nfl_alt_dispersion_2026-12-04/fits.json").read_text())
    F = fits["final"]
    for mk, block in F.items():
        if "nb_bucket" in block:
            block["nb_bucket"] = {int(k): v for k, v in block["nb_bucket"].items()}
        for key in ("gamma_a", "logn_s"):
            if key in block:
                block[key] = {int(k): v for k, v in block[key].items()}

    N = K[(K.league == "nfl") & K.family.isin(FAMILIES)].copy()
    N["event_id"] = N["event_id"].astype(str)
    N["pnorm"] = N["player"].astype(str).str.strip().str.lower()
    A = A.copy()
    A["event_id"] = A["event_id"].astype(str)
    A["pnorm"] = A["pnorm"].astype(str).str.strip().str.lower()
    Aprim = A[A.asrc == "box"].copy()

    # one primary anchor per (event, player, market)
    keys = ["event_id", "pnorm", "market"]
    Adedup = Aprim.drop_duplicates(keys, keep="first")
    J = N.merge(
        Adedup[keys + ["line", "p", "gid", "actual", "asrc"]].rename(columns={"p": "book_nv", "market": "family", "line": "main_line"}),
        on=["event_id", "pnorm", "family"],
        how="left",
        indicator=True,
    )

    cov = dict(
        k_legs_nfl_family_rows=int(len(N)),
        k_legs_days=(str(N.day.min()), str(N.day.max()), int(N.day.nunique())),
        k_legs_games=int(N.event_id.nunique()),
        served_notna=int(N.model_p.notna().sum()),
        served_saturated=int(N.model_p_saturated.fillna(False).sum()) if "model_p_saturated" in N.columns else None,
        joined_box_anchor=int((J["_merge"] == "both").sum()),
        no_anchor=int((J["_merge"] == "left_only").sum()),
        overlap_games=int(len(set(N.event_id) & set(A.event_id))),
    )

    scored_frames = []
    for mk, sub in J[J["_merge"] == "both"].groupby("family"):
        te = pd.DataFrame({"line": sub["main_line"].to_numpy(float), "p": sub["book_nv"].to_numpy(float)})
        arm = "NB_POOL" if mk == "player_receptions" else "NB_BUCK"
        sf, ok = lib.price(te, mk, F[mk], arm)
        scout_yes = np.full(len(sub), np.nan)
        good = ok & sub["threshold"].notna().to_numpy()
        if good.any():
            thr = sub.loc[good, "threshold"].to_numpy(float)
            scout_yes[np.asarray(good)] = sf(thr)
        side = sub["side"].astype(str).str.lower().to_numpy()
        scout = np.where(side == "no", 1.0 - scout_yes, scout_yes)
        out = sub.copy()
        out["scout_nb"] = scout
        out["scout_arm"] = arm
        out["p_new"] = np.minimum(out["model_p"].to_numpy(float), out["scout_nb"].to_numpy(float) - 0.02)
        # clip only after min, for numerical safety of Brier
        out["p_new"] = np.clip(out["p_new"], 1e-6, 1 - 1e-6)
        scored_frames.append(out)
    S = pd.concat(scored_frames, ignore_index=True) if scored_frames else J.iloc[0:0]
    usable = S[S.model_p.notna() & S.scout_nb.notna() & S.y.notna()].copy()
    usable["binds"] = usable["p_new"] < (usable["model_p"] - 1e-12)

    def pack(df, tag):
        if df.empty:
            return dict(tag=tag, n=0, underpowered=True)
        a = boot_ci(df, "model_p")
        b = boot_ci(df, "p_new")
        d_gap = (b["gap"] - a["gap"]) if a and b else None
        d_brier = (a["brier"] - b["brier"]) if a and b else None  # positive = p_new better (lower Brier)
        # bootstrap delta by using same seed/order — recompute paired
        return dict(
            tag=tag,
            served=a,
            p_new=b,
            binds=int(df["binds"].sum()),
            bind_rate=float(df["binds"].mean()),
            mean_served=float(df.model_p.mean()),
            mean_scout=float(df.scout_nb.mean()),
            mean_p_new=float(df.p_new.mean()),
            brier_improvement=d_brier,
            gap_change=d_gap,  # p_new gap minus served gap (positive = less overconfident)
        )

    slices = []
    windows = [
        ("all_joined_Nov15-29", usable),
        ("Nov15-27_exp191_window", usable[usable.day <= "2026-11-27"]),
        ("Nov15-27_p>=.80", usable[(usable.day <= "2026-11-27") & (usable.model_p >= 0.80)]),
        ("Nov15-29_p>=.80", usable[usable.model_p >= 0.80]),
        ("Nov15-29_yes_p>=.80", usable[(usable.side.str.lower() == "yes") & (usable.model_p >= 0.80)]),
    ]
    for name, df in windows:
        slices.append(pack(df, name))
        for mk, sub in df.groupby("family"):
            slices.append(pack(sub, f"{name}|{mk}"))

    # Reproduce Exp 191 A2 served-only numbers as a check (p>=.80, Nov 15-27, no scout join required)
    A2src = N[(N.day <= "2026-11-27") & N.model_p.notna() & (N.model_p >= 0.80)].copy()
    a2 = []
    for label, sub in [
        ("yardage", A2src[A2src.family.isin(["player_reception_yds", "player_rush_yds"])]),
        ("receptions", A2src[A2src.family == "player_receptions"]),
        ("rec_yds", A2src[A2src.family == "player_reception_yds"]),
        ("rush_yds", A2src[A2src.family == "player_rush_yds"]),
        ("pass_yds", N[(N.day <= "2026-11-27") & N.model_p.notna() & (N.model_p >= 0.80) & (N.family == "player_pass_yds")]),
    ]:
        a2.append(dict(tag=f"exp191_A2_check|{label}", served=boot_ci(sub, "model_p") if not sub.empty else None,
                       n=int(len(sub)), games=int(sub.event_id.nunique()) if not sub.empty else 0,
                       days=int(sub.day.nunique()) if not sub.empty else 0))

    return dict(coverage=cov, n_usable=int(len(usable)), slices=slices, exp191_A2_check=a2,
                usable_days=(str(usable.day.min()) if len(usable) else None,
                             str(usable.day.max()) if len(usable) else None,
                             int(usable.day.nunique()) if len(usable) else 0),
                usable_games=int(usable.event_id.nunique()) if len(usable) else 0)


def main():
    tickets, rows = audit_tickets()
    mx = defaultdict(Counter)
    px = Counter()
    daily = Counter()
    unique_legs = defaultdict(set)
    for r in rows:
        mx[r["market"]][r["path_id"]] += 1
        px[r["path_id"]] += 1
        if r["daily_plan"]:
            daily[r["market"]] += 1
        unique_legs[r["market"]].add((r["ticker"], r["side"]))
    yardage_n = sum(c for m, c in ((m, sum(v.values())) for m, v in mx.items()) if m in ("KXNFLRECYDS", "KXNFLRSHYDS"))
    rec_daily = daily.get("KXNFLREC", 0)

    audit = dict(
        unique_tickets_with_nfl=len(tickets),
        nfl_ticket_leg_occurrences=len(rows),
        unique_ticker_side={m: len(s) for m, s in unique_legs.items()},
        tickets_by_source=dict(Counter(t["source"] for t in tickets)),
        market_x_path={m: dict(c) for m, c in mx.items()},
        path_totals=dict(px),
        daily_plan_leg_occurrences=int(sum(daily.values())),
        daily_plan_by_market=dict(daily),
        yardage_ticket_leg_occurrences=int(yardage_n),
        haircut_reaches_historical_yardage=False,
        haircut_reaches_sunday_yardage=False,
        tickets=[{k: t[k] for k in ("placed_at", "source", "n_nfl", "legs_file")} for t in tickets],
        path_definitions={},
    )
    # path definitions from first row of each path
    seen = {}
    for r in rows:
        if r["path_id"] not in seen:
            seen[r["path_id"]] = {k: r[k] for k in ("path", "code", "daily_plan", "haircut_applies")}
    audit["path_definitions"] = seen

    feas = feasibility()
    out = dict(audit=audit, feasibility=feas, seed=SEED, B=B, note="paper only; underpowered")
    (HERE / "results.json").write_text(json.dumps(out, indent=2, default=str))

    # compact table
    lines = ["tag n games days bind_rate mean_served mean_scout mean_pnew gap_served_pp gap_new_pp brier_served brier_new brier_impr"]
    for s in feas["slices"]:
        if not s.get("served"):
            lines.append(f"{s['tag']} n=0")
            continue
        a, b = s["served"], s["p_new"]
        lines.append(
            f"{s['tag']} n={a['n']} games={a['n_games']} days={a['n_days']} bind={s['bind_rate']:.3f} "
            f"p={a['mean_p']:.3f}->{b['mean_p']:.3f} scout={s['mean_scout']:.3f} "
            f"gap={100*a['gap']:+.2f}[{100*a['gap_lo']:+.2f},{100*a['gap_hi']:+.2f}] "
            f"-> {100*b['gap']:+.2f}[{100*b['gap_lo']:+.2f},{100*b['gap_hi']:+.2f}] "
            f"Brier {a['brier']:.4f}->{b['brier']:.4f} d={s['brier_improvement']:+.4f}"
        )
    (HERE / "feasibility_table.txt").write_text("\n".join(lines) + "\n")
    print("tickets", audit["unique_tickets_with_nfl"], "legs", audit["nfl_ticket_leg_occurrences"])
    print("daily_plan legs", audit["daily_plan_leg_occurrences"], audit["daily_plan_by_market"])
    print("paths", audit["path_totals"])
    print("usable", feas["n_usable"], "games", feas["usable_games"])
    print("\n".join(lines))


if __name__ == "__main__":
    main()
