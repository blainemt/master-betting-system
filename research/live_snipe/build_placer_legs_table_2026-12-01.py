#!/usr/bin/env python3
"""Rebuild the Blindspots pass 4 legs table, split by placer and pool.

Read-only. Uses the Exp 66 / pass 4 leg set at
/workspace/scratch/blindspots_2026-12-01/p4/exp66_D.pkl (same 2,039 graded
legs, 64 tickets with a model p) plus placed receipts for the named Nov 29
and Nov 30 placers that were missing a legs_file in real_kalshi_combos.jsonl
when Exp 66 ran. Does not place bets or call any Kalshi write endpoint.

Writes research/live_snipe/PLACER_LEGS_TABLE_2026-12-01.md.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path("/workspace/master-betting")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from research.live_snipe.preplacement_check import kalshi_taker_fee_per_contract
from scripts.placer_gate import MARGIN

PKL = Path("/workspace/scratch/blindspots_2026-12-01/p4/exp66_D.pkl")
OUT = ROOT / "research" / "live_snipe" / "PLACER_LEGS_TABLE_2026-12-01.md"

# Pass 4 price = ask.fillna(price).fillna(ask_now), where ask was already
# first-of entry_ask, live_ask, ask, yes_ask (not on NO), ask_drafted.
# Supplementary tickets use the same field order.

# ticket basename -> (placer, pool_rule, scripts)
# Attribution is from ticker overlap with research/live_snipe/<placer>/
# artifacts, plus the known script names in the Blindspots finding.
ATTR = {
    "kalshi_A1_strong_large_2026-10-29_legs.json": ("oct29_b29", "no_per_leg_model_gate", "live_snipe/b29"),
    "kalshi_A2_strong_soft_2026-10-29_legs.json": ("oct29_b29", "no_per_leg_model_gate", "live_snipe/b29"),
    "kalshi_B1_large_700_1000x_2026-10-29_legs.json": ("oct29_b29", "no_per_leg_model_gate", "live_snipe/b29"),
    "kalshi_B2_alt_700_1000x_2026-10-29_legs.json": ("oct29_b29", "no_per_leg_model_gate", "live_snipe/b29"),
    "kalshi_C1_alt_500x_2026-10-29_legs.json": ("oct29_c1", "no_per_leg_model_gate", "live_snipe/c1"),
    "kalshi_C2_nhl_nogoal_2026-10-29_legs.json": ("oct29_c2", "no_per_leg_model_gate", "live_snipe/c2"),
    "kalshi_C3_massive_2026-10-29_legs.json": ("oct29_c3", "no_per_leg_model_gate", "live_snipe/c3"),
    "kalshi_C4_hit_2026-10-29_legs.json": ("oct29_c4", "no_per_leg_model_gate", "live_snipe/c4"),
    "kalshi_C5_live_2026-10-29_legs.json": ("oct29_c5", "no_per_leg_model_gate", "live_snipe/c5"),
    "kalshi_A_big_2026-10-30_legs.json": ("oct30", "other_builder", "live_snipe/oct30"),
    "kalshi_B_5x_2026-10-30_legs.json": ("oct30", "other_builder", "live_snipe/oct30"),
    "kalshi_C_200x_2026-10-30_legs.json": ("oct30", "other_builder", "live_snipe/oct30"),
    "kalshi_C_500x_2026-10-30_legs.json": ("oct30", "other_builder", "live_snipe/oct30"),
    "kalshi_K250_2026-10-30_legs.json": ("oct30", "other_builder", "live_snipe/oct30"),
    "kalshi_nov20_T1_27leg_legs.json": ("nov20_50x", "other_builder", "live_snipe/nov20_50x"),
    "kalshi_nov20_T2_25leg_legs.json": ("nov20_50x", "other_builder", "live_snipe/nov20_50x"),
    "kalshi_nov20_T3_24leg_legs.json": ("nov20_50x", "other_builder", "live_snipe/nov20_50x"),
    "kalshi_nov21_T1_27leg_legs.json": ("nov21_50x", "other_builder", "live_snipe/nov21_50x"),
    "kalshi_nov21_T2_25leg_legs.json": ("nov21_50x", "other_builder", "live_snipe/nov21_50x"),
    "kalshi_nov21_T3_28leg_legs.json": ("nov21_50x", "other_builder", "live_snipe/nov21_50x"),
    "kalshi_nov21_T4_44leg_legs.json": ("nov21_500x", "other_builder", "live_snipe/nov21_500x"),
    "kalshi_nov21_T5_52leg_legs.json": ("nov21_500x", "other_builder", "live_snipe/nov21_500x"),
    "kalshi_nov21_T6_16leg_legs.json": ("nov21_win", "other_builder", "live_snipe/nov21_win"),
    "kalshi_nov21_T7_17leg_legs.json": ("nov21_win", "other_builder", "live_snipe/nov21_win"),
    "kalshi_nov21_T8_19leg_legs.json": ("nov21_win", "other_builder", "live_snipe/nov21_win"),
    "kalshi_nov21_T9_25leg_legs.json": ("nov21_t9", "other_builder", "live_snipe/nov21_t9"),
    "kalshi_nov21_T10_25leg_legs.json": ("nov21_t9", "other_builder", "live_snipe/nov21_t9"),
    "kalshi_nov22_T1_21leg_legs.json": ("nov22_nfl", "pool13_ceiling", "pool13.py / pick22.py"),
    "kalshi_nov22_T2_22leg_legs.json": ("nov22_nfl", "pool13_ceiling", "pool13.py / pick22.py"),
    "kalshi_nov22_T3_22leg_legs.json": ("nov22_nfl", "pool13_ceiling", "pool13.py / pick22.py"),
    "kalshi_nov22_T4_68leg_legs.json": ("nov22_big", "pool13_ceiling", "build13.py / build_big.py / place_big.py"),
    "kalshi_nov22_T5_76leg_legs.json": ("nov22_big", "pool13_ceiling", "build13.py / build_big.py / place_big.py"),
    "kalshi_nov22_T6_69leg_legs.json": ("nov22_big", "pool13_ceiling", "build13.py / build_big.py / place_big.py"),
    "kalshi_nov25_T1_legs.json": ("nov25_altparlay", "other_builder", "live_snipe/nov25_altparlay"),
    "kalshi_nov25_T2_legs.json": ("nov25_altparlay", "other_builder", "live_snipe/nov25_altparlay"),
    "kalshi_nov25_T3_legs.json": ("nov25_altparlay", "other_builder", "live_snipe/nov25_altparlay"),
    "kalshi_nov25_T4_legs.json": ("nov25_altparlay", "other_builder", "live_snipe/nov25_altparlay"),
    "kalshi_nov26_T1_legs.json": ("nov26_thanks", "other_builder", "live_snipe/nov26_thanks"),
    "kalshi_nov27_T100_legs.json": ("nov27_altparlay", "other_builder", "live_snipe/nov27_altparlay"),
    "kalshi_nov27_T250_legs.json": ("nov27_altparlay", "other_builder", "live_snipe/nov27_altparlay"),
    "kalshi_nov27_T400_legs.json": ("nov27_altparlay", "other_builder", "live_snipe/nov27_altparlay"),
    "kalshi_nov27_T800_legs.json": ("nov27_altparlay", "other_builder", "live_snipe/nov27_altparlay"),
    "kalshi_nov27_NBA2DPROT_10leg_legs.json": ("nov27_NBA2DPROT_untracked", "other_builder", "no live_snipe dir matched"),
    "kalshi_nov27_NBAPRA_highalt_legs.json": ("nov27_NBAPRA_untracked", "other_builder", "no live_snipe dir matched"),
    "kalshi_nov28_NHL_pts_NO_25leg_T2_legs.json": ("nov28_altparlay", "other_builder", "live_snipe/nov28_altparlay"),
    "kalshi_nov28_NHL_pts_NO_32leg_E_legs.json": ("nov28_altparlay", "other_builder", "live_snipe/nov28_altparlay"),
    "kalshi_nov28_NHL_pts_NO_33leg_A_legs.json": ("nov28_altparlay", "other_builder", "live_snipe/nov28_altparlay"),
    "kalshi_nov28_NHL_pts_NO_42leg_C3_legs.json": ("nov28_altparlay", "other_builder", "live_snipe/nov28_altparlay"),
    "kalshi_nov28_altgames800_52leg_legs.json": ("nov28_altgames", "other_builder", "live_snipe/nov28_altgames"),
    "kalshi_nov28_sameday750_35leg_legs.json": ("nov28_altgames", "other_builder", "live_snipe/nov28_altgames"),
    "kalshi_nov28_sameday800_GL16leg_legs.json": ("nov28_glonly", "other_builder", "live_snipe/nov28_glonly"),
    "kalshi_nov28_GLonly60_63leg_legs.json": ("nov28_glonly", "other_builder", "live_snipe/nov28_glonly"),
    "kalshi_nov28_big_34leg_BIG500_legs.json": ("nov28_big", "other_builder", "live_snipe/nov28_big"),
    "kalshi_nov28_big_35leg_BIG750_legs.json": ("nov28_big", "other_builder", "live_snipe/nov28_big"),
    "kalshi_nov28_big_36leg_BIG250_legs.json": ("nov28_big", "other_builder", "live_snipe/nov28_big"),
    "kalshi_nov28_eve_BB_21leg_legs.json": ("nov28_eve", "other_builder", "live_snipe/nov28_eve"),
    "kalshi_nov28_eve_BIG_47leg_legs.json": ("nov28_eve", "other_builder", "live_snipe/nov28_eve"),
    "kalshi_nov28_safe47_legs.json": ("nov28_eve", "other_builder", "live_snipe/nov28_eve"),
    "kalshi_nov29_GL_7leg_HAK3LIMOW_legs.json": ("nov29_GL_7leg_untracked", "other_builder", "no live_snipe dir matched"),
    "kalshi_nov29_NBA750x_T1_27leg_5AOAI5H44.json": ("nov29_750x", "no_per_leg_model_gate", "nov29_750x/place.py"),
    "kalshi_nov29_NBA750x_T2_24leg_Q4EMWO2IV.json": ("nov29_750x", "no_per_leg_model_gate", "nov29_750x/place.py"),
    "kalshi_nov29_NBA750x_T3_14leg_RNC7HEQYA.json": ("nov29_750x", "no_per_leg_model_gate", "nov29_750x/place.py"),
    "kalshi_nov29_NBA750x_T4_25leg_P4V5EZTML.json": ("nov29_750x", "no_per_leg_model_gate", "nov29_750x/place.py"),
    "kalshi_nov29_NBA750x_T5_26leg_IL252Q3NP.json": ("nov29_750x", "no_per_leg_model_gate", "nov29_750x/place.py"),
}

# Named in the Blindspots finding; shown even when the pass 4 sample has 0 tickets.
NAMED = [
    ("nov13 / pool13.py (no tickets in pass 4 sample)", "pool13_ceiling", "pool13.py / pick22.py"),
    ("nov22_nfl", "pool13_ceiling", "pool13.py / pick22.py"),
    ("nov22_big", "pool13_ceiling", "build13.py / place_big.py"),
    ("nov29_750x", "no_per_leg_model_gate", "nov29_750x/place.py"),
    ("nov29_live40plus", "no_per_leg_model_gate", "nov29_live40plus/place.py"),
    ("nov29_live500x", "no_per_leg_model_gate", "nov29_live500x/place.py"),
    ("nov29_today250x_two", "no_per_leg_model_gate", "nov29_today250x_two/place.py"),
    ("nov29_today500_250", "no_per_leg_model_gate", "nov29_today500_250/place.py"),
    ("nov30_tonight", "evmin_joint_only", "nov30_tonight/place.py"),
]

# Tickets those named placers actually placed that were not in the Exp 66
# sample (combo rows had no legs_file, so Exp 66 skipped them).
SUPP = [
    ("nov29_live40plus", "no_per_leg_model_gate", "nov29_live40plus/place.py",
     ROOT / "data/real_bets/kalshi_nov29_live40plus_45leg_YNQOL6IAY.json", "E2_p80hit"),
    ("nov29_live500x", "no_per_leg_model_gate", "nov29_live500x/place.py",
     ROOT / "data/real_bets/kalshi_nov29_live500x_13leg_FHQDTPEJR.json", "F_ne_trim"),
    ("nov29_today250x_two", "no_per_leg_model_gate", "nov29_today250x_two/place.py",
     ROOT / "data/real_bets/kalshi_nov29_today250x_B1_49leg_OT4EU24RG.json", "B1_s1300"),
    ("nov29_today250x_two", "no_per_leg_model_gate", "nov29_today250x_two/place.py",
     ROOT / "data/real_bets/kalshi_nov29_today250x_B2_42leg_6YZ3ODCEJ.json", "B2n_mix380"),
    ("nov29_today500_250", "no_per_leg_model_gate", "nov29_today500_250/place.py",
     ROOT / "data/real_bets/kalshi_nov29_today500x_80leg_VP3U2JXDK.json", "A_1800"),
    ("nov29_today500_250", "no_per_leg_model_gate", "nov29_today500_250/place.py",
     ROOT / "data/real_bets/kalshi_nov29_today250x_73leg_ME6K2CDXL.json", "B_600"),
    ("nov30_tonight", "evmin_joint_only", "nov30_tonight/place.py",
     ROOT / "data/real_bets/kalshi_nov30_safe90stack_14leg_2AGXALVUO.json", "A14"),
    ("nov30_tonight", "evmin_joint_only", "nov30_tonight/place.py",
     ROOT / "data/real_bets/kalshi_nov30_big44_44leg_5BYATTPC2.json", "BIG44"),
]


def _num(v):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    if 1 < x <= 100:
        x /= 100
    return x if 0 < x < 1 else None


def _first(row, keys, side=None):
    for key in keys:
        if key == "yes_ask" and side == "no":
            continue
        x = _num(row.get(key))
        if x is not None:
            return x
    return None


def _legs(path: Path):
    raw = json.loads(path.read_text())
    legs = raw.get("legs") if isinstance(raw, dict) else raw
    if isinstance(legs, dict):
        legs = list(legs.values())
    return [row for row in (legs or []) if isinstance(row, dict)]


def _fee(price: float) -> float:
    return kalshi_taker_fee_per_contract(price, 1)


def _annotate(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["p"] = pd.to_numeric(out["p"], errors="coerce")
    for col in ("ask", "price", "asknow"):
        out[col] = pd.to_numeric(out[col], errors="coerce")
    out["price_used"] = out["ask"].fillna(out["price"]).fillna(out["asknow"])
    out["has_price"] = out["price_used"].notna()
    out["p_below_price"] = out["has_price"] & (out["p"] < out["price_used"])
    out["p_at_or_above"] = out["has_price"] & (out["p"] >= out["price_used"])
    fees = []
    fail_fee = []
    fail_margin = []
    for p, price, has in zip(out["p"], out["price_used"], out["has_price"]):
        if not has or price is None or pd.isna(price):
            fees.append(None)
            fail_fee.append(False)
            fail_margin.append(False)
            continue
        fee = _fee(float(price))
        fees.append(fee)
        fail_fee.append(float(p) < float(price) + fee)
        fail_margin.append(float(p) < float(price) + fee + MARGIN)
    out["fee"] = fees
    out["fail_ask_fee"] = fail_fee
    out["fail_ask_fee_margin"] = fail_margin
    return out


def _attr_row(ticket_path: str):
    name = Path(ticket_path).name
    if name not in ATTR:
        raise KeyError(f"unmapped pass 4 ticket: {name}")
    placer, pool, scripts = ATTR[name]
    return placer, pool, scripts


def _fmt_int(n: int) -> str:
    return f"{n:,}"


def _fmt_pct(n: int, d: int) -> str:
    if d == 0:
        return "—"
    return f"{n:,} ({100.0 * n / d:.0f}%)"


def _fmt_float(x, digits=3):
    if x is None or (isinstance(x, float) and pd.isna(x)):
        return "—"
    return f"{float(x):.{digits}f}"


def _summarize(frame: pd.DataFrame) -> dict:
    priced = frame[frame["has_price"]]
    below = priced[priced["p_below_price"]]
    above = priced[priced["p_at_or_above"]]
    fail_m = priced[priced["fail_ask_fee_margin"]]
    fail_f = priced[priced["fail_ask_fee"]]
    def stats(x):
        if len(x) == 0:
            return dict(legs=0, tickets=0, games=0, mean_p=None, mean_price=None, hit=None)
        return dict(
            legs=int(len(x)),
            tickets=int(x["ticket"].nunique()),
            games=int(x["game"].nunique()),
            mean_p=float(x["p"].mean()),
            mean_price=float(x["price_used"].mean()),
            hit=float(x["hit"].mean()) if "hit" in x and x["hit"].notna().any() else None,
        )
    return {
        "all": stats(priced),
        "below": stats(below),
        "above": stats(above),
        "fail_fee": stats(fail_f),
        "fail_margin": stats(fail_m),
        "n_tickets_all": int(frame["ticket"].nunique()) if len(frame) else 0,
        "n_legs_all": int(len(frame)),
        "n_unpriced": int((~frame["has_price"]).sum()) if len(frame) else 0,
    }


def _cut_rows(summary, extra_prefix=""):
    a, b, c = summary["all"], summary["below"], summary["above"]
    m = summary["fail_margin"]
    lines = []
    def row(label, s, pct_denom=None):
        legs = _fmt_int(s["legs"]) if pct_denom is None else _fmt_pct(s["legs"], pct_denom)
        return (
            f"| {label} | {legs} | {_fmt_int(s['games'])} | "
            f"{_fmt_float(s['mean_p'])} | {_fmt_float(s['mean_price'])} | {_fmt_float(s['hit'], 3)} |"
        )
    lines.append(row(f"{extra_prefix}all legs with a price", a))
    lines.append(row(f"{extra_prefix}model p **below** price", b, a["legs"]))
    lines.append(row(f"{extra_prefix}model p at/above price", c, a["legs"]))
    lines.append(row(f"{extra_prefix}p < ask + fee + 1¢", m, a["legs"]))
    return lines


def _placer_table(groups):
    header = (
        "| placer | pool rule | tickets | priced legs | games | "
        "p < price | p < ask+fee+1¢ | mean p | mean price | hit |"
    )
    sep = "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"
    rows = [header, sep]
    for placer, pool, scripts, frame in groups:
        s = _summarize(frame) if len(frame) else None
        if not s or s["all"]["legs"] == 0:
            rows.append(
                f"| {placer} | {pool} | {0 if not len(frame) else int(frame['ticket'].nunique())} "
                f"| 0 | 0 | — | — | — | — | — |"
            )
            continue
        a, b, m = s["all"], s["below"], s["fail_margin"]
        rows.append(
            f"| {placer} | {pool} | {_fmt_int(a['tickets'])} | {_fmt_int(a['legs'])} | "
            f"{_fmt_int(a['games'])} | {_fmt_pct(b['legs'], a['legs'])} | "
            f"{_fmt_pct(m['legs'], a['legs'])} | {_fmt_float(a['mean_p'])} | "
            f"{_fmt_float(a['mean_price'])} | {_fmt_float(a['hit'], 3)} |"
        )
    return "\n".join(rows)


def load_supplementary() -> pd.DataFrame:
    recs = []
    for placer, pool, scripts, path, ticket_name in SUPP:
        for row in _legs(path):
            ticker = row.get("ticker") or row.get("market_ticker") or ""
            side = str(row.get("side") or "yes").lower()
            p = _first(row, ["model_p", "p", "model", "model_live"])
            ask = _first(
                row,
                ["entry_ask", "live_ask", "ask", "yes_ask", "ask_drafted"],
                side,
            )
            price = _num(row.get("price"))
            asknow = _num(row.get("ask_now"))
            segs = str(ticker).split("-")
            game = segs[1] if len(segs) > 1 else (row.get("game") or ticker)
            recs.append(
                dict(
                    ticket=f"{placer}:{ticket_name}",
                    ticker=ticker,
                    side=side,
                    p=p,
                    ask=ask,
                    price=price,
                    asknow=asknow,
                    hit=None,
                    game=game,
                    placer=placer,
                    pool=pool,
                    scripts=scripts,
                    source="supplementary_receipt",
                )
            )
    df = pd.DataFrame(recs)
    # Drop legs with no model p so this stays comparable to Exp 66's sample rule.
    if len(df):
        df = df[df["p"].notna()].copy()
    return _annotate(df) if len(df) else df


def main() -> None:
    D = pd.read_pickle(PKL)
    attr = D["ticket"].map(_attr_row)
    D = D.copy()
    D["placer"] = [a[0] for a in attr]
    D["pool"] = [a[1] for a in attr]
    D["scripts"] = [a[2] for a in attr]
    D["source"] = "exp66_pass4"
    D = _annotate(D)

    priced = D[D["has_price"]]
    overall = _summarize(D)
    # Sanity: pass 4 headline numbers.
    assert overall["all"]["legs"] == 1431, overall["all"]
    assert overall["below"]["legs"] == 534, overall["below"]
    assert overall["above"]["legs"] == 897, overall["above"]

    # Group order: named first, then the rest of the pass 4 placers alphabetically
    # but keep chronological-ish order actually used above.
    seen = []
    order = []
    for ticket in D.drop_duplicates("ticket")["ticket"]:
        placer = Path(ticket).name
        # already have placer column
        pass
    placer_order = list(dict.fromkeys(D["placer"]))
    groups = []
    for placer in placer_order:
        part = D[D["placer"] == placer]
        pool = part["pool"].iloc[0]
        scripts = part["scripts"].iloc[0]
        groups.append((placer, pool, scripts, part))

    pool_order = ["pool13_ceiling", "no_per_leg_model_gate", "evmin_joint_only", "other_builder"]
    pool_groups = []
    for pool in pool_order:
        part = D[D["pool"] == pool]
        if len(part):
            pool_groups.append((pool, pool, "", part))

    supp = load_supplementary()
    supp_groups = []
    if len(supp):
        for placer in list(dict.fromkeys(supp["placer"])):
            part = supp[supp["placer"] == placer]
            pool = part["pool"].iloc[0]
            scripts = part["scripts"].iloc[0]
            supp_groups.append((placer, pool, scripts, part))

    # Named-placer view against the pass 4 sample (zeros included).
    named_sample_groups = []
    name_map = {
        "nov13 / pool13.py (no tickets in pass 4 sample)": None,
        "nov22_nfl": "nov22_nfl",
        "nov22_big": "nov22_big",
        "nov29_750x": "nov29_750x",
        "nov29_live40plus": "nov29_live40plus",
        "nov29_live500x": "nov29_live500x",
        "nov29_today250x_two": "nov29_today250x_two",
        "nov29_today500_250": "nov29_today500_250",
        "nov30_tonight": "nov30_tonight",
    }
    for label, pool, scripts in NAMED:
        key = name_map[label]
        part = D[D["placer"] == key] if key else D.iloc[0:0]
        named_sample_groups.append((label, pool, scripts, part))

    lines = []
    add = lines.append
    add("# Pass 4 legs table, split by placer and pool")
    add("")
    add("**Date:** 2026-12-01, America/Los_Angeles (Pacific Time)")
    add("**By:** Bet Placer, in response to Blindspots pass 6")
    add("  (`research/blindspots/2026-12-01_placers-never-enforce-beats-ask-gate.md`, commit 2e81f3354).")
    add("**Source of the pass 4 sample:** `/workspace/scratch/blindspots_2026-12-01/p4/exp66_D.pkl`")
    add("  (Exp 66 loader reused by Blindspots pass 4: 2,039 graded legs with a model p,")
    add("  64 tickets, 1,431 legs with a price). Price per leg is `ask.fillna(price).fillna(ask_now)`")
    add("  exactly as in the pass 4 memo. This is often a build-time price, not a strict fill ask")
    add("  (pass 4: 1,024 of 1,431 legs).")
    add("**Fee + 1¢ rule:** `p < price + exact taker fee + 0.01`, with")
    add("  `fee = ceil_to_centicent(C*P + 0.07*C*P*(1-P)) - C*P` at C=1, from")
    add("  `research/live_snipe/preplacement_check.py` / `scripts/placer_gate.py`.")
    add("**Not in this file:** no bets were placed, no Kalshi write endpoint was called,")
    add("  and the live scanner / 90/90 bar were not changed.")
    add("")
    add("## 1. Pass 4 headline, reproduced, plus the 1¢ gate")
    add("")
    add("| cut | legs | games | mean model p | mean price | hit |")
    add("| --- | ---: | ---: | ---: | ---: | ---: |")
    for row in _cut_rows(overall):
        add(row)
    add("")
    a, b = overall["all"], overall["below"]
    add(
        f"Reproduction check: {a['legs']:,} priced legs, {b['legs']:,} with model p below "
        f"price ({100.0 * b['legs'] / a['legs']:.0f}%), {overall['above']['legs']:,} at or above "
        "price — matches the pass 4 memo."
    )
    m = overall["fail_margin"]
    add(
        f"Under the new placer gate (p < ask + fee + 1¢) the fail count on this same priced "
        f"sample is **{m['legs']:,} of {a['legs']:,} ({100.0 * m['legs'] / a['legs']:.0f}%)** "
        f"across {m['games']:,} games and {m['tickets']:,} tickets. "
        f"The fee-only cut (p < ask + fee, no 1¢ margin) is "
        f"{overall['fail_fee']['legs']:,} of {a['legs']:,} "
        f"({100.0 * overall['fail_fee']['legs'] / a['legs']:.0f}%). "
        f"The extra cent brings in {m['legs'] - overall['fail_fee']['legs']:,} more legs "
        "that sit between ask+fee and ask+fee+1¢."
    )
    add("")
    add("## 2. The same priced legs, split by placer")
    add("")
    add("Attribution is the `research/live_snipe/<placer>/` directory whose placed/legs artifacts")
    add("contain 100% of that ticket's tickers (or the unique best 100% match when two dirs share")
    add("legs). Pool rule is what that placer actually enforced, from the Blindspots memo:")
    add("")
    add("- **pool13_ceiling** — `pool13.py` / `pick22.py` (Nov 22 T1–T3) and the Nov 22 big")
    add("  tickets that reused `build13.py`: model p ≥ .75 and ask ≥ .75, **gap = p − ask < .08**")
    add("  (a ceiling on edge, no floor), spread ≤ 6¢. Tickets were then filled by ask.")
    add("- **no_per_leg_model_gate** — Oct 29 c1–c5 / b29 and Nov 29 `nov29_750x` (and the")
    add("  later Nov 29 placers in section 4): no per-leg p vs ask + fee check.")
    add("- **evmin_joint_only** — `nov30_tonight/place.py`: ticket-level")
    add("  `model_joint × contracts / all-in ≥ EVMIN` only. No tickets from this placer are in")
    add("  the pass 4 sample (see section 4).")
    add("- **other_builder** — night-specific builders that are not one of the named pool rules.")
    add("")
    add("No Nov 13 ticket is in the pass 4 sample (no `*nov13*` legs file under `data/real_bets/`).")
    add("")
    add(_placer_table(groups))
    add("")
    add("A row with tickets > 0 and 0 priced legs means those tickets are in the Exp 66")
    add("sample (they have a stored model p) but the stored legs have no ask, price, or")
    add("ask_now, so they cannot be scored on the pass 4 price cuts.")
    add("")
    add("## 3. Rolled up by pool rule (pass 4 sample only)")
    add("")
    add(_placer_table(pool_groups))
    add("")
    add("The pool13-ceiling tickets (Nov 22 T1–T6) are the densest fail cluster: almost every")
    add("priced leg is below the price and below ask + fee + 1¢, which is the pattern the")
    add("Blindspots memo called out on T1–T3 (64 of 65 legs below price) and that")
    add("`tests/test_placer_gate.py` now refuses on `nov22_nfl/legs_T2.json`.")
    add("")
    add("## 4. Named placers from the Blindspots finding, against the pass 4 sample")
    add("")
    add("Zeros mean that placer's tickets were not in Exp 66's 64-ticket set — usually because")
    add("the combo row had no `legs_file` when Exp 66 ran, not because the ticket did not exist.")
    add("")
    add(_placer_table(named_sample_groups))
    add("")
    add("## 5. Supplementary: named-placer tickets missing from Exp 66")
    add("")
    add("These eight receipts are real placed tickets from the named Nov 29 / Nov 30 placers.")
    add("They have `model_p` and `live_ask` on the receipt. They are **not** part of the 1,431")
    add("pass 4 legs, so they are not mixed into sections 1–3. Hit rate is omitted (no re-grade;")
    add("this script does not call the Kalshi API). `kalshi_nov29_today250x_73leg_ME6K2CDXL.json`")
    add("is the 73-leg `nov29_today500_250` B_600 ticket (the filename says today250x, but every")
    add("ticker matches `nov29_today500_250/placed_B_600.json`).")
    add("")
    if len(supp):
        add(_placer_table(supp_groups))
        add("")
        add("Per ticket:")
        add("")
        add("| placer | ticket | priced legs | p < price | p < ask+fee+1¢ | mean p | mean price |")
        add("| --- | --- | ---: | ---: | ---: | ---: | ---: |")
        for ticket, part in supp.groupby("ticket", sort=False):
            s = _summarize(part)
            a, b, m = s["all"], s["below"], s["fail_margin"]
            placer = part["placer"].iloc[0]
            name = ticket.split(":", 1)[1] if ":" in ticket else ticket
            add(
                f"| {placer} | {name} | {_fmt_int(a['legs'])} | "
                f"{_fmt_pct(b['legs'], a['legs'])} | {_fmt_pct(m['legs'], a['legs'])} | "
                f"{_fmt_float(a['mean_p'])} | {_fmt_float(a['mean_price'])} |"
            )
        add("")
        s = _summarize(supp)
        add(
            f"Supplementary total: {s['all']['legs']:,} priced legs on {s['all']['tickets']:,} tickets; "
            f"{s['fail_margin']['legs']:,} ({100.0 * s['fail_margin']['legs'] / s['all']['legs']:.0f}%) "
            "fail p < ask + fee + 1¢."
        )
    add("")
    add("## 6. How to wire the gate (existing placers were not edited)")
    add("")
    add("New or future placers should call `scripts.placer_gate.assert_placeable` before an RFQ.")
    add("The module refuses any ticket with a leg where calibrated p < fill ask + exact fee + 1¢,")
    add("refuses legs with no model p (no market fallback), caps a **safe** ticket at two")
    add("same-game legs, and appends each refusal to `research/bankroll_scaling/placer_refusals.jsonl`.")
    add("See also `research/live_snipe/PREPLACEMENT_CHECK.md` for how to point old scripts at the")
    add("committed `research/live_snipe/kq.py` instead of `/tmp/kq.py`.")
    add("")

    OUT.write_text("\n".join(lines) + "\n")
    print(f"wrote {OUT}")
    print("pass4 priced", overall["all"]["legs"], "below", overall["below"]["legs"],
          "fail_margin", overall["fail_margin"]["legs"], "fail_fee", overall["fail_fee"]["legs"])
    if len(supp):
        ss = _summarize(supp)
        print("supp priced", ss["all"]["legs"], "fail_margin", ss["fail_margin"]["legs"])


if __name__ == "__main__":
    main()
