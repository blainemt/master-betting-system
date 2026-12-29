#!/usr/bin/env python3
"""Exp 157: Dec 3+ model-floor tier scorer v2.3 (70/75/80/85). SCORER OF RECORD from Dec 9 2026 (addendum exp157_ADDENDUM_v2_3.md).
v2.3 = frozen v2.2 plus ONE rule (cal_source guard): a leg whose cal_source is 'raw' or 'none' is UNCALIBRATED; cal_of() returns None for it
even when cal_p holds a raw model p. An uncalibrated leg does not make the ticket unscoreable (v2.2 would have counted raw cal_p as a
calibrated value, and a 'none' leg as missing_cal_or_ask = unscoreable); the ticket stays in construction-floor / realized tables, its implied floor is None,
and it is reported in implied_floor_uncalibrated and in the coverage counters. Outputs go to *_v2_3 files.
v2.2 below:
v2.2 = frozen v2.1 plus ONE rule (floor provenance, Blindspots pass 90): a ticket counts in a construction_floor tier only if
its model floor came from MODEL_FLOOR env (model_floor_source == 'env') AND >= 80% of its legs are model-priced
(p_source starts with 'model'). Otherwise model_floor is set to None so the ticket lands in construction_floor_MISSING.
Legacy receipts with no provenance fields that were placed before commit 612a54d46 (2026-12-09 00:06:57 PT) are grandfathered.
Outputs go to *_v2_2 files.
v2.1 = frozen v2 except bundle() skips row_type == "leg_grades" rows.

PAPER / OFFLINE / READ-ONLY on live data already on disk. No RFQs, no orders,
no DB writes, no network. Idempotent: same inputs -> same results JSON
(except generated_at_pt).

This is a side-correct re-freeze of exp151_floor_tier_score.py. The Exp 151
script and spec are hash-locked and were NOT edited. Tier definitions, bootstrap
(B=10000, seed 20261203), tables, and count|grade|report are the same.

Ask of the bought side (IDEA-212 / Blindspots pass 44):
  1. leg['side_ask'] if present (Bet Placer quote-time ask of the bought side)
  2. else, NO legs: 1 - bid_at_place (place-time NO ask) if present, else 'ask',
     then live_ask, then no_ask
  3. else, YES legs: ask_at_place, then live_ask, then ask, then yes_ask

Ticket fields are read exactly as Bet Placer writes them (commit f25cadb8d):
model_floor, target_multiple, slate_date, paper, floor_rule, plus the Exp 151
aliases. If those fields are missing on the receipt, the scorer joins
research/bankroll_scaling/ticket_meta.jsonl on order_id or ticker/mve (append-only
rows written at placement).

Usage (from research/strategy_lab/; this is the strategy-lab-experiment-cycle hook):
  python3 exp157_floor_tier_score_v2.py count
  python3 exp157_floor_tier_score_v2.py grade
  python3 exp157_floor_tier_score_v2.py report
  python3 exp157_floor_tier_score_v2.py count --receipt PATH [--start YYYY-MM-DD]
"""
from __future__ import annotations
import json, math, os, sys, hashlib, collections, datetime
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

PT = ZoneInfo("America/Los_Angeles")
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
JSONL = ROOT / "data" / "real_kalshi_combos.jsonl"
SNIPE = ROOT / "research" / "live_snipe"
REAL_BETS = ROOT / "data" / "real_bets"
OUT_JSON = HERE / "exp157_floor_tier_results_v2_3.json"
OUT_SUM = HERE / "exp157_floor_tier_SUMMARY_v2_3.txt"
DATA_DIR = HERE / "exp157_floor_tier_data_v2_3"

FLOORS = (0.70, 0.75, 0.80, 0.85)
LADDER = (50, 100, 250, 500, 750, 1000)
LEG_BUCKETS = ((2, 10, "2-10"), (11, 20, "11-20"), (21, 40, "21-40"),
               (41, 60, "41-60"), (61, 10**9, "61+"))
WINDOW_START = "2026-12-03"
SEED = 20261203
B = 10000
ALIASES_FLOOR = ("model_floor", "floor_tier", "leg_floor")
ALIASES_TARGET = ("target_multiple", "target_mult", "aim_mult")


def now_pt() -> str:
    return datetime.now(PT).isoformat(timespec="seconds")


def parse_ts(v):
    if v is None or v == "":
        return None
    s = str(v)
    try:
        if s.endswith("Z"):
            dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        else:
            dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=PT)
        return dt.astimezone(PT)
    except Exception:
        return None


def slate_date_of(rec: dict):
    if rec.get("slate_date"):
        return str(rec["slate_date"])[:10]
    for k in ("ts_pt", "placed_pt", "fill_pt", "placed_at", "logged_at", "ts_rfq", "date"):
        dt = parse_ts(rec.get(k))
        if dt:
            return dt.date().isoformat()
    # ticker date code 26DEC03
    tk = str(rec.get("ticker") or rec.get("market_ticker") or rec.get("mve") or "")
    return ticker_slate(tk)


def ticker_slate(tk: str):
    # ...-26DEC03... or 26DEC03 in a segment
    parts = (tk or "").split("-")
    months = dict(JAN="01", FEB="02", MAR="03", APR="04", MAY="05", JUN="06",
                  JUL="07", AUG="08", SEP="09", OCT="10", NOV="11", DEC="12")
    for p in parts:
        if len(p) >= 7 and p[0:2].isdigit() and p[2:5] in months and p[5:7].isdigit():
            yy, mon, dd = p[0:2], months[p[2:5]], p[5:7]
            return f"20{yy}-{mon}-{dd}"
    return None


def fnum(*vals):
    for v in vals:
        if v is None or v == "":
            continue
        try:
            return float(v)
        except (TypeError, ValueError):
            continue
    return None


def first(rec, keys):
    for k in keys:
        if rec.get(k) not in (None, ""):
            return rec[k]
    return None


def read_floor(rec):
    present = [(k, rec[k]) for k in ALIASES_FLOOR if rec.get(k) not in (None, "")]
    if not present:
        return None, None
    vals = []
    for k, v in present:
        try:
            vals.append((k, float(v) if not isinstance(v, str) or not v.endswith("%")
                         else float(v.strip("%")) / 100.0))
        except (TypeError, ValueError):
            return None, "unparseable_model_floor"
    # 70 meaning 0.70
    norm = []
    for k, v in vals:
        if v > 1:
            v = v / 100.0
        norm.append((k, round(v, 2)))
    uniq = {v for _, v in norm}
    if len(uniq) > 1:
        return None, "conflicting_model_floor_aliases"
    v = next(iter(uniq))
    if v not in FLOORS:
        return v, "model_floor_not_in_70_75_80_85"
    return v, None


def read_target(rec):
    if rec.get("target_mult_band") not in (None, ""):
        band = str(rec["target_mult_band"]).lower().replace("x", "").replace("+", "").strip()
        try:
            # "500" or "500-1000" — only take a single ladder value
            n = int(float(band.split("-")[0]))
            if n in LADDER:
                return n, False
        except (TypeError, ValueError):
            pass
    present = [(k, rec[k]) for k in ALIASES_TARGET if rec.get(k) not in (None, "")]
    if not present:
        return None, False
    vals = []
    for k, v in present:
        try:
            vals.append(int(float(str(v).lower().replace("x", ""))))
        except (TypeError, ValueError):
            return None, False
    if len(set(vals)) > 1:
        return None, False
    n = vals[0]
    return (n if n in LADDER else None), False


def infer_target(posted):
    if not posted or posted <= 0:
        return None
    best = min(LADDER, key=lambda t: abs(math.log(posted) - math.log(t)))
    return best


def is_paper(rec):
    if rec.get("paper") is True or rec.get("is_paper") is True:
        return True
    if rec.get("paper") is False:
        return False
    mode = str(rec.get("mode") or rec.get("label") or rec.get("tag") or "").lower()
    return mode == "paper" or "paper" in mode


def ask_of(leg):
    """Quote-time ask of the bought side. See module docstring."""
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


UNCAL_SOURCES = ("raw", "none")


def cal_source_of(leg):
    v = leg.get("cal_source")
    return str(v) if v not in (None, "") else None


def is_uncalibrated(leg):
    """v2.3: cal_source raw/none = uncalibrated (Bet Placer 26eb79af6 / Bugs 1caf3f7d5 labels)."""
    return cal_source_of(leg) in UNCAL_SOURCES


def cal_of(leg):
    if is_uncalibrated(leg):
        return None
    return fnum(leg.get("cal_use"), leg.get("cal_p"))


def game_of(leg):
    g = leg.get("game") or leg.get("ev") or ""
    if g:
        return str(g)
    tk = str(leg.get("ticker") or "")
    parts = tk.split("-")
    if len(parts) >= 2 and len(parts[1]) > 7:
        return parts[1][7:]
    return tk or "unknown"


def implied_floor(cals):
    if not cals or any(c is None for c in cals):
        return None
    m = min(cals)
    hit = [f for f in FLOORS if m + 1e-12 >= f]
    return max(hit) if hit else "below_0.70"


def implied_floor_and(cals, asks):
    if not cals or not asks or any(x is None for x in list(cals) + list(asks)):
        return None
    if min(asks) + 1e-12 < 0.80:
        return "fails_ask_ge_080"
    return implied_floor(cals)


def load_jsonl():
    rows = []
    if not JSONL.exists():
        return rows
    with JSONL.open() as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except Exception:
                continue
    return rows


EXTRA_RECEIPTS = []  # filled from --receipt
META_JSONL = ROOT / "research" / "bankroll_scaling" / "ticket_meta.jsonl"


def iter_receipt_files():
    paths = []
    if SNIPE.exists():
        for p in SNIPE.rglob("placed_*.json"):
            paths.append(p)
        for pat in ("*dry_receipt*.json", "dry_placed_*.json", "paper_placed_*.json"):
            for p in SNIPE.rglob(pat):
                paths.append(p)
    if REAL_BETS.exists():
        # known family; do not recurse the rest of data/
        for p in REAL_BETS.glob("*"):
            if p.is_file() and p.suffix == ".json" and "receipt" in p.name.lower():
                paths.append(p)
    for p in EXTRA_RECEIPTS:
        paths.append(Path(p))
    # unique, keep order
    seen, out = set(), []
    for p in paths:
        rp = p.resolve() if p.exists() else p
        if rp in seen:
            continue
        seen.add(rp)
        out.append(p)
    return out


def load_ticket_meta():
    rows = []
    if not META_JSONL.exists():
        return rows
    with META_JSONL.open() as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except Exception:
                continue
    return rows


def apply_ticket_meta(rec, meta_rows):
    """Fill missing Bet Placer fields from the append-only ticket_meta.jsonl row.
    Never overwrite a field already on the receipt."""
    if not meta_rows:
        return rec
    oid = rec.get("order_id")
    tk = rec.get("ticker") or rec.get("market_ticker") or rec.get("mve")
    hits = []
    for m in meta_rows:
        if oid and m.get("order_id") and str(m["order_id"]) == str(oid):
            hits.append(m)
        elif tk and m.get("ticker") and str(m["ticker"]) == str(tk):
            hits.append(m)
    if not hits:
        return rec
    # last matching row (append-only; later write wins)
    m = hits[-1]
    rec = dict(rec)
    rec["_ticket_meta_joined"] = True
    for k in ("model_floor", "target_multiple", "slate_date", "paper", "floor_rule"):
        if rec.get(k) in (None, "") and m.get(k) not in (None, ""):
            rec[k] = m[k]
    return rec


def load_receipts():
    recs = []
    seen = set()
    paper_paths = []
    for p in iter_receipt_files():
        try:
            obj = json.loads(p.read_text())
        except Exception:
            continue
        items = obj if isinstance(obj, list) else [obj]
        for rec in items:
            if not isinstance(rec, dict):
                continue
            rec = dict(rec)
            rec["_src_path"] = str(p.relative_to(ROOT)) if str(p).startswith(str(ROOT)) else str(p)
            if is_paper(rec):
                paper_paths.append(rec["_src_path"])
            raw_key = rec.get("order_id") or rec.get("rfq") or rec.get("rfq_id") or rec.get("ticker") or rec["_src_path"]
            key = json.dumps(raw_key, sort_keys=True, default=str) if not isinstance(raw_key, (str, int, float)) else str(raw_key)
            if key in seen:
                continue
            seen.add(key)
            recs.append(rec)
    meta = load_ticket_meta()
    recs = [apply_ticket_meta(r, meta) for r in recs]
    return recs, sorted(set(paper_paths))


def join_rows(jsonl_rows, receipts):
    """Merge fill + settlement + receipt legs into one ticket dict."""
    by_oid = collections.defaultdict(list)
    by_tk = collections.defaultdict(list)
    for r in jsonl_rows:
        if r.get("order_id"):
            by_oid[r["order_id"]].append(r)
        tk = r.get("ticker") or r.get("market_ticker")
        if tk:
            by_tk[tk].append(r)
        if r.get("rfq"):
            by_oid.setdefault("rfq:" + str(r["rfq"]), []).append(r)
        if r.get("rfq_id"):
            by_oid.setdefault("rfq:" + str(r["rfq_id"]), []).append(r)

    def bundle(group, extra=None):
        fill, sett, legs = {}, {}, []
        for r in group + (extra or []):
            if r.get("row_type") == "leg_grades":
                continue  # v2.1: per-leg grade rows (Results & Grading) carry graded_at but no ticket result
            if r.get("legs") and isinstance(r["legs"], list) and r["legs"] and isinstance(r["legs"][0], dict):
                if len(r["legs"]) >= len(legs):
                    legs = r["legs"]
                    fill = r
            ev = str(r.get("event") or "")
            if ev == "settlement" or r.get("result") not in (None, "") or r.get("graded_at"):
                # prefer a later graded settlement
                if not sett or str(r.get("graded_at") or r.get("settled_time") or "") >= str(
                        sett.get("graded_at") or sett.get("settled_time") or ""):
                    sett = r
            if not fill and ev in ("accept_fill", "accept_fill_reconstructed"):
                fill = r
        if not fill:
            fill = (group + (extra or []) + [{}])[0]
        rec = dict(fill)
        if sett:
            for k in ("result", "won", "revenue", "payout", "pnl", "settled_time",
                      "graded_at", "source"):
                if sett.get(k) not in (None, "") and (rec.get(k) in (None, "") or k in
                                                      ("result", "won", "revenue", "payout", "pnl",
                                                       "settled_time", "graded_at")):
                    rec[k] = sett[k]
            rec["_settlement_source"] = sett.get("source")
        if legs:
            rec["legs"] = legs
        return rec

    tickets = []
    used = set()
    # receipts first, then jsonl groups
    for rec in receipts:
        key = rec.get("order_id") or rec.get("ticker") or rec.get("rfq")
        group = []
        if rec.get("order_id") and rec["order_id"] in by_oid:
            group += by_oid[rec["order_id"]]
            used.add("oid:" + rec["order_id"])
        tk = rec.get("ticker") or rec.get("market_ticker")
        if tk and tk in by_tk:
            group += by_tk[tk]
            used.add("tk:" + tk)
        tickets.append(bundle(group, extra=[rec]))
    for oid, group in by_oid.items():
        if oid.startswith("rfq:"):
            continue
        if "oid:" + oid in used:
            continue
        tickets.append(bundle(group))
        used.add("oid:" + oid)
    meta = load_ticket_meta()
    tickets = [apply_ticket_meta(t, meta) for t in tickets]
    return tickets


LEGACY_CUTOFF = datetime.fromisoformat("2026-12-09T00:06:57-08:00")  # Bet Placer 612a54d46: 0.85 default floor
MIN_MODEL_LEG_SHARE = 0.80


def _is_model_src(v):
    return isinstance(v, str) and v.startswith("model")


def floor_provenance(rec, legs, floor):
    """v2.2 rule. Returns dict(ok, status, source, share, share_strict)."""
    if floor is None:
        return dict(applies=False, ok=True, status="no_floor")
    ld = [l for l in (legs or []) if isinstance(l, dict)]
    leg_src = [l.get("model_floor_source") for l in ld if l.get("model_floor_source") not in (None, "")]
    has_new = bool(rec.get("model_floor_source")) or bool(leg_src) or any(
        l.get("p_source") not in (None, "") for l in ld)
    if not has_new:
        ts = parse_ts(first(rec, ("ts_pt", "placed_pt", "fill_pt", "placed_at", "ts")))
        if ts is not None:
            old = ts < LEGACY_CUTOFF
        else:
            sd = slate_date_of(rec)
            old = sd is not None and sd < "2026-12-09"
        return dict(applies=True, ok=old, status="legacy_grandfathered" if old else "legacy_no_provenance_after_cutoff",
                    source=None, share=None, share_strict=None)
    if rec.get("model_floor_source") not in (None, ""):
        src = str(rec["model_floor_source"])
    else:
        vals = {str(v) for v in leg_src if v != "unpriced_leg"}
        src = "env" if vals == {"env"} else ("none" if "none" in vals else (
            "unpriced_leg" if leg_src else "unknown"))
    ps = [(l.get("p_source") if l.get("p_source") not in (None, "") else l.get("model_source")) for l in ld]
    n = len(ps)
    share = (sum(1 for v in ps if _is_model_src(v)) / n) if n else 0.0
    share_strict = (sum(1 for v in ps if v == "model") / n) if n else 0.0
    ok = (src == "env") and (share + 1e-12 >= MIN_MODEL_LEG_SHARE)
    status = "ok_env_and_model_share" if ok else (
        "fail_source_not_env" if src != "env" else "fail_model_leg_share_lt_80pct")
    return dict(applies=True, ok=ok, status=status, source=src, share=round(share, 4),
                share_strict=round(share_strict, 4))


def ticket_status(rec):
    legs = rec.get("legs") if isinstance(rec.get("legs"), list) else []
    n = len(legs) if legs and legs and isinstance(legs[0], dict) else int(fnum(rec.get("n_legs")) or 0)
    sd = slate_date_of(rec)
    floor, ferr = read_floor(rec)
    floor_raw = floor
    prov = floor_provenance(rec, legs, floor) if (floor in FLOORS and not ferr) else dict(applies=False, ok=True, status="n/a")
    reasons_pre = []
    if not prov["ok"]:
        floor = None  # v2.2: provenance fail -> construction_floor_MISSING
        reasons_pre.append("floor_provenance_" + prov["status"])
    tgt, _ = read_target(rec)
    posted = fnum(rec.get("posted_mult"), rec.get("filled_allin_mult"))
    tgt_inf = infer_target(posted) if tgt is None and posted else None
    paper = is_paper(rec)
    settled = rec.get("result") not in (None, "") or rec.get("won") is not None or rec.get("graded_at")
    pending = not settled
    unscoreable = False
    reasons = list(reasons_pre)
    if ferr:
        reasons.append(ferr)
        unscoreable = True
    if n < 2:
        reasons.append("not_multileg" if n else "no_legs")
        if n < 2:
            unscoreable = True if n == 1 else True
    cals, asks, games = [], [], []
    n_uncal = 0
    cal_srcs = collections.Counter()
    if legs and n >= 2 and isinstance(legs[0], dict):
        for lg in legs:
            c, a = cal_of(lg), ask_of(lg)
            cals.append(c)
            asks.append(a)
            games.append(game_of(lg))
            cal_srcs[cal_source_of(lg) or "absent"] += 1
            if a is None:
                unscoreable = True
                reasons.append("missing_cal_or_ask")
            elif c is None:
                if is_uncalibrated(lg):
                    n_uncal += 1
                    reasons.append("uncalibrated_leg_" + str(cal_source_of(lg)))
                else:
                    unscoreable = True
                    reasons.append("missing_cal_or_ask")
    else:
        if n >= 2:
            unscoreable = True
            reasons.append("legs_not_on_disk")
    # settlement economics
    stake = fnum(rec.get("stake_allin"), rec.get("est_allin"), rec.get("stake"))
    fee = fnum(rec.get("fee"), rec.get("fees"))
    # if stake looks pre-fee and fee present, add
    if fee and rec.get("stake_allin") in (None, "") and rec.get("est_allin") in (None, "") and rec.get("stake") is not None:
        stake = (stake or 0) + fee
    payout = fnum(rec.get("payout"), rec.get("revenue"))
    contracts = fnum(rec.get("contracts"), rec.get("payout_if_win"))
    result = rec.get("result")
    won = rec.get("won")
    if won is None and str(result).lower() == "yes":
        won = True
    if won is None and str(result).lower() in ("no", "lost"):
        won = False
    scalar = str(result).lower() == "scalar"
    return dict(
        slate_date=sd, n_legs=n, model_floor=floor, floor_error=ferr, model_floor_raw=floor_raw, floor_prov=prov, n_uncal_legs=n_uncal, cal_sources=dict(cal_srcs),
        target_multiple=tgt, target_inferred=tgt_inf, paper=paper,
        settled=bool(settled), pending=bool(pending), unscoreable=unscoreable,
        reasons=sorted(set(reasons)), cals=cals, asks=asks, games=games,
        implied=implied_floor(cals) if cals and all(c is not None for c in cals) else None,
        implied_and=implied_floor_and(cals, asks) if cals and asks else None,
        stake_allin=stake, payout=payout, contracts=contracts, fee=fee,
        result=result, won=won, scalar_combo=scalar, rec=rec, legs=legs,
    )


def in_window(sd):
    return sd is not None and sd >= WINDOW_START


def prod(xs):
    p = 1.0
    for x in xs:
        p *= x
    return p


def r_leg(y, a):
    return (y - a - 0.07 * a * (1.0 - a)) * 100.0


def leg_y(leg, ticket):
    """Fractional y if already on the leg; else None (pending) or 0/1 from a ticket-only result is NOT assumed per leg."""
    for k in ("y", "settlement_value", "settlement", "result_value"):
        v = leg.get(k)
        if v is None or v == "":
            continue
        if isinstance(v, str) and v.lower() in ("yes", "hit"):
            return 1.0, False
        if isinstance(v, str) and v.lower() in ("no", "miss"):
            return 0.0, False
        if isinstance(v, str) and v.lower() == "scalar":
            sv = fnum(leg.get("settlement_value"), leg.get("expiration_value"),
                      leg.get("settlement_value_dollars"))
            return (sv, True) if sv is not None else (None, True)
        try:
            fv = float(v)
            # 0/1 or fractional
            scalar = not (abs(fv - 0) < 1e-12 or abs(fv - 1) < 1e-12)
            side = str(leg.get("side") or "yes").lower()
            if side == "no" and not scalar and fv in (0.0, 1.0) and k == "y":
                return fv, False  # already on the bought side
            return fv, scalar
        except (TypeError, ValueError):
            continue
    if str(leg.get("result") or "").lower() == "scalar":
        sv = fnum(leg.get("settlement_value"), leg.get("settlement_value_dollars"))
        side = str(leg.get("side") or "yes").lower()
        if sv is None:
            return None, True
        return (sv if side != "no" else 1.0 - sv), True
    if str(leg.get("result") or "").lower() == "yes":
        return (1.0 if str(leg.get("side") or "yes").lower() == "yes" else 0.0), False
    if str(leg.get("result") or "").lower() == "no":
        return (0.0 if str(leg.get("side") or "yes").lower() == "yes" else 1.0), False
    return None, False


def bootstrap_mean(values, clusters, rng, B=B):
    """Game-clustered bootstrap CI for the mean of values."""
    if not values:
        return None, None, 0
    cl = np.array(clusters)
    va = np.array(values, dtype=float)
    uniq, inv = np.unique(cl, return_inverse=True)
    ng = len(uniq)
    buckets = [va[inv == i] for i in range(ng)]
    obs = float(va.mean())
    if ng < 2:
        return obs, None, ng
    # resample games
    means = np.empty(B)
    for b in range(B):
        pick = rng.integers(0, ng, ng)
        parts = [buckets[i] for i in pick]
        means[b] = np.concatenate(parts).mean() if parts else 0.0
    lo, hi = np.percentile(means, [2.5, 97.5])
    return obs, [float(lo), float(hi)], ng


def idea56(dates, games):
    ds = sorted({d for d in dates if d})
    n_days = len(ds)
    return dict(date_min=ds[0] if ds else None, date_max=ds[-1] if ds else None,
                n_days=n_days, n_games=int(len(set(games))),
                flag="TOO SHORT" if n_days < 14 else "ok")


def ev_realized(t):
    if t["payout"] is None or t["stake_allin"] in (None, 0):
        return None
    return (t["payout"] - t["stake_allin"]) / t["stake_allin"]


def ev_expected(t, joint):
    if t["contracts"] is None or t["stake_allin"] in (None, 0) or joint is None:
        return None
    return (t["contracts"] * joint - t["stake_allin"]) / t["stake_allin"]


def summarize(tickets, rng):
    """tickets is a list of ticket_status dicts that are scoreable + in window.
    Uses per-leg y when present; otherwise legs contribute no r (pending legs)."""
    dates, games_all = [], []
    n_scalar_legs = 0
    n_tix_scalar = 0
    n_pending_legs = 0
    rvals, rclus = [], []
    hits, asks_l, cals_l = [], [], []
    t_full_yes = 0
    t_no = 0
    t_scalar = 0
    t_pending = 0
    exp_ask, exp_cal = [], []
    ev_real, ev_ask, ev_cal = [], [], []
    n_legs_scored = 0
    for t in tickets:
        dates.append(t["slate_date"])
        games_all.extend(t["games"] or [])
        has_scalar = False
        joint_ask = prod(t["asks"]) if t["asks"] and all(a is not None for a in t["asks"]) else None
        joint_cal = prod(t["cals"]) if t["cals"] and all(c is not None for c in t["cals"]) else None
        if t["pending"] or not t["settled"]:
            t_pending += 1
        elif t["scalar_combo"]:
            t_scalar += 1
        elif t["won"] is True:
            t_full_yes += 1
        elif t["won"] is False:
            t_no += 1
        if joint_ask is not None:
            exp_ask.append(joint_ask)
            e = ev_expected(t, joint_ask)
            if e is not None:
                ev_ask.append(e)
        if joint_cal is not None:
            exp_cal.append(joint_cal)
            e = ev_expected(t, joint_cal)
            if e is not None:
                ev_cal.append(e)
        er = ev_realized(t)
        if er is not None and t["settled"]:
            ev_real.append(er)
        for i, lg in enumerate(t["legs"] or []):
            if not isinstance(lg, dict):
                continue
            y, sc = leg_y(lg, t)
            a = t["asks"][i] if i < len(t["asks"]) else ask_of(lg)
            c = t["cals"][i] if i < len(t["cals"]) else cal_of(lg)
            g = t["games"][i] if i < len(t["games"]) else game_of(lg)
            if sc:
                n_scalar_legs += 1
                has_scalar = True
            if y is None:
                n_pending_legs += 1
                continue
            if a is None:
                continue
            n_legs_scored += 1
            rvals.append(r_leg(y, a))
            rclus.append(g)
            hits.append(float(y))
            asks_l.append(float(a))
            if c is not None:
                cals_l.append(float(c))
        if has_scalar:
            n_tix_scalar += 1
    mean_r, ci, n_g = bootstrap_mean(rvals, rclus, rng)
    n_settled_tix = t_full_yes + t_no + t_scalar
    win_rate = (t_full_yes / (t_full_yes + t_no)) if (t_full_yes + t_no) else None
    return dict(
        n_tickets=len(tickets),
        n_tickets_settled=n_settled_tix,
        n_tickets_pending=t_pending,
        n_full_yes=t_full_yes,
        n_full_no=t_no,
        n_scalar_combos=t_scalar,
        n_legs=int(sum(t["n_legs"] or 0 for t in tickets)),
        n_legs_with_y=n_legs_scored,
        n_legs_pending_y=n_pending_legs,
        n_scalar_legs=n_scalar_legs,
        n_tickets_with_a_scalar_leg=n_tix_scalar,
        hit_rate=round(float(np.mean(hits)), 4) if hits else None,
        mean_ask=round(float(np.mean(asks_l)), 4) if asks_l else None,
        mean_cal=round(float(np.mean(cals_l)), 4) if cals_l else None,
        mean_r=None if mean_r is None else round(float(mean_r), 4),
        r_ci95=None if ci is None else [round(ci[0], 4), round(ci[1], 4)],
        ticket_win_rate_full_yes=None if win_rate is None else round(win_rate, 4),
        expected_win_rate_at_ask=None if not exp_ask else round(float(np.mean(exp_ask)), 6),
        expected_win_rate_at_cal=None if not exp_cal else round(float(np.mean(exp_cal)), 6),
        ev_per_dollar_realized=None if not ev_real else round(float(np.mean(ev_real)), 4),
        ev_per_dollar_expected_at_ask=None if not ev_ask else round(float(np.mean(ev_ask)), 4),
        ev_per_dollar_expected_at_cal=None if not ev_cal else round(float(np.mean(ev_cal)), 4),
        idea56=idea56(dates, games_all),
    )


def bucket_n(n):
    for lo, hi, name in LEG_BUCKETS:
        if lo <= n <= hi:
            return name
    return "other"


def group_and_score(tick, rng):
    tables = {}

    def add(name, pred):
        sub = [t for t in tick if pred(t)]
        tables[name] = summarize(sub, rng)
        tables[name]["n_in_group"] = len(sub)

    # construction floor (primary)
    for f in FLOORS:
        add(f"construction_floor_{f:.2f}", lambda t, f=f: t["model_floor"] == f)
    add("construction_floor_MISSING", lambda t: t["model_floor"] is None)
    # implied
    for f in FLOORS:
        add(f"implied_floor_{f:.2f}", lambda t, f=f: t["implied"] == f)
    add("implied_floor_below_0.70", lambda t: t["implied"] == "below_0.70")
    add("implied_floor_uncalibrated", lambda t: (t.get("n_uncal_legs") or 0) > 0)  # v2.3: any raw/none leg
    # implied AND
    for f in FLOORS:
        add(f"implied_and_ask080_floor_{f:.2f}", lambda t, f=f: t["implied_and"] == f)
    add("implied_and_ask080_fails_ask", lambda t: t["implied_and"] == "fails_ask_ge_080")
    # construction AND: tickets built under AND rule, or construction floor + all asks>=.80
    for f in FLOORS:
        add(f"construction_{f:.2f}_and_all_asks_ge_080",
            lambda t, f=f: t["model_floor"] == f and t["asks"] and min(t["asks"]) + 1e-12 >= 0.80)
    # ladder
    for m in LADDER:
        add(f"target_{m}x_logged", lambda t, m=m: t["target_multiple"] == m)
        add(f"target_{m}x_inferred", lambda t, m=m: t["target_multiple"] is None and t["target_inferred"] == m)
    # leg count
    for _, _, name in LEG_BUCKETS:
        add(f"legs_{name}", lambda t, name=name: bucket_n(t["n_legs"]) == name)
    # placed vs paper, with construction if present
    add("placed", lambda t: not t["paper"])
    add("paper", lambda t: t["paper"])
    for f in FLOORS:
        add(f"construction_{f:.2f}_placed", lambda t, f=f: t["model_floor"] == f and not t["paper"])
        add(f"construction_{f:.2f}_paper", lambda t, f=f: t["model_floor"] == f and t["paper"])
        for m in LADDER:
            add(f"construction_{f:.2f}__target_{m}x",
                lambda t, f=f, m=m: t["model_floor"] == f and t["target_multiple"] == m)
        for _, _, name in LEG_BUCKETS:
            add(f"construction_{f:.2f}__legs_{name}",
                lambda t, f=f, name=name: t["model_floor"] == f and bucket_n(t["n_legs"]) == name)
    return tables


def leg_level_tables(tick, rng):
    """One row per threshold: legs that clear cal>=F, and cal>=F AND ask>=.80."""
    out = {}
    for f in FLOORS:
        for variant, pred in (
            (f"legs_cal_ge_{f:.2f}", lambda c, a, f=f: c is not None and c + 1e-12 >= f),
            (f"legs_cal_ge_{f:.2f}_and_ask_ge_080",
             lambda c, a, f=f: c is not None and a is not None and c + 1e-12 >= f and a + 1e-12 >= 0.80),
        ):
            rvals, rclus, hits, asks, cals, dates, games = [], [], [], [], [], [], []
            n_scalar = 0
            n_pending = 0
            n = 0
            for t in tick:
                for i, lg in enumerate(t["legs"] or []):
                    if not isinstance(lg, dict):
                        continue
                    c = t["cals"][i] if i < len(t["cals"]) else cal_of(lg)
                    a = t["asks"][i] if i < len(t["asks"]) else ask_of(lg)
                    if not pred(c, a):
                        continue
                    n += 1
                    dates.append(t["slate_date"])
                    g = t["games"][i] if i < len(t["games"]) else game_of(lg)
                    games.append(g)
                    y, sc = leg_y(lg, t)
                    if sc:
                        n_scalar += 1
                    if y is None or a is None:
                        n_pending += 1
                        continue
                    rvals.append(r_leg(y, a))
                    rclus.append(g)
                    hits.append(float(y))
                    asks.append(float(a))
                    if c is not None:
                        cals.append(float(c))
            mean_r, ci, ng = bootstrap_mean(rvals, rclus, rng)
            out[variant] = dict(
                n_legs=n, n_legs_with_y=len(rvals), n_legs_pending_y=n_pending,
                n_scalar_legs=n_scalar,
                hit_rate=round(float(np.mean(hits)), 4) if hits else None,
                mean_ask=round(float(np.mean(asks)), 4) if asks else None,
                mean_cal=round(float(np.mean(cals)), 4) if cals else None,
                mean_r=None if mean_r is None else round(float(mean_r), 4),
                r_ci95=None if ci is None else [round(ci[0], 4), round(ci[1], 4)],
                idea56=idea56(dates, games),
            )
    return out


def coverage(all_t):
    w = [t for t in all_t if in_window(t["slate_date"])]
    return dict(
        n_jsonl_plus_receipts=len(all_t),
        n_in_window_dec3plus=len(w),
        n_multileg=sum(1 for t in w if (t["n_legs"] or 0) >= 2),
        n_with_construction_floor=sum(1 for t in w if t["model_floor"] in FLOORS),
        n_tickets_with_uncalibrated_legs_v2_3=sum(1 for t in w if (t.get("n_uncal_legs") or 0) > 0),
        n_uncalibrated_legs_v2_3=sum(t.get("n_uncal_legs") or 0 for t in w),
        cal_source_counts_legs_v2_3=dict(sum((collections.Counter(t.get("cal_sources") or {}) for t in w), collections.Counter())),
        n_missing_construction_floor=sum(1 for t in w if t["model_floor"] is None and (t["n_legs"] or 0) >= 2),
        n_unscoreable=sum(1 for t in w if t["unscoreable"]),
        n_settled=sum(1 for t in w if t["settled"] and (t["n_legs"] or 0) >= 2),
        n_pending=sum(1 for t in w if t["pending"] and (t["n_legs"] or 0) >= 2),
        n_paper=sum(1 for t in w if t["paper"] and (t["n_legs"] or 0) >= 2),
        n_placed=sum(1 for t in w if (not t["paper"]) and (t["n_legs"] or 0) >= 2),
        unscoreable_reasons=dict(collections.Counter(
            r for t in w if t["unscoreable"] for r in t["reasons"])),
        construction_floor_available=any(t["model_floor"] in FLOORS for t in w),
        n_floor_demoted_to_missing_v2_2=sum(1 for t in w if t["model_floor_raw"] is not None and t["model_floor"] is None and not t["floor_error"]),
        floor_provenance_status=dict(collections.Counter(t["floor_prov"]["status"] for t in w if t["floor_prov"].get("applies"))),
    )


def run():
    jsonl_rows = load_jsonl()
    receipts, paper_paths = load_receipts()
    raw = join_rows(jsonl_rows, receipts)
    all_t = [ticket_status(r) for r in raw]
    cov = coverage(all_t)
    window_tix = [t for t in all_t if in_window(t["slate_date"]) and (t["n_legs"] or 0) >= 2 and not t["unscoreable"]]
    rng = np.random.default_rng(SEED)
    tables = group_and_score(window_tix, rng)
    legs = leg_level_tables(window_tix, rng)
    headline = summarize(window_tix, rng)
    out = dict(
        exp=157,
        scorer="exp157_floor_tier_score_v2_3.py",
        idea="Dec 3 2026 model-floor tier test (70/75/80/85), standing orders commit 7b94b6e77",
        paper_only=True, offline=True, read_only=True,
        no_rfq=True, no_orders=True,
        generated_at_pt=now_pt(),
        spec="exp151_floor_tier_spec.md",
        spec_addendum="exp157_floor_tier_spec_addendum.md",
        ask_rule="side_ask, else NO: 1-bid_at_place else ask; YES: ask_at_place/live_ask/ask",
        window_start=WINDOW_START,
        floors=list(FLOORS),
        seed=SEED, B=B,
        field_requirements=dict(
            required_ticket_fields=["model_floor", "target_multiple", "slate_date", "paper"],
            model_floor="float 0.70 | 0.75 | 0.80 | 0.85 — construction floor actually used",
            target_multiple="int 50 | 100 | 250 | 500 | 750 | 1000",
            slate_date="YYYY-MM-DD America/Los_Angeles",
            paper="boolean, required on paper tickets",
            floor_rule='optional; "cal_ge_floor" or "cal_ge_floor_and_ask_ge_080"',
            as_of_freeze="data/real_kalshi_combos.jsonl has no model_floor / floor_tier / leg_floor on any of 629 tickets. Primary construction-floor tables stay empty until Bet Placer logs model_floor.",
        ),
        h14="DNP legs settle scalar at fair value, not void; keep fractional y; combo payout multiplies the value in.",
        coverage=cov,
        paper_paths_seen=paper_paths,
        n_scoreable_in_window=len(window_tix),
        headline_all_scoreable_dec3plus=headline,
        ticket_tables=tables,
        leg_tables=legs,
        verdict=("NO TICKETS YET in the Dec 3+ window." if not window_tix
                 else ("NO_CONSTRUCTION_FLOOR: Bet Placer has not logged model_floor; "
                       "implied-floor and leg-level tables only. "
                       if not cov["construction_floor_available"] else
                       "Construction-floor tables printed. IDEA-56 " + headline["idea56"]["flag"] +
                       ". This run does not pick a floor.")),
        pick_a_floor="NOT IN THIS SCRIPT. 80% remains the placeholder. No floor is adopted until n_days >= 14 and a later decision uses these tables.",
    )
    return out, cov, window_tix


def fmt_row(d):
    if not d or d.get("n_tickets") == 0 and d.get("n_legs") == 0 and d.get("n_in_group", d.get("n_tickets", 0)) == 0:
        return "n=0"
    i56 = d.get("idea56") or {}
    parts = []
    if "n_tickets" in d:
        parts.append(f"n_tix={d['n_tickets']} settled={d.get('n_tickets_settled')} pending={d.get('n_tickets_pending')}")
        parts.append(f"legs={d.get('n_legs')} with_y={d.get('n_legs_with_y')} scalar_legs={d.get('n_scalar_legs')}")
        parts.append(f"hit={d.get('hit_rate')} ask={d.get('mean_ask')} cal={d.get('mean_cal')}")
        parts.append(f"r={d.get('mean_r')} ci={d.get('r_ci95')}")
        parts.append(f"win={d.get('ticket_win_rate_full_yes')} vs ask {d.get('expected_win_rate_at_ask')} vs cal {d.get('expected_win_rate_at_cal')}")
        parts.append(f"EV/$ realized={d.get('ev_per_dollar_realized')} exp_ask={d.get('ev_per_dollar_expected_at_ask')} exp_cal={d.get('ev_per_dollar_expected_at_cal')}")
    else:
        parts.append(f"n_legs={d.get('n_legs')} with_y={d.get('n_legs_with_y')} scalar={d.get('n_scalar_legs')}")
        parts.append(f"hit={d.get('hit_rate')} ask={d.get('mean_ask')} cal={d.get('mean_cal')}")
        parts.append(f"r={d.get('mean_r')} ci={d.get('r_ci95')}")
    parts.append(f"IDEA-56 {i56.get('date_min')}..{i56.get('date_max')} n_days={i56.get('n_days')} n_games={i56.get('n_games')} {i56.get('flag')}")
    return " | ".join(parts)


def write_summary(out):
    lines = []
    w = lines.append
    w("Exp 157 — Dec 3+ model-floor tier scorer v2.3 (70/75/80/85). SCORER OF RECORD. v2.3: cal_source raw/none legs are uncalibrated (cal None, ticket stays scoreable, implied floor None, listed in implied_floor_uncalibrated). v2.2 floor-provenance rule: tier only if model_floor_source=='env' AND >=80% legs p_source model*; else MISSING.")
    w("PAPER, offline, read-only, idempotent. No RFQ, no order. Generated " + out["generated_at_pt"] + " PT.")
    w("Spec: exp151_floor_tier_spec.md plus exp157_floor_tier_spec_addendum.md. SHA-256 in exp157_floor_tier_SHA256.txt.")
    w("Cycle: python3 exp157_floor_tier_score_v2.py count|grade|report   (strategy-lab-experiment-cycle)")
    w("Ask: side_ask if present; else NO = 1-bid_at_place or ask; YES = ask_at_place/live_ask/ask.")
    w("")
    w("FIELD REQUIREMENT (Bet Placer): log model_floor (0.70|0.75|0.80|0.85) on every Dec 3+ placed or paper ticket,")
    w("plus target_multiple (50|100|250|500|750|1000), slate_date (YYYY-MM-DD PT), paper=true on paper tickets,")
    w("and floor_rule if the AND variant is used. jsonl currently has NO construction-floor field.")
    w("")
    cov = out["coverage"]
    w("COVERAGE (slate_date >= 2026-12-03): " + json.dumps(cov, sort_keys=True))
    w("Scoreable multi-leg tickets in window: " + str(out["n_scoreable_in_window"]))
    w("HEADLINE (all scoreable Dec 3+): " + fmt_row(out["headline_all_scoreable_dec3plus"]))
    w("")
    w("PRIMARY — construction model_floor (empty until Bet Placer logs the field):")
    for f in FLOORS:
        key = f"construction_floor_{f:.2f}"
        w(f"  {key}: {fmt_row(out['ticket_tables'][key])}")
    w("  construction_floor_MISSING: " + fmt_row(out["ticket_tables"]["construction_floor_MISSING"]))
    w("")
    w("SECONDARY — implied floor (min cal_p); not a substitute for construction floor:")
    for f in FLOORS:
        key = f"implied_floor_{f:.2f}"
        w(f"  {key}: {fmt_row(out['ticket_tables'][key])}")
    w("  implied_floor_below_0.70: " + fmt_row(out["ticket_tables"]["implied_floor_below_0.70"]))
    w("")
    w("VARIANT — implied cal>=F AND every ask>=.80:")
    for f in FLOORS:
        key = f"implied_and_ask080_floor_{f:.2f}"
        w(f"  {key}: {fmt_row(out['ticket_tables'][key])}")
    w("  fails ask>=.80: " + fmt_row(out["ticket_tables"]["implied_and_ask080_fails_ask"]))
    w("")
    w("LEG-LEVEL (a leg may appear in several floors it clears):")
    for k, v in out["leg_tables"].items():
        w(f"  {k}: {fmt_row(v)}")
    w("")
    w("LADDER (logged target_multiple, then INFERRED from posted_mult — inferred is not primary):")
    for m in LADDER:
        w(f"  {m}x logged:   {fmt_row(out['ticket_tables'][f'target_{m}x_logged'])}")
        w(f"  {m}x inferred: {fmt_row(out['ticket_tables'][f'target_{m}x_inferred'])}")
    w("")
    w("LEG-COUNT BUCKETS:")
    for _, _, name in LEG_BUCKETS:
        w(f"  {name}: {fmt_row(out['ticket_tables'][f'legs_{name}'])}")
    w("")
    w("VERDICT: " + out["verdict"])
    w("PICK A FLOOR: " + out["pick_a_floor"])
    w("H14: DNP scalar y is kept (fair value, not void). n_scalar_legs are in the rows above.")
    OUT_SUM.write_text("\n".join(lines) + "\n")


def parse_cli(argv):
    argv = list(argv)
    cmd = "report"
    if argv and argv[0] in ("count", "grade", "report"):
        cmd = argv.pop(0)
    i = 0
    while i < len(argv):
        if argv[i] == "--receipt" and i + 1 < len(argv):
            EXTRA_RECEIPTS.append(Path(argv[i + 1])); i += 2; continue
        if argv[i] == "--start" and i + 1 < len(argv):
            global WINDOW_START
            WINDOW_START = argv[i + 1]; i += 2; continue
        print("usage: exp157_floor_tier_score_v2.py count|grade|report [--receipt PATH] [--start YYYY-MM-DD]", file=sys.stderr)
        sys.exit(2)
    return cmd


def main():
    cmd = parse_cli(sys.argv[1:] or ["report"])
    out, cov, window_tix = run()
    if cmd == "count":
        print(json.dumps(dict(exp=157, scorer="exp157_floor_tier_score_v2.py",
                              generated_at_pt=out["generated_at_pt"], coverage=cov,
                              n_scoreable_in_window=len(window_tix),
                              construction_floor_available=cov["construction_floor_available"],
                              field_requirement="Bet Placer must log model_floor in {0.70,0.75,0.80,0.85} on each Dec 3+ ticket."),
                         indent=2))
        return
    # idempotent write
    DATA_DIR.mkdir(exist_ok=True)
    # drop raw ticket recs from json (too large / unstable); coverage is enough
    slim = dict(out)
    OUT_JSON.write_text(json.dumps(slim, indent=2, sort_keys=True) + "\n")
    write_summary(out)
    print(OUT_SUM.read_text())
    print("WROTE", OUT_JSON, OUT_SUM)


if __name__ == "__main__":
    main()
