"""daexretry1_00-cla-824: CLA-824 leg-selection rules, pass 3.

Research/spec/prototype only. Follows CLA-775 (live/sharp integration pass 3)
and the sibling CLA-823 retry ledger with new chronological walk-forward
calibration tests and compliance-first ladder/Dabble16 audits. Strict sport
isolation: full-file SHA-256 is verified before partitioning; every sport is
processed separately with its own ticker regex, walk-forward state, variants,
Dabble selector and ladder supply. No protected database/SQLite/WAL/SHM, live
model, recorder, credential, port 8787, network call or production edit.
"""

from __future__ import annotations

import collections
import csv
import gzip
import importlib.util
import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUTPUTS_DIR = os.path.dirname(HERE)


def _load_prior(dirname, module_name):
    path = os.path.join(OUTPUTS_DIR, dirname, "analyze.py")
    spec = importlib.util.spec_from_file_location(module_name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


cla823 = _load_prior("daexretry1_00-cla-823", "cla823_frozen")

FULL_DATASET_FILENAME = cla823.FULL_DATASET_FILENAME
FULL_DATASET_SHA256 = cla823.FULL_DATASET_SHA256
CORE_SPORTS = cla823.CORE_SPORTS
TICKER_PATTERNS = cla823.TICKER_PATTERNS
REQUIRED_COLUMNS = cla823.REQUIRED_COLUMNS
MAX_DATE = cla823.MAX_DATE
SPLITS = cla823.SPLITS
FEE_RATE = cla823.FEE_RATE
DABBLE_SLIP_SIZE = 16
DABBLE_MAX_PER_GAME = 3
DABBLE_MAX_PER_PLAYER = 1
DABBLE_MAX_PER_UNIT = 1
WALK_PRIOR_K = 10.0
WALK_ASK_BANDS = (
    ("85_875", 0.85, 0.875),
    ("875_90", 0.875, 0.90),
    ("90_925", 0.90, 0.925),
    ("925_95", 0.925, 0.95),
)
LADDER_RUNGS = (10, 25, 50, 100, 250, 500, 1000)
COMPLIANCE_PLAYER_MIN_ASK = 0.93
COMPLIANCE_GAME_MIN_ASK = 0.90
PRIOR_CANDIDATE = "cla823_nfl_right_tail_breakout_proxy_yes_89_93"
PRIOR_CANDIDATE_SPORT = "NFL"
PRIOR_CANDIDATE_KEY = "right_tail_breakout_proxy_yes_89_93"
LEDGER_PATH = os.path.join(HERE, "variant_ledger.csv")

EXTRA_METRIC_FIELDS = [
    "mean_p_walk", "calib_residual_p_hit_pp", "brier_p_walk",
    "brier_improvement_p_vs_ask", "mean_walk_net_edge_pp",
    "mean_walk_prior_n", "share_walk_prior_n_ge20",
]
METRIC_FIELDS = list(cla823.METRIC_FIELDS) + EXTRA_METRIC_FIELDS
METADATA_FIELDS = [
    "sport", "variant_id", "variant_key", "variant_family",
    "rule_definition", "is_synthetic_dabble_proxy",
    "uses_walk_forward_calibration", "walk_prior_k",
    "walk_bucket_definition", "verdict",
]
LEDGER_FIELDS = list(METADATA_FIELDS)
for _sp in SPLITS:
    for _f in METRIC_FIELDS:
        LEDGER_FIELDS.append(f"{_sp}_{_f}")

VARIANT_SPECS = (
    {
        "key": "walk_pcal_protected_floor_yes_ge93",
        "family": "walk_cal_protected_floor",
        "rule": (
            "YES player prop, ask>=0.93, p_walk>=ask (walk-forward calibrated "
            "probability; *PROT marker unavailable)"
        ),
        "dabble": False,
    },
    {
        "key": "walk_pcal_right_tail_yes_89_93",
        "family": "walk_cal_right_tail",
        "rule": (
            "YES player prop, 0.89<=ask<0.93, p_walk>=ask"
        ),
        "dabble": False,
    },
    {
        "key": "walk_pcal_booster_game_ge93",
        "family": "walk_cal_booster",
        "rule": (
            "game Spread/Total, ask>=0.93, p_walk>=ask"
        ),
        "dabble": False,
    },
    {
        "key": "walk_pcal_tight_quote_le5c",
        "family": "walk_cal_tight_book",
        "rule": (
            "bid>0, ask-bid<=0.05, p_walk>=ask"
        ),
        "dabble": False,
    },
    {
        "key": "walk_pcal_net_edge_ge1pp",
        "family": "walk_cal_edge_threshold",
        "rule": "p_walk - ask - fee >= 0.01",
        "dabble": False,
    },
    {
        "key": "walk_pcal_net_edge_ge2pp",
        "family": "walk_cal_edge_threshold",
        "rule": "p_walk - ask - fee >= 0.02",
        "dabble": False,
    },
    {
        "key": "dabble16_walk_pcal_ranked",
        "family": "dabble16_walk_calibrated",
        "rule": (
            "per sport/date exactly 16 legs ranked by descending p_walk, "
            "max 1/player, max 3/game, max 1/game-line unit; <16 skipped"
        ),
        "dabble": True,
    },
)


def locate_full_dataset():
    return cla823.locate_full_dataset()


def ask_band_name(ask):
    for name, lo, hi in WALK_ASK_BANDS:
        if lo - 1e-12 <= ask <= hi + 1e-12:
            if name == "925_95" and ask > hi + 1e-12:
                continue
            return name
    if ask < WALK_ASK_BANDS[0][1]:
        return WALK_ASK_BANDS[0][0]
    return WALK_ASK_BANDS[-1][0]


def market_bucket(row):
    if row["is_player"]:
        return "player_yes" if row["side"] == "yes" else "player_no"
    fam = row["stat_family"] or "OTHER"
    return "game_" + fam


def walk_bucket_key(row):
    return (market_bucket(row), row["side"], ask_band_name(row["ask"]))


def annotate_walk_forward(rows):
    """Strict chronological expanding-window calibration state, per sport.

    Predictions for all rows on date d use only outcomes from dates < d.
    Beta prior of strength K centered on ask prevents early-date overfit.
    """
    by_date = collections.defaultdict(list)
    for r in rows:
        by_date[r["date"]].append(r)
    state = collections.defaultdict(lambda: [0.0, 0.0])  # hits, n
    dates = sorted(by_date)
    updates = 0
    for date in dates:
        day = by_date[date]
        for r in day:
            key = walk_bucket_key(r)
            hits, n = state[key]
            r["walk_bucket"] = "|".join(key)
            r["walk_prior_n"] = n
            r["walk_prior_hits"] = hits
            r["p_walk"] = (hits + WALK_PRIOR_K * r["ask"]) / (
                n + WALK_PRIOR_K
            )
            r["walk_net_edge"] = r["p_walk"] - r["ask"] - r["fee"]
        for r in day:
            key = walk_bucket_key(r)
            state[key][0] += r["outcome_hit"]
            state[key][1] += 1.0
            updates += 1
    return {
        "n_rows": len(rows),
        "n_dates": len(dates),
        "first_date": dates[0] if dates else None,
        "last_date": dates[-1] if dates else None,
        "updates": updates,
        "prior_k": WALK_PRIOR_K,
        "bucket_groups": len(state),
        "ask_bands": [b[0] for b in WALK_ASK_BANDS],
        "definition": (
            "per sport; chronological expanding-window bucket calibration "
            "(market class x side x ask band); p_walk=(prior_hits + "
            f"{WALK_PRIOR_K}*ask)/(prior_n+{WALK_PRIOR_K}); state updated "
            "only after all date-d predictions, so no same-date/future leak"
        ),
    }


def evaluate_walk_selection(selected):
    out = cla823.evaluate_selection(selected)
    n = len(selected)
    if n == 0:
        for f in EXTRA_METRIC_FIELDS:
            out[f] = None
        return out
    p = [r["p_walk"] for r in selected]
    hit = out["hit_rate"]
    ask = out["mean_ask"]
    brier_p = sum(
        (r["p_walk"] - r["outcome_hit"]) ** 2 for r in selected
    ) / n
    out.update({
        "mean_p_walk": sum(p) / n,
        "calib_residual_p_hit_pp": (sum(p) / n - hit) * 100.0,
        "brier_p_walk": brier_p,
        "brier_improvement_p_vs_ask": out["brier_ask"] - brier_p,
        "mean_walk_net_edge_pp": sum(
            r["walk_net_edge"] for r in selected
        ) / n * 100.0,
        "mean_walk_prior_n": sum(
            r["walk_prior_n"] for r in selected
        ) / n,
        "share_walk_prior_n_ge20": sum(
            1 for r in selected if r["walk_prior_n"] >= 20
        ) / n,
    })
    return out


def calibration_summary(rows):
    n = len(rows)
    if n == 0:
        out = {f: None for f in EXTRA_METRIC_FIELDS}
        out.update({
            "n": 0, "n_games": 0, "n_dates": 0, "hit_rate": None,
            "mean_ask": None, "mean_p_walk": None, "brier_p_walk": None,
            "brier_ask": None, "brier_improvement_p_vs_ask": None,
            "calib_residual_p_hit_pp": None,
            "mean_walk_net_edge_pp": None,
        })
        return out
    hit = sum(r["outcome_hit"] for r in rows) / n
    ask = sum(r["ask"] for r in rows) / n
    p = sum(r["p_walk"] for r in rows) / n
    bp = sum((r["p_walk"] - r["outcome_hit"]) ** 2 for r in rows) / n
    ba = sum((r["ask"] - r["outcome_hit"]) ** 2 for r in rows) / n
    return {
        "n": n,
        "n_games": len({cla823._game_key(r) for r in rows}),
        "n_dates": len({r["date"] for r in rows}),
        "hit_rate": hit,
        "mean_ask": ask,
        "mean_p_walk": p,
        "brier_p_walk": bp,
        "brier_ask": ba,
        "brier_improvement_p_vs_ask": ba - bp,
        "calib_residual_p_hit_pp": (p - hit) * 100.0,
        "mean_walk_net_edge_pp": sum(
            r["walk_net_edge"] for r in rows
        ) / n * 100.0,
    }


def variant_rule_match(row, key, dabble_orders):
    if key == "walk_pcal_protected_floor_yes_ge93":
        return bool(row["is_yes_prop"] and row["ask"] >= 0.93 - 1e-12
                    and row["p_walk"] >= row["ask"] - 1e-12)
    if key == "walk_pcal_right_tail_yes_89_93":
        return bool(row["is_yes_prop"]
                    and 0.89 - 1e-12 <= row["ask"] < 0.93 - 1e-12
                    and row["p_walk"] >= row["ask"] - 1e-12)
    if key == "walk_pcal_booster_game_ge93":
        return bool(row["is_game"]
                    and row["stat_family"] in ("Spread", "Total")
                    and row["ask"] >= 0.93 - 1e-12
                    and row["p_walk"] >= row["ask"] - 1e-12)
    if key == "walk_pcal_tight_quote_le5c":
        return bool(row["bid"] > 0 and row["spread"] <= 0.05 + 1e-12
                    and row["p_walk"] >= row["ask"] - 1e-12)
    if key == "walk_pcal_net_edge_ge1pp":
        return row["walk_net_edge"] >= 0.01 - 1e-12
    if key == "walk_pcal_net_edge_ge2pp":
        return row["walk_net_edge"] >= 0.02 - 1e-12
    if key == "dabble16_walk_pcal_ranked":
        return (row["date"], row["_order"]) in dabble_orders
    raise ValueError(key)


def synthetic_dabble16_walk(rows):
    by_date = collections.defaultdict(list)
    for r in rows:
        by_date[r["date"]].append(r)
    picked_all = []
    tickets = []
    skipped = []
    for date in sorted(by_date):
        candidates = sorted(
            by_date[date],
            key=lambda r: (
                -r["p_walk"], -r["ask"], r["kalshi_ticker"],
                r["side"], r["game"], r["player"], r["_order"],
            ),
        )
        picked = []
        used_players = set()
        used_units = set()
        per_game = collections.Counter()
        for r in candidates:
            gk = r["game"]
            if per_game[gk] >= DABBLE_MAX_PER_GAME:
                continue
            uk = cla823._unit_key(r)
            if uk in used_units:
                continue
            pk = None
            if r["is_player"] and (r["player"] or r["team"]):
                pk = (r["date"], r["game"], r["player"] or r["team"])
                if pk in used_players:
                    continue
            picked.append(r)
            per_game[gk] += 1
            used_units.add(uk)
            if pk is not None:
                used_players.add(pk)
            if len(picked) == DABBLE_SLIP_SIZE:
                break
        if len(picked) == DABBLE_SLIP_SIZE:
            picked_all.extend(picked)
            prod_p = 1.0
            prod_ask = 1.0
            for r in picked:
                prod_p *= r["p_walk"]
                prod_ask *= r["ask"]
            all16_hit = int(all(r["outcome_hit"] == 1 for r in picked))
            tickets.append({
                "date": date, "split": picked[0]["split"],
                "n_legs": len(picked),
                "leg_hits": sum(r["outcome_hit"] for r in picked),
                "leg_hit_rate": sum(r["outcome_hit"] for r in picked) / 16.0,
                "product_p_walk": prod_p,
                "product_ask": prod_ask,
                "all16_hit": all16_hit,
                "brier_product_p_walk": (prod_p - all16_hit) ** 2,
                "brier_product_ask": (prod_ask - all16_hit) ** 2,
                "mean_leg_p_walk": sum(r["p_walk"] for r in picked) / 16.0,
                "mean_leg_ask": sum(r["ask"] for r in picked) / 16.0,
            })
        else:
            skipped.append({
                "date": date, "n_candidates": len(candidates),
                "n_picked": len(picked), "split": by_date[date][0]["split"],
            })
    return picked_all, tickets, skipped


def dabble_summary_walk(tickets_by_split):
    out = {}
    for sp in SPLITS:
        tickets = tickets_by_split[sp]
        n = len(tickets)
        if n == 0:
            out[sp] = {
                "n_tickets": 0, "n_dates": 0, "all16_hits": 0,
                "all16_hit_rate": None, "mean_product_p_walk": None,
                "mean_product_ask": None, "brier_product_p_walk": None,
                "brier_product_ask": None,
                "calib_residual_p_walk_pp": None,
                "calib_residual_ask_pp": None,
                "mean_leg_p_walk": None, "mean_leg_ask": None,
                "mean_leg_hit_rate": None,
            }
            continue
        hits = sum(t["all16_hit"] for t in tickets)
        hr = hits / n
        mp = sum(t["product_p_walk"] for t in tickets) / n
        ma = sum(t["product_ask"] for t in tickets) / n
        out[sp] = {
            "n_tickets": n,
            "n_dates": len({t["date"] for t in tickets}),
            "all16_hits": hits,
            "all16_hit_rate": hr,
            "mean_product_p_walk": mp,
            "mean_product_ask": ma,
            "brier_product_p_walk": sum(
                t["brier_product_p_walk"] for t in tickets
            ) / n,
            "brier_product_ask": sum(
                t["brier_product_ask"] for t in tickets
            ) / n,
            "calib_residual_p_walk_pp": (hr - mp) * 100.0,
            "calib_residual_ask_pp": (hr - ma) * 100.0,
            "mean_leg_p_walk": sum(
                t["mean_leg_p_walk"] for t in tickets
            ) / n,
            "mean_leg_ask": sum(
                t["mean_leg_ask"] for t in tickets
            ) / n,
            "mean_leg_hit_rate": sum(
                t["leg_hit_rate"] for t in tickets
            ) / n,
        }
    return out


def compliance_eligible(row):
    if row["quote_minutes"] <= 0:
        return False
    if row["is_yes_prop"]:
        return row["ask"] >= COMPLIANCE_PLAYER_MIN_ASK - 1e-12
    if row["is_game"] and row["stat_family"] in ("Spread", "Total"):
        return row["ask"] >= COMPLIANCE_GAME_MIN_ASK - 1e-12
    return False


def _product_for_selected(selected):
    p = 1.0
    for r in selected:
        p *= 1.0 / r["ask"]
    return p


def compliance_ladder_supply(rows):
    """Synthetic compliance-first posted supply per sport/split/date.

    Eligible: pregame; YES player prop ask>=0.93 proxy for *PROT, or game
    Spread/Total ask>=0.90. Excludes player NO, Total/Spread non-game, ML.
    Scenarios:
      strict_one_per_game: <=1 leg/game, <=1/unit, <=1/player.
      two_per_game_independent: <=2 legs/game, <=1/unit, <=1/player, and
        independence requires L>=4 and distinct_games>=max(4,ceil(.75L));
        dates failing independence are vetoed for ladder supply.
    """
    by_date = collections.defaultdict(list)
    for r in rows:
        if compliance_eligible(r):
            by_date[r["date"]].append(r)
    out = {}
    for scenario in ("strict_one_per_game", "two_per_game_independent"):
        per_split = {}
        for sp in SPLITS:
            date_results = []
            veto_dates = 0
            for date in sorted(by_date):
                date_rows = by_date[date]
                if date_rows[0]["split"] != sp:
                    continue
                selected = []
                used_units = set()
                used_players = set()
                per_game = collections.Counter()
                cap_game = 1 if scenario == "strict_one_per_game" else 2
                for r in sorted(
                    date_rows,
                    key=lambda x: (-1.0 / x["ask"], x["kalshi_ticker"],
                                   x["side"], x["_order"]),
                ):
                    gk = r["game"]
                    if per_game[gk] >= cap_game:
                        continue
                    uk = cla823._unit_key(r)
                    if uk in used_units:
                        continue
                    pk = None
                    if r["is_player"] and (r["player"] or r["team"]):
                        pk = (r["date"], r["game"], r["player"] or r["team"])
                        if pk in used_players:
                            continue
                    selected.append(r)
                    per_game[gk] += 1
                    used_units.add(uk)
                    if pk is not None:
                        used_players.add(pk)
                if not selected:
                    continue
                product = _product_for_selected(selected)
                distinct_games = len({r["game"] for r in selected})
                l_len = len(selected)
                independence_ok = (
                    l_len >= 4
                    and distinct_games >= max(4, math.ceil(0.75 * l_len))
                )
                if not independence_ok:
                    veto_dates += 1
                date_results.append({
                    "date": date, "split": sp, "n_legs": l_len,
                    "distinct_games": distinct_games,
                    "posted_gross_product": product,
                    "independence_ok": independence_ok,
                })
            buildable = [x for x in date_results if x["independence_ok"]]
            prods = [x["posted_gross_product"] for x in buildable]
            per_split[sp] = {
                "n_dates": len(date_results),
                "n_dates_independence_ok": len(buildable),
                "n_dates_independence_veto": veto_dates,
                "median_posted_gross": (
                    sorted(prods)[len(prods) // 2] if prods else None
                ),
                "max_posted_gross": max(prods) if prods else None,
                "dates_ge_rung": {
                    str(rung): sum(1 for x in prods if x >= rung)
                    for rung in LADDER_RUNGS
                },
            }
        out[scenario] = per_split
    return out


def analyze_sport(sport, all_raw, source_rows):
    raw_sport = [
        r for r in all_raw
        if str(r.get("sport", "")).strip().upper() == sport
    ]
    if not raw_sport:
        return {
            "sport": sport, "present": False, "raw_sport_rows": 0,
            "variant_metrics": {}, "ledger_rows": [],
            "verdict_summary": {},
            "note": "SPORT_ABSENT_FROM_VERIFIED_DATASET",
        }
    rows, parse_meta = cla823.parse_sport_rows(raw_sport, sport)
    walk_meta = annotate_walk_forward(rows)
    rows_by_split = {
        sp: [r for r in rows if r["split"] == sp] for sp in SPLITS
    }
    dabble_rows, dabble_tickets, dabble_skipped = (
        synthetic_dabble16_walk(rows)
    )
    dabble_orders = {(r["date"], r["_order"]) for r in dabble_rows}
    tickets_by_split = {
        sp: [t for t in dabble_tickets if t["split"] == sp]
        for sp in SPLITS
    }
    variants = []
    for idx, spec in enumerate(VARIANT_SPECS, start=1):
        variants.append({
            "new_index": idx,
            "variant_id": f"cla824_{sport.lower()}_{spec['key']}",
            "variant_key": spec["key"],
            "variant_family": spec["family"],
            "rule_definition": spec["rule"],
            "is_synthetic_dabble_proxy": spec["dabble"],
            "uses_walk_forward_calibration": True,
        })
    metrics_by_id = {}
    selected_by_id = {}
    for v in variants:
        m = {}
        sel_map = {}
        for sp in SPLITS:
            selected = [
                r for r in rows_by_split[sp]
                if variant_rule_match(
                    r, v["variant_key"],
                    dabble_orders if v["is_synthetic_dabble_proxy"] else set(),
                )
            ]
            sel_map[sp] = selected
            m[sp] = evaluate_walk_selection(selected)
        metrics_by_id[v["variant_id"]] = m
        selected_by_id[v["variant_id"]] = sel_map
    ledger_rows = []
    for v in variants:
        vid = v["variant_id"]
        row = {
            "sport": sport, "variant_id": vid,
            "variant_key": v["variant_key"],
            "variant_family": v["variant_family"],
            "rule_definition": v["rule_definition"],
            "is_synthetic_dabble_proxy": v["is_synthetic_dabble_proxy"],
            "uses_walk_forward_calibration": True,
            "walk_prior_k": WALK_PRIOR_K,
            "walk_bucket_definition": (
                "market(class/side/stat) x side x ask band "
                "{85-87.5,87.5-90,90-92.5,92.5-95}"
            ),
            "verdict": cla823.variant_verdict(metrics_by_id[vid]),
        }
        for sp in SPLITS:
            for f in METRIC_FIELDS:
                row[f"{sp}_{f}"] = metrics_by_id[vid][sp][f]
        ledger_rows.append(row)
    baseline_by_split = {
        sp: evaluate_walk_selection(rows_by_split[sp]) for sp in SPLITS
    }
    calibration_by_split = {
        sp: calibration_summary(rows_by_split[sp]) for sp in SPLITS
    }
    coverage = {
        "sport": sport, "present": True,
        "strict_sport_only": all(r["sport"] == sport for r in rows),
        "rows_by_split": {sp: len(rows_by_split[sp]) for sp in SPLITS},
        "games_by_split": {
            sp: len({cla823._game_key(r) for r in rows_by_split[sp]})
            for sp in SPLITS
        },
        "dates_by_split": {
            sp: len({r["date"] for r in rows_by_split[sp]}) for sp in SPLITS
        },
        "player_rows_by_split": {
            sp: sum(r["is_player"] for r in rows_by_split[sp])
            for sp in SPLITS
        },
        "yes_prop_rows_by_split": {
            sp: sum(r["is_yes_prop"] for r in rows_by_split[sp])
            for sp in SPLITS
        },
        "duplicate_exposure": cla823.duplicate_exposure(rows),
        "walk_forward_calibration": walk_meta,
        "calibration_by_split": calibration_by_split,
        "dabble16": {
            "slip_size": DABBLE_SLIP_SIZE,
            "max_per_game": DABBLE_MAX_PER_GAME,
            "max_per_player": DABBLE_MAX_PER_PLAYER,
            "max_per_unit": DABBLE_MAX_PER_UNIT,
            "selected_legs_total": len(dabble_rows),
            "tickets_total": len(dabble_tickets),
            "tickets_by_split": dabble_summary_walk(tickets_by_split),
            "skipped_dates": dabble_skipped,
            "selection_uses_outcomes": False,
            "ranking_key": "descending p_walk, then ask/ticker",
        },
        "compliance_ladder_supply": compliance_ladder_supply(rows),
        "compliance_ladder_note": (
            "Synthetic posted supply: eligible YES player props ask>=0.93 "
            "(no *PROT marker available) or game Spread/Total ask>=0.90; "
            "max1/unit, max1/player, max2/game (strict scenario max1/game); "
            "independence veto unless L>=4 and distinct_games>=max(4,ceil(.75L)). "
            "Not an executable RFQ quote; no ladder ticket placed."
        ),
    }
    # post-hoc diagnostic only; no rule training/selection from outcomes
    best_test = None
    for v in variants:
        m = metrics_by_id[v["variant_id"]]["test"]
        if cla823._adequate(m) and m["mean_profit"] is not None:
            if best_test is None or (
                m["mean_profit"] > best_test[1]["mean_profit"]
            ):
                best_test = (v, m)
    best_hold = None
    for v in variants:
        m = metrics_by_id[v["variant_id"]]["holdout"]
        if cla823._adequate(m) and m["mean_profit"] is not None:
            if best_hold is None or (
                m["mean_profit"] > best_hold[1]["mean_profit"]
            ):
                best_hold = (v, m)
    return {
        "sport": sport, "present": True,
        **{k: v for k, v in parse_meta.items()
           if k not in ("rows_by_split",)},
        "coverage": coverage,
        "baseline_by_split": baseline_by_split,
        "variants_count": len(variants),
        "variants_definitions": variants,
        "variant_metrics": metrics_by_id,
        "selected_by_id": selected_by_id,
        "ledger_rows": ledger_rows,
        "verdict_summary": dict(sorted(collections.Counter(
            r["verdict"] for r in ledger_rows).items())),
        "training_selection_possible": False,
        "training_leading_variant": None,
        "posthoc_best_test_variant": (
            best_test[0]["variant_id"] if best_test else None
        ),
        "posthoc_best_holdout_variant": (
            best_hold[0]["variant_id"] if best_hold else None
        ),
    }


def write_ledger(rows, path=LEDGER_PATH):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(LEDGER_FIELDS)
        for row in rows:
            writer.writerow([
                cla823._format_cell(row.get(f)) for f in LEDGER_FIELDS
            ])
    return path


def load_prior_ledger(dirname):
    path = os.path.join(OUTPUTS_DIR, dirname, "variant_ledger.csv")
    if not os.path.isfile(path):
        return None
    with open(path, "r", encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    max_cum = 0
    for r in rows:
        try:
            max_cum = max(
                max_cum, int(float(r.get("cumulative_tested_count", "0")))
            )
        except (TypeError, ValueError):
            pass
    return {
        "dir": dirname, "path": path, "rows": rows,
        "max_cumulative": max_cum,
    }


def red_team_prior_candidate(all_raw):
    raw_nfl = [
        r for r in all_raw
        if str(r.get("sport", "")).strip().upper() == PRIOR_CANDIDATE_SPORT
    ]
    rows, meta = cla823.parse_sport_rows(raw_nfl, PRIOR_CANDIDATE_SPORT)
    selected = [
        r for r in rows
        if cla823.rule_matches(r, PRIOR_CANDIDATE_KEY, set())
    ]
    by_split = {
        sp: cla823.evaluate_selection([
            r for r in selected if r["split"] == sp
        ]) for sp in SPLITS
    }
    pooled = cla823.evaluate_selection(selected)
    verdict = cla823.variant_verdict(by_split)
    raw = {
        "sport": PRIOR_CANDIDATE_SPORT,
        "variant_id": PRIOR_CANDIDATE,
        "variant_key": PRIOR_CANDIDATE_KEY,
        "variant_family": "right_tail_breakout_proxy",
        "rule_definition": (
            "YES player prop, 0.89 <= ask < 0.93"
        ),
        "is_synthetic_dabble_proxy": False,
        "verdict": verdict,
    }
    for sp in SPLITS:
        for f in cla823.METRIC_FIELDS:
            raw[f"{sp}_{f}"] = by_split[sp][f]
    formatted = {
        k: str(cla823._format_cell(v)) for k, v in raw.items()
    }
    prior = load_prior_ledger("daexretry1_00-cla-823")
    prior_row = next(
        (dict(r) for r in prior["rows"]
         if r.get("variant_id") == PRIOR_CANDIDATE), None
    )
    if prior_row is None:
        raise ValueError("prior CLA-823 candidate row unavailable")
    diffs = {}
    for k in prior_row.keys():
        if str(prior_row.get(k)) != formatted.get(k):
            diffs[k] = {
                "prior": prior_row.get(k), "recomputed": formatted.get(k)
            }
    return {
        "prior_ledger_dir": "daexretry1_00-cla-823",
        "prior_ledger_max_cumulative": prior["max_cumulative"],
        "prior_ledger_rows": len(prior["rows"]),
        "candidate_id": PRIOR_CANDIDATE,
        "prior_row": prior_row,
        "comparison_field_count": len(prior_row),
        "comparison_diffs": diffs,
        "all_compared_fields_exact": not diffs,
        "recomputed_by_split": by_split,
        "recomputed_pooled": pooled,
        "recomputed_verdict": verdict,
        "duplicate_exposure": {
            "selected": cla823.duplicate_exposure(selected),
            "by_split": {
                sp: cla823.duplicate_exposure([
                    r for r in selected if r["split"] == sp
                ]) for sp in SPLITS
            },
            "full_nfl": cla823.duplicate_exposure(rows),
        },
        "correlation": {
            sp: {
                "reported_se": by_split[sp]["reported_se"],
                "game_cluster_se": by_split[sp]["game_cluster_se"],
                "date_cluster_se": by_split[sp]["date_cluster_se"],
                "naive_se": by_split[sp]["naive_se"],
                "ratio": (
                    by_split[sp]["reported_se"]
                    / by_split[sp]["naive_se"]
                    if by_split[sp]["reported_se"]
                    and by_split[sp]["naive_se"] else None
                ),
            } for sp in SPLITS
        },
        "calibration": {
            sp: {
                "n": by_split[sp]["n"],
                "hit_rate": by_split[sp]["hit_rate"],
                "mean_ask": by_split[sp]["mean_ask"],
                "calib_residual_pp": by_split[sp]["calib_residual_pp"],
                "brier_ask": by_split[sp]["brier_ask"],
                "mean_profit": by_split[sp]["mean_profit"],
            } for sp in SPLITS
        },
        "leakage": {
            "all_dates_lte_max": all(r["date"] <= MAX_DATE for r in rows),
            "full_dataset_sha256_verified": True,
            "strict_sport_only": True,
            "ticker_verification_applied": True,
            "rule_uses_quotes_only": True,
            "outcomes_used_in_rule": False,
            "fitted_model": False,
            "sharp_odds_available": False,
            "devig_performed": False,
            "observed_ticket_or_rfq_data_available": False,
            "caveat": (
                "CLA-823 quote-only proxy; test-positive but train negative, "
                "zero holdout; *PROT marker and actual ticket data absent"
            ),
        },
    }


def analyze():
    full_path, full_sha, checked = locate_full_dataset()
    if not full_path or full_sha != FULL_DATASET_SHA256:
        raise FileNotFoundError("verified full public dataset unavailable; stop")
    with gzip.open(full_path, "rt", encoding="utf-8", newline="") as fh:
        all_raw = list(csv.DictReader(fh))
    if all_raw:
        missing = [
            c for c in REQUIRED_COLUMNS if c not in all_raw[0]
        ]
        if missing:
            raise ValueError(f"dataset missing columns: {missing}")
    source_rows = len(all_raw)
    source_sport_counts = collections.Counter(
        str(r.get("sport", "")).strip().upper() for r in all_raw
    )
    per_sport = {}
    all_ledger = []
    for sport in CORE_SPORTS:
        s = analyze_sport(sport, all_raw, source_rows)
        per_sport[sport] = s
        all_ledger.extend(s.get("ledger_rows", []))
    write_ledger(all_ledger)
    prior = red_team_prior_candidate(all_raw)
    present = [s for s in CORE_SPORTS if per_sport[s]["present"]]
    absent = [s for s in CORE_SPORTS if not per_sport[s]["present"]]
    verdict_total = collections.Counter()
    for s in present:
        verdict_total.update(per_sport[s]["verdict_summary"])
    derived_audit = {
        rel: {
            "exists": os.path.exists(
                os.path.join(cla823.PROJECT_ROOT, rel)
            ),
            "used": False,
        } for rel in (
            "research/claude_architect/reports/"
            "cla-775_live_and_sharp_market_integration_follow_through_on_report_c.md",
            "research/claude_handoff/real_tickets_export.csv",
            "research/claude_handoff/real_ticket_legs_export.csv",
        )
    }
    return {
        "lane_task": "daexretry1_00-cla-824",
        "data_source": {
            "full_dataset_path": full_path,
            "full_dataset_sha256": full_sha,
            "full_dataset_sha256_verified": full_sha == FULL_DATASET_SHA256,
            "full_dataset_found": True,
            "fallback_used": False,
            "network_retrieval_used": False,
            "source_rows": source_rows,
            "source_sport_counts": dict(sorted(source_sport_counts.items())),
            "candidate_paths_checked": checked,
        },
        "derived_input_audit": derived_audit,
        "core_sports": list(CORE_SPORTS),
        "present_sports": present,
        "absent_sports": absent,
        "strict_isolation": True,
        "max_date": MAX_DATE,
        "fee_formula": "0.07*P*(1-P), P=ask in dollars (NOT x100)",
        "walk_prior_k": WALK_PRIOR_K,
        "per_sport": per_sport,
        "ledger_row_count": len(all_ledger),
        "ledger_fields_count": len(LEDGER_FIELDS),
        "variant_count_by_sport": {
            s: per_sport[s]["variants_count"] for s in present
        },
        "verdict_summary_by_sport": {
            s: per_sport[s]["verdict_summary"] for s in present
        },
        "verdict_summary_overall_administrative_only": dict(sorted(
            verdict_total.items()
        )),
        "prior_red_team": prior,
        "prior_cla823_variant_count": 35,
        "new_variant_count": len(all_ledger),
        "cumulative_retry_variant_count": 35 + len(all_ledger),
        "prior_report_embedded": {
            "id": "CLA-775 pass 3",
            "cannot_verify_here": True,
            "key_claims": [
                "freeze V1 at open; require >=2 books; never use alt Over",
                "news re-lint process L4; no steam rescue; in-game post-mortem only",
                "no NBA/NHL train rows in public source; derived ticket exports absent",
            ],
        },
        "no_live_action": True,
    }


def _fmt(mm):
    if mm["n"] == 0:
        return "n0"
    def f4(v, signed=False):
        if v is None:
            return "n/a"
        return f"{v:+.4f}" if signed else f"{v:.4f}"
    return (
        f"n{mm['n']} hit={f4(mm['hit_rate'])} "
        f"ask={f4(mm['mean_ask'])} p={f4(mm['mean_p_walk'])} "
        f"profit={f4(mm['mean_profit'], True)} "
        f"brierP={f4(mm['brier_p_walk'])} brierAsk={f4(mm['brier_ask'])} "
        f"resP={f4(mm['calib_residual_p_hit_pp'], True)}pp "
        f"se={f4(mm['reported_se'])}"
    )


def main():
    summary = analyze()
    ds = summary["data_source"]
    print("LANE:", summary["lane_task"])
    print("DATA:", ds["full_dataset_sha256_verified"],
          ds["full_dataset_path"])
    print("SHA:", ds["full_dataset_sha256"])
    print("SOURCE:", json.dumps({
        "source_rows": ds["source_rows"],
        "source_sport_counts": ds["source_sport_counts"],
        "present_sports": summary["present_sports"],
        "absent_sports": summary["absent_sports"],
        "ledger_rows": summary["ledger_row_count"],
        "ledger_fields": summary["ledger_fields_count"],
        "new_variant_count": summary["new_variant_count"],
        "cumulative_retry_variant_count":
            summary["cumulative_retry_variant_count"],
    }, sort_keys=True))
    print("DERIVED_AUDIT:", json.dumps(
        summary["derived_input_audit"], sort_keys=True))
    for sport in summary["present_sports"]:
        s = summary["per_sport"][sport]
        cov = s["coverage"]
        print(f"--- {sport} ---")
        print("ISOLATION:", json.dumps({
            "raw_sport_rows": s["raw_sport_rows"],
            "ticker_valid_rows": s["ticker_valid_rows"],
            "ticker_mismatch_count": s["ticker_mismatch_count"],
            "ticker_mismatch_prefixes": s["ticker_mismatch_prefixes"],
            "parsed_used_rows": s["parsed_used_rows"],
            "discarded_total": s["discarded_total"],
            "rows_by_split": cov["rows_by_split"],
            "player_rows_by_split": cov["player_rows_by_split"],
            "yes_prop_rows_by_split": cov["yes_prop_rows_by_split"],
            "duplicate_exposure": cov["duplicate_exposure"],
        }, sort_keys=True))
        print("WALK:", json.dumps(
            cov["walk_forward_calibration"], sort_keys=True))
        print("CALIB:", json.dumps(
            cov["calibration_by_split"], sort_keys=True))
        print("BASELINE:", json.dumps({
            sp: s["baseline_by_split"][sp] for sp in SPLITS
        }, sort_keys=True))
        print("DABBLE16:", json.dumps(
            cov["dabble16"]["tickets_by_split"], sort_keys=True))
        print("DABBLE16_SKIPPED:", len(cov["dabble16"]["skipped_dates"]))
        print("LADDER:", json.dumps(
            cov["compliance_ladder_supply"], sort_keys=True))
        print("VERDICTS:", s["verdict_summary"],
              "POSTHOC_BEST_TEST:", s["posthoc_best_test_variant"],
              "POSTHOC_BEST_HOLD:", s["posthoc_best_holdout_variant"])
        for row in s["ledger_rows"]:
            vid = row["variant_id"]
            m = s["variant_metrics"][vid]
            print(vid, row["verdict"], "| TRAIN", _fmt(m["train"]),
                  "| TEST", _fmt(m["test"]),
                  "| HOLD", _fmt(m["holdout"]))
    print("VERDICTS_BY_SPORT:", json.dumps(
        summary["verdict_summary_by_sport"], sort_keys=True))
    print("VERDICTS_OVERALL_ADMIN:", json.dumps(
        summary["verdict_summary_overall_administrative_only"], sort_keys=True))
    pr = summary["prior_red_team"]
    print("PRIOR_REDTEAM:", json.dumps({
        "candidate": pr["candidate_id"],
        "exact": pr["all_compared_fields_exact"],
        "fields": pr["comparison_field_count"],
        "diffs": pr["comparison_diffs"],
        "by_split": pr["recomputed_by_split"],
        "pooled": pr["recomputed_pooled"],
        "duplicate": pr["duplicate_exposure"],
        "correlation": pr["correlation"],
        "calibration": pr["calibration"],
        "leakage": pr["leakage"],
    }, sort_keys=True))


if __name__ == "__main__":
    main()
