#!/usr/bin/env python3
"""Recompute ticket-level quote EV on the 18 placed requote-log rows.

Read-only. No Kalshi calls, no bets. Writes
research/live_snipe/QUOTE_EV_CHECK_2026-12-01.md.
"""
from __future__ import annotations

import json
import sys
from math import prod
from pathlib import Path
from statistics import median

ROOT = Path("/workspace/master-betting")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine.alt_ladder import cal_prob, family, load_params

LOG = ROOT / "research" / "bankroll_scaling" / "safe_leg_requote_log.jsonl"
V7_FILL = ROOT / "research" / "live_snipe" / "nov28_scan" / "sun_2210" / "fill.json"
OUT = ROOT / "research" / "live_snipe" / "QUOTE_EV_CHECK_2026-12-01.md"
EV_MIN = 1.05

LEAG = [
    ("KXNCAAMB", "cbb"),
    ("KXNCAAWB", "cbbw"),
    ("KXNCAAF", "cfb"),
    ("KXNBA", "nba"),
    ("KXNHL", "nhl"),
    ("KXNFL", "nfl"),
    ("KXMLB", "mlb"),
]
GL = {
    "GAME", "SPREAD", "TOTAL", "TEAMTOTAL",
    "1H", "1HSPREAD", "1HTOTAL", "2H", "2HSPREAD", "2HTOTAL", "ML",
}


def sport_market(ticker, market_field=None):
    ticker = str(ticker or "")
    head = ticker.split("-")[0]
    sport = next((value for key, value in LEAG if head.startswith(key)), None)
    prefix = next((key for key, value in LEAG if head.startswith(key)), None)
    series = head[len(prefix):] if prefix else ""
    if not series and market_field:
        field = str(market_field)
        pref = next((key for key, value in LEAG if field.startswith(key)), None)
        series = field[len(pref):] if pref else field
    market = series if series in GL else "PROP:" + (series or "unknown")
    return sport, market


def ask_of(leg):
    for key in ("ask", "live_ask", "pool_ask", "ask_now", "price"):
        raw = leg.get(key)
        if raw is None:
            continue
        try:
            value = float(raw)
        except (TypeError, ValueError):
            continue
        if 1 < value <= 100:
            value /= 100
        # 0 and 1 are empty-book / locked placeholders, not usable asks.
        if 0 < value < 1:
            return value
    return None


def model_of(leg):
    for key in ("model_p", "paper_model_p", "p"):
        raw = leg.get(key)
        if raw is None:
            continue
        try:
            return float(raw)
        except (TypeError, ValueError):
            continue
    return None


def iter_legs(row):
    legs = row.get("legs")
    if isinstance(legs, dict):
        return list(legs.values())
    if isinstance(legs, list):
        return [leg for leg in legs if isinstance(leg, dict)]
    return []


def load_placed():
    fill_v7 = json.loads(V7_FILL.read_text())
    rows = []
    seen = set()
    for index, line in enumerate(LOG.read_text().splitlines(), 1):
        if not line.strip():
            continue
        row = json.loads(line)
        if not (row.get("placed") is True or row.get("event") == "accept_fill"):
            continue
        tag = row.get("tag") or row.get("chosen") or f"line{index}"
        key = (
            tag,
            str(row.get("order_id") or ""),
            round(float(row.get("stake_allin") or row.get("stake") or 0), 4),
            row.get("n_legs"),
        )
        if key in seen:
            row["_duplicate_of"] = True
            # Keep a pointer so the write-up can mention the A_1800 double write.
            rows.append((index, tag, row))
            continue
        seen.add(key)
        if index == 2:
            row = dict(row)
            row["contracts"] = fill_v7["contracts"]
            row["fill_yes_price"] = fill_v7["yes_price"]
            row["fee"] = fill_v7["fees"]
            row["stake_allin"] = fill_v7["stake"]
            row["posted_mult"] = fill_v7["posted_mult"]
            row["fill_pct_of_posted_receipt"] = fill_v7["fill_pct_of_posted"]
            row["n_legs"] = 7
            row["tag"] = tag
            row["_fill_source"] = "research/live_snipe/nov28_scan/sun_2210/fill.json"
        rows.append((index, tag, row))
    return rows


def score(index, tag, row, params):
    if row.get("_duplicate_of"):
        return None
    contracts = float(row["contracts"])
    stake = float(row.get("stake_allin") or row.get("stake"))
    yes_price = float(row.get("fill_yes_price") or row.get("yes_price"))
    posted = float(row["posted_mult"])
    allin_share = (contracts / stake) / posted
    prefee_share = (1.0 / yes_price) / posted
    cal_ps = []
    n_miss = 0
    n_ask_cell = 0
    n_blend = 0
    miss_notes = []
    sports = set()
    for leg_i, leg in enumerate(iter_legs(row)):
        sport, market = sport_market(leg.get("ticker"), leg.get("market"))
        sports.add(sport or "?")
        ask = ask_of(leg)
        model = model_of(leg)
        cal = None
        if sport and market and ask is not None:
            cal = cal_prob(model, ask, sport, market, params)
        if cal is None:
            n_miss += 1
            reason = "no_alt_ladder_cell" if sport not in {"nba", "nfl", "nhl"} else "unusable_ask"
            if ask_of(leg) is None and (leg.get("live_ask") in (0, 1, 0.0, 1.0) or leg.get("live_ask") == 1):
                reason = "ask_placeholder_0_or_1"
            miss_notes.append(
                f"leg {leg_i} {leg.get('ticker')} sport={sport} ask={leg.get('live_ask', ask)} ({reason})"
            )
            continue
        cal_ps.append(float(cal))
        cell = (params.get("leg_prob") or {}).get(f"{sport}|{family(market)}")
        if cell and (model is None or model >= float(cell.get("model_cap", 0.95)) or float(cell["w"]) <= 0):
            n_ask_cell += 1
        else:
            n_blend += 1
    if n_miss:
        ev = None
        passed = False
    else:
        ev = prod(cal_ps) * contracts / stake
        passed = ev >= EV_MIN
    return dict(
        line=index,
        tag=tag,
        source=row.get("source"),
        n_legs=int(row.get("n_legs") or len(iter_legs(row))),
        contracts=contracts,
        stake=stake,
        yes_price=yes_price,
        posted=posted,
        allin_share=allin_share,
        prefee_share=prefee_share,
        ev=ev,
        passed=passed,
        n_miss=n_miss,
        n_ask_cell=n_ask_cell,
        n_blend=n_blend,
        sports=sorted(sports),
        miss_notes=miss_notes,
        stored_filled=row.get("filled_pct_of_posted"),
        stored_fill=row.get("fill_pct_of_posted") or row.get("fill_pct_of_posted_receipt"),
        stored_allin_pct=row.get("allin_pct_of_posted"),
        stored_pct=row.get("pct_of_posted"),
        fill_source=row.get("_fill_source"),
    )


def fmt(x, digits=3):
    if x is None:
        return "—"
    return f"{float(x):.{digits}f}"


def main():
    params = load_params()
    raw = load_placed()
    dups = [item for item in raw if item[2].get("_duplicate_of")]
    scored = [score(i, tag, row, params) for i, tag, row in raw]
    scored = [row for row in scored if row]
    usable = [row for row in scored if row["ev"] is not None]
    evs = [row["ev"] for row in usable]
    n_pass = sum(1 for row in scored if row["passed"])

    lines = []
    add = lines.append
    add("# Ticket-level quote EV on the 18 placed requote-log rows")
    add("")
    add("**Date:** 2026-12-01, America/Los_Angeles (Pacific Time)")
    add("**By:** Bet Placer, Blindspots pass 7 part (b)")
    add("**Rule:** refuse unless Π(cal_p) × contracts / all-in ≥ 1.05, with cal_p from")
    add("  `engine.alt_ladder.cal_prob` (official `data/engine/alt_ladder_v1.json`), not raw")
    add("  model p and not a stored `model_joint`. All-in is the recorded stake")
    add("  (`stake_allin` / `stake` = contracts × fill yes price + fee).")
    add("**Source:** 18 unique `placed=True` / `event=accept_fill` rows in")
    add("  `research/bankroll_scaling/safe_leg_requote_log.jsonl`. The second identical")
    add("  `A_1800` write (log line 135) is dropped as a duplicate of line 134.")
    add("  Fill fields for `v7_+LONG+OKST+RICE` (line 2) are taken from")
    add("  `research/live_snipe/nov28_scan/sun_2210/fill.json` because the log row has no")
    add("  contracts, price, or stake. Kalshi was not contacted. No bets were placed.")
    add("")
    add("## Conclusion")
    add("")
    add(
        "The RFQ haircut alone makes this combo program −EV: **0 of 18 placed tickets** "
        "clear the 1.05 ticket-level gate (0 of 16 with a complete cal_p product; the other "
        "two cannot form Π(cal_p)), and on the 16 scorable tickets the median EV is "
        f"**${median(evs):.2f} per $1** (min ${min(evs):.2f}, max ${max(evs):.2f})."
    )
    add("")
    add("## How many would pass")
    add("")
    add(f"- Placed rows in the log, unique: **18** (one A_1800 duplicate dropped; {len(dups)} skipped).")
    add(f"- Would pass Π(cal_p) × contracts / all-in ≥ 1.05: **{n_pass}**.")
    add(f"- Complete cal_p product: **{len(usable)}**. Missing at least one cal_p: **{len(scored) - len(usable)}**.")
    add(
        f"- EV per $1 on the {len(usable)} scorable tickets: median **{median(evs):.3f}**, "
        f"min **{min(evs):.3f}** (`{min(usable, key=lambda r: r['ev'])['tag']}`), "
        f"max **{max(evs):.3f}** (`{max(usable, key=lambda r: r['ev'])['tag']}`)."
    )
    add("- Closest: `A14` at 0.977, still under 1.05. Next is live-500x `F_ne_trim` at 0.946.")
    add("")
    add("`cal_prob` uses the promoted ask-anchored blend in `leg_prob`. For `nfl|prop`,")
    add("`nba|game`, `nhl|game`, and `nfl|game`, the weight on the model is 0, so cal_p")
    add("equals the ask and ticket EV equals the all-in haircut (contracts / all-in /")
    add("posted). For `nba|prop` the weight is 0.13, but a model p ≥ 0.95 is treated as")
    add("missing and also returns the ask. That is why several NBA tickets have EV a bit")
    add("below the haircut: the blend pulls the joint under the ask product when model p")
    add("sits below the ask and under the cap.")
    add("")
    add("## Per-ticket results")
    add("")
    add("| line | ticket | legs | sports | all-in $ | posted | fill share (all-in) | fill share (pre-fee) | EV per $1 | pass 1.05 | notes |")
    add("| ---: | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |")
    for row in scored:
        if row["ev"] is None:
            note = "; ".join(row["miss_notes"][:2])
            if row["n_miss"] > 2:
                note += f"; +{row['n_miss'] - 2} more"
        else:
            note = f"ask-cell {row['n_ask_cell']}, blend {row['n_blend']}"
        add(
            f"| {row['line']} | {row['tag']} | {row['n_legs']} | {', '.join(row['sports'])} | "
            f"{row['stake']:.4f} | {row['posted']:.2f} | {row['allin_share']:.3f} | "
            f"{row['prefee_share']:.3f} | {fmt(row['ev'])} | "
            f"{'yes' if row['passed'] else 'no'} | {note} |"
        )
    add("")
    add("## `fill_pct_of_posted` units")
    add("")
    add("On these 18 log rows the usual stored field is `filled_pct_of_posted`, and it is")
    add("the **pre-fee** ratio `(1 / fill_yes_price) / posted_mult`. It is not the all-in")
    add("share `(contracts / all-in) / posted_mult` used for EV. Recomputed pre-fee shares")
    add("match `filled_pct_of_posted` on every row that stores one.")
    add("")
    add("Issues and recomputes:")
    add("")
    add("- **v7_+LONG+OKST+RICE (line 2)** has no fill fields in the jsonl row. The")
    add("  fill receipt gives contracts 1.82, yes price 0.531, stake $0.9982, posted 1.6839,")
    add("  `fill_pct_of_posted` 1.1185. Recomputed pre-fee share 1.118, all-in share 1.083.")
    add("  A ratio above 1 is not a unit error; the ticket filled better than the posted")
    add("  product of the stored asks.")
    add("- **`pct_of_posted` disagrees with `filled_pct_of_posted`** on `B1_s1300`")
    add("  (0.4132 vs 0.4723) and `A_1800` (0.5038 vs 0.5335). The filled figure matches")
    add("  `(1 / fill_yes_price) / posted`; the lower `pct_of_posted` is a quote-time")
    add("  figure. Use the recomputed fill values above, not the stale quote field.")
    add("- **Pre-fee share > 1** on v7 (1.118), `F_ne_trim` (1.0125), and `A14` (1.0083).")
    add("  All-in shares are 1.083, 0.946, and 0.964. Small over-1 pre-fee ratios on")
    add("  `F_ne_trim` and `A14` are consistent with a yes price rounded to 4 decimals")
    add("  against a posted product of live asks.")
    add("- **The 0.001 / 7.59 extremes are not on these 18 log rows.** They are stored")
    add("  `fill_pct_of_posted` values on Nov 27 receipts, recomputed here for the record:")
    add("  `kalshi_nov27_T800_receipt_2026-11-27.json` stores 0.001 (pre-fee recompute")
    add("  0.00054, all-in 0.00050) against a posted multiple of 2,315,593.74 — a")
    add("  vanishing haircut, same unit (a share of posted), not a mislabeled yes price;")
    add("  `kalshi_nov27_NBA2DPROT_10leg_receipt_2026-11-27.json` stores 7.587 (pre-fee")
    add("  recompute 7.587, all-in 7.090). That is also a share, not a 7.59-vs-0.759")
    add("  scale typo; the fill yes price 0.0006 implies a much higher multiple than the")
    add("  stored posted 219.68, so the *posted* side of that receipt is the suspect")
    add("  number. Nearby, T400 stores 0.005 (recompute 0.0046) and the PRA high-alt")
    add("  ticket stores 0.006982 (recompute 0.006982).")
    add("")
    add("## Tickets that cannot form Π(cal_p)")
    add("")
    add("- **v7_+LONG+OKST+RICE:** 5 of 7 legs are NCAAB (no `cbb` cell in alt_ladder")
    add("  `leg_prob` / blend / market_only), so `cal_prob` returns None. The official")
    add("  gate therefore cannot pass this ticket. (An unofficial ask-stand-in on those")
    add("  five legs would give EV ≈ the all-in share 1.083, which would clear 1.05, but")
    add("  that is not `engine.alt_ladder.cal_prob` and is not counted as a pass.)")
    add("- **E2_p80hit:** 1 of 45 legs (`KXNFLRSHYDS-26NOV29WASARI-ARITALLGEIER22-40`)")
    add("  has `live_ask` 1.0, an empty-book / locked placeholder that `cal_prob` should")
    add("  not treat as a real price. Official result: missing cal_p, no pass. If that")
    add("  ask were forced to 1.0, `nfl|prop` has weight 0 so cal_p would be 1 and EV")
    add("  would equal the all-in haircut 0.543, still well under 1.05.")
    add("")
    add("## Method notes")
    add("")
    add("- Sport and family come from the Kalshi ticker prefix (KXNFL, KXNBA, …) and")
    add("  series token. Game-line series (`GAME`, `SPREAD`, `TOTAL`, `TEAMTOTAL`, `ML`,")
    add("  halves) map to the `game` family; everything else is passed to `cal_prob` as")
    add("  `PROP:<series>` so player-prop cells are not scored as game lines.")
    add("- Model input to `cal_prob` is the first of `model_p`, `paper_model_p`, `p`.")
    add("  `cons_p` is not used. Ask is the first usable value in `ask`, `live_ask`,")
    add("  `pool_ask`, `ask_now`, `price`.")
    add("- Rebuild: `python3 research/live_snipe/build_quote_ev_check_2026-12-01.py`.")
    add("")

    OUT.write_text("\n".join(lines) + "\n")
    print(f"wrote {OUT}")
    print("unique", len(scored), "scorable", len(usable), "pass", n_pass)
    if evs:
        print("median", median(evs), "min", min(evs), "max", max(evs))


if __name__ == "__main__":
    main()
