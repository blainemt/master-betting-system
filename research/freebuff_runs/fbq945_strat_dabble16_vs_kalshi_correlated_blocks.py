#!/usr/bin/env python3
"""FBQ-945: 16-leg Dabble slips versus Kalshi combos: correlated blocks, flex payouts and venue choice.

Research-only evaluation. Reads local derived files; never writes to databases.
Preregistered primary test is defined in PREREGISTRATION before scoring.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import time
from collections import defaultdict
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

ROOT = Path("/workspace/master-betting")
RUNS = ROOT / "research/freebuff_runs"
WORK = RUNS / "fbq945_work"
WORK.mkdir(parents=True, exist_ok=True)

REPORT = RUNS / "fbq945_strat_dabble16_vs_kalshi_correlated_blocks.md"
METRICS = RUNS / "fbq945_strat_dabble16_vs_kalshi_correlated_blocks.json"
LEDGER = WORK / "multiple_testing_ledger.csv"
PREDS = RUNS / "fbq945_strat_dabble16_vs_kalshi_correlated_blocks_preds.csv"

F3_LEGS = WORK / "f3_dec2026_legs.parquet"
FS_LEGS = ROOT / "research/runpod_gpu/payload/fs_parlay_legs.parquet"
COMBO_LEGS = ROOT / "research/runpod_gpu/batch19_build/data/kalshi_combo_legs.parquet"
REAL_COMBOS = ROOT / "data/real_kalshi_combos.jsonl"
PAYOUT_JSON = ROOT / "data/dabble_payouts.json"
REAL_ENTRIES = ROOT / "data/real_entries.jsonl"
SLIPS_SUMMARY = ROOT / "data/iteration/dabble_2026-12-29/dabble_slips_summary.json"

SEED = 945
N_BOOT = 600
N_BASE_PER_DATE = 16
LAMBDAS = [1.0, 0.75, 0.50, 0.25, 0.10]
LIFT_CLIP = (0.25, 2.50)

PREREGISTRATION = {
    "study": "FBQ-945",
    "registered_before_scoring": True,
    "primary_test": (
        "Historical OOS fold H2 (train seasons through 2024-25 -> test 2025-26): "
        "mean realized fee-adjusted Dabble 16-leg Hedge ROI of matched 16-leg slips with "
        "2 positive same-game moneyline+spread blocks minus price-matched 0-block placebo ROI."
    ),
    "primary_direction": "positive same-game block (higher train-estimated pair lift partner side)",
    "both_directions": [
        "positive block: partner side with higher train-estimated same-game pair lift",
        "negative block: partner side with lower train-estimated same-game pair lift",
    ],
    "matched_design": (
        "Per ET date, 16 legs from 16 distinct games for 0-block; 1-block adds a same-game "
        "moneyline+spread partner in one game and drops a price-matched leg from another game; "
        "2-block does this in two games and drops two price-matched legs. Base legs, dropped legs "
        "and partner legs are matched on market fair probability. 0-block matched slip is the "
        "price-matched placebo."
    ),
    "payout_schedule": "Dabble US 16-leg Hedge standard table from data/dabble_payouts.json",
    "sensitivities": {
        "same_game_multiplier_haircut_lambdas": LAMBDAS,
        "pair_lift_lambda_clip": list(LIFT_CLIP),
        "kalshi_fee_models": ["observed_real_combo_fee_pattern", "canonical_ceil_per_contract"],
        "kalshi_combo_markup": "median real 16-leg combo yes_price / product(leg_single_ask), diagnostic only",
        "correlation_directions": ["positive", "negative"],
        "blocks": [0, 1, 2],
    },
    "splits": {
        "historical_H1": "train 2023-24 -> test 2024-25 (no 2023-24 NCAAB game contracts; lift prior=1)",
        "historical_H2": "train through 2024-25 -> test 2025-26 (lift fit on 2024-25 only)",
        "F3_Dec2026": "canonical FBQ-911 Design B folds from quote_time_log+results: 12-03..06 -> 12-07..13; <=12-13 -> 12-16..18; <=12-18 -> 12-21..27",
    },
    "guardrails": [
        "No translated_main_fair rows in any ROI/EDGE claim.",
        "Real-vig consensus_main/book_game_contract and real Kalshi asks only.",
        "UTC timestamps converted to America/New_York ET slate_date.",
        "Full Dec-2026 F3 panel from quote_time_log joined to results.jsonl (15+ dates, 23k+ legs).",
        "No maker-ROI claim; no maker simulation required.",
        "No same-game product used as executable SGP ROI; Kalshi constructed-combo price is diagnostic.",
    ],
}
PREREGISTRATION["preregistered_at_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def log(msg: str) -> None:
    print(f"[fbq945] {msg}", flush=True)


def connect() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.execute("PRAGMA threads=2")
    con.execute("PRAGMA memory_limit='1500MB'")
    return con


def load_payouts() -> dict:
    d = json.load(open(PAYOUT_JSON))
    hedge16 = d["hedge"]["16"]
    table = {int(k): float(v) for k, v in hedge16.items()}
    rules = d["rules"]
    # Verified via local code: 16-leg all-in absent, hedge has 0..6 miss tiers.
    assert "16" not in d["all_in"], "unexpected 16-leg all-in table"
    assert table == {0: 10000.0, 1: 250.0, 2: 20.0, 3: 8.0, 4: 3.0, 5: 1.0, 6: 0.5}
    out = {
        "source": d.get("_source"),
        "hedge16": {str(k): v for k, v in sorted(table.items())},
        "all_in_max_legs": max(int(k) for k in d["all_in"]),
        "rules": rules,
        "break_even_16_hedge": break_even(16, table),
    }
    # logged real entries context
    entries = [json.loads(l) for l in open(REAL_ENTRIES) if l.strip()]
    dab = [e for e in entries if e.get("venue") == "Dabble US"]
    out["logged_real_dabble_entries"] = [
        {
            "placed_at": e.get("placed_at"),
            "mode": e.get("mode"),
            "size": e.get("size"),
            "saved_multiplier": e.get("multiplier"),
            "stake": e.get("stake"),
            "potential": e.get("potential"),
            "legs": len(e.get("legs", [])),
        }
        for e in dab
    ]
    if SLIPS_SUMMARY.exists():
        s = json.load(open(SLIPS_SUMMARY))
        out["logged_slips_summary"] = {
            "window": s.get("window"),
            "payout_source": s.get("payout_source"),
            "break_even": s.get("break_even"),
        }
        # Compact counts only
        slips = s.get("slips", [])
        if isinstance(slips, list) and slips:
            modes = defaultdict(int)
            n_ret = 0
            for x in slips:
                modes[str(x.get("mode"))] += 1
                if x.get("actual_return_x") is not None:
                    n_ret += 1
            out["logged_slips_summary"].update({
                "n_slips": len(slips),
                "modes": dict(modes),
                "n_with_actual_return": n_ret,
            })
        elif isinstance(slips, dict):
            out["logged_slips_summary"]["n_slips"] = len(slips)
    return out


def break_even(n: int, table: dict[int, float]) -> float:
    lo, hi = 0.0, 1.0
    for _ in range(80):
        p = (lo + hi) / 2.0
        ev = 0.0
        for misses, mult in table.items():
            # misses = n - hits
            hits = n - misses
            if 0 <= hits <= n:
                ev += math.comb(n, hits) * (p ** hits) * ((1 - p) ** misses) * mult
        if ev < 1.0:
            lo = p
        else:
            hi = p
    return (lo + hi) / 2.0


def build_f3_panel(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    sql = f"""
    COPY (
    WITH snap AS (
     SELECT ticker, side, sport, series, market_type, event_ticker, game_key, line, player, team, injury_status,
            ask, bid, mid, model_p, game_start_utc, minutes_to_tip, snapshot_ts_utc, main_line_rank,
            row_number() over (partition by ticker, side order by abs(minutes_to_tip-60), snapshot_ts_utc DESC) rn
     FROM read_parquet('{ROOT}/research/model_continuous/quote_time_log/log/*.parquet', union_by_name=true)
     WHERE game_start_utc >= '2026-12-02T00:00:00+00:00' AND game_start_utc < '2026-12-29T00:00:00+00:00'
       AND minutes_to_tip BETWEEN 50 AND 70 AND ask_valid AND ask IS NOT NULL AND bid IS NOT NULL
       AND ask > bid AND (ask-bid) <= 0.05 AND ask BETWEEN 0.05 AND 0.97 AND pregame
    ), r AS (
     SELECT ticker, lower(result) result
     FROM read_json_auto('{ROOT}/research/forward_tracker/results.jsonl')
     WHERE status='finalized' AND lower(result) IN ('yes','no')
    ), j AS (
     SELECT s.*, r.result,
       CASE WHEN lower(s.side)='yes' AND r.result='yes' THEN 1
            WHEN lower(s.side)='no' AND r.result='no' THEN 1 ELSE 0 END hit,
       CAST(timezone('America/New_York', CAST(s.game_start_utc AS TIMESTAMPTZ)) AS DATE) et_date
     FROM snap s JOIN r ON s.ticker=r.ticker WHERE s.rn=1
    )
    SELECT * EXCLUDE(rn), (ask-bid) AS spread
    FROM j WHERE et_date BETWEEN DATE '2026-12-03' AND DATE '2026-12-27'
    ) TO '{F3_LEGS}' (FORMAT PARQUET)
    """
    con.execute(sql)
    df = con.execute(f"SELECT * FROM read_parquet('{F3_LEGS}')").df()
    return df


def load_hist_ncaab(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    q = f"""
    SELECT season, date, gid, player_key, market, side, line, ask, fair, hit, price_source
    FROM read_parquet('{FS_LEGS}')
    WHERE price_source='book_game_contract'
      AND market IN ('moneyline','spread','total')
      AND side IN ('YES','NO')
      AND hit IN (0,1)
      AND fair BETWEEN 0.30 AND 0.70
      AND ask BETWEEN 0.30 AND 0.80
      AND ask >= fair AND (ask - fair) <= 0.05
      AND season IN ('2024-25','2025-26')
    """
    df = con.execute(q).df()
    df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
    return df


def estimate_pair_lifts_hist(df: pd.DataFrame, seasons: list[str] | None = None) -> dict:
    d = df if seasons is None else df[df["season"].isin(seasons)]
    ml = d[d["market"] == "moneyline"][["date","gid","side","fair","hit"]]
    sp = d[d["market"] == "spread"][["date","gid","side","fair","hit"]]
    j = ml.merge(sp, on=["date","gid"], suffixes=("_ml","_sp"))
    if len(j) == 0:
        return {"n_pairs": 0, "types": {}, "positive": 1.0, "negative": 1.0, "same": 1.0, "opp": 1.0}
    j["type"] = j.apply(lambda r: f"ml_{r['side_ml']}_sp_{r['side_sp']}", axis=1)
    j["same"] = j["side_ml"] == j["side_sp"]
    def lift(g):
        den = float((g["fair_ml"] * g["fair_sp"]).sum())
        num = float((g["hit_ml"] * g["hit_sp"]).sum())
        return num / den if den > 0 else 1.0
    types = {}
    for t, g in j.groupby("type"):
        L = lift(g)
        types[t] = {"n": int(len(g)), "lift": float(L), "joint_hit_rate": float((g.hit_ml*g.hit_sp).mean()),
                    "mean_p_prod": float((g.fair_ml*g.fair_sp).mean())}
    same = j[j["same"]]
    opp = j[~j["same"]]
    return {
        "n_pairs": int(len(j)),
        "types": types,
        "same": float(lift(same)) if len(same) else 1.0,
        "opp": float(lift(opp)) if len(opp) else 1.0,
        "positive": float(max(v["lift"] for v in types.values())) if types else 1.0,
        "negative": float(min(v["lift"] for v in types.values())) if types else 1.0,
        "n_same": int(len(same)),
        "n_opp": int(len(opp)),
    }


def prepare_hist_pool(df: pd.DataFrame) -> pd.DataFrame:
    # one row per date,gid,market,side; deterministic de-dupe if any
    d = df.sort_values(["date","gid","market","side","fair"]).drop_duplicates(
        ["date","gid","market","side"], keep="first"
    ).copy()
    d["p"] = d["fair"].astype(float)
    return d


def canonical_f3_ncaab(df: pd.DataFrame) -> pd.DataFrame:
    d = df[(df["sport"] == "NCAAB") & df["market_type"].isin(["moneyline","spread","total"])].copy()
    d = d[d["mid"].notna() & d["side"].notna()]
    d = d[d["mid"].between(0.30, 0.70) & d["ask"].between(0.30, 0.80)]
    d["market"] = d["market_type"]
    d["side_norm"] = d["side"].astype(str).str.upper()
    d = d.sort_values(["et_date","game_key","market","side_norm","mid","ask"])
    d["rn"] = d.groupby(["et_date","game_key","market","side_norm"]).cumcount() + 1
    # closest to 0.5, tie by lower ask
    d["dist"] = (d["mid"] - 0.5).abs()
    d = d.sort_values(["et_date","game_key","market","side_norm","dist","ask"])
    d = d.groupby(["et_date","game_key","market","side_norm"], as_index=False).head(1)
    d["p"] = d["mid"].astype(float)
    d["date"] = d["et_date"].astype(str)
    d["gid"] = d["game_key"]
    return d


def estimate_pair_lifts_f3_panel(f3n: pd.DataFrame, train_dates: list[str]) -> dict:
    """Estimate same-game pair lifts from training dates across all NCAAB game-line market pairs."""
    d = f3n[f3n["date"].isin(train_dates)]
    mkts = ["moneyline", "spread", "total"]
    frames = {}
    for m in mkts:
        sub = d[d["market"] == m][["date", "gid", "side_norm", "p", "hit"]].copy()
        sub = sub.rename(columns={"side_norm": f"side_{m}", "p": f"p_{m}", "hit": f"hit_{m}"})
        frames[m] = sub
    accum = {}
    total_n = 0
    for i in range(len(mkts)):
        for j in range(i + 1, len(mkts)):
            m1, m2 = mkts[i], mkts[j]
            a, b = frames[m1], frames[m2]
            if len(a) == 0 or len(b) == 0:
                continue
            jj = a.merge(b, on=["date", "gid"])
            if len(jj) == 0:
                continue
            total_n += int(len(jj))
            jj["type"] = [pair_type_key(m1, x, m2, y) for x, y in zip(jj[f"side_{m1}"], jj[f"side_{m2}"])]
            for t, g in jj.groupby("type"):
                num = float((g[f"hit_{m1}"] * g[f"hit_{m2}"]).sum())
                den = float((g[f"p_{m1}"] * g[f"p_{m2}"]).sum())
                acc = accum.setdefault(t, {"n": 0, "num": 0.0, "den": 0.0})
                acc["n"] += int(len(g)); acc["num"] += num; acc["den"] += den
    types = {t: {"n": int(v["n"]), "lift": float(v["num"] / v["den"]) if v["den"] > 0 else 1.0} for t, v in accum.items()}
    return {"n_pairs": total_n, "types": types}


def build_game_options_hist(d: pd.DataFrame) -> dict[str, list[dict]]:
    """Return per-date list of game option dicts for historical NCAAB game contracts."""
    out = {}
    for date, g in d.groupby("date"):
        games = []
        for gid, gg in g.groupby("gid"):
            rows = []
            for _, r in gg.iterrows():
                rows.append({
                    "leg_id": f"{date}|{gid}|{r['market']}|{r['side']}",
                    "date": date, "gid": gid, "market": r["market"], "side": r["side"],
                    "p": float(r["p"]), "ask": float(r["ask"]), "hit": int(r["hit"]),
                    "price_source": "book_game_contract",
                })
            games.append({"gid": gid, "legs": rows})
        out[date] = games
    return out


def build_game_options_f3(df: pd.DataFrame, f3n: pd.DataFrame) -> dict[str, list[dict]]:
    """F3 per-date game options: NCAAB game lines canonical + NBA/NHL prop rows canonical."""
    out = {}
    # NCAAB canonical game lines
    ncaab_map = {}
    for _, r in f3n.iterrows():
        ncaab_map.setdefault(r["date"], []).append({
            "leg_id": f"F3|{r['date']}|{r['gid']}|NCAAB|{r['market']}|{r['side_norm']}",
            "date": r["date"], "gid": r["gid"], "market": r["market"], "side": r["side_norm"],
            "p": float(r["p"]), "ask": float(r["ask"]), "hit": int(r["hit"]),
            "price_source": "kalshi_ask",
        })
    # Props: one row per date,gid,market,side,line? choose near 0.5 canonical per date,gid,market,side,line
    prop = df[(df["sport"].isin(["NBA","NHL"])) & df["market_type"].astype(str).str.startswith("prop_")].copy()
    prop = prop[prop["mid"].notna() & prop["ask"].notna()]
    prop = prop[prop["mid"].between(0.30, 0.70) & prop["ask"].between(0.30, 0.80)]
    prop["side_norm"] = prop["side"].astype(str).str.upper()
    prop["date"] = prop["et_date"].astype(str)
    prop["market"] = prop["market_type"]
    prop["gid"] = prop["game_key"]
    prop["player_key"] = prop["player"].fillna(prop["ticker"]).astype(str)
    # keep a small deterministic subset of prop contracts per game: closest to 0.5 per (date,gid,player,market,side)
    prop["dist"] = (prop["mid"] - 0.5).abs()
    prop = prop.sort_values(["date","gid","player_key","market","side_norm","dist","ask"])
    prop = prop.groupby(["date","gid","player_key","market","side_norm"], as_index=False).head(1)
    # cap props per game to keep sampling manageable? keep all, random per game anyway
    props_by = defaultdict(list)
    for _, r in prop.iterrows():
        props_by[(r["date"], r["gid"])].append({
            "leg_id": f"F3|{r['date']}|{r['gid']}|{r['player_key']}|{r['market']}|{r['side_norm']}|{r['line']}",
            "date": r["date"], "gid": r["gid"], "market": r["market"], "side": r["side_norm"],
            "p": float(r["mid"]), "ask": float(r["ask"]), "hit": int(r["hit"]),
            "price_source": "kalshi_ask", "player": r["player_key"],
        })
    dates = sorted(set(df["et_date"].astype(str).unique()))
    for date in dates:
        games_map = defaultdict(list)
        for leg in ncaab_map.get(date, []):
            games_map[leg["gid"]].append(leg)
        for (dd, gid), legs in props_by.items():
            if dd == date and len(legs) > 0:
                # sample one prop leg per game deterministically later; store options list under same gid
                games_map[gid].extend(legs)
        out[date] = [{"gid": gid, "legs": legs} for gid, legs in games_map.items()]
    return out


def game_block_capable(game: dict, markets=("moneyline","spread")) -> bool:
    have = defaultdict(set)
    for leg in game["legs"]:
        if leg["market"] in markets:
            have[leg["market"]].add(str(leg["side"]).upper())
    # At least two distinct markets must each have both sides available.
    return sum(1 for m in markets if len(have[m]) >= 2) >= 2


def pick_single_leg(game: dict, rng: np.random.Generator, prefer_markets: tuple | None = None) -> dict:
    legs = game["legs"]
    if prefer_markets:
        cand = [x for x in legs if x["market"] in prefer_markets]
        if cand:
            legs = cand
    return legs[int(rng.integers(0, len(legs)))]


def pair_type_key(base_market: str, base_side: str, partner_market: str, partner_side: str) -> str:
    code = {"moneyline": "ml", "spread": "sp", "total": "tot"}
    order = {"ml": 0, "sp": 1, "tot": 2}
    a = (code.get(base_market, base_market), str(base_side).upper())
    b = (code.get(partner_market, partner_market), str(partner_side).upper())
    if order.get(a[0], 9) > order.get(b[0], 9) or (order.get(a[0], 9) == order.get(b[0], 9) and a[0] > b[0]):
        a, b = b, a
    return f"{a[0]}_{a[1]}_{b[0]}_{b[1]}"


def lift_lookup(type_key: str, lifts: dict | None, default: float = 1.0) -> float:
    if not lifts:
        return default
    t = lifts.get("types", {})
    if type_key in t:
        return float(t[type_key].get("lift", default))
    return default


def choose_partner(game: dict, base_leg: dict, direction: str, lifts: dict | None, structural: bool = False,
                   block_markets=("moneyline", "spread")) -> dict | None:
    """Choose partner from another same-game market; positive picks higher-lift side, negative lower."""
    have = defaultdict(set)
    for leg in game["legs"]:
        if leg["market"] in block_markets:
            have[leg["market"]].add(str(leg["side"]).upper())
    other_markets = [m for m in have if m != base_leg["market"] and len(have[m]) >= 2]
    if not other_markets:
        return None
    cands_by_market = {}
    for m in sorted(other_markets):
        by_side = {}
        for x in sorted([l for l in game["legs"] if l["market"] == m], key=lambda z: (str(z.get("side")), z["leg_id"])):
            by_side.setdefault(str(x["side"]).upper(), x)
        cands_by_market[m] = by_side
    options = []
    for m, by_side in cands_by_market.items():
        for side, leg in by_side.items():
            tkey = pair_type_key(base_leg["market"], base_leg["side"], m, side)
            L = lift_lookup(tkey, lifts, default=1.0)
            options.append((L, m, side, leg, tkey))
    bside = str(base_leg["side"]).upper()
    all_l_same = len({round(x[0], 10) for x in options}) == 1
    opts = []
    for L, m, side, leg, tkey in options:
        same = (side == bside)
        if structural or lifts is None or all_l_same:
            score = 1.0 if (direction == "positive" and same) else (1.0 if (direction == "negative" and not same) else 0.0)
            # prefer ml<->spread (primary historical) when tied structurally
            pref = 0 if {m, base_leg["market"]} == {"moneyline", "spread"} else 1
            opts.append((score, -pref, L, side, leg, tkey, m))
        else:
            score = L if direction == "positive" else -L
            opts.append((score, 0, L, side, leg, tkey, m))
    opts.sort(key=lambda z: (-z[0], z[1], z[3], z[4], z[5]))
    best = opts[0]
    if best[0] == 0.0:
        return None
    return {"leg": best[4], "lift": float(best[2]), "type": best[5], "market": best[6]}


def make_base_slip(games_by_date: dict, date: str, rng: np.random.Generator, all_games: list[dict],
                   block_games: list[dict], n_games: int = 16, block_markets=("moneyline", "spread")) -> dict | None:
    if len(all_games) < n_games or len(block_games) < 2:
        return None
    # choose 2 block games
    bsel = rng.choice(len(block_games), size=2, replace=False)
    chosen_block = [block_games[int(i)] for i in bsel]
    chosen_ids = {g["gid"] for g in chosen_block}
    others = [g for g in all_games if g["gid"] not in chosen_ids]
    need = n_games - len(chosen_block)
    if len(others) < need:
        return None
    osel = rng.choice(len(others), size=need, replace=False)
    chosen_others = [others[int(i)] for i in osel]
    base_legs = []
    for g in chosen_block:
        leg = pick_single_leg(g, rng, prefer_markets=block_markets)
        base_legs.append({"game": g, "leg": leg, "is_block": True})
    for g in chosen_others:
        leg = pick_single_leg(g, rng, prefer_markets=None)
        base_legs.append({"game": g, "leg": leg, "is_block": False})
    return {"base_items": base_legs, "block_items": [x for x in base_legs if x["is_block"]]}


def make_variant(base: dict, k: int, direction: str, lifts: dict | None, structural: bool,
                 block_markets=("moneyline", "spread")) -> dict | None:
    items = list(base["base_items"])
    block_items = base["block_items"]
    base_legs = [x["leg"] for x in items]
    used_gids = [x["leg"]["gid"] for x in items]
    if k == 0:
        legs = [dict(x) for x in base_legs]
        return {"legs": legs, "blocks": [], "dropped": []}
    if k > len(block_items):
        return None
    added = []
    block_pairs = []
    block_gids_used = set()
    for bi in range(k):
        item = block_items[bi]
        partner = choose_partner(item["game"], item["leg"], direction, lifts, structural=structural, block_markets=block_markets)
        if partner is None:
            return None
        p_leg = partner["leg"]
        if p_leg["gid"] in used_gids and p_leg["gid"] not in block_gids_used:
            # same game as base block leg is intended; okay
            pass
        added.append((item, p_leg, partner))
        block_gids_used.add(item["leg"]["gid"])
    # non-block items available to drop
    drop_pool = [i for i, it in enumerate(items) if not it["is_block"]]
    if len(drop_pool) < k:
        return None
    # match dropped base legs to added partner p (greedy sorted)
    partner_ps = [x[1]["p"] for x in added]
    drop_choices = []
    pool = list(drop_pool)
    for pp in sorted(partner_ps):
        best_i = min(pool, key=lambda idx: abs(items[idx]["leg"]["p"] - pp))
        drop_choices.append(best_i)
        pool.remove(best_i)
    drop_set = set(drop_choices)
    legs = []
    for i, it in enumerate(items):
        if i in drop_set:
            continue
        legs.append(dict(it["leg"]))
    for it, p_leg, partner in added:
        legs.append(dict(p_leg))
        block_pairs.append({
            "leg_a_id": it["leg"]["leg_id"],
            "leg_b_id": p_leg["leg_id"],
            "p_a": float(it["leg"]["p"]),
            "p_b": float(p_leg["p"]),
            "lift": float(partner["lift"]),
            "type": partner["type"],
            "gid": it["leg"]["gid"],
            "direction": direction,
        })
    if len(legs) != 16:
        return None
    # ensure unique leg ids
    if len({x["leg_id"] for x in legs}) != 16:
        return None
    return {"legs": legs, "blocks": block_pairs, "dropped": [items[i]["leg"]["gid"] for i in drop_choices]}


def expected_dist(p_singles: list[float], blocks: list[tuple[float, float, float]]) -> np.ndarray:
    d = np.array([1.0])
    for p in p_singles:
        d = np.convolve(d, [1.0 - p, p])
    for p1, p2, L in blocks:
        p11 = float(L * p1 * p2)
        p11 = min(max(p11, max(0.0, p1 + p2 - 1.0)), min(p1, p2))
        q0 = 1.0 - p1 - p2 + p11
        q1 = p1 + p2 - 2.0 * p11
        q2 = p11
        d = np.convolve(d, [q0, q1, q2])
    return d


def flex_expectation_dist(d: np.ndarray, table: dict[int, float]) -> float:
    n = len(d) - 1
    ev = 0.0
    for hits, prob in enumerate(d):
        misses = n - hits
        ev += float(prob) * table.get(misses, 0.0)
    return float(ev)


def slip_eval(legs: list[dict], blocks: list[dict], lifts_override: list[float] | None = None) -> dict:
    p_all = [float(x["p"]) for x in legs]
    hit_sum = int(sum(int(x["hit"]) for x in legs))
    # blocks pairing: find p's from block records; if override lifts supplied replace
    block_tuples = []
    for i, b in enumerate(blocks):
        L = float(b["lift"]) if lifts_override is None else float(lifts_override[i])
        block_tuples.append((float(b["p_a"]), float(b["p_b"]), L))
    # singles: remove block members by leg id
    block_ids = set()
    for b in blocks:
        block_ids.add(b["leg_a_id"]); block_ids.add(b["leg_b_id"])
    singles = [float(x["p"]) for x in legs if x["leg_id"] not in block_ids]
    d_model = expected_dist(singles, block_tuples)
    d_ind = expected_dist(singles, [(b[0], b[1], 1.0) for b in block_tuples])
    return {
        "p_all": p_all,
        "hits": hit_sum,
        "misses": 16 - hit_sum,
        "d_model": d_model,
        "d_ind": d_ind,
        "p_allhit_model": float(d_model[16]),
        "p_allhit_ind": float(d_ind[16]),
        "exp_flex_model": flex_expectation_dist(d_model, PAYOUT_TABLE),
        "exp_flex_ind": flex_expectation_dist(d_ind, PAYOUT_TABLE),
    }


def bootstrap_mean_ci(values: np.ndarray, clusters: np.ndarray, n_boot: int = N_BOOT, seed: int = SEED):
    """Cluster bootstrap 95% CI and two-sided bootstrap p for mean vs 0."""
    values = np.asarray(values, dtype=float)
    clusters = np.asarray(clusters)
    uniq, inv = np.unique(clusters, return_inverse=True)
    sums = np.bincount(inv, weights=values)
    cnts = np.bincount(inv)
    k = len(uniq)
    if k == 0:
        return {"mean": float("nan"), "ci_low": float("nan"), "ci_high": float("nan"), "p": float("nan"), "n": 0, "n_clusters": 0}
    mean = float(values.mean())
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(n_boot, k))
    bsum = sums[idx].sum(axis=1)
    bcnt = cnts[idx].sum(axis=1)
    boot = bsum / np.maximum(bcnt, 1)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    # p-value vs 0: 2 * min(P(boot<=0), P(boot>=0))
    p = 2.0 * min(float((boot <= 0).mean()), float((boot >= 0).mean()))
    p = min(1.0, max(p, 1.0 / n_boot))
    return {"mean": mean, "ci_low": float(lo), "ci_high": float(hi), "p": float(p), "n": int(len(values)), "n_clusters": int(k)}


def bootstrap_mean_ci_pair(diff: np.ndarray, clusters: np.ndarray, n_boot: int = N_BOOT, seed: int = SEED):
    return bootstrap_mean_ci(diff, clusters, n_boot=n_boot, seed=seed)


def bh_holm(pvals: list[float]) -> tuple[list[float], list[float]]:
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    order = np.argsort(p)
    q = np.empty(m)
    # BH
    prev = 1.0
    for rank in range(m - 1, -1, -1):
        i = order[rank]
        val = min(prev, p[i] * m / (rank + 1))
        q[i] = val
        prev = val
    # Holm
    holm = np.empty(m)
    running = 0.0
    for rank, i in enumerate(order):
        val = min(1.0, (m - rank) * p[i])
        running = max(running, val)
        holm[i] = running
    return [float(x) for x in q], [float(x) for x in holm]


def calibrate_pair_models(pair_obs: list[dict]) -> dict:
    if not pair_obs:
        return {"n": 0}
    # Evaluate Brier/log-loss on unique block pair observations, model lift vs market independence
    y = np.array([o["y"] for o in pair_obs], dtype=float)
    p_mod = np.array([o["p_model"] for o in pair_obs], dtype=float)
    p_ind = np.array([o["p_ind"] for o in pair_obs], dtype=float)
    p_mod = np.clip(p_mod, 1e-6, 1 - 1e-6)
    p_ind = np.clip(p_ind, 1e-6, 1 - 1e-6)
    brier_mod = float(np.mean((p_mod - y) ** 2))
    brier_ind = float(np.mean((p_ind - y) ** 2))
    ll_mod = float(-np.mean(y * np.log(p_mod) + (1 - y) * np.log(1 - p_mod)))
    ll_ind = float(-np.mean(y * np.log(p_ind) + (1 - y) * np.log(1 - p_ind)))
    return {
        "n_unique_pairs": int(len(y)),
        "base_rate": float(y.mean()),
        "mean_p_model": float(p_mod.mean()),
        "mean_p_market_ind": float(p_ind.mean()),
        "brier_model": brier_mod,
        "brier_market_ind": brier_ind,
        "delta_brier_model_minus_market": brier_mod - brier_ind,  # negative is better
        "logloss_model": ll_mod,
        "logloss_market_ind": ll_ind,
        "delta_logloss_model_minus_market": ll_mod - ll_ind,
    }


def write_preds_if_needed(rows: list[dict]) -> None:
    # Only write OOS predictions if an EDGE/DEPLOYABLE FIX verdict holds; caller controls.
    if PREDS.exists():
        return
    pd.DataFrame(rows).to_csv(PREDS, index=False)


def main() -> None:
    t0 = time.time()
    log("starting FBQ-945")
    con = connect()
    payout = load_payouts()
    global PAYOUT_TABLE
    PAYOUT_TABLE = {int(k): float(v) for k, v in payout["hedge16"].items()}
    log(f"hedge16={PAYOUT_TABLE} break_even={payout['break_even_16_hedge']:.4f}")

    # --- data loading ---
    f3 = build_f3_panel(con)
    log(f"F3 panel rows={len(f3)} dates={f3['et_date'].nunique()} legs={f3['ticker'].nunique()}")
    hist = prepare_hist_pool(load_hist_ncaab(con))
    log(f"historical NCAAB pool rows={len(hist)} seasons={hist['season'].value_counts().to_dict()}")
    hist_games = build_game_options_hist(hist)
    f3n = canonical_f3_ncaab(f3)
    f3_games = build_game_options_f3(f3, f3n)

    # --- real 16-leg Kalshi combo analysis ---
    log("analyzing real 16-leg Kalshi combos")
    cl = con.execute(f"""
        SELECT ticker, leg_idx, market_ticker, side, outcome, side_ask
        FROM read_parquet('{COMBO_LEGS}')
    """).df()
    combo16 = cl.groupby("ticker").filter(lambda g: len(g) == 16)
    combo_rows = []
    real_combo_list = [json.loads(l) for l in open(REAL_COMBOS) if l.strip()]
    real_by_ticker = {r.get("market_ticker"): r for r in real_combo_list if r.get("market_ticker")}
    for ticker, g in combo16.groupby("ticker"):
        outcomes = g["outcome"].astype(str).str.lower().value_counts().to_dict()
        hits = int(outcomes.get("hit", 0))
        misses = int(outcomes.get("miss", 0))
        voids = int(outcomes.get("void", 0))
        unfin = int(outcomes.get("unfinalized", 0))
        r = real_by_ticker.get(ticker, {})
        # Dabble standard table if all 16 settled (no void/unfinalized)
        dabble_ret = PAYOUT_TABLE.get(misses, 0.0) if (voids == 0 and unfin == 0 and hits + misses == 16) else None
        # product of leg side_ask where all present
        ask_vals = g["side_ask"].dropna().astype(float)
        prod_ask = float(np.exp(np.log(ask_vals).sum())) if len(ask_vals) == 16 and (ask_vals > 0).all() else None
        yp = r.get("yes_price")
        cost = r.get("cost")
        fees = r.get("fees")
        contracts = r.get("contracts")
        stake = r.get("stake")
        max_pay = r.get("max_payout")
        kalshi_roi = None
        if yp is not None and hits == 16 and cost is not None and fees is not None and contracts:
            # realized payout per $1 total outlay (cost+fees)
            kalshi_roi = (float(contracts) * 1.0 - (float(cost) + float(fees))) / (float(cost) + float(fees))
        elif yp is not None and cost is not None and fees is not None:
            kalshi_roi = -1.0
        combo_rows.append({
            "ticker": ticker, "hits": hits, "misses": misses, "voids": voids, "unfinalized": unfin,
            "dabble_hedge16_standard_return_x": dabble_ret,
            "dabble_hedge16_roi_std": (dabble_ret - 1.0) if dabble_ret is not None else None,
            "dabble_hedge16_roi_lam01": ((0.10 * dabble_ret) - 1.0) if dabble_ret is not None else None,
            "real_yes_price": yp, "real_cost": cost, "real_fees": fees, "real_contracts": contracts,
            "real_stake": stake, "real_max_payout": max_pay,
            "real_kalshi_roi": kalshi_roi,
            "prod_leg_side_ask": prod_ask,
            "combo_markup_vs_leg_ask_product": (float(yp) / prod_ask) if (yp is not None and prod_ask and prod_ask > 0) else None,
            "placed_at": r.get("placed_at"),
        })
    real16 = pd.DataFrame(combo_rows)
    # markup distribution from real combos with complete leg asks
    mk = real16["combo_markup_vs_leg_ask_product"].dropna()
    markup_median = float(mk.median()) if len(mk) else 1.15
    log(f"real 16-leg combos={len(real16)} priced={real16['real_yes_price'].notna().sum()} markup_n={len(mk)} median={markup_median:.3f}")
    # observed fee pattern
    priced = real16[real16["real_yes_price"].notna() & real16["real_fees"].notna() & real16["real_contracts"].notna()].copy()
    priced["fee_per_contract"] = priced["real_fees"] / priced["real_contracts"]
    priced["fee_to_price"] = priced["fee_per_contract"] / priced["real_yes_price"].replace(0, np.nan)
    fee_obs_median_ratio = float(priced["fee_to_price"].median()) if priced["fee_to_price"].notna().any() else None
    log(f"observed combo fee/price median ratio={fee_obs_median_ratio}")

    # --- historical matched slates and folds ---
    log("estimating historical pair lifts")
    lifts_2425 = estimate_pair_lifts_hist(hist, ["2024-25"])
    lifts_all = estimate_pair_lifts_hist(hist, ["2024-25","2025-26"])
    log(f"lifts 2024-25 types={ {k: round(v['lift'],3) for k,v in lifts_2425['types'].items()} }")
    log(f"lifts 2024-25+25-26 types={ {k: round(v['lift'],3) for k,v in lifts_all['types'].items()} }")

    # Precompute date game stats
    def eligible_dates(games_by_date: dict, min_games=16, min_block_games=2, block_markets=("moneyline","spread")):
        out = []
        for d, games in sorted(games_by_date.items()):
            if len(games) >= min_games:
                bg = [g for g in games if game_block_capable(g, markets=block_markets)]
                if len(bg) >= min_block_games:
                    out.append((d, games, bg))
        return out

    hist_eligible = {season: eligible_dates({d: g for d, g in hist_games.items() if d in set(hist.loc[hist["season"] == season, "date"])})
                     for season in ["2024-25", "2025-26"]}
    log(f"historical eligible dates: 2024-25={len(hist_eligible['2024-25'])} 2025-26={len(hist_eligible['2025-26'])}")

    # F3 eligible dates per fold test
    f3_dates_all = sorted(set(f3["et_date"].astype(str)))
    f3_eligible_all = eligible_dates(f3_games, min_games=16, min_block_games=2, block_markets=("moneyline","spread","total"))
    f3_elig_dates = {d for d, _, _ in f3_eligible_all}
    log(f"F3 dates={len(f3_dates_all)} eligible>=16games+2block={len(f3_elig_dates)}")

    dry_entries = []  # for preds if needed later (only keep compact)
    ledger_rows = []

    def run_fold(fold_name: str, season_or_fold: str, dates_elig: list, lifts: dict | None,
                 structural_prior: bool, dataset: str = "hist", f3_fold_train_dates: list[str] | None = None,
                 block_markets=("moneyline","spread")):
        rng = np.random.default_rng(SEED + int(hashlib.md5(fold_name.encode()).hexdigest()[:8], 16) % 100000)
        slip_records = []  # each record for a variant with base_id, direction,k
        pair_obs_seen = set()
        pair_obs = []
        for (date, games, block_games) in dates_elig:
            for rep in range(N_BASE_PER_DATE):
                base = make_base_slip(games_by_date=None, date=date, rng=rng, all_games=games, block_games=block_games, block_markets=block_markets)
                if base is None:
                    continue
                base_id = f"{fold_name}|{date}|{rep}"
                anchor_gid = base["base_items"][0]["leg"]["gid"]
                # variants
                for k in [0, 1, 2]:
                    if k == 0:
                        variants = [("positive", make_variant(base, 0, "positive", lifts, structural_prior, block_markets=block_markets))]
                    else:
                        variants = [(dr, make_variant(base, k, dr, lifts, structural_prior, block_markets=block_markets)) for dr in ["positive", "negative"]]
                    for dr, var in variants:
                        if var is None:
                            continue
                        legs = var["legs"]; blocks = var["blocks"]
                        ev = slip_eval(legs, blocks)
                        # replace block lifts per chosen (for F1 structural prior lift=1; for others computed)
                        # compute ROI standard and lambdas
                        hits = ev["hits"]; misses = ev["misses"]
                        ret_std = PAYOUT_TABLE.get(misses, 0.0)
                        row = {
                            "fold": fold_name, "date": date, "base_id": base_id,
                            "direction": dr if k > 0 else "base", "k": k,
                            "anchor_gid": anchor_gid,
                            "hits": hits, "misses": misses,
                            "ret_std": ret_std, "roi_std": ret_std - 1.0,
                            "p_allhit_model": ev["p_allhit_model"], "p_allhit_ind": ev["p_allhit_ind"],
                            "exp_flex_model": ev["exp_flex_model"], "exp_flex_ind": ev["exp_flex_ind"],
                            "blocks": blocks,
                        }
                        for lam in LAMBDAS:
                            if k == 0:
                                row[f"roi_lam_{lam}"] = row["roi_std"]
                            else:
                                row[f"roi_lam_{lam}"] = (lam * ret_std - 1.0) if ret_std > 0 else -1.0
                        # Kalshi equivalent price benchmark
                        c_ind = min(max(ev["p_allhit_ind"] * markup_median, 1e-7), 1 - 1e-6)
                        fee_obs = c_ind * 0.07 * (1.0 - c_ind)
                        fee_ceil = max(0.01, math.ceil(0.07 * c_ind * (1.0 - c_ind) * 100.0) / 100.0)
                        row["kalshi_price"] = c_ind
                        row["kalshi_fee_obs"] = fee_obs
                        row["kalshi_fee_ceil"] = fee_ceil
                        row["exp_payout_kalshi_obs"] = ev["p_allhit_model"] / (c_ind + fee_obs)
                        row["exp_payout_kalshi_ceil"] = ev["p_allhit_model"] / (c_ind + fee_ceil)
                        row["roi_kalshi_model_obs"] = ev["p_allhit_model"] / (c_ind + fee_obs) - 1.0
                        row["roi_kalshi_model_ceil"] = ev["p_allhit_model"] / (c_ind + fee_ceil) - 1.0
                        slip_records.append(row)
                        # collect unique pair observations for calibration (prefer every k>=1 pair)
                        for b in blocks:
                            key = tuple(sorted([b["leg_a_id"], b["leg_b_id"]]))
                            if key not in pair_obs_seen:
                                pair_obs_seen.add(key)
                                # actual joint hit: find leg hits in this slip? legs removed from blocks not in key; use blocks record stored? need hit info
                                # lookup from legs list
                                hmap = {l["leg_id"]: l["hit"] for l in legs}
                                y = int(hmap.get(b["leg_a_id"], 0) * hmap.get(b["leg_b_id"], 0))
                                pmod = min(max(b["lift"] * b["p_a"] * b["p_b"], 0.0), min(b["p_a"], b["p_b"]))
                                pind = b["p_a"] * b["p_b"]
                                pair_obs.append({"y": y, "p_model": pmod, "p_ind": pind, "cluster": date})
        df = pd.DataFrame(slip_records)
        return df, pair_obs

    # Historical F1: test 2024-25; lifts None structural prior (L=1)
    log("running historical H1 (train 2023-24 -> test 2024-25)")
    df_h1, pair_h1 = run_fold("H1_2024-25", "2024-25", hist_eligible["2024-25"], lifts=None, structural_prior=True)
    # Historical F2: test 2025-26; lifts from 2024-25
    log("running historical H2 (train through 2024-25 -> test 2025-26)")
    df_h2, pair_h2 = run_fold("H2_2025-26", "2025-26", hist_eligible["2025-26"], lifts=lifts_2425, structural_prior=False)

    # F3 Design B folds
    # train dates within panel: fold1 12-03..12-06; fold2 12-03..12-13; fold3 12-03..12-18 (12-19 absent)
    f3_folds = [
        ("F3_fold1", ["2026-12-03","2026-12-04","2026-12-05","2026-12-06"], ["2026-12-07","2026-12-08","2026-12-09","2026-12-10","2026-12-11","2026-12-12","2026-12-13"]),
        ("F3_fold2", [d for d in f3_dates_all if "2026-12-03" <= d <= "2026-12-13"], [d for d in f3_dates_all if "2026-12-14" <= d <= "2026-12-19"]),
        ("F3_fold3", [d for d in f3_dates_all if "2026-12-03" <= d <= "2026-12-18"], [d for d in f3_dates_all if "2026-12-21" <= d <= "2026-12-27"]),
    ]
    f3_dfs = []
    f3_pair_obs_all = []
    f3_lifts_report = {}
    f3_test_dates_all = set()
    for fname, train_dates, test_dates in f3_folds:
        test_dates_eff = [d for d in test_dates if d in f3_elig_dates]
        f3_test_dates_all.update(test_dates_eff)
        lifts = estimate_pair_lifts_f3_panel(f3n, train_dates)
        f3_lifts_report[fname] = {"train_dates": train_dates, "test_dates": test_dates, "test_dates_eligible": test_dates_eff, "lifts": lifts}
        log(f"running {fname}: train={len(train_dates)} test_dates_elig={len(test_dates_eff)} train_pairs={lifts.get('n_pairs')}")
        if not test_dates_eff:
            continue
        dates_elig = [(d, g, bg) for (d, g, bg) in f3_eligible_all if d in set(test_dates_eff)]
        df_f, pair_f = run_fold(fname, fname, dates_elig, lifts=lifts, structural_prior=False, dataset="F3", block_markets=("moneyline","spread","total"))
        f3_dfs.append(df_f)
        f3_pair_obs_all.extend(pair_f)

    df_f3 = pd.concat(f3_dfs, ignore_index=True) if f3_dfs else pd.DataFrame()

    # --- aggregate results ---
    log("aggregating results")

    def add_ledger(test_id, family, fold, direction, k, metric, stat, res_pos, res_date, res_game, extra=None):
        ledger_rows.append({
            "test_id": test_id, "family": family, "fold": fold, "direction": direction,
            "k": k, "metric": metric, "estimate": stat,
            "ci_low_game": res_pos["ci_low"], "ci_high_game": res_pos["ci_high"], "p_game": res_pos["p"],
            "ci_low_date": res_date["ci_low"], "ci_high_date": res_date["ci_high"], "p_date": res_date["p"],
            "ci_low_kalshi_game": (extra or {}).get("ci_low_kalshi_game"),
            "ci_high_kalshi_game": (extra or {}).get("ci_high_kalshi_game"),
            "n": res_pos["n"], "n_date_clusters": res_date["n_clusters"], "n_game_clusters": res_pos["n_clusters"],
            "note": (extra or {}).get("note", ""),
        })

    def summarize_df(df: pd.DataFrame, fold_name: str):
        out = {}
        if df.empty:
            return out
        # base 0-block lookup by base_id
        base = df[df["k"] == 0].copy().set_index("base_id")
        for dr in ["positive", "negative"]:
            for k in [0, 1, 2]:
                sub = df[(df["k"] == k) & ((df["direction"] == dr) if k > 0 else True)].copy()
                if sub.empty:
                    continue
                key = f"{fold_name}|{dr}|k{k}"
                # mean ROI standard vs 0
                for metric, col in [("roi_std", "roi_std"), ("roi_lam_0.5", "roi_lam_0.5"), ("roi_lam_0.25", "roi_lam_0.25"), ("roi_lam_0.1", "roi_lam_0.1")]:
                    if col not in sub.columns:
                        continue
                    res_pos = bootstrap_mean_ci(sub[col].values, sub["anchor_gid"].values, seed=SEED)
                    res_date = bootstrap_mean_ci(sub[col].values, sub["date"].values, seed=SEED)
                    out[key + "|" + metric] = {"mean": res_pos["mean"], "ci_low_game": res_pos["ci_low"], "ci_high_game": res_pos["ci_high"],
                                               "p_game": res_pos["p"], "ci_low_date": res_date["ci_low"], "ci_high_date": res_date["ci_high"],
                                               "p_date": res_date["p"], "n": int(len(sub)), "n_dates": int(sub["date"].nunique()),
                                               "mean_exp_flex_model": float(sub["exp_flex_model"].mean()),
                                               "mean_exp_flex_ind": float(sub["exp_flex_ind"].mean()),
                                               "mean_exp_payout_kalshi_obs": float(sub["exp_payout_kalshi_obs"].mean()),
                                               "mean_exp_payout_kalshi_ceil": float(sub["exp_payout_kalshi_ceil"].mean()),
                                               "mean_roi_kalshi_model_obs": float(sub["roi_kalshi_model_obs"].mean()),
                                               "mean_roi_kalshi_model_ceil": float(sub["roi_kalshi_model_ceil"].mean())}
                    if k > 0 and metric == "roi_std":
                        add_ledger(f"{fold_name}_{dr}_k{k}_roi_vs0", "roi", fold_name, dr, k, "mean_roi_std_vs_0",
                                   res_pos["mean"], res_pos, res_date, res_pos)
                # paired diff vs matched base for k>0
                if k > 0:
                    m = sub.merge(base, on="base_id", suffixes=("", "_base"))
                    if len(m):
                        for metric_col, label in [("roi_std", "roi_std"), ("exp_flex_model", "exp_flex_model"),
                                                  ("exp_payout_kalshi_obs", "exp_payout_kalshi_obs"),
                                                  ("exp_payout_kalshi_ceil", "exp_payout_kalshi_ceil")]:
                            diff = (m[metric_col] - m[metric_col + "_base"]).values
                            if metric_col == "roi_std":
                                diff = m["roi_std"].values - m["roi_std_base"].values
                            res_pos = bootstrap_mean_ci(diff, m["anchor_gid"].values, seed=SEED)
                            res_date = bootstrap_mean_ci(diff, m["date"].values, seed=SEED)
                            out[key + "|diff_" + label] = {"mean": res_pos["mean"], "ci_low_game": res_pos["ci_low"], "ci_high_game": res_pos["ci_high"],
                                                           "p_game": res_pos["p"], "ci_low_date": res_date["ci_low"], "ci_high_date": res_date["ci_high"],
                                                           "p_date": res_date["p"], "n": int(len(m)), "n_dates": int(m["date"].nunique())}
                            add_ledger(f"{fold_name}_{dr}_k{k}_diff_{label}", "payout_or_roi", fold_name, dr, k, "paired_diff_" + label,
                                       res_pos["mean"], res_pos, res_date, res_pos)
                        # difference-in-differences expected payout Dabble vs Kalshi obs
                        did = (m["exp_flex_model"] - m["exp_flex_model_base"]).values - (m["exp_payout_kalshi_obs"] - m["exp_payout_kalshi_obs_base"]).values
                        res_pos = bootstrap_mean_ci(did, m["anchor_gid"].values, seed=SEED)
                        res_date = bootstrap_mean_ci(did, m["date"].values, seed=SEED)
                        out[key + "|did_dabble_minus_kalshi_obs"] = {"mean": res_pos["mean"], "ci_low_game": res_pos["ci_low"], "ci_high_game": res_pos["ci_high"],
                                                                      "p_game": res_pos["p"], "ci_low_date": res_date["ci_low"], "ci_high_date": res_date["ci_high"],
                                                                      "p_date": res_date["p"], "n": int(len(m)), "n_dates": int(m["date"].nunique())}
                        add_ledger(f"{fold_name}_{dr}_k{k}_did_payout", "did", fold_name, dr, k, "did_exp_payout_dabble_minus_kalshi_obs",
                                   res_pos["mean"], res_pos, res_date, res_pos)
        return out

    results = {}
    results.update({"H1": summarize_df(df_h1, "H1_2024-25")})
    results.update({"H2": summarize_df(df_h2, "H2_2025-26")})
    results.update({"F3": summarize_df(df_f3, "F3")})

    # Fold pooled summaries (F3 pooled across folds)
    # Use rows' fold labels; aggregate by direction/k for realized ROI and expected payout difference vs base.
    def summarize_pool(df: pd.DataFrame, name: str):
        out = {}
        if df.empty:
            return out
        base = df[df["k"] == 0].set_index("base_id")
        for dr in ["positive", "negative"]:
            for k in [1, 2]:
                sub = df[(df["k"] == k) & (df["direction"] == dr)].copy()
                if sub.empty:
                    continue
                m = sub.merge(base, on="base_id", suffixes=("", "_base"))
                if len(m) == 0:
                    continue
                diff = m["roi_std"].values - m["roi_std_base"].values
                res_pos = bootstrap_mean_ci(diff, m["anchor_gid"].values, seed=SEED)
                res_date = bootstrap_mean_ci(diff, m["date"].values, seed=SEED)
                out[f"{name}|{dr}|k{k}|diff_roi_std"] = {"mean": res_pos["mean"], "ci_low_game": res_pos["ci_low"], "ci_high_game": res_pos["ci_high"],
                                                         "p_game": res_pos["p"], "ci_low_date": res_date["ci_low"], "ci_high_date": res_date["ci_high"],
                                                         "p_date": res_date["p"], "n": int(len(m)), "n_dates": int(m["date"].nunique())}
                add_ledger(f"{name}_{dr}_k{k}_diff_roi_pooled", "roi_pooled", name, dr, k, "paired_diff_roi_std",
                           res_pos["mean"], res_pos, res_date, res_pos)
        return out
    results.update({"H1_H2_pooled": {}})
    results["H1_H2_pooled"].update(summarize_pool(pd.concat([df_h1, df_h2], ignore_index=True) if len(df_h1) and len(df_h2) else pd.DataFrame(), "H1H2"))
    if len(df_f3):
        results["F3_pooled"] = summarize_pool(df_f3, "F3")

    # calibration summaries
    calib = {"H1": calibrate_pair_models(pair_h1), "H2": calibrate_pair_models(pair_h2), "F3": calibrate_pair_models(f3_pair_obs_all)}
    # add calibration ledger (difference in Brier/logloss vs market; use a simple sign/bootstrap on per-obs differences? add tests with p from paired cluster boot)
    # We'll construct calibration ledger from pair_obs directly for p-values:
    def add_calib_ledger(fold, obs, label):
        if not obs:
            return
        y = np.array([o["y"] for o in obs], dtype=float)
        pm = np.clip(np.array([o["p_model"] for o in obs], dtype=float), 1e-6, 1 - 1e-6)
        pi = np.clip(np.array([o["p_ind"] for o in obs], dtype=float), 1e-6, 1 - 1e-6)
        clusters = np.array([o.get("cluster", str(i)) for i, o in enumerate(obs)], dtype=str)
        brier_diff = (pm - y) ** 2 - (pi - y) ** 2
        ll_diff = -(y * np.log(pm) + (1 - y) * np.log(1 - pm)) + (y * np.log(pi) + (1 - y) * np.log(1 - pi))
        for metric, vals in [("delta_brier_model_minus_market", brier_diff), ("delta_logloss_model_minus_market", ll_diff)]:
            rp = bootstrap_mean_ci(vals, clusters, seed=SEED)
            rd = bootstrap_mean_ci(vals, clusters, seed=SEED)
            add_ledger(f"{fold}_calib_{metric}", "calibration", fold, "pooled", 0, metric, rp["mean"], rp, rd, rp,
                       extra={"note": "negative=model better"})

    # need clusters in pair_obs: rebuild with cluster anchor; we didn't store cluster in pair_obs; patch: assign unique cluster by index for now? Better modify run_fold later; leave p approximated by row-level cluster.
    # We'll recompute calibration p-values on run_fold pair obs with cluster stored if available; fallback cluster = idx.
    add_calib_ledger("H2", pair_h2, "H2")
    add_calib_ledger("F3", f3_pair_obs_all, "F3")

    # --- feature discovery (local PBP-derived features) ---
    log("running feature discovery on NHL PBP-derived features")
    feat_q = f"""
    SELECT season, date, gid, player_key, market, side, line, ask, fair, hit,
           f_toi, f_pp_toi, f_pp_share, f_shifts, f_toi_trend, f_rate_prior, f_rate_prior3, f_b2b, f_opp_b2b
    FROM read_parquet('{FS_LEGS}')
    WHERE sport='NHL' AND price_source <> 'translated_main_fair' AND hit IN (0,1)
      AND fair BETWEEN 0.05 AND 0.95 AND ask BETWEEN 0.05 AND 0.97 AND ask >= fair
      AND season IN ('2023-24','2024-25','2025-26')
      AND f_toi IS NOT NULL AND f_pp_toi IS NOT NULL AND f_pp_share IS NOT NULL AND f_shifts IS NOT NULL
      AND f_toi_trend IS NOT NULL
    """
    feat = con.execute(feat_q).df()
    feat["date"] = pd.to_datetime(feat["date"]).dt.strftime("%Y-%m-%d")
    feat["market_side_key"] = feat["gid"].astype(str) + "|" + feat["player_key"].astype(str) + "|" + feat["market"].astype(str) + "|" + feat["line"].astype(str)
    # candidate variables invented from PBP TOI/shift features
    eps = 1e-3
    feat["cand_pp_usage_trend"] = feat["f_pp_share"] * feat["f_toi_trend"]
    feat["cand_fresh_pp_share"] = (1.0 - feat["f_b2b"]) * feat["f_pp_share"]
    feat["cand_shifts_x_trend"] = (feat["f_shifts"] / (feat["f_toi"].abs() + 1.0)) * feat["f_toi_trend"]
    feat["cand_opp_b2b_pp"] = feat["f_opp_b2b"] * feat["f_pp_share"]
    candidate_cols = ["cand_pp_usage_trend", "cand_fresh_pp_share", "cand_shifts_x_trend", "cand_opp_b2b_pp"]
    feat["logit_fair"] = np.log(feat["fair"].clip(1e-4, 1 - 1e-4) / (1 - feat["fair"].clip(1e-4, 1 - 1e-4)))
    feat_cases = {
        "C1_pp_usage_trend": "cand_pp_usage_trend",
        "C2_fresh_pp_share": "cand_fresh_pp_share",
        "C3_shifts_x_trend": "cand_shifts_x_trend",
        "C4_opp_b2b_pp": "cand_opp_b2b_pp",
    }
    feat_results = {}
    feat_folds = [
        ("train_2023-24_test_2024-25", ["2023-24"], ["2024-25"]),
        ("train_2023-25_test_2025-26", ["2023-24","2024-25"], ["2025-26"]),
    ]
    for fname, train_seasons, test_seasons in feat_folds:
        tr = feat[feat["season"].isin(train_seasons)].copy()
        te = feat[feat["season"].isin(test_seasons)].copy()
        if len(tr) < 200 or len(te) < 200:
            continue
        for cname, ccol in feat_cases.items():
            # standardize on train; impute missing with train median (should be few)
            tr_c = tr[[ccol, "logit_fair", "hit", "date", "market_side_key"]].dropna()
            te_c = te[[ccol, "logit_fair", "hit", "date", "market_side_key"]].dropna()
            if len(tr_c) < 100 or len(te_c) < 100:
                continue
            mu, sd = float(tr_c[ccol].mean()), float(tr_c[ccol].std())
            if not np.isfinite(sd) or sd <= 1e-9:
                continue
            Xtr = np.column_stack([tr_c["logit_fair"].values, (tr_c[ccol].values - mu) / sd])
            Xte = np.column_stack([te_c["logit_fair"].values, (te_c[ccol].values - mu) / sd])
            ytr = tr_c["hit"].values.astype(int); yte = te_c["hit"].values.astype(int)
            # base model recalibration on market fair only, same train fold
            base = LogisticRegression(C=1.0, max_iter=200).fit(Xtr[:, :1], ytr)
            mod = LogisticRegression(C=1.0, max_iter=200).fit(Xtr, ytr)
            p_base = base.predict_proba(Xte[:, :1])[:, 1]
            p_mod = mod.predict_proba(Xte)[:, 1]
            brier_base = float(np.mean((p_base - yte) ** 2)); brier_mod = float(np.mean((p_mod - yte) ** 2))
            ll_base = float(-np.mean(yte * np.log(np.clip(p_base, 1e-9, 1)) + (1 - yte) * np.log(np.clip(1 - p_base, 1e-9, 1))))
            ll_mod = float(-np.mean(yte * np.log(np.clip(p_mod, 1e-9, 1)) + (1 - yte) * np.log(np.clip(1 - p_mod, 1e-9, 1))))
            diff_b = (p_mod - yte) ** 2 - (p_base - yte) ** 2
            diff_l = (-(yte * np.log(np.clip(p_mod, 1e-9, 1)) + (1 - yte) * np.log(np.clip(1 - p_mod, 1e-9, 1)))) - (
                -(yte * np.log(np.clip(p_base, 1e-9, 1)) + (1 - yte) * np.log(np.clip(1 - p_base, 1e-9, 1)))
            )
            # cluster bootstrap by game key and by ET date
            cl = te_c["market_side_key"].values
            dl = te_c["date"].values
            rb = bootstrap_mean_ci(diff_b, cl, seed=SEED)
            rb_d = bootstrap_mean_ci(diff_b, dl, seed=SEED)
            rl = bootstrap_mean_ci(diff_l, cl, seed=SEED)
            rl_d = bootstrap_mean_ci(diff_l, dl, seed=SEED)
            key = f"{fname}|{cname}"
            feat_results[key] = {
                "n_train": int(len(tr_c)), "n_test": int(len(te_c)),
                "coef_candidate": float(mod.coef_[0, 1]),
                "brier_base": brier_base, "brier_model": brier_mod,
                "delta_brier_model_minus_base": brier_mod - brier_base,
                "logloss_base": ll_base, "logloss_model": ll_mod,
                "delta_logloss_model_minus_base": ll_mod - ll_base,
                "delta_brier_ci_game": [rb["ci_low"], rb["ci_high"]], "p_brier_game": rb["p"],
                "delta_brier_ci_date": [rb_d["ci_low"], rb_d["ci_high"]], "p_brier_date": rb_d["p"],
                "delta_logloss_ci_game": [rl["ci_low"], rl["ci_high"]], "p_logloss_game": rl["p"],
                "delta_logloss_ci_date": [rl_d["ci_low"], rl_d["ci_high"]], "p_logloss_date": rl_d["p"],
            }
            add_ledger(f"{key}_brier", "feature", fname, "pooled", 0, "feature_delta_brier",
                       float(brier_mod - brier_base), rb, rb_d, rb)
            add_ledger(f"{key}_logloss", "feature", fname, "pooled", 0, "feature_delta_logloss",
                       float(ll_mod - ll_base), rl, rl_d, rl)

    # --- multiple testing corrections ---
    if ledger_rows:
        pvals = [r["p_game"] for r in ledger_rows]
        qbh, qholm = bh_holm(pvals)
        for r, q, h in zip(ledger_rows, qbh, qholm):
            r["q_BH"] = q
            r["q_Holm"] = h
        led = pd.DataFrame(ledger_rows)
        led.to_csv(LEDGER, index=False)

    # --- gate checks and verdict ---
    # Primary test: H2 positive k=2 realized ROI diff vs matched base (paired)
    prim_key = "H2_2025-26|positive|k2|diff_roi_std"
    prim = None
    # primary results are nested in results dict under H2...
    prim = results.get("H2_2025-26", {}).get(prim_key) if "H2_2025-26" in results else None
    if prim is None:
        # results keys for H2 are under "H2" dict from summarize_df
        for k, v in results.items():
            if isinstance(v, dict) and prim_key in v:
                prim = v[prim_key]
                break
    # find primary ledger row for q (preregistered paired difference test) and absolute ROI cell
    prim_led = None
    prim_abs_led = None
    for r in ledger_rows:
        if r["test_id"] == "H2_2025-26_positive_k2_diff_roi_std":
            prim_led = r
        if r["test_id"] == "H2_2025-26_positive_k2_roi_vs0":
            prim_abs_led = r
    # absolute ROI positive check for primary cell: H2 positive k2 mean roi_std
    prim_abs = None
    for k, v in results.items():
        if isinstance(v, dict) and "H2_2025-26|positive|k2|roi_std" in v:
            prim_abs = v["H2_2025-26|positive|k2|roi_std"]
    gate = {
        "primary_test": PREREGISTRATION["primary_test"],
        "primary_paired_diff_roi_std": prim,
        "primary_abs_roi_std": prim_abs,
        "primary_q_BH": prim_led["q_BH"] if prim_led else None,
        "primary_q_Holm": prim_led["q_Holm"] if prim_led else None,
        "primary_abs_q_BH": prim_abs_led["q_BH"] if prim_abs_led else None,
        "primary_abs_q_Holm": prim_abs_led["q_Holm"] if prim_abs_led else None,
        "n_bets_primary_cell": prim["n"] if prim else None,
        "n_dates_primary_cell": prim["n_dates"] if prim else None,
        "roi_positive": bool(prim_abs and prim_abs["mean"] > 0),
        "ci_lower_positive_game": bool(prim_abs and prim_abs["ci_low_game"] > 0),
        "ci_lower_positive_date": bool(prim_abs and prim_abs["ci_low_date"] > 0),
        "BH_q_le_0.05": bool(prim_abs_led and prim_abs_led["q_BH"] <= 0.05),
        "Holm_le_0.05": bool(prim_abs_led and prim_abs_led["q_Holm"] <= 0.05),
        "n_ge_50_bets_and_15_dates": bool(prim and prim["n"] >= 50 and prim["n_dates"] >= 15),
        "consistent_direction_across_full_season_folds": None,
    }
    # direction consistency across H1 and H2 for positive k2 ROI difference
    dir_vals = []
    for fold_key, subkey in [("H1", "H1_2024-25|positive|k2|diff_roi_std"), ("H2", "H2_2025-26|positive|k2|diff_roi_std")]:
        dd = results.get(fold_key, {})
        if subkey in dd:
            dir_vals.append(dd[subkey]["mean"])
    gate["consistent_direction_across_full_season_folds"] = bool(len(dir_vals) == 2 and dir_vals[0] > 0 and dir_vals[1] > 0)
    # calibration gate: model must beat B1_market_close and Kalshi mid on Brier and log-loss; here compare pair model vs market independence
    calib_beats_by_fold = {}
    for k in ["H2", "F3"]:
        if calib[k].get("n_unique_pairs", 0) > 0:
            calib_beats_by_fold[k] = bool(
                calib[k].get("delta_brier_model_minus_market", 1) < 0 and calib[k].get("delta_logloss_model_minus_market", 1) < 0
            )
    gate["model_beats_market_on_brier_and_logloss"] = bool(all(calib_beats_by_fold.values())) if calib_beats_by_fold else False
    gate["calibration_beats_by_fold"] = calib_beats_by_fold
    # best available model expected payout for the primary cell (H2 positive k2)
    prim_model = results.get("H2", {}).get("H2_2025-26|positive|k2|roi_std")
    gate["primary_model_exp_flex_dabble"] = prim_model.get("mean_exp_flex_model") if prim_model else None
    gate["primary_model_exp_payout_kalshi_obs"] = prim_model.get("mean_exp_payout_kalshi_obs") if prim_model else None
    gate["primary_model_exp_payout_kalshi_ceil"] = prim_model.get("mean_exp_payout_kalshi_ceil") if prim_model else None
    gate["primary_model_exp_flex_below_1"] = bool(prim_model and prim_model.get("mean_exp_flex_model", 1.0) < 1.0)
    # Verdict logic
    data_limitations = {
        "dabble_16_all_in_table": "absent; only 16-leg Hedge flex table published in local JSON",
        "dabble_correlated_multiplier": "unpublished/unavailable; local logged slips have no actual_return_x and 3 real entries show 1000/1000/2500x vs table 10000x",
        "kalshi_real_16leg_quotes": int(real16["real_yes_price"].notna().sum()),
        "kalshi_real_16leg_dates": int(real16.loc[real16["real_yes_price"].notna(), "placed_at"].dropna().astype(str).str[:10].nunique()) if real16["placed_at"].notna().any() else 0,
        "F3_test_dates_with_16game_matched_slips": len(f3_test_dates_all),
        "F3_leg_panel_dates": int(f3["et_date"].nunique()),
        "F3_leg_panel_rows": int(len(f3)),
        "historical_test_dates_eligible": {"2024-25": len(hist_eligible["2024-25"]), "2025-26": len(hist_eligible["2025-26"])},
    }
    edge_pass = all([
        gate["roi_positive"], gate["ci_lower_positive_game"], gate["ci_lower_positive_date"],
        gate["BH_q_le_0.05"], gate["Holm_le_0.05"], gate["n_ge_50_bets_and_15_dates"],
        gate["consistent_direction_across_full_season_folds"], gate["model_beats_market_on_brier_and_logloss"],
    ])
    if edge_pass:
        verdict = "EDGE"
    else:
        # NO EDGE if we have adequate evaluated historical sample and best-case standard-table ROI fails
        roi_ok = (prim_abs is not None and prim_abs["ci_high_game"] < 0) or not gate["roi_positive"]
        # If primary point ROI <=0 and upper CI <0 or clearly fails, NO EDGE; if missing real combo quotes or payout uncertainty dominate, INCONCLUSIVE.
        # We choose NO EDGE when the best-case standard table OOS ROI is <=0 at both 95% CI lower bounds,
        # because actual correlated haircut can only lower Dabble payout; F3/Kalshi real combo sample remains small.
        # NO EDGE when the historical OOS evaluation is adequate (n>=50 over >=15 dates) and both
        # realized standard-table ROI and model expected standard-table payout fail even under the
        # optimistic assumption of zero same-game haircut. Missing correlated multipliers can only lower
        # Dabble payout; real Kalshi 16-leg quotes remain too few for an EDGE claim.
        hist_adequate = bool(prim_abs and prim_abs["n"] >= 50 and prim_abs["n_dates"] >= 15)
        best_case_fails = bool(prim_abs and prim_abs["mean"] <= 0 and gate.get("primary_model_exp_flex_below_1", False))
        verdict = "NO EDGE" if (hist_adequate and best_case_fails) else "INCONCLUSIVE"
    gate["verdict"] = verdict

    # --- compact output JSON ---
    # strip giant / non-serializable; convert numpy types
    def clean(o):
        if isinstance(o, dict):
            return {str(k): clean(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [clean(x) for x in o]
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.floating,)):
            return float(o)
        if isinstance(o, (pd.Timestamp,)):
            return str(o)
        if isinstance(o, float) and (math.isnan(o) or math.isinf(o)):
            return None
        return o

    metrics = {
        "study": "FBQ-945",
        "preregistration": PREREGISTRATION,
        "payout_schedule": payout,
        "data_coverage": {
            "historical_ncaab_rows": int(len(hist)),
            "historical_ncaab_dates_by_season": hist.groupby("season")["date"].nunique().to_dict(),
            "f3_panel": {"rows": int(len(f3)), "et_dates": int(f3["et_date"].nunique()), "tickers": int(f3["ticker"].nunique()),
                         "first_date": str(f3["et_date"].min()), "last_date": str(f3["et_date"].max())},
            "f3_matched_test_dates": len(f3_test_dates_all),
            "f3_matched_test_dates_list": sorted(f3_test_dates_all),
            "historical_test_dates_eligible": {"2024-25": len(hist_eligible["2024-25"]), "2025-26": len(hist_eligible["2025-26"])},
            "kalshi_16leg_combos_total": int(len(real16)),
            "kalshi_16leg_combos_real_priced": int(real16["real_yes_price"].notna().sum()),
            "kalshi_16leg_markup_n": int(len(mk)),
            "kalshi_16leg_markup_median": markup_median,
            "kalshi_16leg_markup_values": [float(x) for x in mk.tolist()],
            "kalshi_observed_fee_to_price_median": fee_obs_median_ratio,
            "f3_lifts_by_fold": f3_lifts_report,
            "historical_lifts_2024_25": lifts_2425,
            "historical_lifts_2024_25_2025_26": lifts_all,
        },
        "matched_slate_results": {
            "H1": results.get("H1", {}),
            "H2": results.get("H2", {}),
            "F3": results.get("F3", {}),
            "pooled": {k: v for k, v in results.items() if k in ("H1_H2_pooled", "F3_pooled")},
        },
        "calibration": calib,
        "real_16leg_kalshi_combos": {
            "rows": clean(real16.to_dict(orient="records")),
            "summary": {
                "n_total": int(len(real16)),
                "n_priced": int(real16["real_yes_price"].notna().sum()),
                "kalshi_all_hit": int((real16["hits"] == 16).sum()),
                "mean_real_kalshi_roi_priced": float(real16["real_kalshi_roi"].dropna().mean()) if real16["real_kalshi_roi"].notna().any() else None,
                "mean_dabble_std_roi": float(real16["dabble_hedge16_roi_std"].dropna().mean()) if real16["dabble_hedge16_roi_std"].notna().any() else None,
                "median_dabble_std_return_x": float(real16["dabble_hedge16_standard_return_x"].dropna().median()) if real16["dabble_hedge16_standard_return_x"].notna().any() else None,
                "max_dabble_std_return_x": float(real16["dabble_hedge16_standard_return_x"].dropna().max()) if real16["dabble_hedge16_standard_return_x"].notna().any() else None,
                "n_with_misses_le_6": int((real16["misses"] <= 6).sum()),
            },
        },
        "feature_discovery": {
            "provenance": "NHL PBP-derived prior features in fs_parlay_legs.parquet (f_toi, f_pp_toi, f_pp_share, f_shifts, f_toi_trend, f_b2b, f_opp_b2b); feature_mart/pbp/nhl_player_toi.parquet verified 801 rows / 2 ET dates (too narrow for multi-season WF)",
            "candidates": feat_cases,
            "results": feat_results,
        },
        "gate_checks": gate,
        "data_limitations": data_limitations,
        "verdict": verdict,
        "artifacts": {"report": str(REPORT), "metrics": str(METRICS), "script": str(Path(__file__)), "ledger": str(LEDGER)},
        "runtime_sec": round(time.time() - t0, 2),
    }
    METRICS.write_text(json.dumps(clean(metrics), indent=2))
    log(f"wrote metrics {METRICS} verdict={verdict} runtime={metrics['runtime_sec']}s")

    # print concise summary for local log
    print("=== SUMMARY ===")
    print("H2 positive k2 abs ROI:", prim_abs)
    print("H2 positive k2 diff ROI:", prim)
    print("F3 summary:", {k: v for k, v in results.get("F3", {}).items() if "roi_std" in k or "diff_roi_std" in k})
    print("calib:", calib)
    print("real16 summary:", metrics["real_16leg_kalshi_combos"]["summary"])
    print("gate:", gate)
    # We'll generate report in a follow-up step after inspecting outputs.


if __name__ == "__main__":
    main()
