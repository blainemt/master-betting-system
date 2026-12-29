#!/usr/bin/env python3
"""Descriptive NCAAB same-game pair dependence study (not a model look).

Uses the same retrospective explicit_close rows as the 19e3862f8 walk-forward
study (research/codex_manager/builds/2026-12-04_ncaab_wf/). Paper only.
"""
from __future__ import annotations

import json
import math
import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from dep_ratio import nearest_offset, team_is_side

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
STUDY = ROOT / "research/codex_manager/builds/2026-12-04_ncaab_wf"
COMBOS = ROOT / "data/real_kalshi_combos.jsonl"
GAME_LINES = ROOT / "data/game_lines.db"
PT = ZoneInfo("America/Los_Angeles")
SEED = 20261204
B = 2000
OFFSETS = (5, 10, 15, 20)
TAGS = ("ACa", "AEa", "AIa", "AJa", "AKa", "ALa")
# First ticket 10:39 AM PT; use last observed_pregame at or before this.
LINE_CUTOFF_UTC = pd.Timestamp("2026-12-04T18:39:00Z")


def min_games_table(games: pd.DataFrame) -> pd.DataFrame:
    """Prior same-season completed games for each team before this tip."""
    g = games.copy()
    g["start"] = pd.to_datetime(g["start_utc"], utc=True)
    g = g.sort_values(["season", "start", "game_id"])
    rows = []
    for season, part in g.groupby("season", sort=True):
        counts: dict[int, int] = {}
        for z in part.itertuples(index=False):
            h, a = int(z.home_id), int(z.away_id)
            hg, ag = counts.get(h, 0), counts.get(a, 0)
            rows.append((int(z.game_id), int(season), int(min(hg, ag)), hg, ag))
            if bool(z.final) and pd.notna(z.home_score) and pd.notna(z.away_score) and z.home_score != z.away_score:
                counts[h] = hg + 1
                counts[a] = ag + 1
    return pd.DataFrame(rows, columns=["game_id", "season_mg", "min_games", "home_prior_games", "away_prior_games"])


def load_study_games() -> pd.DataFrame:
    matches = pd.read_csv(STUDY / "retrospective_moneyline_matches.csv")
    # Same closes the study used: unique explicit_close, already merged, valid two-sided ML.
    assert matches.game_id.is_unique
    assert (matches.phase == "explicit_close").all()
    d = matches[matches.home_spread.notna() & matches.total.notna()].copy()
    d["home_spread"] = d["home_spread"].astype(float)
    d["total"] = d["total"].astype(float)
    d["home_score"] = d["home_score"].astype(float)
    d["away_score"] = d["away_score"].astype(float)
    d["total_pts"] = d["home_score"] + d["away_score"]
    d["home_margin"] = d["home_score"] - d["away_score"]
    # Favorite from the close. No pick'ems in this sample (checked).
    d["fav_is_home"] = d["home_spread"] < 0
    d["S0"] = d["home_spread"].abs()
    d["T0"] = d["total"]
    d["fav_margin"] = np.where(d["fav_is_home"], d["home_margin"], -d["home_margin"])
    d["fav_win"] = d["fav_margin"] > 0
    d["dog_win"] = d["fav_margin"] < 0
    games = pd.read_parquet(STUDY / "games_snapshot.parquet", columns=[
        "game_id", "season", "start_utc", "final", "home_id", "away_id", "home_score", "away_score"
    ])
    mg = min_games_table(games)
    d = d.merge(mg, on="game_id", how="left", validate="one_to_one")
    assert d["min_games"].notna().all()
    d["regular"] = d["min_games"] >= 5
    return d


def boot_ratio(over: np.ndarray, other: np.ndarray, joint: np.ndarray, seed: int = SEED, B: int = B) -> dict:
    n = int(len(over))
    p_over = float(over.mean()) if n else float("nan")
    p_other = float(other.mean()) if n else float("nan")
    p_joint = float(joint.mean()) if n else float("nan")
    prod = p_over * p_other
    point = (p_joint / prod) if prod > 0 else float("nan")
    if n < 2:
        return dict(n=n, p_over=p_over, p_other=p_other, p_joint=p_joint, p_product=prod,
                    ratio=point, ci_lo=None, ci_hi=None, n_boot_ok=0, seed=seed, B=B)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(B, n))
    po = over[idx].mean(axis=1)
    pr = other[idx].mean(axis=1)
    pj = joint[idx].mean(axis=1)
    denom = po * pr
    ok = denom > 0
    ratios = np.full(B, np.nan)
    ratios[ok] = pj[ok] / denom[ok]
    lo, hi = (float(v) for v in np.nanquantile(ratios, [0.025, 0.975]))
    return dict(n=n, p_over=p_over, p_other=p_other, p_joint=p_joint, p_product=prod,
                ratio=float(point), ci_lo=lo, ci_hi=hi, n_boot_ok=int(ok.sum()), seed=seed, B=B,
                upper_ci_lt_0_98=bool(hi < 0.98) if math.isfinite(hi) else False)


def cell_indicators(df: pd.DataFrame, dT: int, dS: int | None, mode: str):
    T = df["T0"].to_numpy() - dT
    over = (df["total_pts"].to_numpy() > T)
    if mode == "total_yes_spread_no_fav":
        S = df["S0"].to_numpy() + dS
        other = df["fav_margin"].to_numpy() <= S
    elif mode == "ml_yes_fav_total_yes":
        other = df["fav_win"].to_numpy()
    elif mode == "ml_yes_dog_total_yes":
        other = df["dog_win"].to_numpy()
    else:
        raise ValueError(mode)
    joint = over & other
    return over.astype(float), other.astype(float), joint.astype(float)


def measure_grid(df: pd.DataFrame, mode: str, with_spread: bool) -> list[dict]:
    rows = []
    spread_iter = OFFSETS if with_spread else (None,)
    for dT in OFFSETS:
        for dS in spread_iter:
            over, other, joint = cell_indicators(df, dT, dS, mode)
            rec = boot_ratio(over, other, joint)
            rec.update(mode=mode, d_total=dT, d_spread=dS,
                       diagonal=bool(with_spread and dT == dS),
                       n_games=int(len(df)))
            rows.append(rec)
    return rows


def measure_exact(df: pd.DataFrame, dT: float, dS: float | None, mode: str) -> dict:
    # Use the exact alt lines T0-dT, S0+dS (not snapped).
    T = df["T0"].to_numpy() - dT
    over = (df["total_pts"].to_numpy() > T).astype(float)
    if mode == "total_yes_spread_no_fav":
        S = df["S0"].to_numpy() + dS
        other = (df["fav_margin"].to_numpy() <= S).astype(float)
    elif mode == "ml_yes_fav_total_yes":
        other = df["fav_win"].to_numpy().astype(float)
    elif mode == "ml_yes_dog_total_yes":
        other = df["dog_win"].to_numpy().astype(float)
    else:
        raise ValueError(mode)
    joint = over * other  # 0/1
    rec = boot_ratio(over, other, joint)
    rec.update(mode=mode, d_total=dT, d_spread=dS, exact=True, n_games=int(len(df)))
    return rec


def load_today_book_lines() -> pd.DataFrame:
    import sqlite3
    con = sqlite3.connect(f"file:{GAME_LINES}?mode=ro", uri=True)
    ev = pd.read_sql_query(
        "SELECT event_key, source_event_id, home, away FROM game_events "
        "WHERE sport='CBB' AND game_date='2026-12-04'",
        con,
    )
    keys = list(ev.event_key)
    q = (
        "SELECT event_key, book_or_source, market, line, home_price, away_price, "
        "fetched_at, closing_status, is_open FROM game_lines WHERE event_key IN ({})"
    ).format(",".join("?" * len(keys)))
    gl = pd.read_sql_query(q, con, params=keys)
    con.close()
    gl = gl.merge(ev, on="event_key")
    gl["fetched_at"] = pd.to_datetime(gl["fetched_at"], utc=True)
    pre = gl[(gl.closing_status == "observed_pregame") & (gl.fetched_at <= LINE_CUTOFF_UTC)].copy()
    pre = pre.sort_values("fetched_at").drop_duplicates(["source_event_id", "market"], keep="last")
    rows = []
    for gid, sub in pre.groupby("source_event_id"):
        rec = {r.market: r for r in sub.itertuples()}
        sp, tot, ml = rec.get("spread"), rec.get("total"), rec.get("moneyline")
        if sp is None or tot is None:
            continue
        home_spread = float(sp.line)
        rows.append(dict(
            game_id=str(int(gid) if str(gid).isdigit() else gid),
            home=sp.home, away=sp.away,
            book=sp.book_or_source,
            home_spread=home_spread,
            total=float(tot.line),
            fetched_at=str(sp.fetched_at),
            closing_status=sp.closing_status,
            home_ml=getattr(ml, "home_price", None) if ml is not None else None,
            away_ml=getattr(ml, "away_price", None) if ml is not None else None,
            S0=abs(home_spread),
            T0=float(tot.line),
            fav_is_home=home_spread < 0,
            fav_team=(sp.home if home_spread < 0 else sp.away),
            dog_team=(sp.away if home_spread < 0 else sp.home),
        ))
    return pd.DataFrame(rows)


def load_today_tickets() -> list[dict]:
    wanted = set(TAGS)
    found = {}
    # Read from the end; file is a few MB.
    text = COMBOS.read_bytes()
    for line in text.splitlines():
        if not line:
            continue
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("tag") in wanted and "legs" in r:
            found[r["tag"]] = r
    return [found[t] for t in TAGS if t in found]


def mkt_kind(leg: dict) -> str:
    m = leg.get("market") or ""
    t = leg.get("ticker") or ""
    if "TOTAL" in m or "TOTAL" in t:
        return "TOTAL"
    if "SPREAD" in m or "SPREAD" in t:
        return "SPREAD"
    if "ML" in m or re.search(r"NCAAMB(?:ML)?-", t) or m.endswith("ML"):
        return "ML"
    return "OTHER"


def spread_team_from_leg(leg: dict) -> str:
    ys = leg.get("leg") or ""
    # "Wagner@High Point SPREAD 35.5 no (High Point wins by over 35.5 points)"
    m = re.search(r"\((.+?) wins by", ys)
    if m:
        return m.group(1).strip()
    return (leg.get("team") or "").split("@")[-1]


def ml_team_from_leg(leg: dict) -> str:
    ys = leg.get("leg") or ""
    m = re.search(r"\((.+?)\)\s*$", ys)
    if m:
        return m.group(1).strip()
    return ""


def extract_pairs(tickets: list[dict], lines: pd.DataFrame) -> tuple[list[dict], list[dict], list[dict]]:
    by_id = {str(r.game_id): r for r in lines.itertuples(index=False)}
    typ_sn, typ_ml, missing = [], [], []
    for t in tickets:
        by_game = defaultdict(list)
        for leg in t["legs"]:
            if (leg.get("sport") or "").lower() not in ("cbb", "ncaab"):
                continue
            by_game[str(leg.get("game"))].append(leg)
        for gid, legs in by_game.items():
            totals_yes = [l for l in legs if mkt_kind(l) == "TOTAL" and l.get("side") == "yes"]
            spreads_no = [l for l in legs if mkt_kind(l) == "SPREAD" and l.get("side") == "no"]
            mls_yes = [l for l in legs if mkt_kind(l) == "ML" and l.get("side") == "yes"]
            info = by_id.get(gid)
            for a in totals_yes:
                for b in spreads_no:
                    rec = _pair_record(t, gid, a, b, info, "total_yes_spread_no")
                    typ_sn.append(rec)
            for a in mls_yes:
                for b in totals_yes:
                    rec = _pair_record(t, gid, a, b, info, "ml_yes_total_yes")
                    typ_ml.append(rec)
            if (totals_yes or spreads_no or mls_yes) and info is None:
                missing.append(gid)
    return typ_sn, typ_ml, missing


def _pair_record(ticket, gid, leg_a, leg_b, info, pair_kind) -> dict:
    # typ_sn: a is TOTAL, b is SPREAD; typ_ml: a is ML, b is TOTAL
    if pair_kind == "total_yes_spread_no":
        tot, sp = leg_a, leg_b
        T_leg = float(tot["line"])
        S_leg = float(sp["line"])
        spread_team = spread_team_from_leg(sp)
    else:
        ml, tot = leg_a, leg_b
        T_leg = float(tot["line"])
        S_leg = None
        spread_team = ml_team_from_leg(ml)
        sp = ml
    base = dict(
        tag=ticket["tag"],
        game_id=str(gid),
        pair_kind=pair_kind,
        teams=(tot if pair_kind == "total_yes_spread_no" else leg_a).get("team"),
        T_leg=T_leg,
        S_leg=S_leg if pair_kind == "total_yes_spread_no" else None,
        spread_or_ml_team=spread_team,
        tot_cal_use=float((tot if pair_kind == "total_yes_spread_no" else tot).get("cal_use") or 0),
        tot_model_p=float((tot if pair_kind == "total_yes_spread_no" else tot).get("model_p") or 0),
        tot_ask=float((tot if pair_kind == "total_yes_spread_no" else tot).get("ask") or 0),
        other_cal_use=float(sp.get("cal_use") or 0),
        other_model_p=float(sp.get("model_p") or 0),
        other_ask=float(sp.get("ask") or 0),
        tot_leg=(tot if pair_kind == "total_yes_spread_no" else tot).get("leg"),
        other_leg=sp.get("leg"),
        model_joint_ticket=ticket.get("model_joint"),
        cal_joint_ticket=ticket.get("cal_joint"),
        ask_joint_ticket=ticket.get("ask_joint"),
        posted_mult=ticket.get("posted_mult"),
        n_legs=ticket.get("n_legs"),
        ts_pt=ticket.get("ts_pt"),
    )
    if info is None:
        base.update(classified="no_book_line")
        return base
    side = team_is_side(spread_team, info.home, info.away)
    fav_side = "home" if info.fav_is_home else "away"
    dog_side = "away" if info.fav_is_home else "home"
    if pair_kind == "total_yes_spread_no":
        if side == fav_side:
            role = "favorite"
        elif side == dog_side:
            role = "dog"
        else:
            role = "unmatched"
        dT = info.T0 - T_leg
        dS = (S_leg - info.S0) if role == "favorite" else None
        dS_dog = (S_leg - 0.0) if role == "dog" else None  # dog line is an absolute margin, not vs S0
        base.update(
            T0=info.T0, S0=info.S0, fav_team=info.fav_team, dog_team=info.dog_team,
            fav_is_home=bool(info.fav_is_home), book=info.book, book_fetched_at=info.fetched_at,
            home_spread=info.home_spread, team_side=side, role=role,
            d_total=dT, d_spread=dS, d_spread_dog_line=S_leg if role == "dog" else None,
            nearest_d_total=nearest_offset(dT) if dT is not None else None,
            nearest_d_spread=nearest_offset(dS) if dS is not None else None,
            classified=role,
        )
    else:
        if side == fav_side:
            role = "favorite"
        elif side == dog_side:
            role = "dog"
        else:
            role = "unmatched"
        dT = info.T0 - T_leg
        base.update(
            T0=info.T0, S0=info.S0, fav_team=info.fav_team, dog_team=info.dog_team,
            fav_is_home=bool(info.fav_is_home), book=info.book, book_fetched_at=info.fetched_at,
            home_spread=info.home_spread, team_side=side, role=role,
            d_total=dT, d_spread=None,
            nearest_d_total=nearest_offset(dT) if dT is not None else None,
            classified=role,
        )
    return base


def pack_cell(rec: dict) -> dict:
    keys = ["mode", "d_total", "d_spread", "diagonal", "n", "p_over", "p_other",
            "p_joint", "p_product", "ratio", "ci_lo", "ci_hi", "upper_ci_lt_0_98",
            "n_boot_ok", "seed", "B"]
    return {k: rec.get(k) for k in keys if k in rec or True}


def main():
    created = datetime.now(PT).isoformat(timespec="seconds")
    games = load_study_games()
    book_counts = games.book.value_counts().to_dict()
    cohorts = {
        "all": games,
        "regular": games[games.regular].copy(),
        "early": games[~games.regular].copy(),
    }
    cohort_n = {k: int(len(v)) for k, v in cohorts.items()}

    results = {
        "record_type": "descriptive_dependence_audit_not_a_model_look",
        "created_pt": created,
        "seed": SEED,
        "B": B,
        "closes": {
            "description": (
                "Same retrospective provider-labeled explicit_close rows as the "
                "19e3862f8 NCAAB walk-forward study (score.py + "
                "retrospective_closes_snapshot.parquet / retrospective_moneyline_matches.csv). "
                "One unique close per game_id already stored in the snapshot: priority 0 "
                "DraftKings, else priority 1 ESPN BET. None of these records was retrieved "
                "before tip. The 6,862-game sample is the study's valid two-sided moneyline "
                "subset; this audit further requires a non-missing home_spread and total."
            ),
            "source_commit_study": "19e3862f8cd93a0a10b6bc655819511d6e29c6e7",
            "n_study_ml": 6862,
            "n_with_spread_and_total": int(len(games)),
            "dropped_missing_spread_or_total": 6862 - int(len(games)),
            "books": book_counts,
            "priority": games.priority.value_counts().to_dict(),
            "phase": "explicit_close",
            "seasons": games.season.value_counts().to_dict(),
            "regular_definition": "min(home, away) prior same-season completed (unequal-score) games >= 5, counted from games_snapshot.parquet in tip order",
            "cohort_n": cohort_n,
        },
        "grids": {},
        "today": {},
    }

    for cname, cdf in cohorts.items():
        if cname == "early":
            # reported only as a size check; primary tables are all + regular
            results["grids"][cname] = {"n": int(len(cdf))}
            continue
        block = {"n": int(len(cdf)), "total_yes_spread_no_fav": {}, "ml_yes_fav_total_yes": {}, "ml_yes_dog_total_yes": {}}
        fav_grid = measure_grid(cdf, "total_yes_spread_no_fav", True)
        block["total_yes_spread_no_fav"]["grid"] = [pack_cell(r) for r in fav_grid]
        block["total_yes_spread_no_fav"]["diagonal"] = [pack_cell(r) for r in fav_grid if r["diagonal"]]
        block["ml_yes_fav_total_yes"]["by_total_offset"] = [pack_cell(r) for r in measure_grid(cdf, "ml_yes_fav_total_yes", False)]
        block["ml_yes_dog_total_yes"]["by_total_offset"] = [pack_cell(r) for r in measure_grid(cdf, "ml_yes_dog_total_yes", False)]
        results["grids"][cname] = block

    # Today's tickets and book lines (DraftKings observed_pregame, last at or before 10:39 AM PT)
    lines = load_today_book_lines()
    tickets = load_today_tickets()
    typ_sn, typ_ml, missing = extract_pairs(tickets, lines)

    # Exact-offset ratios for every distinct today (dT, dS) on fav pairs, plus nearest-grid.
    exact_needed = []
    for rec in typ_sn:
        if rec.get("role") == "favorite" and rec.get("d_total") is not None and rec.get("d_spread") is not None:
            exact_needed.append(("total_yes_spread_no_fav", float(rec["d_total"]), float(rec["d_spread"])))
    for rec in typ_ml:
        if rec.get("role") in ("favorite", "dog") and rec.get("d_total") is not None:
            mode = "ml_yes_fav_total_yes" if rec["role"] == "favorite" else "ml_yes_dog_total_yes"
            exact_needed.append((mode, float(rec["d_total"]), None))
    # unique
    uniq = []
    seen = set()
    for item in exact_needed:
        key = (item[0], round(item[1], 2), None if item[2] is None else round(item[2], 2))
        if key not in seen:
            seen.add(key)
            uniq.append(item)

    exact = {"all": [], "regular": []}
    for cname in ("all", "regular"):
        cdf = cohorts[cname]
        for mode, dT, dS in uniq:
            exact[cname].append(pack_cell(measure_exact(cdf, dT, dS, mode)) | {"exact": True, "mode": mode, "d_total": dT, "d_spread": dS})

    # Also measure dog-side SPREAD-NO + TOTAL-YES at the dog lines used today,
    # paired with the corresponding total offsets. Define: other = dog_margin <= S_leg
    # i.e. fav_margin >= -S_leg.
    def measure_dog_spread(df, dT, S_leg):
        T = df["T0"].to_numpy() - dT
        over = (df["total_pts"].to_numpy() > T).astype(float)
        other = (df["fav_margin"].to_numpy() >= -S_leg).astype(float)  # dog margin <= S_leg
        rec = boot_ratio(over, other, over * other)
        rec.update(mode="total_yes_spread_no_dog", d_total=dT, d_spread=S_leg, exact=True, n_games=int(len(df)))
        return rec

    dog_keys = []
    for rec in typ_sn:
        if rec.get("role") == "dog":
            dog_keys.append((round(float(rec["d_total"]), 2), float(rec["S_leg"])))
    dog_keys = sorted(set(dog_keys))
    dog_exact = {"all": [], "regular": []}
    for cname in ("all", "regular"):
        for dT, S_leg in dog_keys:
            dog_exact[cname].append(pack_cell(measure_dog_spread(cohorts[cname], dT, S_leg)) | {
                "exact": True, "mode": "total_yes_spread_no_dog", "d_total": dT, "d_spread": S_leg
            })

    # Attach ratios onto each today pair
    def find_ratio(store, mode, dT, dS):
        for r in store:
            if r.get("mode") == mode and abs(float(r["d_total"]) - dT) < 1e-9:
                if dS is None and r.get("d_spread") in (None,):
                    return r
                if r.get("d_spread") is not None and dS is not None and abs(float(r["d_spread"]) - dS) < 1e-9:
                    return r
        return None

    def attach(rec, kind):
        out = dict(rec)
        if rec.get("role") == "favorite" and kind == "sn":
            ex = find_ratio(exact["regular"], "total_yes_spread_no_fav", rec["d_total"], rec["d_spread"])
            out["ratio_regular_exact"] = ex
            # nearest grid cell
            grid = results["grids"]["regular"]["total_yes_spread_no_fav"]["grid"]
            cell = next((c for c in grid if c["d_total"] == rec["nearest_d_total"] and c["d_spread"] == rec["nearest_d_spread"]), None)
            out["ratio_regular_nearest_grid"] = cell
        elif rec.get("role") == "dog" and kind == "sn":
            ex = find_ratio(dog_exact["regular"], "total_yes_spread_no_dog", rec["d_total"], rec["S_leg"])
            out["ratio_regular_exact"] = ex
        elif rec.get("role") in ("favorite", "dog") and kind == "ml":
            mode = "ml_yes_fav_total_yes" if rec["role"] == "favorite" else "ml_yes_dog_total_yes"
            ex = find_ratio(exact["regular"], mode, rec["d_total"], None)
            out["ratio_regular_exact"] = ex
            grid = results["grids"]["regular"][mode]["by_total_offset"]
            cell = next((c for c in grid if c["d_total"] == rec["nearest_d_total"]), None)
            out["ratio_regular_nearest_grid"] = cell
        return out

    typ_sn_a = [attach(r, "sn") for r in typ_sn]
    typ_ml_a = [attach(r, "ml") for r in typ_ml]

    # Ticket-level joint impact (regular, exact ratios). Ask joint is unchanged.
    # Independent games: multiply the ticket product by the product of pair ratios.
    ticket_impact = []
    for t in tickets:
        tag = t["tag"]
        fav_sn = [r for r in typ_sn_a if r["tag"] == tag and r.get("role") == "favorite"]
        dog_sn = [r for r in typ_sn_a if r["tag"] == tag and r.get("role") == "dog"]
        fav_ml = [r for r in typ_ml_a if r["tag"] == tag and r.get("role") == "favorite"]
        def prod_ratios(rows, only_if_apply=False):
            acc = 1.0
            used = []
            for r in rows:
                ex = r.get("ratio_regular_exact") or {}
                ratio = ex.get("ratio")
                if ratio is None or not math.isfinite(ratio):
                    continue
                if only_if_apply and not ex.get("upper_ci_lt_0_98"):
                    continue
                acc *= ratio
                used.append(ratio)
            return acc, used
        # Decision rule: apply only when upper CI < 0.98
        m_apply, used_apply = prod_ratios(fav_sn + fav_ml, only_if_apply=True)
        m_allfav, used_all = prod_ratios(fav_sn + fav_ml, only_if_apply=False)
        m_dog, used_dog = prod_ratios(dog_sn, only_if_apply=True)
        mj, cj = t.get("model_joint"), t.get("cal_joint")
        ticket_impact.append(dict(
            tag=tag, n_legs=t.get("n_legs"), posted_mult=t.get("posted_mult"),
            n_fav_spread_no_pairs=len(fav_sn), n_dog_spread_no_pairs=len(dog_sn),
            n_fav_ml_total_pairs=len(fav_ml),
            model_joint=mj, cal_joint=cj, ask_joint=t.get("ask_joint"),
            multiplier_apply_rule=m_apply,
            multiplier_all_fav_exact=m_allfav,
            multiplier_dog_apply_rule=m_dog,
            model_joint_if_apply=None if mj is None else mj * m_apply,
            cal_joint_if_apply=None if cj is None else cj * m_apply,
            model_joint_if_all_fav_ratios=None if mj is None else mj * m_allfav,
            cal_joint_if_all_fav_ratios=None if cj is None else cj * m_allfav,
        ))

    results["today"] = {
        "tickets": list(TAGS),
        "book_lines": "DraftKings observed_pregame, last row at or before 2026-12-04 10:39 AM PT (18:39 UTC), from data/game_lines.db opened read-only. These are pregame lines, not closes (games not yet tipped).",
        "line_cutoff_utc": str(LINE_CUTOFF_UTC),
        "n_total_yes_spread_no_pairs": len(typ_sn_a),
        "n_fav_no_blowout": sum(1 for r in typ_sn_a if r.get("role") == "favorite"),
        "n_dog_spread_no": sum(1 for r in typ_sn_a if r.get("role") == "dog"),
        "n_unmatched_spread": sum(1 for r in typ_sn_a if r.get("role") not in ("favorite", "dog")),
        "n_ml_yes_total_yes": len(typ_ml_a),
        "n_ml_fav": sum(1 for r in typ_ml_a if r.get("role") == "favorite"),
        "n_ml_dog": sum(1 for r in typ_ml_a if r.get("role") == "dog"),
        "pairs_total_yes_spread_no": typ_sn_a,
        "pairs_ml_yes_total_yes": typ_ml_a,
        "exact_offset_ratios": exact,
        "dog_spread_exact_ratios": dog_exact,
        "ticket_impact": ticket_impact,
        "book_line_rows": lines.to_dict(orient="records"),
    }

    # Decision summary
    used_fav_cells = []
    for r in typ_sn_a:
        if r.get("role") == "favorite" and r.get("ratio_regular_exact"):
            used_fav_cells.append(r["ratio_regular_exact"])
    used_ml_cells = []
    for r in typ_ml_a:
        if r.get("role") == "favorite" and r.get("ratio_regular_exact"):
            used_ml_cells.append(r["ratio_regular_exact"])
    def any_trigger(cells):
        return [c for c in cells if c.get("upper_ci_lt_0_98")]

    results["decision"] = {
        "rule": "If a used bucket's bootstrap upper 95% CI on joint/product is < 0.98, the builder should either multiply those same-game joints by the measured ratio or ban the pair type until calibrated.",
        "fav_spread_no_used_exact_triggers": any_trigger(used_fav_cells),
        "fav_ml_total_used_exact_triggers": any_trigger(used_ml_cells),
        "n_fav_sn_triggers": len(any_trigger(used_fav_cells)),
        "n_fav_ml_triggers": len(any_trigger(used_ml_cells)),
        "grid_regular_triggers": [
            c for c in results["grids"]["regular"]["total_yes_spread_no_fav"]["grid"]
            if c.get("upper_ci_lt_0_98")
        ],
        "grid_all_triggers": [
            c for c in results["grids"]["all"]["total_yes_spread_no_fav"]["grid"]
            if c.get("upper_ci_lt_0_98")
        ],
        "ml_fav_regular_triggers": [
            c for c in results["grids"]["regular"]["ml_yes_fav_total_yes"]["by_total_offset"]
            if c.get("upper_ci_lt_0_98")
        ],
        "ml_dog_regular_triggers": [
            c for c in results["grids"]["regular"]["ml_yes_dog_total_yes"]["by_total_offset"]
            if c.get("upper_ci_lt_0_98")
        ],
    }

    # Slim lookup table for the helper
    lookup = {
        "meta": {
            "created_pt": created,
            "seed": SEED,
            "B": B,
            "closes": results["closes"]["description"],
            "source_study_commit": "19e3862f8cd93a0a10b6bc655819511d6e29c6e7",
            "regular_definition": results["closes"]["regular_definition"],
            "cohort_n": cohort_n,
            "record_type": "descriptive_dependence_audit_not_a_model_look",
            "apply_rule": "multiply joint by ratio when ci_hi < 0.98; otherwise 1.0",
            "default_cohort": "regular",
        },
        "offsets": list(OFFSETS),
        "cells": {},
    }
    for cname in ("all", "regular"):
        lookup["cells"][cname] = {
            "total_yes_spread_no_fav": results["grids"][cname]["total_yes_spread_no_fav"]["grid"],
            "ml_yes_fav_total_yes": results["grids"][cname]["ml_yes_fav_total_yes"]["by_total_offset"],
            "ml_yes_dog_total_yes": results["grids"][cname]["ml_yes_dog_total_yes"]["by_total_offset"],
            "total_yes_spread_no_fav_exact_today": exact[cname],
            "total_yes_spread_no_dog_exact_today": dog_exact[cname],
        }

    (HERE / "results.json").write_text(json.dumps(results, indent=2, default=str) + "\n")
    (HERE / "ratios.json").write_text(json.dumps(lookup, indent=2, default=str) + "\n")
    pd.DataFrame(typ_sn_a).to_csv(HERE / "today_pairs_total_yes_spread_no.csv", index=False)
    pd.DataFrame(typ_ml_a).to_csv(HERE / "today_pairs_ml_yes_total_yes.csv", index=False)
    pd.DataFrame(ticket_impact).to_csv(HERE / "today_ticket_impact.csv", index=False)

    # stdout summary
    def fmt(c):
        if not c or c.get("ratio") is None:
            return "NA"
        lo = c.get("ci_lo"); hi = c.get("ci_hi")
        flag = " TRIGGER" if c.get("upper_ci_lt_0_98") else ""
        return f"n={c['n']}  Pjoint={c['p_joint']:.4f}  Pprod={c['p_product']:.4f}  ratio={c['ratio']:.4f}  CI[{lo:.4f},{hi:.4f}]{flag}"

    print(f"created {created}")
    print("cohort n", cohort_n, "books", book_counts)
    print("\n===== TOTAL YES + FAV SPREAD NO, regular cohort, full grid =====")
    for r in results["grids"]["regular"]["total_yes_spread_no_fav"]["grid"]:
        print(f"  dT={r['d_total']:>2} dS={r['d_spread']:>2} {'diag' if r['diagonal'] else '    '}  {fmt(r)}")
    print("\n===== same, all 6832 =====")
    for r in results["grids"]["all"]["total_yes_spread_no_fav"]["grid"]:
        print(f"  dT={r['d_total']:>2} dS={r['d_spread']:>2} {'diag' if r['diagonal'] else '    '}  {fmt(r)}")
    print("\n===== ML FAV YES + TOTAL YES, regular =====")
    for r in results["grids"]["regular"]["ml_yes_fav_total_yes"]["by_total_offset"]:
        print(f"  dT={r['d_total']:>2}  {fmt(r)}")
    print("\n===== ML DOG YES + TOTAL YES, regular =====")
    for r in results["grids"]["regular"]["ml_yes_dog_total_yes"]["by_total_offset"]:
        print(f"  dT={r['d_total']:>2}  {fmt(r)}")
    print("\n===== today pairs =====")
    print("TY+SN", len(typ_sn_a), "fav", results["today"]["n_fav_no_blowout"], "dog", results["today"]["n_dog_spread_no"])
    print("ML+TY", len(typ_ml_a), "fav", results["today"]["n_ml_fav"], "dog", results["today"]["n_ml_dog"])
    for r in typ_sn_a:
        ex = r.get("ratio_regular_exact") or {}
        print(f"  {r['tag']} {r['teams']} T{r['T_leg']} S{r['S_leg']} role={r.get('role')} dT={r.get('d_total')} dS={r.get('d_spread')} ratio={ex.get('ratio')} hi={ex.get('ci_hi')} trigger={ex.get('upper_ci_lt_0_98')}")
    print("\n===== ticket impact =====")
    for r in ticket_impact:
        print(r)
    print("wrote", HERE / "results.json")


if __name__ == "__main__":
    main()
