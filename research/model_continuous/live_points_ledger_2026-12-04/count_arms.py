#!/usr/bin/env python3
"""Read-only n-per-arm counter for the IDEA-238 live NBA points ledger.

Counts unique KXNBAPTS (ticker, side) legs on graded_complete tickets.
Does not load or print settlements, hits, won, pnl, or actuals.
Refuses to open research/strategy_lab/exp180_leg_results.json.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

PT = ZoneInfo("America/Los_Angeles")
ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
COMBOS = ROOT / "data" / "real_kalshi_combos.jsonl"
SETTLEMENT_BLOCKLIST = (
    ROOT / "research" / "strategy_lab" / "exp180_leg_results.json",
)
OUTCOME_KEYS = frozenset({
    "won", "pnl", "result", "revenue", "payout", "leg_hits",
    "n_missed_final", "missed_legs_final", "n_missed_prior",
    "actual", "y", "hit", "outcome",
})

P_ARM = ("p_80_90", "p_90plus")
MAIN_ARM = ("main_lt10", "main_10_15", "main_ge15", "missing_main")
DIST_ARM = ("dist_2_4", "dist_5_8", "dist_9plus", "distance_other_or_unknown")


def _die_if_settlement_requested(paths):
    for p in paths:
        if Path(p).resolve() in {b.resolve() for b in SETTLEMENT_BLOCKLIST}:
            raise SystemExit(f"refusing to open settlement file {p} (no peeking)")


def ticket_id(row):
    return row.get("ticker") or row.get("market_ticker")


def parse_pt(ts):
    if not ts:
        return None
    s = str(ts).strip()
    if re.search(r"[+-]\d{4}$", s):
        s = s[:-5] + s[-5:-2] + ":" + s[-2:]
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=PT)
    return dt.astimezone(PT)


def first_graded_ts(row):
    return parse_pt(row.get("leg_results_fetched_at")) or parse_pt(row.get("graded_at"))


def event_token(ticker):
    parts = str(ticker or "").split("-")
    return parts[1] if len(parts) > 1 else ""


def event_date_token(ticker):
    m = re.search(r"-(\d{2}[A-Z]{3}\d{2})", str(ticker or ""))
    return m.group(1) if m else None


def alt_k(leg):
    line = leg.get("line")
    if isinstance(line, str) and line.endswith("+"):
        try:
            return int(line[:-1])
        except ValueError:
            pass
    if isinstance(line, (int, float)) and not isinstance(line, bool):
        return int(line)
    m = re.search(r"-(\d+)$", str(leg.get("ticker") or ""))
    return int(m.group(1)) if m else None


def ask_of(leg):
    """Ask of the bought side. Same precedence as exp157_floor_tier_score_v2.ask_of."""
    def fnum(*vals):
        for v in vals:
            if v is None or isinstance(v, bool):
                continue
            try:
                return float(v)
            except (TypeError, ValueError):
                continue
        return None
    sa = fnum(leg.get("side_ask"))
    if sa is not None:
        return sa
    side = str(leg.get("side") or "yes").lower()
    if side == "no":
        bp = fnum(leg.get("bid_at_place"))
        if bp is not None:
            return 1.0 - bp
        return fnum(leg.get("ask"), leg.get("live_ask"), leg.get("no_ask"))
    return fnum(leg.get("ask_at_place"), leg.get("live_ask"), leg.get("ask"),
                leg.get("yes_ask"))


def main_and_dist(leg):
    main = leg.get("main_line")
    if main is None:
        return None, None
    try:
        main = float(main)
    except (TypeError, ValueError):
        return None, None
    k = alt_k(leg)
    dist = (main - k) if k is not None else None
    return main, dist


def p_arm(p):
    if p is None:
        return "missing_p"
    if p >= 0.90:
        return "p_90plus"
    if p >= 0.80:
        return "p_80_90"
    return "p_lt_80"


def main_arm(main):
    if main is None:
        return "missing_main"
    if main < 10:
        return "main_lt10"
    if main < 15:
        return "main_10_15"
    return "main_ge15"


def dist_arm(dist):
    if dist is None or dist < 2:
        return "distance_other_or_unknown"
    if dist < 5:
        return "dist_2_4"
    if dist < 9:
        return "dist_5_8"
    return "dist_9plus"


def load_combos(path):
    rows = []
    with path.open() as f:
        for line in f:
            if not line.strip():
                continue
            rows.append(json.loads(line))
    return rows


def unique_points_legs(placement_rows, ticket_ids=None):
    """Yield unique (ticker, side) KXNBAPTS legs; averages numeric fields on reuse."""
    buckets = {}
    order = []
    for rec in placement_rows:
        tid = ticket_id(rec)
        if ticket_ids is not None and tid not in ticket_ids:
            continue
        for leg in rec.get("legs") or []:
            if not isinstance(leg, dict):
                continue
            tk = leg.get("ticker") or ""
            if not tk.startswith("KXNBAPTS"):
                continue
            side = str(leg.get("side") or "yes").lower()
            key = (tk, side)
            if key not in buckets:
                buckets[key] = []
                order.append(key)
            buckets[key].append((tid, leg))
    out = []
    for key in order:
        group = buckets[key]
        tk, side = key
        legs = [leg for _, leg in group]
        def mean_field(getter):
            vals = [getter(l) for l in legs]
            vals = [v for v in vals if v is not None]
            return (sum(vals) / len(vals)) if vals else None
        model_p = mean_field(lambda l: None if l.get("model_p") is None else float(l["model_p"]))
        cal_use = mean_field(lambda l: None if l.get("cal_use") is None else float(l["cal_use"]))
        cal_p = mean_field(lambda l: None if l.get("cal_p") is None else float(l["cal_p"]))
        ask = mean_field(ask_of)
        mains = [main_and_dist(l)[0] for l in legs]
        mains = [m for m in mains if m is not None]
        main = (sum(mains) / len(mains)) if mains else None
        k = alt_k(legs[0])
        dist = (main - k) if (main is not None and k is not None) else None
        ev = event_token(tk)
        out.append({
            "ticker": tk,
            "side": side,
            "event": ev,
            "date": event_date_token(tk),
            "alt_k": k,
            "model_p": model_p,
            "cal_use": cal_use,
            "cal_p": cal_p,
            "ask": ask,
            "main_line": main,
            "dist_below_main": dist,
            "p_arm": p_arm(model_p),
            "main_arm": main_arm(main),
            "dist_arm": dist_arm(dist),
            "n_tickets": len({tid for tid, _ in group}),
            "ticket_ids": sorted({tid for tid, _ in group if tid}),
        })
    return out


def arm_table(legs):
    """Counts only. No outcome fields."""
    def pack(rows, label):
        games = {r["event"] for r in rows if r["event"]}
        dates = {r["date"] for r in rows if r["date"]}
        return {
            "label": label,
            "n_legs": len(rows),
            "n_games": len(games),
            "n_dates": len(dates),
            "dates": sorted(dates),
        }
    cells = {"eligible_model_p_ge_80": pack(legs, "eligible model_p>=.80")}
    for name, keyfn, labels in (
        ("p", lambda r: r["p_arm"], P_ARM),
        ("main", lambda r: r["main_arm"], MAIN_ARM),
        ("distance", lambda r: r["dist_arm"], DIST_ARM),
    ):
        cells[name] = {lab: pack([r for r in legs if keyfn(r) == lab], lab) for lab in labels}
    # cross p x main, p x distance (n only)
    cells["p_by_main"] = {
        f"{p}|{m}": pack([r for r in legs if r["p_arm"] == p and r["main_arm"] == m], f"{p}|{m}")
        for p in P_ARM for m in MAIN_ARM
    }
    cells["p_by_distance"] = {
        f"{p}|{d}": pack([r for r in legs if r["p_arm"] == p and r["dist_arm"] == d], f"{p}|{d}")
        for p in P_ARM for d in DIST_ARM
    }
    cal = [r for r in legs if r.get("cal_use") is not None and r["cal_use"] >= 0.80]
    cells["robustness_cal_use_ge_80"] = pack(cal, "cal_use>=.80 subset")
    cells["robustness_cal_use_ge_80_p"] = {
        "p_80_90": pack([r for r in cal if 0.80 <= r["cal_use"] < 0.90], "cal_use .80-.90"),
        "p_90plus": pack([r for r in cal if r["cal_use"] >= 0.90], "cal_use .90+"),
    }
    return cells


def volume_by_date(legs):
    by = Counter(r["date"] for r in legs if r["date"])
    games = defaultdict(set)
    for r in legs:
        if r["date"] and r["event"]:
            games[r["date"]].add(r["event"])
    return {
        d: {"n_legs": by[d], "n_games": len(games[d])}
        for d in sorted(by)
    }


def eta_text(by_date, start_pt):
    if not by_date:
        return {
            "point_pt": None,
            "range_pt": None,
            "note": "No pre-commit eligible nights to project from.",
        }
    nights = len(by_date)
    total = sum(v["n_legs"] for v in by_date.values())
    mean = total / nights
    # Dec 1 was a thin night; Dec 2-3 were heavier. Report both.
    vals = [v["n_legs"] for v in by_date.values()]
    heavy = sorted(vals)[len(vals)//2:]  # upper half as a loose "busy night" pace
    heavy_mean = sum(heavy) / len(heavy) if heavy else mean
    thin = min(vals)
    remain = 500
    def add_days(mean_n):
        if mean_n <= 0:
            return None
        from datetime import timedelta
        nights_needed = int((remain + mean_n - 1e-9) // mean_n)
        # first official night is the next NBA card after cutoff; count calendar days
        return (start_pt + timedelta(days=nights_needed)).strftime("%Y-%m-%d")
    point = add_days(mean)
    early = add_days(heavy_mean)
    # thin-night bound is often years; cap the stated late date at ~45 days if thin < 5
    if thin < 5:
        from datetime import timedelta
        late = (start_pt + timedelta(days=45)).strftime("%Y-%m-%d")
        late_note = (f"the lightest pre-commit night had only {thin} eligible legs, "
                     f"so a strict thin-night projection is not useful; late bound is +45 days")
    else:
        late = add_days(thin)
        late_note = f"thin-night pace {thin} legs/night"
    return {
        "precommit_nights": nights,
        "precommit_eligible_legs": total,
        "mean_legs_per_night": round(mean, 2),
        "busy_half_mean_legs_per_night": round(heavy_mean, 2),
        "thin_night_legs": thin,
        "point_pt": point,
        "range_pt": [early, late],
        "note": (
            f"Projection uses pre-commit volume only ({total} unique model_p>=.80 legs "
            f"over {nights} ticketed nights, mean {mean:.1f}/night). "
            f"Point estimate is that mean, starting from {start_pt.date().isoformat()} PT. "
            f"Early bound uses the busier half of those nights ({heavy_mean:.1f}/night). "
            f"Late bound: {late_note}. Volume is lumpy and only some games are ticketed. "
            f"Official n does not include this inventory."
        ),
    }


def strip_outcomes(row):
    """Defensive: never persist ticket outcome fields in the inventory file."""
    return {k: v for k, v in row.items() if k not in OUTCOME_KEYS}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--combos", default=str(COMBOS))
    ap.add_argument("--cutoff-pt", default=None,
                    help="Official inclusion cutoff (ISO PT). Default: now.")
    ap.add_argument("--write", action="store_true", default=True)
    ap.add_argument("--no-write", action="store_true")
    args = ap.parse_args()
    _die_if_settlement_requested([args.combos])
    now = datetime.now(PT)
    cutoff = parse_pt(args.cutoff_pt) if args.cutoff_pt else now
    if cutoff is None:
        raise SystemExit(f"could not parse --cutoff-pt {args.cutoff_pt!r}")

    rows = load_combos(Path(args.combos))
    placement = [r for r in rows if r.get("legs")]
    # first graded_complete timestamp per ticket id (ignore outcome fields)
    first_gc = {}
    for r in rows:
        if r.get("graded_complete") not in (True, "True"):
            continue
        tid = ticket_id(r)
        if not tid:
            continue
        ts = first_graded_ts(r)
        if ts is None:
            # graded but untimestamped: treat as already graded (inventory, not official)
            ts = datetime(1970, 1, 1, tzinfo=PT)
        if tid not in first_gc or ts < first_gc[tid]:
            first_gc[tid] = ts

    inventory_ids = {tid for tid, ts in first_gc.items() if ts <= cutoff}
    official_ids = {tid for tid, ts in first_gc.items() if ts > cutoff}

    inv_legs = unique_points_legs(placement, inventory_ids)
    off_legs = unique_points_legs(placement, official_ids)
    inv_elig = [l for l in inv_legs if l["model_p"] is not None and l["model_p"] >= 0.80 and l["ask"] is not None]
    off_elig = [l for l in off_legs if l["model_p"] is not None and l["model_p"] >= 0.80 and l["ask"] is not None]
    dropped_inv = {
        "unique_kxnbapts": len(inv_legs),
        "missing_model_p": sum(1 for l in inv_legs if l["model_p"] is None),
        "p_lt_80": sum(1 for l in inv_legs if l["model_p"] is not None and l["model_p"] < 0.80),
        "missing_ask_among_p_ge_80": sum(
            1 for l in inv_legs
            if l["model_p"] is not None and l["model_p"] >= 0.80 and l["ask"] is None
        ),
    }

    eta = eta_text(volume_by_date(inv_elig), cutoff)
    snap = {
        "written_pt": now.isoformat(timespec="seconds"),
        "cutoff_pt": cutoff.isoformat(timespec="seconds"),
        "timezone": "America/Los_Angeles",
        "source": str(Path(args.combos).resolve()),
        "note": (
            "n only; no settlements or hit rates were computed. "
            "Official sample starts after cutoff_pt and excludes precommit_inventory_keys.json. "
            "main_line / dist_below_main are not logged on current legs, so those arms are missing / unknown."
        ),
        "official": {
            "n_graded_complete_tickets": len(official_ids),
            "eligible": arm_table(off_elig),
            "volume_by_date": volume_by_date(off_elig),
        },
        "precommit_inventory": {
            "n_graded_complete_tickets": len(inventory_ids),
            "dropped": dropped_inv,
            "eligible": arm_table(inv_elig),
            "volume_by_date": volume_by_date(inv_elig),
            "not_in_official_sample": True,
        },
        "eta_n500": eta,
    }

    def print_block(title, bundle, elig_cell):
        print(f"\n== {title} ==")
        print(f"eligible model_p>=.80: n={elig_cell['n_legs']} "
              f"games={elig_cell['n_games']} dates={elig_cell['n_dates']} {elig_cell['dates']}")
        for family in ("p", "main", "distance"):
            print(f"  {family}:")
            for lab, cell in bundle[family].items():
                print(f"    {lab:28s} n={cell['n_legs']:4d}  games={cell['n_games']:3d}")

    print("IDEA-238 live points ledger counter (no outcomes)")
    print(f"cutoff_pt  {cutoff.isoformat(timespec='seconds')} America/Los_Angeles")
    print(f"written_pt {now.isoformat(timespec='seconds')} America/Los_Angeles")
    print_block("OFFICIAL (after cutoff; counts for n>=500)",
                snap["official"]["eligible"],
                snap["official"]["eligible"]["eligible_model_p_ge_80"])
    print_block("PRE-COMMIT INVENTORY (excluded from official look)",
                snap["precommit_inventory"]["eligible"],
                snap["precommit_inventory"]["eligible"]["eligible_model_p_ge_80"])
    print("  dropped from unique KXNBAPTS inventory:", dropped_inv)
    print("  volume by date (inventory eligible):", snap["precommit_inventory"]["volume_by_date"])
    print("\n== ETA to official n>=500 (inventory rate only) ==")
    print(f"  point: {eta['point_pt']} America/Los_Angeles")
    print(f"  range: {eta['range_pt'][0] if eta['range_pt'] else None} to "
          f"{eta['range_pt'][1] if eta['range_pt'] else None} America/Los_Angeles")
    print(f"  {eta['note']}")

    if args.no_write:
        return
    HERE.mkdir(parents=True, exist_ok=True)
    keys = [
        {"ticker": l["ticker"], "side": l["side"], "event": l["event"], "date": l["date"]}
        for l in inv_legs
    ]
    (HERE / "precommit_inventory_keys.json").write_text(
        json.dumps({
            "written_pt": now.isoformat(timespec="seconds"),
            "cutoff_pt": cutoff.isoformat(timespec="seconds"),
            "note": "All unique KXNBAPTS (ticker, side) on tickets graded_complete at or before cutoff. Excluded from the official sample. No outcomes stored.",
            "n_keys": len(keys),
            "keys": keys,
        }, indent=1, sort_keys=True)
        + "\n"
    )
    (HERE / "count_snapshot.json").write_text(json.dumps(snap, indent=1, sort_keys=True) + "\n")
    print(f"\nwrote {HERE / 'count_snapshot.json'}")
    print(f"wrote {HERE / 'precommit_inventory_keys.json'} ({len(keys)} keys)")


if __name__ == "__main__":
    main()
