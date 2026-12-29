#!/usr/bin/env python3
"""Read-only export of every real ticket (Kalshi + Dabble) for Claude's catch-up.

Reads only append-only JSONL/CSV/JSON logs and receipts. Never opens any .db,
-wal/-shm, box-store snapshot, recorder, or live model. Places nothing and
changes nothing outside research/claude_handoff/.

Outputs:
  real_tickets_export.csv      one row per real ticket
  real_ticket_legs_export.csv  one row per leg of every real ticket
  export_summary.json          coverage and P&L summary used by CATCH_UP.md
"""
import csv, glob, json, os, re, collections
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

ROOT = "/workspace/master-betting"
OUT = os.environ.get("CLAUDE_HANDOFF_OUT") or os.path.join(ROOT, "research/claude_handoff")
PT = ZoneInfo("America/Los_Angeles")
JSONL = os.path.join(ROOT, "data/real_kalshi_combos.jsonl")
BACKFILL = os.path.join(ROOT, "data/real_kalshi_combos_backfill.jsonl")
REAL_BETS = os.path.join(ROOT, "data/real_bets")

GRADE = {"settlement", "close", "leg_grades", "leg_grades_update",
         "missed_legs_final_regrade", "ticket_dead_unsettled"}

def kind(r):
    return r.get("event") if isinstance(r.get("event"), str) else r.get("row_type")

def read_jsonl(p):
    out = []
    if not os.path.exists(p):
        return out
    with open(p) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except Exception:
                pass
    return out

def read_json(p):
    try:
        with open(p) as f:
            return json.load(f)
    except Exception:
        return None

def fnum(v):
    if v is None or isinstance(v, bool):
        return None
    try:
        return float(v)
    except Exception:
        return None

def prob(v):
    x = fnum(v)
    if x is None:
        return None
    if 1 < x <= 100:
        x = x / 100.0
    return x if 0 < x < 1 else None

def parse_ts(v):
    if not v or not isinstance(v, str):
        return None
    s = v.strip().replace("Z", "+00:00")
    s = re.sub(r"\s+PT$", "", s)
    try:
        d = datetime.fromisoformat(s)
    except Exception:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
            try:
                d = datetime.strptime(s, fmt)
                break
            except Exception:
                d = None
        if d is None:
            return None
    if d.tzinfo is None:
        # naive timestamps in the ledger are Pacific unless marked Z (handled above)
        d = d.replace(tzinfo=PT)
    return d

def fmt_utc(d):
    return d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if d else ""

def fmt_pt(d):
    return d.astimezone(PT).strftime("%Y-%m-%d %H:%M:%S PT") if d else ""

def combo_id(r):
    for k in ("mve", "ticker", "market_ticker", "market"):
        v = r.get(k)
        if isinstance(v, str) and v.startswith("KXMVE"):
            return v
    return None

def top_ticker(r):
    for k in ("mve", "ticker", "market_ticker", "market"):
        v = r.get(k)
        if isinstance(v, str) and v.startswith("KX"):
            return v
    return None

LEAG = [("KXNCAAMB", "ncaab"), ("KXNCAAWB", "ncaawb"), ("KXNCAAF", "ncaaf"),
        ("KXNBA", "nba"), ("KXNHL", "nhl"), ("KXNFL", "nfl"), ("KXMLB", "mlb"),
        ("KXNCAAB", "ncaab")]

def sport_of(t, fallback=None):
    if isinstance(t, str):
        for p, s in LEAG:
            if t.startswith(p):
                return s
    if fallback:
        return str(fallback).lower()
    return ""

def game_of(t):
    if not isinstance(t, str):
        return ""
    parts = t.split("-")
    if len(parts) >= 2:
        m = re.match(r"^\d{2}[A-Z]{3}\d{2}(?:\d{4})?([A-Z]+)$", parts[1])
        if m:
            return m.group(1)
    return ""

def leg_ticker(l):
    for k in ("market_ticker", "kalshi_ticker", "ticker"):
        v = l.get(k)
        if isinstance(v, str) and v.startswith("KX") and not v.startswith("KXMVE"):
            return v
    return None

def leg_side(l):
    s = str(l.get("side") or l.get("selected_side") or "yes").lower()
    return s if s in ("yes", "no") else "yes"

def extract_legs(d):
    if isinstance(d, list):
        return [x for x in d if isinstance(x, dict) and leg_ticker(x)]
    if isinstance(d, dict):
        for k in ("legs", "receipt_legs", "selected_legs"):
            v = d.get(k)
            if isinstance(v, list):
                z = [x for x in v if isinstance(x, dict) and leg_ticker(x)]
                if z:
                    return z
    return []

def leg_desc(l):
    for k in ("title", "leg", "label", "who", "player", "name", "desc"):
        v = l.get(k)
        if isinstance(v, str) and v.strip():
            base = v.strip()
            break
    else:
        base = ""
    strike = l.get("strike") or l.get("line")
    if strike and str(strike) not in base:
        base = (base + " " + str(strike)).strip()
    return base

def leg_ask(l, side):
    keys = ["side_ask", "entry_ask", "live_ask", "ask"]
    if side == "yes":
        keys += ["yes_ask", "ask_drafted"]
    for k in keys:
        p = prob(l.get(k))
        if p is not None:
            return p
    if side == "no":
        b = prob(l.get("yes_bid"))
        if b is not None:
            return round(1 - b, 4)
    return None

def leg_model(l):
    for k in ("model_p", "p", "model", "model_live", "hit_prob", "model_prob"):
        p = prob(l.get(k))
        if p is not None:
            return p, k
    pa = l.get("placement_p_alt")
    if isinstance(pa, dict):
        p = prob(pa.get("hit_prob"))
        if p is not None:
            return p, "placement_p_alt.hit_prob"
    return None, None

def is_prot(l, t):
    if l.get("protected_picks") is True:
        return True
    return isinstance(t, str) and "PROT" in t.split("-")[0]

# ---------------------------------------------------------------- Kalshi
rows = read_jsonl(JSONL)
backfill = read_jsonl(BACKFILL)

tickets = collections.OrderedDict()   # ticker -> dict
def T(t):
    if t not in tickets:
        tickets[t] = dict(ticker=t, rows=[], place=[], settle=[], close=[], grades=[], other=[], files=set())
    return tickets[t]

singles = collections.defaultdict(list)
for i, r in enumerate(rows):
    r["_i"] = i
    c = combo_id(r)
    if c:
        t = T(c)
        t["rows"].append(r)
        k = kind(r)
        if k == "settlement":
            t["settle"].append(r)
        elif k == "close":
            t["close"].append(r)
        elif k in GRADE:
            t["grades"].append(r)
        else:
            t["place"].append(r)
    else:
        tt = top_ticker(r)
        if tt:
            singles[tt].append(r)

# singles: include only if a top-level placement row exists for that market
single_notes = {}
for tt, rs in singles.items():
    placed = [r for r in rs if kind(r) not in GRADE and (r.get("order_id") or r.get("contracts") is not None)]
    if not placed:
        continue
    t = T(tt)
    t["single"] = True
    for r in rs:
        t["rows"].append(r)
        k = kind(r)
        if k == "settlement":
            t["settle"].append(r)
        elif k == "close":
            t["close"].append(r)
        elif k in GRADE:
            t["grades"].append(r)
        else:
            t["place"].append(r)

# receipts in data/real_bets
receipt_files = sorted(glob.glob(os.path.join(REAL_BETS, "*.json")))
receipt_legs = collections.defaultdict(list)
unmatched_receipts = []
for f in receipt_files:
    d = read_json(f)
    if d is None:
        continue
    roots = d if isinstance(d, list) else [d]
    hit = False
    for root in roots:
        if not isinstance(root, dict):
            continue
        cands = [root] + [root.get(k) for k in ("receipt", "placed", "place_combo_result") if isinstance(root.get(k), dict)]
        for c in cands:
            cid = combo_id(c)
            if cid and cid in tickets:
                tickets[cid]["files"].add(os.path.relpath(f, ROOT))
                lg = extract_legs(c) or extract_legs(root)
                if lg:
                    receipt_legs[cid].append((os.path.relpath(f, ROOT), lg, c))
                hit = True
        if not hit:
            # legs-only files: map by filename tag later
            pass
    if not hit and isinstance(d, list) and d and isinstance(d[0], dict) and leg_ticker(d[0]):
        unmatched_receipts.append(os.path.relpath(f, ROOT))

# legs files referenced by placement rows
def load_legs_file(p):
    if not p or not isinstance(p, str):
        return []
    fp = p if os.path.isabs(p) else os.path.join(ROOT, p)
    if ".db" in fp or not os.path.exists(fp):
        return []
    return extract_legs(read_json(fp))

# Saved Kalshi API settlement + fill snapshots (read-only JSON only; never opens any .db)
SNAP_SETT = {}   # ticker -> dict(contracts, cost, fee, allin, source, two_sided)
SNAP_FILLS = collections.defaultdict(list)  # ticker -> list of unique fill dicts
_SNAP_FILL_KEYS = set()
_SNAP_PATHS = [
    "/workspace/rg24/kalshi_snapshot.json",
    "/workspace/rg25/kalshi_snapshot.json",
    "/workspace/rg23/kalshi_snapshot.json",
    "/workspace/rg22/kalshi_snapshot.json",
    "/workspace/rg_dec25_pm/hist.json",
    "/workspace/grading_1225/api.json",
    "/workspace/results_grading_work/rg_1608/settlements_all.json",
    "/workspace/results_grading_work/rg_1608/api.json",
    "/workspace/risk_dec16_6pm/raw_live/settlements.json",
    "/workspace/risk_check_dec16/before/risk/raw_live/settlements.json",
    "/workspace/risk_check_dec16/before/risk/raw/settlements.json",
    "/workspace/bugs_dec15_late/settlements.json",
    "/workspace/wk/live.json",
    "/workspace/wk/allhist.json",
    "/workspace/rg16/pull.json",
    "/workspace/rg14/kalshi.json",
]
def _walk_snap(obj, src_label):
    if isinstance(obj, dict):
        tk = obj.get("ticker")
        if isinstance(tk, str) and tk.startswith("KX"):
            if ("yes_total_cost_dollars" in obj or "no_total_cost_dollars" in obj) and (
                "yes_count_fp" in obj or "no_count_fp" in obj
            ):
                yc = fnum(obj.get("yes_count_fp")) or 0.0
                nc = fnum(obj.get("no_count_fp")) or 0.0
                ycost = fnum(obj.get("yes_total_cost_dollars")) or 0.0
                ncost = fnum(obj.get("no_total_cost_dollars")) or 0.0
                fee = fnum(obj.get("fee_cost")) or 0.0
                two_sided = (yc > 0 and nc > 0)
                if not two_sided:
                    if yc > 0:
                        c, cost, side = yc, ycost, "yes"
                    elif nc > 0:
                        c, cost, side = nc, ncost, "no"
                    else:
                        return
                    allin = cost + fee
                    prev = SNAP_SETT.get(tk)
                    if prev is None or (prev.get("two_sided") and not two_sided) or (not prev.get("two_sided") and allin > prev["allin"] + 1e-6):
                        SNAP_SETT[tk] = dict(contracts=c, cost=cost, fee=fee, allin=allin, source=src_label, two_sided=False, side=side)
                else:
                    # Two-sided (cashed out): settlement fee_cost mixes entry + exit fees!
                    # Record entry_side as the lower-cost side (for longshots, YES cost << NO close cost).
                    if tk not in SNAP_SETT:
                        entry_side = "yes" if ycost <= ncost else "no"
                        SNAP_SETT[tk] = dict(contracts=yc if entry_side == "yes" else nc, cost=ycost if entry_side == "yes" else ncost,
                                             fee=None, allin=None, source=src_label, two_sided=True, side=entry_side)
            elif "count_fp" in obj and ("yes_price_dollars" in obj or "no_price_dollars" in obj) and "fee_cost" in obj:
                fk = obj.get("trade_id") or obj.get("fill_id") or (tk, obj.get("order_id"), obj.get("created_time"), obj.get("count_fp"), obj.get("side"))
                if fk not in _SNAP_FILL_KEYS:
                    _SNAP_FILL_KEYS.add(fk)
                    SNAP_FILLS[tk].append(dict(obj, _src=src_label))
        for v in obj.values():
            _walk_snap(v, src_label)
    elif isinstance(obj, list):
        for v in obj:
            _walk_snap(v, src_label)

for _sp in _SNAP_PATHS:
    if ".db" in _sp or not os.path.exists(_sp):
        continue
    _d = read_json(_sp)
    if _d is not None:
        _walk_snap(_d, os.path.relpath(_sp, "/workspace"))

# Resolve two-sided (cashed-out) tickets using ONLY entry-side fills from snapshots
for _tk, _info in list(SNAP_SETT.items()):
    if _info.get("two_sided"):
        _es = _info["side"]
        _ef = [x for x in SNAP_FILLS.get(_tk, []) if str(x.get("side") or "").lower() == _es and str(x.get("action") or "buy").lower() == "buy"]
        if _ef:
            _c = sum(fnum(x.get("count_fp")) or 0.0 for x in _ef)
            _p_key = "yes_price_dollars" if _es == "yes" else "no_price_dollars"
            _cost = sum((fnum(x.get("count_fp")) or 0.0) * (fnum(x.get(_p_key)) or 0.0) for x in _ef)
            _fee = sum(fnum(x.get("fee_cost")) or 0.0 for x in _ef)
            # Match settlement entry cost when available (more precise than count*rounded_price)
            if abs(_cost - _info["cost"]) < 0.05:
                _cost = _info["cost"]
            SNAP_SETT[_tk] = dict(contracts=_c, cost=_cost, fee=_fee, allin=_cost + _fee, source=_ef[0]["_src"] + " (entry fills)", two_sided=True, side=_es)
        else:
            del SNAP_SETT[_tk]

# backfill rows keyed by ticker
bf_by = collections.defaultdict(list)
for r in backfill:
    c = combo_id(r) or top_ticker(r)
    if c:
        bf_by[c].append(r)

def last_val(rs, *keys):
    v = None
    for r in rs:
        for k in keys:
            if r.get(k) is not None and r.get(k) != "":
                v = r.get(k)
                break
    return v

def first_val(rs, *keys):
    for r in rs:
        for k in keys:
            if r.get(k) is not None and r.get(k) != "":
                return r.get(k)
    return None

ticket_rows = []
leg_rows = []
excluded = []

for t, info in tickets.items():
    place = info["place"]
    settle = info["settle"]
    close = info["close"]
    grades = info["grades"]
    allr = info["rows"]
    notes = []

    # placement evidence: a non-grade row with an order/contracts/stake, or any settlement/close
    filled = [r for r in place if (r.get("order_id") or r.get("order_ids") or r.get("contracts") is not None
                                   or r.get("stake") is not None or r.get("cost") is not None or extract_legs(r))]
    statuses = {str(r.get("status") or "").lower() for r in place}
    if not settle and not close and not filled:
        excluded.append((t, "no fill/placement evidence"))
        continue
    if not settle and not close and statuses and statuses <= {"resting", "canceled", "cancelled", "rejected", "failed"}:
        excluded.append((t, "order never filled (status %s)" % ",".join(sorted(statuses))))
        continue
    if any(r.get("paper") is True for r in place) and not settle and not close:
        excluded.append((t, "paper"))
        continue

    label = ""
    for r in place + grades + settle + close:
        for k in ("tag", "ticket", "ticket_id"):
            v = r.get(k)
            if isinstance(v, str) and v and not v.startswith("real:") and not v.startswith("api_backfill"):
                label = v
                break
        if label:
            break
    if not label:
        label = t.split("-")[-1]
    if isinstance(label, str) and label.startswith("real:"):
        alt = first_val(place, "ticket_id", "id")
        label = alt if alt and not str(alt).startswith("real:") else label

    # time placed
    tsv = first_val(place, "placed_at", "executed_ts", "fill_ts_utc", "ts_pt", "ts", "filled_at", "created_ts", "placed_ts", "fill_pt")
    dt = parse_ts(tsv) if isinstance(tsv, str) else None
    if dt is None:
        for r in place:
            cq = r.get("chosen_quote")
            if isinstance(cq, dict) and cq.get("created_ts"):
                dt = parse_ts(cq["created_ts"])
                if dt:
                    notes.append("time from chosen_quote.created_ts")
                    break
    if dt is None:
        for b in bf_by.get(t, []):
            dt = parse_ts(b.get("row_time"))
            if dt:
                notes.append("time from backfill row_time")
                break

    prot = None
    for r in place:
        if r.get("protected_picks") is True:
            prot = True
        elif r.get("protected_picks") is False and prot is None:
            prot = False

    # Sum across all distinct fill rows in place (avoiding single-row truncation on multi-fill tickets)
    def _row_fee(r):
        for k in ("fees", "fee", "fee_usd", "fees_usd", "fee_dollars"):
            v = fnum(r.get(k))
            if v is not None:
                return v
        return None

    def _row_stake(r):
        for k in ("stake", "all_in", "allin", "cost_all_in", "total_cost"):
            v = fnum(r.get(k))
            if v is not None and v > 0:
                return v
        c = fnum(r.get("cost"))
        if c is not None and c > 0:
            return c + (_row_fee(r) or 0.0)
        return None

    fill_rows = [r for r in place if (fnum(r.get("contracts")) or 0) > 0 or _row_stake(r) is not None or _row_fee(r) is not None]
    seen_fill_keys = set()
    uniq_fills = []
    for r in fill_rows:
        oid = r.get("order_id")
        if oid:
            fk = ("oid", oid, round(fnum(r.get("contracts")) or 0.0, 4), round(_row_stake(r) or 0.0, 6), round(_row_fee(r) or 0.0, 6))
            if fk in seen_fill_keys:
                continue
            seen_fill_keys.add(fk)
        uniq_fills.append(r)

    sum_contracts = sum(fnum(r.get("contracts")) or 0.0 for r in uniq_fills) if uniq_fills else None
    fill_fee_vals = [_row_fee(r) for r in uniq_fills if _row_fee(r) is not None]
    sum_fees = sum(fill_fee_vals) if fill_fee_vals else None
    fill_stake_vals = [_row_stake(r) for r in uniq_fills if _row_stake(r) is not None]
    sum_fill_stake = sum(fill_stake_vals) if fill_stake_vals else None

    stake = None
    for src in (settle[-1:], close[-1:]):
        for r in src:
            for k in ("stake", "all_in", "allin", "cost_all_in", "total_cost"):
                v = fnum(r.get(k))
                if v is not None and v > 0:
                    stake = v
                    break
            if stake is not None:
                break
        if stake is not None:
            break
    if stake is None and sum_fill_stake is not None and sum_fill_stake > 0:
        stake = sum_fill_stake
    if stake is None:
        cost = fnum(first_val(list(reversed(place)), "cost"))
        if cost is not None:
            stake = cost + (sum_fees or 0.0)
            notes.append("stake = cost + fees" if sum_fees is not None else "stake = cost (fees unknown)")

    fees = sum_fees
    contracts = sum_contracts if (sum_contracts is not None and sum_contracts > 0) else None
    if contracts is None:
        for r in settle[-1:] + close[-1:]:
            v = fnum(r.get("contracts"))
            if v and v > 0:
                contracts = v
                break
    if fees is None:
        for r in settle[-1:] + close[-1:]:
            v = _row_fee(r)
            if v is not None:
                fees = v
                break

    # Cross-check against saved Kalshi settlement JSON snapshots for missing add-on fills
    # or rounded JSONL contract counts (never opens any .db).
    snap_r = SNAP_SETT.get(t)
    if snap_r is not None:
        use_snap = False
        if stake is None or contracts is None or fees is None:
            use_snap = True
        elif sum_fill_stake is not None and stake is not None and abs(sum_fill_stake - stake) > 0.01:
            use_snap = True
        elif abs(snap_r["allin"] - (stake or 0.0)) <= 0.01 and contracts is not None and abs(snap_r["contracts"] - contracts) > 0.05:
            use_snap = True
        elif abs(snap_r["allin"] - (stake or 0.0)) <= 0.01 and fees is not None and abs(snap_r["fee"] - fees) > 0.005:
            use_snap = True
        elif sum_fill_stake is None and snap_r["allin"] > 0:
            use_snap = True
        # Also catch rounded-single JSONL rows where snap has exact fractional contracts (e.g. GBTKRAFT85-15)
        if not use_snap and stake is not None and snap_r["allin"] > 0 and abs(stake - snap_r["allin"]) < 1e-4 and abs((contracts or 0) - snap_r["contracts"]) > 0.01:
            use_snap = True
        if use_snap:
            stake = snap_r["allin"]
            contracts = snap_r["contracts"]
            fees = snap_r["fee"]
            notes.append("entry totals from Kalshi settlement snapshot (%s)" % snap_r["source"])

    for fp, lg, c in receipt_legs.get(t, []):
        if dt is None:
            dt = parse_ts(c.get("ts") or c.get("placed_at") or c.get("ts_pt"))
        if stake is None:
            v = fnum(c.get("stake")) or fnum(c.get("total_cost"))
            if v:
                stake = v
            elif fnum(c.get("cost_dollars")):
                stake = fnum(c.get("cost_dollars"))
                notes.append("stake from receipt cost_dollars (fee not included in receipt; all-in may be slightly higher)")
        if fees is None and fnum(c.get("fees")) is not None:
            fees = fnum(c.get("fees"))
        if prot is None and c.get("protected_picks") is True:
            prot = True

    yes_price = None
    for r in list(reversed(place)):
        for k in ("yes_price", "fill_price", "avg_price", "price"):
            v = prob(r.get(k))
            if v is not None:
                yes_price = v
                break
        if yes_price is not None:
            break

    # All-in multiplier: always compute total_contracts / total_allin_stake when available
    # (prevents single-fill truncation and pre-fee contracts/cost inflation).
    fill_mult = None
    if contracts and stake and stake > 0:
        fill_mult = contracts / stake
    else:
        for r in list(reversed(place)):
            for k in ("filled_allin_mult", "filled_mult", "multiplier"):
                v = fnum(r.get(k))
                if v and v > 1:
                    fill_mult = v
                    break
            if fill_mult:
                break
        if fill_mult is None and yes_price:
            fill_mult = 1 / yes_price
    for r in place:
        if r.get("protected_picks") is True:
            prot = True
        elif r.get("protected_picks") is False and prot is None:
            prot = False
    tags = []
    for r in place:
        if isinstance(r.get("tags"), list):
            tags += [str(x) for x in r["tags"]]
    if prot is None and any("protected" in x.lower() for x in tags):
        prot = True

    # ---- legs
    legs = []
    legs_src = ""
    grade_rows = [r for r in grades if isinstance(r.get("legs"), list) and r.get("legs")]
    # prefer latest grade row with legs
    if grade_rows:
        legs = [l for l in grade_rows[-1]["legs"] if isinstance(l, dict) and leg_ticker(l)]
        legs_src = "leg_grades"
    place_legs = []
    place_src = ""
    for r in place:
        lg = extract_legs(r)
        if len(lg) > len(place_legs):
            place_legs, place_src = lg, "placement row"
    if len(place_legs) < 1:
        for r in place:
            for k in ("legs_file", "receipt", "legs_path", "receipt_path"):
                lg = load_legs_file(r.get(k))
                if len(lg) > len(place_legs):
                    place_legs, place_src = lg, str(r.get(k))
    for fp, lg, c in receipt_legs.get(t, []):
        if len(lg) > len(place_legs):
            place_legs, place_src = lg, fp
    if info.get("single"):
        place_legs = [dict(r, ticker=t) for r in place[:1]]
        place_src = "single-market order row"
    if not legs:
        legs = place_legs
        legs_src = place_src
    # enrich graded legs with placement fields
    pmap = {}
    for l in place_legs:
        pmap[(leg_ticker(l), leg_side(l))] = l
    n_legs_rec = first_val(list(reversed(grade_rows)) + list(reversed(place)), "n_legs", "size")
    n_legs = len(legs) if legs else (int(n_legs_rec) if fnum(n_legs_rec) else None)

    if prot is None and legs:
        prot_legs = sum(1 for l in legs if is_prot(l, leg_ticker(l)))
        if prot_legs:
            prot = True
            notes.append("%d/%d legs are *PROT markets" % (prot_legs, len(legs)))

    # ---- result
    st = settle[-1] if settle else None
    cl = close[-1] if close else None
    status = "open"
    result = ""
    payout = None
    pnl = None
    cashout = None
    if cl:
        status = "cashed_out"
        cashout = fnum(cl.get("revenue"))
        if cashout is None:
            cashout = fnum(cl.get("payout"))
        pnl = fnum(cl.get("pnl"))
        if pnl is None and cashout is not None and stake is not None:
            pnl = cashout - stake
        payout = cashout
        result = "cashed_out"
        if st:
            notes.append("later settlement result=%s" % st.get("result"))
    elif st:
        won = st.get("won")
        if won is True or (won is None and st.get("result") == "yes"):
            status, result = "settled", "won"
        elif won is False or (won is None and st.get("result") == "no"):
            status, result = "settled", "lost"
        else:
            status, result = "settled", str(st.get("result") or "unknown")
        rev = fnum(st.get("revenue"))
        payout = rev
        pnl = fnum(st.get("pnl"))
        if pnl is None and rev is not None and stake is not None:
            pnl = rev - stake
        if len(settle) > 1:
            ws = {s.get("won") for s in settle}
            if len(ws) > 1:
                notes.append("conflicting settlement rows; latest used")
    dead = [r for r in grades if kind(r) == "ticket_dead_unsettled"]
    if status == "open" and dead:
        notes.append("marked effectively dead (legs missed) but not yet settled")

    # leg results from latest grade rows
    legres = {}
    for r in grades:
        for l in (r.get("legs") or []) if isinstance(r.get("legs"), list) else []:
            if isinstance(l, dict) and leg_ticker(l):
                o = l.get("outcome")
                if o:
                    legres[(leg_ticker(l), leg_side(l))] = o
        for key, o in (("missed_legs_final", "miss"), ("missed_legs", "miss"), ("voided_legs", "void")):
            v = r.get(key)
            if isinstance(v, list):
                for m in v:
                    if isinstance(m, dict) and leg_ticker(m):
                        legres[(leg_ticker(m), leg_side(m))] = o
                    elif isinstance(m, str) and m.startswith("KX"):
                        legres[(m, None)] = o

    src_files = ["data/real_kalshi_combos.jsonl"] + sorted(info["files"])
    short = t.split("-")[-1]
    ticket_type = "single" if info.get("single") else "combo"
    owner = ""
    if any("outside_local_scripts" == str(r.get("source")) or "Blaine's own" in str(r.get("note") or "") for r in allr) or str(label).startswith("blaine"):
        owner = "placed by Blaine manually/outside pipeline"
    if str(label).startswith("untracked"):
        owner = "untracked fill backfilled from Kalshi API; placer not recorded"
    if owner:
        notes.append(owner)

    ticket_rows.append(dict(
        platform="kalshi", ticket_id=t, label=label,
        time_placed_pt=fmt_pt(dt), time_placed_utc=fmt_utc(dt),
        ticket_type=ticket_type, leg_count=n_legs if n_legs is not None else "",
        protected_picks=("yes" if prot else ("no" if prot is False else "")),
        stake_usd=round(stake, 4) if stake is not None else "",
        fill_price_or_mult=(round(fill_mult, 4) if fill_mult else ""),
        fees_usd=round(fees, 6) if fees is not None else "",
        status=status, result=result,
        cash_out_proceeds_usd=round(cashout, 4) if cashout is not None else "",
        payout_usd=round(payout, 4) if payout is not None else "",
        net_pnl_usd=round(pnl, 4) if pnl is not None else "",
        source_file=";".join(dict.fromkeys(src_files)),
        notes="; ".join(notes + (["short id " + short] if short else []) + (["legs from " + legs_src] if legs_src else ["no leg list found"])),
        _dt=dt,
    ))

    for idx, l in enumerate(legs, 1):
        lt = leg_ticker(l)
        side = leg_side(l)
        pl = pmap.get((lt, side), {})
        merged = dict(pl)
        merged.update({k: v for k, v in l.items() if v is not None})
        mp, mk = leg_model(merged)
        ask = leg_ask(merged, side)
        res = l.get("outcome") or legres.get((lt, side)) or legres.get((lt, None)) or ""
        if not res and l.get("result") in ("hit", "miss", "void"):
            res = l.get("result")
        ln = []
        basis = merged.get("model_p_basis")
        if isinstance(basis, str) and "no model" in basis:
            ln.append("model_p is " + basis)
            mp = None
        if mp is not None and mk and mk != "model_p":
            ln.append("model prob from " + mk)
        leg_rows.append(dict(
            platform="kalshi", ticket_id=t, leg_index=idx, time_placed_utc=fmt_utc(dt),
            sport=sport_of(lt, merged.get("sport") or merged.get("sport_from_series")),
            game_or_event=merged.get("game") or game_of(lt),
            market_or_ticker=lt, side=side, selection_desc=leg_desc(merged),
            is_protected="yes" if is_prot(merged, lt) else "no",
            model_prob=round(mp, 6) if mp is not None else "",
            fill_price=round(ask, 4) if ask is not None else "",
            closing_market_price="",
            leg_result=res,
            notes="; ".join(ln),
            _slate=None,
        ))

# ---------------------------------------------------------------- closing prices
close_map = {}   # (ticket, legticker, side) -> (price, source)
close_by_leg = collections.defaultdict(set)
clv_path = os.path.join(ROOT, "research/line_movement/clv/clv_ledger.csv")
clv_stats = collections.Counter()
if os.path.exists(clv_path):
    with open(clv_path) as f:
        for r in csv.DictReader(f):
            if r.get("platform") != "kalshi":
                continue
            cp = prob(r.get("close_prob"))
            if cp is None or r.get("status") != "closed":
                continue
            tid = r.get("ticket_id") or ""
            lid = r.get("leg_id")
            lt = r.get("leg_desc") if (r.get("leg_desc") or "").startswith("KX") else None
            if lt is None:
                for v in r.values():
                    if isinstance(v, str) and v.startswith("KX") and not v.startswith("KXMVE") and "-" in v:
                        lt = v
                        break
            side = (r.get("side") or "").lower()
            side = {"under": "no", "over": "yes"}.get(side, side)
            if lt:
                close_map[(tid, lt, side)] = (cp, "clv_ledger")
                close_by_leg[(lt, side)].add(round(cp, 4))
            clv_stats["kalshi_rows_with_close"] += 1

for p in ["research/loss_autopsy/postmortems/clv_execution_2026-12-25.json",
          "research/loss_autopsy/postmortems/clv_execution_2026-12-26.json"]:
    d = read_json(os.path.join(ROOT, p)) or {}
    for l in d.get("legs") or []:
        if l.get("platform") != "kalshi":
            continue
        m = fnum(l.get("kalshi_close_mid"))
        if m is None or l.get("kalshi_close_status") != "closed":
            continue
        side = (l.get("side") or "yes").lower()
        close_map[(l.get("ticket"), l.get("ticker"), side)] = (m, "postmortem kalshi close mid")
        close_by_leg[(l.get("ticker"), side)].add(round(m, 4))

label_to_ticker = {}
for tr in ticket_rows:
    if tr["label"]:
        label_to_ticker.setdefault(str(tr["label"]), tr["ticket_id"])

close_hit = 0
close_src_count = collections.Counter()
for lr in leg_rows:
    key1 = (lr["ticket_id"], lr["market_or_ticker"], lr["side"])
    hit = close_map.get(key1)
    if hit is None:
        # clv ledger ticket_id may be the short id or tag
        short = lr["ticket_id"].split("-")[-1]
        for tk in (short,):
            hit = close_map.get((tk, lr["market_or_ticker"], lr["side"]))
            if hit:
                break
    if hit is None:
        s = close_by_leg.get((lr["market_or_ticker"], lr["side"]))
        if s and len(s) == 1:
            hit = (next(iter(s)), "same market+side close")
    if hit is not None:
        lr["closing_market_price"] = round(hit[0], 4)
        lr["notes"] = "; ".join(x for x in [lr["notes"], "close: " + hit[1]] if x)
        close_hit += 1
        close_src_count[hit[1]] += 1

# ---------------------------------------------------------------- Dabble
audit = read_json(os.path.join(ROOT, "research/loss_autopsy/dabble_audit.json")) or {}
entries_doc = read_json(os.path.join(ROOT, "research/live_tracker/dabble_entries.json")) or {}
entries = entries_doc.get("entries") or []
real_entries_rows = read_jsonl(os.path.join(ROOT, "data/real_entries.jsonl"))
results_ledger = {}
rl_path = os.path.join(ROOT, "research/dabble_tracking/results_ledger.csv")
if os.path.exists(rl_path):
    with open(rl_path) as f:
        for r in csv.DictReader(f):
            results_ledger[r["entry_id"]] = r

slips = {s["slip_id"]: s for s in audit.get("slips") or []}
dabble_class = collections.Counter(s.get("placement") for s in slips.values())

def dabble_leg_rows(ticket_id, slip, dt):
    out = []
    for i, l in enumerate(slip.get("legs") or [], 1):
        mp = fnum(l.get("model_p"))
        out.append(dict(
            platform="dabble", ticket_id=ticket_id, leg_index=i, time_placed_utc=fmt_utc(dt),
            sport=(l.get("sport") or "").lower(), game_or_event=l.get("game") or "",
            market_or_ticker=(l.get("stat") or l.get("market") or "") + ((" " + str(l.get("line"))) if l.get("line") is not None else ""),
            side=l.get("dabble_side") or l.get("side") or "",
            selection_desc=l.get("label") or "",
            is_protected="yes" if str(l.get("prot_status") or "").lower() in ("prot", "protected") else "no",
            model_prob=round(mp, 6) if mp is not None else "",
            fill_price="", closing_market_price="",
            leg_result=l.get("result") or "",
            notes="Dabble has no per-leg market price recorded" if l.get("ask") is None else "",
        ))
    return out

dabble_included = []
# Oct 21 entries with real entry ids
oct21_map = {"2026-10-21_entry1": 0, "2026-10-21_entry2": 1, "2026-10-21_entry3": 2}
dab_real = [r for r in real_entries_rows if r.get("tag") == "real:dabble"]
for sid, idx in oct21_map.items():
    s = slips.get(sid)
    if not s or idx >= len(dab_real):
        continue
    e = dab_real[idx]
    dt = parse_ts(e.get("placed_at"))
    c = s.get("counts") or {}
    stake = fnum(e.get("stake"))
    res = "lost" if c.get("miss", 0) > 0 else "won"
    ticket_rows.append(dict(
        platform="dabble", ticket_id=e.get("id"), label=sid,
        time_placed_pt=fmt_pt(dt), time_placed_utc=fmt_utc(dt),
        ticket_type="dabble_%s_%s_pick" % (e.get("mode"), e.get("size")), leg_count=s.get("n_legs"),
        protected_picks="", stake_usd=stake, fill_price_or_mult=e.get("multiplier"),
        fees_usd="", status="settled", result=res + " (graded from box scores)",
        cash_out_proceeds_usd="", payout_usd="", net_pnl_usd="",
        source_file="data/real_entries.jsonl;research/dabble_tracking/slips/%s.json" % sid,
        notes="payout and net P&L not recorded in repo; multiplier %sx, potential $%s" % (e.get("multiplier"), e.get("potential")),
        _dt=dt))
    leg_rows += dabble_leg_rows(e.get("id"), s, dt)
    dabble_included.append(e.get("id"))

# entries registry (Dec 8-11)
for e in entries:
    sid = e.get("slip")
    s = slips.get(sid) if sid else None
    date = e.get("date") or "2026-12-08"
    dt = None
    ent = e.get("entered")
    if isinstance(ent, str) and re.match(r"^\d", ent):
        try:
            dt = datetime.strptime(date + " " + ent, "%Y-%m-%d %I:%M %p").replace(tzinfo=PT)
        except Exception:
            dt = None
    rl = results_ledger.get(e.get("id")) or {}
    if not rl and sid:
        rl = results_ledger.get(sid) or {}
    payout = fnum(rl.get("payout"))
    profit = fnum(rl.get("profit"))
    stake = fnum(e.get("stake"))
    notes = []
    if rl:
        notes.append("payout from results_ledger: " + str(rl.get("hedge_tier_model") or "")[:160])
    if e.get("note"):
        notes.append(str(e["note"])[:200])
    if dt is None:
        notes.append("placed time not recorded")
    if s is None:
        notes.append("legs not in repo")
    c = (s or {}).get("counts") or {}
    if s is not None:
        result = "lost" if c.get("miss", 0) > 0 else "won"
        if profit is not None and profit > -(stake or 0) + 1e-9:
            result = "partial_payout (hedge tier)" if profit < 0 else ("push" if abs(profit) < 1e-9 else "won")
    else:
        result = ""
    ticket_rows.append(dict(
        platform="dabble", ticket_id=e.get("id"), label=(sid or e.get("name") or ""),
        time_placed_pt=fmt_pt(dt), time_placed_utc=fmt_utc(dt),
        ticket_type="dabble_%s_%s_pick" % (e.get("mode"), e.get("picks")), leg_count=(s or {}).get("n_legs") or e.get("picks") or "",
        protected_picks="", stake_usd=stake if stake is not None else "",
        fill_price_or_mult=e.get("mult") or "",
        fees_usd="", status="settled" if (s is not None or rl) else "unknown",
        result=result, cash_out_proceeds_usd="",
        payout_usd=payout if payout is not None else "",
        net_pnl_usd=profit if profit is not None else "",
        source_file="research/live_tracker/dabble_entries.json" + (";research/dabble_tracking/results_ledger.csv" if rl else "") + ((";research/dabble_tracking/slips/%s.json" % sid) if sid else ""),
        notes="; ".join(notes), _dt=dt))
    if s is not None:
        leg_rows += dabble_leg_rows(e.get("id"), s, dt)
    dabble_included.append(e.get("id"))

# slips classified real / reported_real without an entry id
covered_slips = set(oct21_map) | {e.get("slip") for e in entries if e.get("slip")}
dabble_reported = []
for sid, s in slips.items():
    if sid in covered_slips:
        continue
    if s.get("placement") in ("real", "reported_real"):
        fp = os.path.join(ROOT, "research/dabble_tracking/slips/%s.json" % sid)
        sd = read_json(fp) or {}
        dt = parse_ts(sd.get("placed_at") or sd.get("entered_at"))
        c = s.get("counts") or {}
        stake = fnum(s.get("stake"))
        conf = "confirmed" if s.get("placement") == "real" else "reported placed, not confirmed by an entry record"
        ticket_rows.append(dict(
            platform="dabble", ticket_id=sid, label=sid,
            time_placed_pt=fmt_pt(dt), time_placed_utc=fmt_utc(dt),
            ticket_type="dabble_%s_%s_pick" % (sd.get("mode") or "unknown", s.get("n_legs")), leg_count=s.get("n_legs"),
            protected_picks="", stake_usd=stake if stake is not None else "",
            fill_price_or_mult=sd.get("multiplier") or sd.get("mult") or "",
            fees_usd="", status="settled" if s.get("status") == "graded" else s.get("status"),
            result=("lost" if c.get("miss", 0) > 0 else "won") + " (graded from box scores)",
            cash_out_proceeds_usd="", payout_usd="", net_pnl_usd="",
            source_file="research/dabble_tracking/slips/%s.json" % sid,
            notes="placement: %s (%s); payout/P&L not recorded" % (s.get("placement"), s.get("placement_evidence")),
            _dt=dt))
        leg_rows += dabble_leg_rows(sid, s, dt)
        dabble_included.append(sid)
        if s.get("placement") == "reported_real":
            dabble_reported.append(sid)

# ---------------------------------------------------------------- write
TCOLS = ["platform","ticket_id","label","time_placed_pt","time_placed_utc","ticket_type","leg_count","protected_picks","stake_usd","fill_price_or_mult","fees_usd","status","result","cash_out_proceeds_usd","payout_usd","net_pnl_usd","source_file","notes"]
LCOLS = ["platform","ticket_id","leg_index","time_placed_utc","sport","game_or_event","market_or_ticker","side","selection_desc","is_protected","model_prob","fill_price","closing_market_price","leg_result","notes"]

def sortkey(r):
    d = r.get("_dt")
    return (d.timestamp() if d else 9e18, r["platform"], str(r["ticket_id"]))
ticket_rows.sort(key=sortkey)

os.makedirs(OUT, exist_ok=True)
with open(os.path.join(OUT, "real_tickets_export.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=TCOLS, extrasaction="ignore")
    w.writeheader()
    for r in ticket_rows:
        w.writerow(r)
order = {r["ticket_id"]: i for i, r in enumerate(ticket_rows)}
leg_rows.sort(key=lambda r: (order.get(r["ticket_id"], 9e9), r["leg_index"]))
with open(os.path.join(OUT, "real_ticket_legs_export.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=LCOLS, extrasaction="ignore")
    w.writeheader()
    for r in leg_rows:
        w.writerow(r)

# ---------------------------------------------------------------- summary
def summ(rows_):
    out = {}
    for r in rows_:
        k = (r["platform"], r["status"])
        o = out.setdefault(k, dict(n=0, stake=0.0, pnl=0.0, pnl_known=0, stake_known=0))
        o["n"] += 1
        s = fnum(r["stake_usd"])
        p = fnum(r["net_pnl_usd"])
        if s is not None:
            o["stake"] += s; o["stake_known"] += 1
        if p is not None:
            o["pnl"] += p; o["pnl_known"] += 1
    return {"%s|%s" % k: dict(v, stake=round(v["stake"], 4), pnl=round(v["pnl"], 4)) for k, v in out.items()}

kl = [r for r in leg_rows if r["platform"] == "kalshi"]
dl = [r for r in leg_rows if r["platform"] == "dabble"]
kt = [r for r in ticket_rows if r["platform"] == "kalshi"]
summary = dict(
    tickets=len(ticket_rows), legs=len(leg_rows),
    kalshi_tickets=len(kt), dabble_tickets=len(ticket_rows) - len(kt),
    kalshi_legs=len(kl), dabble_legs=len(dl),
    by_platform_status=summ(ticket_rows),
    kalshi_results=dict(collections.Counter(r["result"] or r["status"] for r in kt)),
    kalshi_types=dict(collections.Counter(r["ticket_type"] for r in kt)),
    kalshi_protected=dict(collections.Counter(r["protected_picks"] or "unknown" for r in kt)),
    fees_known_kalshi=sum(1 for r in kt if r["fees_usd"] != ""),
    stake_known_kalshi=sum(1 for r in kt if r["stake_usd"] != ""),
    time_known_kalshi=sum(1 for r in kt if r["time_placed_utc"]),
    pnl_known_kalshi=sum(1 for r in kt if r["net_pnl_usd"] != ""),
    kalshi_tickets_without_legs=[r["ticket_id"] for r in kt if "no leg list found" in r["notes"]],
    leg_fill_price_known=sum(1 for r in kl if r["fill_price"] != ""),
    leg_model_known=sum(1 for r in kl if r["model_prob"] != ""),
    leg_result_known=sum(1 for r in kl if r["leg_result"]),
    closing_known_kalshi=sum(1 for r in kl if r["closing_market_price"] != ""),
    closing_sources=dict(close_src_count),
    closing_known_dabble=sum(1 for r in dl if r["closing_market_price"] != ""),
    excluded_kalshi=excluded,
    dabble_classes=dict(dabble_class),
    dabble_included=dabble_included,
    dabble_reported=dabble_reported,
    unmatched_leg_files=len(unmatched_receipts),
    date_range=[next((r["time_placed_pt"] for r in ticket_rows if r["time_placed_pt"]), ""),
                max((r["time_placed_utc"] for r in ticket_rows if r["time_placed_utc"]), default="")],
)
with open(os.path.join(OUT, "export_summary.json"), "w") as f:
    json.dump(summary, f, indent=1, default=str)
print(json.dumps(summary, indent=1, default=str))
