#!/usr/bin/env python3
"""FROZEN scorer for the NBA YES .973 haircut forward check.

Spec: PREREG.md in this folder. Official look: Fri Dec 18 2026 7:00 AM PT or later.
The only pre-unseal path is --reproduce-dec1-3 (Dec 1-3 tickets + exp173 settlements).
Paper only. No live builder edits, no bets, no live-DB writes.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import statistics
import sys
import time
import urllib.request
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

try:
    import numpy as np
except ImportError:  # pragma: no cover
    np = None

PT = ZoneInfo("America/Los_Angeles")
HERE = Path(__file__).resolve().parent
REPO = Path("/workspace/master-betting")
COMBOS = REPO / "data" / "real_kalshi_combos.jsonl"
EXP173 = REPO / "research" / "strategy_lab" / "exp173_leg_results.json"
LEDGER_PY = REPO / "research" / "model_continuous"

POLICY_MULT = 0.973  # literal in research/live_snipe/dec03_hp/build5.py policy_p
SAMPLE_ID = "nba_yes_973_haircut_fwd_dec4_17"
OFFICIAL_ROUND = "fwd_dec18_look1"
UNSEAL = datetime(2026, 12, 18, 7, 0, 0, tzinfo=PT)
FWD_START = date(2026, 12, 4)
FWD_END = date(2026, 12, 17)
REPRO_DATES = {date(2026, 12, 1), date(2026, 12, 2), date(2026, 12, 3)}
B = 10000
SEED = 973
MIN_LEGS = 150
MIN_GAMES = 40
MIN_DAYS = 8
MONTHS = dict(
    JAN=1, FEB=2, MAR=3, APR=4, MAY=5, JUN=6,
    JUL=7, AUG=8, SEP=9, OCT=10, NOV=11, DEC=12,
)
TICKER_DATE_RE = re.compile(r"-(\d{2})([A-Z]{3})(\d{2})")

# Expected December 1-3 reproduction (Blindspots pass 63, matched Dec 3 2026).
REPRO_EXPECTED = {
    "tickets": 54,
    "binary_legs": 453,
    "nba_yes_hits": 152,
    "nba_yes_n": 189,
    "nba_yes_exp_ask": 146.1,
    "nba_yes_exp_policy": 142.1,
    "nba_yes_games": 18,
    "nba_yes_z_ask": 1.27,
    "nba_yes_z_policy": 2.11,
}


# --- frozen ask_of, copied from research/strategy_lab/exp157_floor_tier_score_v2.py ---

def fnum(*vals):
    for v in vals:
        if v is None or v == "":
            continue
        try:
            return float(v)
        except (TypeError, ValueError):
            continue
    return None


def ask_of(leg):
    """Quote-time ask of the bought side. See exp157_floor_tier_score_v2.ask_of."""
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


def policy_p(ask):
    return POLICY_MULT * ask


def now_pt():
    return datetime.now(PT)


def to_pt_date(value):
    if value is None or value == "":
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    text = str(value)
    try:
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        dt = datetime.fromisoformat(text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=PT)
        return dt.astimezone(PT).date()
    except Exception:
        if len(text) >= 10 and text[4] == "-" and text[7] == "-":
            try:
                return date.fromisoformat(text[:10])
            except ValueError:
                return None
        return None


def ticket_pt_date(rec):
    for field in ("slate_date", "ts_pt", "placed_at", "ledgered_at"):
        d = to_pt_date(rec.get(field))
        if d is not None:
            return d
    return None


def event_date_from_ticker(ticker):
    m = TICKER_DATE_RE.search(str(ticker or ""))
    if not m:
        return None
    try:
        yy, mon, dd = int(m.group(1)), MONTHS[m.group(2)], int(m.group(3))
        return date(2000 + yy, mon, dd)
    except (KeyError, ValueError):
        return None


def game_of(leg):
    g = leg.get("game")
    if g:
        return str(g)
    ticker = str(leg.get("ticker") or "")
    m = TICKER_DATE_RE.search(ticker)
    if m:
        rest = ticker[m.end():]
        # event segment is YYMONDD + teams, so teams = characters just parsed past
        # the date in the second hyphen-field: e.g. 26DEC04LACPHX -> LACPHX
        ev = ticker.split("-")[1] if "-" in ticker else ticker
        return ev[7:] if len(ev) > 7 else ev
    ev = str(leg.get("ev") or "")
    parts = ev.split("-")
    if len(parts) >= 2 and len(parts[1]) > 7:
        return parts[1][7:]
    return ev or ticker or "unknown"


def sport_of(leg):
    sp = str(leg.get("sport") or leg.get("lg") or "").lower()
    if sp == "ncaab":
        return "cbb"
    if sp in {"nba", "nhl", "cbb", "nfl"}:
        return sp
    text = str(leg.get("ticker") or leg.get("market") or "").upper()
    if "KXNBA" in text:
        return "nba"
    if "KXNHL" in text:
        return "nhl"
    if "KXNCAAM" in text or "NCAAB" in text:
        return "cbb"
    if "KXNFL" in text:
        return "nfl"
    return "other"


def load_jsonl(path):
    rows = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows


def load_slots(combos_path, mode):
    """Return ticker -> list of legs, plus ticket count.

    reproduce: only Dec 1-3 ticket PT dates, rows with legs (Blindspots rule).
    official: all rows with legs; event-date filter applied later per ticker.
    Official mode still reads the whole jsonl but never scores a ticker whose
    event date is outside Dec 4-17, and must not be invoked before unseal.
    """
    tickets = 0
    slots = defaultdict(list)
    for rec in load_jsonl(combos_path):
        if not rec.get("legs"):
            continue
        if mode == "reproduce":
            d = ticket_pt_date(rec)
            if d not in REPRO_DATES:
                continue
        tickets += 1
        for leg in rec["legs"]:
            tk = leg.get("ticker")
            if tk:
                slots[tk].append(leg)
    return tickets, slots


def aggregate_tickers(slots):
    rows = []
    for tk, legs in slots.items():
        sides = {str(lg.get("side") or "yes").lower() for lg in legs}
        sports = {sport_of(lg) for lg in legs}
        asks = [a for a in (ask_of(lg) for lg in legs) if a is not None]
        ev_dates = {event_date_from_ticker(tk)}
        games = {game_of(lg) for lg in legs}
        rows.append({
            "ticker": tk,
            "side": sides.pop() if len(sides) == 1 else "MIXED",
            "sport": sports.pop() if len(sports) == 1 else "MIXED",
            "game": sorted(games)[0] if len(games) == 1 else sorted(games)[0] if games else "unknown",
            "game_conflict": len(games) > 1,
            "mean_ask": (sum(asks) / len(asks)) if asks else None,
            "n_slots": len(legs),
            "event_date": ev_dates.pop() if ev_dates else None,
            "market": legs[0].get("market") or "",
        })
    return rows


def load_settlements(path):
    data = json.loads(Path(path).read_text())
    markets = data["markets"] if isinstance(data, dict) and "markets" in data else data
    return data if isinstance(data, dict) else {"markets": markets}, markets


def is_binary_settled(entry):
    if not entry:
        return False
    status = str(entry.get("status") or "").lower()
    result = str(entry.get("result") or "").lower()
    return status in {"finalized", "settled"} and result in {"yes", "no"}


def attach_settlements(rows, markets):
    scored = []
    counts = Counter()
    for r in rows:
        entry = markets.get(r["ticker"])
        if r["side"] == "MIXED":
            counts["mixed_side"] += 1
            continue
        if r["sport"] != "nba":
            counts["not_nba"] += 1
            continue
        if r["side"] != "yes":
            counts["not_yes"] += 1
            continue
        if r["mean_ask"] is None:
            counts["no_ask"] += 1
            continue
        if r["event_date"] is None:
            counts["no_event_date"] += 1
            continue
        if entry is None:
            counts["missing_settlement"] += 1
            continue
        result = str(entry.get("result") or "").lower()
        status = str(entry.get("status") or "").lower()
        if not is_binary_settled(entry):
            if status in {"finalized", "settled"} and result == "scalar":
                counts["scalar"] += 1
            elif status in {"finalized", "settled"}:
                counts["nonbinary_settled"] += 1
            else:
                counts["unsettled"] += 1
            continue
        rec = dict(r)
        rec["result"] = result
        rec["status"] = status
        rec["y"] = 1 if result == "yes" else 0
        rec["p_ask"] = rec["mean_ask"]
        rec["p_policy"] = policy_p(rec["mean_ask"])
        scored.append(rec)
        counts["scored"] += 1
    return scored, counts


def filter_event_window(rows, start, end):
    kept, dropped = [], 0
    for r in rows:
        d = r.get("event_date")
        if isinstance(d, str):
            d = date.fromisoformat(d)
        if d is not None and start <= d <= end:
            kept.append(r)
        else:
            dropped += 1
    return kept, dropped


def clustered_z(items, p_key):
    games = defaultdict(list)
    for r in items:
        games[r["game"]].append(r)
    ds = []
    for rs in games.values():
        ds.append(sum(r["y"] - r[p_key] for r in rs))
    n = len(ds)
    total = sum(ds)
    if n <= 1 or statistics.stdev(ds) == 0:
        return {"n_games": n, "sum_d": total, "sd": None, "z": None}
    sd = statistics.stdev(ds)
    return {"n_games": n, "sum_d": total, "sd": sd, "z": total / (sd * math.sqrt(n))}


def _delta(items, p_key):
    if not items:
        return 0.0
    return sum(r["y"] - r[p_key] for r in items) / len(items)


def _ll(y, p):
    p = min(1.0 - 1e-12, max(1e-12, p))
    return -(y * math.log(p) + (1 - y) * math.log(1 - p))


def _brier(y, p):
    return (p - y) ** 2


def game_arrays(items, p_key):
    games = defaultdict(list)
    for r in items:
        games[r["game"]].append(r)
    keys = sorted(games)
    y = []
    p = []
    n = []
    for g in keys:
        rs = games[g]
        y.append(sum(r["y"] for r in rs))
        p.append(sum(r[p_key] for r in rs))
        n.append(len(rs))
    return keys, y, p, n


def bootstrap_deltas(items, p_key, b=B, seed=SEED):
    if not items:
        return {"delta": None, "ci95": None, "p": None, "boot": []}
    keys, y, p, n = game_arrays(items, p_key)
    y = [float(v) for v in y]
    p = [float(v) for v in p]
    n = [int(v) for v in n]
    g = len(keys)
    n_legs = len(items)
    point = (sum(y) - sum(p)) / n_legs
    if np is not None:
        rng = np.random.default_rng(seed)
        ix = rng.integers(0, g, size=(b, g))
        ya = np.array(y)
        pa = np.array(p)
        na = np.array(n)
        boot = (ya[ix].sum(axis=1) - pa[ix].sum(axis=1)) / na[ix].sum(axis=1)
        boot = [float(x) for x in boot]
    else:
        import random
        rng = random.Random(seed)
        boot = []
        for _ in range(b):
            picks = [rng.randrange(g) for _ in range(g)]
            sy = sum(y[i] for i in picks)
            sp = sum(p[i] for i in picks)
            sn = sum(n[i] for i in picks)
            boot.append((sy - sp) / sn if sn else 0.0)
    lo = float(sorted(boot)[int(math.floor(0.025 * b))])
    # percentile: use linear interpolation when numpy present
    if np is not None:
        lo = float(np.percentile(boot, 2.5))
        hi = float(np.percentile(boot, 97.5))
    else:
        sb = sorted(boot)
        lo = sb[int(math.floor(0.025 * (b - 1)))]
        hi = sb[int(math.ceil(0.975 * (b - 1)))]
    k_le = sum(1 for x in boot if x <= 0.0)
    k_ge = sum(1 for x in boot if x >= 0.0)
    pval = min(1.0, 2.0 * min(k_le, k_ge) / float(b))
    return {"delta": point, "ci95": [lo, hi], "p": pval, "boot": boot}


def holm_adjust(ps):
    m = len(ps)
    order = sorted(range(m), key=lambda i: ps[i])
    out = [0.0] * m
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * ps[i]))
        out[i] = running
    return out


def holm_ci_from_boot(point, boot, other_p, alpha=0.05):
    """Holm-adjusted 95% CI for this effect in a family of 2, via bootstrap p.

    For H0: Δ = c, p_this(c) = 2 * min(share of boot <= c, share >= c) / B.
    The other confirmatory test stays at its null of 0 (its raw p is fixed).
    The interval is {c : Holm p(c) > alpha}. A degenerate bootstrap (all mass
    at the point) returns [point, point].
    """
    if not boot or point is None:
        return None
    b = len(boot)
    xs = sorted(boot)
    span = xs[-1] - xs[0]

    def p_at(c):
        k_le = sum(1 for x in boot if x <= c)
        k_ge = sum(1 for x in boot if x >= c)
        return min(1.0, 2.0 * min(k_le, k_ge) / float(b))

    def holm_p_at(c):
        return holm_adjust([p_at(c), other_p])[0]

    if holm_p_at(point) <= alpha:
        return None
    if span == 0:
        return [point, point]

    lo_search = xs[0] - (span + 1e-6)
    hi_search = xs[-1] + (span + 1e-6)
    # Lower bound: smallest c at which the hypothesis is no longer rejected.
    lo, hi = lo_search, point
    for _ in range(80):
        mid = (lo + hi) / 2.0
        if holm_p_at(mid) > alpha:
            hi = mid
        else:
            lo = mid
    lower = hi
    lo, hi = point, hi_search
    for _ in range(80):
        mid = (lo + hi) / 2.0
        if holm_p_at(mid) > alpha:
            lo = mid
        else:
            hi = mid
    upper = lo
    if abs(upper - lower) <= 1e-15:
        return [point, point]
    if not (lower <= point <= upper):
        return None
    return [lower, upper]


def descriptive_scores(items):
    if not items:
        return {}
    n = len(items)
    ll_ask = sum(_ll(r["y"], r["p_ask"]) for r in items) / n
    ll_pol = sum(_ll(r["y"], r["p_policy"]) for r in items) / n
    br_ask = sum(_brier(r["y"], r["p_ask"]) for r in items) / n
    br_pol = sum(_brier(r["y"], r["p_policy"]) for r in items) / n
    return {
        "logloss_ask": ll_ask,
        "logloss_policy": ll_pol,
        "d_logloss_policy_minus_ask": ll_pol - ll_ask,
        "brier_ask": br_ask,
        "brier_policy": br_pol,
        "d_brier_policy_minus_ask": br_pol - br_ask,
    }


def bootstrap_paired_diff(items, fn_a, fn_b, b=B, seed=SEED):
    """Bootstrap CI for mean(fn_b - fn_a), game-clustered. Descriptive."""
    if not items:
        return None
    games = defaultdict(list)
    for r in items:
        games[r["game"]].append(r)
    keys = sorted(games)
    g = len(keys)
    diffs = []
    ns = []
    for k in keys:
        rs = games[k]
        diffs.append(sum(fn_b(r) - fn_a(r) for r in rs))
        ns.append(len(rs))
    point = sum(diffs) / sum(ns)
    if np is not None:
        rng = np.random.default_rng(seed)
        ix = rng.integers(0, g, size=(b, g))
        da = np.array(diffs, dtype=float)
        na = np.array(ns, dtype=float)
        boot = da[ix].sum(axis=1) / na[ix].sum(axis=1)
        lo, hi = float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))
    else:
        import random
        rng = random.Random(seed)
        boot = []
        for _ in range(b):
            picks = [rng.randrange(g) for _ in range(g)]
            boot.append(sum(diffs[i] for i in picks) / sum(ns[i] for i in picks))
        sb = sorted(boot)
        lo = sb[int(math.floor(0.025 * (b - 1)))]
        hi = sb[int(math.ceil(0.975 * (b - 1)))]
    return {"delta": point, "ci95": [lo, hi]}


def summarize(items, label, counts, extra=None):
    n = len(items)
    days = sorted({(r["event_date"].isoformat() if isinstance(r["event_date"], date) else str(r["event_date"])) for r in items})
    games = sorted({r["game"] for r in items})
    hits = sum(r["y"] for r in items) if items else 0
    exp_ask = sum(r["p_ask"] for r in items) if items else 0.0
    exp_pol = sum(r["p_policy"] for r in items) if items else 0.0
    z_ask = clustered_z(items, "p_ask") if items else {"z": None, "n_games": 0}
    z_pol = clustered_z(items, "p_policy") if items else {"z": None, "n_games": 0}
    boot_pol = bootstrap_deltas(items, "p_policy")
    boot_ask = bootstrap_deltas(items, "p_ask")
    raw_ps = [boot_pol["p"] if boot_pol["p"] is not None else 1.0,
              boot_ask["p"] if boot_ask["p"] is not None else 1.0]
    holm = holm_adjust(raw_ps)
    hci_pol = holm_ci_from_boot(boot_pol["delta"], boot_pol["boot"], raw_ps[1]) if items else None
    hci_ask = holm_ci_from_boot(boot_ask["delta"], boot_ask["boot"], raw_ps[0]) if items else None
    desc = descriptive_scores(items)
    desc["d_logloss_boot"] = bootstrap_paired_diff(
        items, lambda r: _ll(r["y"], r["p_ask"]), lambda r: _ll(r["y"], r["p_policy"])
    ) if items else None
    desc["d_brier_boot"] = bootstrap_paired_diff(
        items, lambda r: _brier(r["y"], r["p_ask"]), lambda r: _brier(r["y"], r["p_policy"])
    ) if items else None
    out = {
        "label": label,
        "n_legs": n,
        "n_games": len(games),
        "n_days": len(days),
        "date_min": days[0] if days else None,
        "date_max": days[-1] if days else None,
        "hits": hits,
        "expected_ask": exp_ask,
        "expected_policy": exp_pol,
        "delta_vs_policy": boot_pol["delta"],
        "delta_vs_ask": boot_ask["delta"],
        "z_vs_ask": z_ask["z"],
        "z_vs_policy": z_pol["z"],
        "ci95_unadj_policy": boot_pol["ci95"],
        "ci95_unadj_ask": boot_ask["ci95"],
        "p_raw_policy": boot_pol["p"],
        "p_raw_ask": boot_ask["p"],
        "holm_p_policy": holm[0] if items else None,
        "holm_p_ask": holm[1] if items else None,
        "ci95_holm_policy": hci_pol,
        "ci95_holm_ask": hci_ask,
        "descriptive": desc,
        "counts": dict(counts),
        "policy_mult": POLICY_MULT,
        "bootstrap_B": B,
        "bootstrap_seed": SEED,
    }
    if extra:
        out.update(extra)
    return out, boot_pol, boot_ask


def verdict_from(summary, clock_ok):
    n_legs = summary["n_legs"]
    n_games = summary["n_games"]
    n_days = summary["n_days"]
    if not clock_ok:
        return "TOO SHORT", "official clock is before 2026-12-18 07:00 America/Los_Angeles; no call"
    if n_days < MIN_DAYS:
        return "TOO SHORT", f"{n_days} event dates with scored legs (< {MIN_DAYS}); no call"
    if n_legs < MIN_LEGS or n_games < MIN_GAMES:
        return "TOO THIN", (
            f"{n_legs} legs / {n_games} games, need >= {MIN_LEGS} legs and >= {MIN_GAMES} games; no call"
        )
    hci_p = summary["ci95_holm_policy"] or summary["ci95_unadj_policy"]
    hci_a = summary["ci95_holm_ask"] or summary["ci95_unadj_ask"]
    used_fallback = summary["ci95_holm_policy"] is None or summary["ci95_holm_ask"] is None
    policy_underprices = hci_p is not None and hci_p[0] > 0
    ask_below = hci_a is not None and hci_a[1] < 0
    note = "holm CI fallback to unadjusted" if used_fallback else "holm-adjusted 95% CI"
    if policy_underprices and not ask_below:
        return "RETIRE", (
            f"{note}: Δ_policy CI {hci_p} excludes 0 from above; Δ_ask CI {hci_a} is not entirely below 0. "
            "Paper recommendation only: set NBA YES cal_use = ask. Apply nothing live."
        )
    if policy_underprices and ask_below:
        return "SOFTEN_ONLY", (
            f"{note}: Δ_policy CI {hci_p} excludes 0 from above and Δ_ask CI {hci_a} is entirely below 0. "
            "Do not fit a new multiplier on this sample. Apply nothing live."
        )
    return "KEEP", (
        f"{note}: Δ_policy CI {hci_p} does not exclude 0 from above. Keep the 0.973 policy. Apply nothing live."
    )


def fetch_settlements(tickers, dest):
    out = {}
    tickers = sorted(set(tickers))
    for i in range(0, len(tickers), 40):
        batch = tickers[i:i + 40]
        url = (
            "https://api.elections.kalshi.com/trade-api/v2/markets?limit=100&tickers="
            + ",".join(batch)
        )
        payload = {"markets": []}
        for attempt in range(3):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "codex-manager-readonly-fwd"})
                payload = json.load(urllib.request.urlopen(req, timeout=30))
                break
            except Exception as exc:
                time.sleep(2)
                payload = {"markets": [], "err": str(exc)}
        for m in payload.get("markets") or []:
            out[m["ticker"]] = {
                "status": m.get("status"),
                "result": m.get("result"),
                "floor_strike": m.get("floor_strike"),
                "expiration_value": m.get("expiration_value"),
            }
        time.sleep(0.3)
    blob = {
        "fetched_pt": now_pt().isoformat(),
        "n_requested": len(tickers),
        "n_returned": len(out),
        "markets": out,
    }
    Path(dest).write_text(json.dumps(blob, indent=0) + "\n")
    return blob


def register_looks(summary):
    sys.path.insert(0, str(LEDGER_PY.parent))
    from research.model_continuous.look_ledger import register_look, look_count, is_closed

    if is_closed(SAMPLE_ID):
        raise SystemExit(f"look ledger sample {SAMPLE_ID} is already closed; refuse to add looks")
    existing = look_count(SAMPLE_ID)
    if existing + 2 > 3:
        raise SystemExit(f"registering 2 looks would exceed the 3-look cap (existing={existing})")

    def ci_for(holm, unadj, effect):
        ci = holm if holm and effect is not None and holm[0] < effect < holm[1] else unadj
        if ci is None or effect is None or not (ci[0] < effect < ci[1]):
            raise SystemExit("cannot register a CI that does not strictly contain the estimate")
        return ci

    e1 = summary["delta_vs_policy"]
    e2 = summary["delta_vs_ask"]
    c1 = ci_for(summary.get("ci95_holm_policy"), summary.get("ci95_unadj_policy"), e1)
    c2 = ci_for(summary.get("ci95_holm_ask"), summary.get("ci95_unadj_ask"), e2)
    r1 = register_look(SAMPLE_ID, OFFICIAL_ROUND, "delta_vs_policy", e1, c1, summary["n_legs"])
    r2 = register_look(SAMPLE_ID, OFFICIAL_ROUND, "delta_vs_ask", e2, c2, summary["n_legs"])
    return r1, r2


def strip_boots(summary):
    """Drop bulky bootstrap draws before writing JSON."""
    return summary


def reproduce(combos=COMBOS, settlements=EXP173):
    tickets, slots = load_slots(combos, mode="reproduce")
    raw = aggregate_tickers(slots)
    meta, markets = load_settlements(settlements)
    # Historical reproduction is not window-filtered by event date; it uses
    # every binary-settled distinct ticker on those 54 tickets.
    scored, counts = attach_settlements(raw, markets)
    # attach_settlements keeps only NBA YES; rebuild cells from all sports
    # by a second pass for the published table.
    all_binary = []
    for r in raw:
        entry = markets.get(r["ticker"])
        if r["mean_ask"] is None or not is_binary_settled(entry):
            continue
        result = str(entry.get("result") or "").lower()
        if r["side"] not in {"yes", "no"}:
            continue
        rec = dict(r)
        rec["result"] = result
        rec["y"] = 1 if result == rec["side"] else 0
        rec["p_ask"] = rec["mean_ask"]
        rec["p_policy"] = policy_p(rec["mean_ask"]) if rec["sport"] == "nba" and rec["side"] == "yes" else rec["mean_ask"]
        all_binary.append(rec)
    cells = {
        "ALL": all_binary,
        "NBA": [r for r in all_binary if r["sport"] == "nba"],
        "CBB": [r for r in all_binary if r["sport"] == "cbb"],
        "NHL": [r for r in all_binary if r["sport"] == "nhl"],
        "NBA YES": [r for r in all_binary if r["sport"] == "nba" and r["side"] == "yes"],
        "NBA NO": [r for r in all_binary if r["sport"] == "nba" and r["side"] == "no"],
        "CBB total YES": [
            r for r in all_binary
            if r["sport"] == "cbb" and "TOTAL" in str(r["market"]).upper() and r["side"] == "yes"
        ],
        "CBB spread": [
            r for r in all_binary
            if r["sport"] == "cbb" and "SPREAD" in str(r["market"]).upper()
        ],
    }
    table = {}
    for name, items in cells.items():
        zask = clustered_z(items, "p_ask")
        table[name] = {
            "hits": sum(r["y"] for r in items),
            "n": len(items),
            "expected_ask": sum(r["p_ask"] for r in items),
            "z_ask": zask["z"],
            "n_games": zask["n_games"],
        }
        if name == "NBA YES":
            zpol = clustered_z(items, "p_policy")
            table[name]["expected_policy"] = sum(r["p_policy"] for r in items)
            table[name]["z_policy"] = zpol["z"]
        if name == "CBB total YES":
            patched = []
            for r in items:
                q = dict(r)
                q["p_ask"] = r["p_ask"] - 0.02
                patched.append(q)
            zp = clustered_z(patched, "p_ask")
            table[name]["expected_ask_minus_0.02"] = sum(q["p_ask"] for q in patched)
            table[name]["z_ask_minus_0.02"] = zp["z"]
    nba_yes = table["NBA YES"]
    match = (
        tickets == REPRO_EXPECTED["tickets"]
        and table["ALL"]["n"] == REPRO_EXPECTED["binary_legs"]
        and nba_yes["hits"] == REPRO_EXPECTED["nba_yes_hits"]
        and nba_yes["n"] == REPRO_EXPECTED["nba_yes_n"]
        and nba_yes["n_games"] == REPRO_EXPECTED["nba_yes_games"]
        and abs(nba_yes["expected_ask"] - REPRO_EXPECTED["nba_yes_exp_ask"]) < 0.05
        and abs(nba_yes["expected_policy"] - REPRO_EXPECTED["nba_yes_exp_policy"]) < 0.05
        and abs(nba_yes["z_ask"] - REPRO_EXPECTED["nba_yes_z_ask"]) < 0.01
        and abs(nba_yes["z_policy"] - REPRO_EXPECTED["nba_yes_z_policy"]) < 0.01
    )
    return {
        "mode": "reproduce-dec1-3",
        "not_a_look": True,
        "tickets": tickets,
        "unique_tickers": len(slots),
        "settlements_fetched_pt": meta.get("fetched_pt") if isinstance(meta, dict) else None,
        "match_blindspots_pass63": match,
        "table": table,
        "counts_nba_yes_filter": dict(counts),
    }


def official(combos=COMBOS, settlements_path=None, do_fetch=True, do_register=True):
    clock_ok = now_pt() >= UNSEAL
    if not clock_ok:
        raise SystemExit(
            f"REFUSING official fetch/score: now {now_pt().isoformat()} is before unseal {UNSEAL.isoformat()}. "
            "The only allowed pre-unseal command is --reproduce-dec1-3."
        )
    tickets, slots = load_slots(combos, mode="official")
    raw = aggregate_tickers(slots)
    windowed, dropped = filter_event_window(raw, FWD_START, FWD_END)
    dest = Path(settlements_path) if settlements_path else HERE / "settlements_official.json"
    if do_fetch or not dest.exists():
        fetch_settlements([r["ticker"] for r in windowed], dest)
    meta, markets = load_settlements(dest)
    # Score only NBA YES in the window
    scored, counts = attach_settlements(windowed, markets)
    counts["tickets_with_legs"] = tickets
    counts["tickers_in_event_window"] = len(windowed)
    counts["tickers_outside_event_window"] = dropped
    summary, _, _ = summarize(scored, "official_nba_yes", counts, extra={
        "sample_id": SAMPLE_ID,
        "round": OFFICIAL_ROUND,
        "window": [FWD_START.isoformat(), FWD_END.isoformat()],
        "unseal_pt": UNSEAL.isoformat(),
        "scored_at_pt": now_pt().isoformat(),
        "settlements_path": str(dest),
        "settlements_fetched_pt": meta.get("fetched_pt") if isinstance(meta, dict) else None,
    })
    decision, reason = verdict_from(summary, clock_ok=True)
    summary["verdict"] = decision
    summary["verdict_reason"] = reason
    # Drop bootstrap arrays (not stored on summary)
    if do_register:
        summary["look_ledger"] = [
            {"sample_id": r["sample_id"], "round": r["round"], "variant": r["variant"],
             "effect": r["effect"], "ci": r["ci"], "n": r["n"]}
            for r in register_looks(summary)
        ]
    out_path = HERE / "look_results.json"
    # Do not persist bootstrap draws
    Path(out_path).write_text(json.dumps(summary, indent=2, default=str) + "\n")
    return summary


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--reproduce-dec1-3", action="store_true",
                   help="Historical reproduction only. Not a look. No Dec 4-17 outcomes.")
    g.add_argument("--official", action="store_true",
                   help="Official Dec 4-17 look. Refuses to run before 2026-12-18 07:00 PT.")
    p.add_argument("--settlements", default=None, help="Override settlements JSON path (official only).")
    p.add_argument("--no-fetch", action="store_true", help="Official: do not hit the network; require a local file.")
    p.add_argument("--no-register", action="store_true", help="Official: skip look-ledger registration (tests only).")
    p.add_argument("--write-repro", action="store_true", help="Write repro_dec1_3.json next to this script.")
    args = p.parse_args(argv)
    if args.reproduce_dec1_3:
        result = reproduce()
        if args.write_repro:
            (HERE / "repro_dec1_3.json").write_text(json.dumps(result, indent=2, default=str) + "\n")
        print(json.dumps(result, indent=2, default=str))
        if not result["match_blindspots_pass63"]:
            raise SystemExit("reproduction does not match Blindspots pass 63")
        return 0
    summary = official(
        settlements_path=args.settlements,
        do_fetch=not args.no_fetch,
        do_register=not args.no_register,
    )
    print(json.dumps({k: summary[k] for k in (
        "label", "n_legs", "n_games", "n_days", "hits",
        "expected_ask", "expected_policy", "delta_vs_policy", "delta_vs_ask",
        "z_vs_ask", "z_vs_policy", "ci95_unadj_policy", "ci95_holm_policy",
        "ci95_unadj_ask", "ci95_holm_ask", "verdict", "verdict_reason",
    ) if k in summary}, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
