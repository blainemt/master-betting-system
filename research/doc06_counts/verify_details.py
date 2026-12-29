import json, glob, os, math
from datetime import datetime, timezone, timedelta
from collections import Counter, defaultdict

PT = timezone(timedelta(hours=-8))
def parse_ts(val):
    if val is None or val == "" or isinstance(val, bool): return None
    if isinstance(val, (int, float)):
        v = float(val)
        if v > 1e12: v /= 1000.0
        return v if 1.6e9 < v < 2.2e9 else None
    s = str(val).strip()
    if not s: return None
    try:
        v = float(s)
        if v > 1e12: v /= 1000.0
        return v if 1.6e9 < v < 2.2e9 else None
    except Exception: pass
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is None: dt = dt.replace(tzinfo=timezone.utc)
        return dt.timestamp()
    except Exception: return None

def ts_to_pt_date(ts): return datetime.fromtimestamp(ts, tz=PT).strftime("%Y-%m-%d")
def get_leg_game_key(leg):
    for k in ("game_key", "game", "event_ticker", "event", "game_name", "matchup"):
        v = leg.get(k)
        if v and str(v).strip(): return str(v).strip()
    return None

def has_num(d, keys):
    for k in keys:
        v = d.get(k)
        if v is not None and v != "":
            try:
                if math.isfinite(float(v)): return True
            except Exception: pass
    return False

def has_leg_bid_ask(leg):
    return any(has_num(leg, b) and has_num(leg, a) for b, a in [
        (("side_bid",), ("side_ask",)), (("bid",), ("ask",)), (("yes_bid",), ("yes_ask",)),
        (("no_bid",), ("no_ask",)), (("bid_at_place",), ("ask_at_place",)), (("yes_bid_at_place",), ("yes_ask_at_place",))
    ])

def get_ticket_quote_ts(rec):
    cq = rec.get("chosen_quote")
    if isinstance(cq, dict):
        t = parse_ts(cq.get("created_ts") or cq.get("updated_ts"))
        if t is not None: return t
    for k in ("chosen_quote_created_ts", "ts_rfq", "accept_ts_utc", "executed_ts", "placed_at", "placed_at_pt", "ts_pt", "ts", "fill_ts_utc", "created_time"):
        t = parse_ts(rec.get(k))
        if t is not None: return t
    return None

def is_pregame_ticket(rec, legs, quote_ts):
    if rec.get("live_in_game") is True or rec.get("live_ingame") is True or rec.get("in_game") is True: return False
    if rec.get("kind") == "in-game": return False
    if rec.get("in_game_legs") not in (None, 0): return False
    if rec.get("live_legs") not in (None, 0) and isinstance(rec.get("live_legs"), (int, float)): return False
    if rec.get("n_live_legs") not in (None, 0) and isinstance(rec.get("n_live_legs"), (int, float)): return False
    if not isinstance(legs, list) or not legs: return None
    saw_live_info = False; saw_tip = False
    for lg in legs:
        if not isinstance(lg, dict): continue
        if lg.get("in_game") is True: return False
        st = str(lg.get("snap_status") or "").lower()
        if st in ("in", "post", "live", "in_progress"): return False
        if st in ("pre", "pregame", "scheduled"): saw_live_info = True
        ls = str(lg.get("live_state") or "").lower()
        if ls and any(w in ls for w in ("in", "live", "q1", "q2", "q3", "q4", "half", "p1", "p2", "p3", "post", "final")): return False
        if lg.get("mins_to_start") is not None:
            saw_live_info = True
            try:
                if float(lg["mins_to_start"]) <= 0: return False
            except Exception: pass
        tip = parse_ts(lg.get("tip") or lg.get("start_time") or lg.get("start_iso") or lg.get("start") or lg.get("tip_pt"))
        if tip is not None and quote_ts is not None:
            saw_tip = True
            if tip <= quote_ts: return False
    if rec.get("live") is False: saw_live_info = True
    if rec.get("live") is True: return False
    return True if (saw_live_info or saw_tip) else None

# Load merged tickets
rc_rows = [json.loads(l) for l in open("/workspace/master-betting/data/real_kalshi_combos.jsonl") if l.strip()]
by_ticker = defaultdict(list)
for r in rc_rows:
    if r.get("is_correction") or r.get("row_type") == "leg_grades": continue
    if r.get("event") in ("settlement", "missed_legs_final_regrade", "leg_grades_update", "ev_correction", "close", "correction", "fill_reconciliation", "ticket_dead_unsettled", "combo_group"): continue
    t = r.get("ticker") or r.get("market_ticker") or r.get("rfq_id") or r.get("rfq")
    if t: by_ticker[t].append(r)

merged = {}
for t, rs in by_ticker.items():
    m = {}
    for r in rs:
        for k, v in r.items():
            if v not in (None, "", [], {}) and (k not in m or m[k] in (None, "", [], {})): m[k] = v
            elif k == "legs" and isinstance(v, list) and len(v) > len(m.get("legs") or []): m[k] = v
            elif k == "chosen_quote" and isinstance(v, dict) and not isinstance(m.get("chosen_quote"), dict): m[k] = v
    merged[t] = m

# Enrich from real_bets
rb_by_ticker = {}
for p in sorted(glob.glob("/workspace/master-betting/data/real_bets/*.json")):
    try: d = json.load(open(p))
    except Exception: continue
    if not isinstance(d, dict): continue
    tk = d.get("ticker") or d.get("market_ticker") or d.get("market")
    if tk and tk not in rb_by_ticker: rb_by_ticker[tk] = (os.path.basename(p), d)

for t, m in merged.items():
    rb = rb_by_ticker.get(t)
    if rb:
        _, d = rb
        rl = m.get("legs"); bl = d.get("legs")
        if isinstance(rl, list) and isinstance(bl, list) and rl and bl and len(rl) == len(bl):
            for i in range(len(rl)):
                if isinstance(rl[i], dict) and isinstance(bl[i], dict):
                    for k, v in bl[i].items():
                        if k not in rl[i] or rl[i][k] in (None, ""): rl[i][k] = v

# 1. Inspect the 4 pregame + one-leg-per-game + bid/ask tickets
print("=== 4 PREGAME + OLPG + BID/ASK TICKETS ===")
for t, m in merged.items():
    qts = get_ticket_quote_ts(m)
    legs = m.get("legs")
    if is_pregame_ticket(m, legs, qts) is not True: continue
    gks = [get_leg_game_key(lg) for lg in legs if isinstance(lg, dict)]
    if not gks or any(g is None for g in gks) or len(gks) != len(set(gks)): continue
    if not all(has_leg_bid_ask(lg) for lg in legs if isinstance(lg, dict)): continue
    lkeys = sorted(set().union(*(lg.keys() for lg in legs if isinstance(lg, dict))))
    print(f"  tag={m.get('tag')} date={ts_to_pt_date(qts) if qts else m.get('slate_date')} n_legs={len(legs)} leg_ts_keys={[k for k in lkeys if any(w in k.lower() for w in ('ts','time','age','snap','fetch','capt'))]}")

# 2. Check accepted vs declined/other individual quote records inside multi-quote arrays
print("\n=== MULTI-QUOTE ARRAYS: ACCEPTED VS DECLINED/OTHER ===")
seen_quote_ids = {}
for field in ("rfq_attempts", "all_quotes", "quotes", "skipped_quotes"):
    acc = 0; dec = 0; dates = set(); tix = 0
    for t, m in merged.items():
        cq = m.get("chosen_quote") if isinstance(m.get("chosen_quote"), dict) else {}
        chosen_id = cq.get("id") or m.get("quote_id")
        if field == "rfq_attempts":
            ra = m.get("rfq_attempts")
            if not isinstance(ra, list) or not ra: continue
            tix += 1
            for a in ra:
                for q in (a.get("quotes") or []):
                    qid = q.get("id") or q.get("quote_id")
                    is_acc = (qid and chosen_id and qid == chosen_id)
                    if is_acc: acc += 1
                    else: dec += 1
                    if qid: seen_quote_ids[qid] = ("accepted" if is_acc else "declined", field, ts_to_pt_date(get_ticket_quote_ts(m)) if get_ticket_quote_ts(m) else m.get("slate_date"))
            dt = ts_to_pt_date(get_ticket_quote_ts(m)) if get_ticket_quote_ts(m) else str(m.get("slate_date"))[:10]
            dates.add(dt)
        else:
            arr = m.get(field)
            if not isinstance(arr, list) or not arr: continue
            tix += 1
            for q in arr:
                qid = q.get("id") or q.get("quote_id")
                is_acc = bool(q.get("chosen")) or (qid and chosen_id and qid == chosen_id)
                if is_acc: acc += 1
                else: dec += 1
                qt = parse_ts(q.get("created_ts")) or get_ticket_quote_ts(m)
                dt = ts_to_pt_date(qt) if qt else str(m.get("slate_date"))[:10]
                dates.add(dt)
                if qid: seen_quote_ids[qid] = ("accepted" if is_acc else "declined", field, dt)
    print(f"  {field}: tickets={tix} accepted={acc} declined_or_other={dec} dates={sorted(dates)}")

# 3. Check all 54 tickets with leg ts (even if same-game) — break down by date, pregame/live, age
print("\n=== 54 TICKETS WITH LEG TS (BY DATE & AGE) ===")
by_date = defaultdict(list)
for t, m in merged.items():
    qts = get_ticket_quote_ts(m)
    legs = m.get("legs")
    if qts is None or not isinstance(legs, list) or not legs: continue
    ages = []; srcs = set(); ok = True
    for lg in legs:
        if not isinstance(lg, dict): continue
        found = None
        for k in ("ts_quote", "quote_ts", "price_ts", "captured_ts", "bid_ask_ts", "snap_ts", "book_ts", "fetched_at"):
            lt = parse_ts(lg.get(k))
            if lt is not None:
                found = (qts - lt, k); break
        if found is None and lg.get("quote_age_s") is not None:
            try: found = (float(lg["quote_age_s"]), "quote_age_s")
            except Exception: pass
        if found is None: ok = False; break
        ages.append(found[0]); srcs.add(found[1])
    if ok and ages:
        gks = [get_leg_game_key(lg) for lg in legs if isinstance(lg, dict)]
        olpg = bool(gks and all(g is not None for g in gks) and len(gks) == len(set(gks)))
        pre = is_pregame_ticket(m, legs, qts)
        by_date[ts_to_pt_date(qts)].append((m.get("tag"), max(ages), min(ages), olpg, pre, sorted(srcs), len(legs)))
for d in sorted(by_date):
    xs = by_date[d]
    olds = sorted(x[1] for x in xs)
    med = olds[len(olds)//2]
    print(f"  {d}: n={len(xs)} pre={sum(1 for x in xs if x[4] is True)} olpg={sum(1 for x in xs if x[3])} gt60={sum(1 for x in xs if x[1]>60)} oldest_med={med:.1f}s max={olds[-1]:.1f}s srcs={set().union(*(x[5] for x in xs))}")

# 4. Also check why DEC09A/DEC10B/DEC26 had NO leg ts or DID have leg ts, and check what the 2026-12-26 real_bets files have
d26_ts = 0; d26_tot = 0
for t, m in merged.items():
    if str(m.get("slate_date",""))[:10] == "2026-12-26" or (get_ticket_quote_ts(m) and ts_to_pt_date(get_ticket_quote_ts(m)) == "2026-12-26"):
        d26_tot += 1
        legs = m.get("legs") or []
        if legs and all(any(lg.get(k) for k in ("ts_quote","quote_ts","quote_age_s")) for lg in legs if isinstance(lg, dict)):
            d26_ts += 1
print(f"\n2026-12-26 merged tickets={d26_tot}, all_legs_have_ts={d26_ts}")
# Check one live_snipe row with leg bid/ask
for p in sorted(glob.glob("/workspace/master-betting/data/live_snipe/combos_*.jsonl")):
    for l in open(p):
        r = json.loads(l)
        legs = r.get("legs")
        if isinstance(legs, list) and legs and isinstance(legs[0], dict) and all(has_leg_bid_ask(lg) for lg in legs if isinstance(lg, dict)):
            print("live_snipe bid/ask sample:", os.path.basename(p), r.get("stage"), r.get("tag"), sorted(legs[0].keys()))
            break
# Check declined file has leg bid/ask?
dp = json.load(open("/workspace/master-betting/data/real_bets/kalshi_nov27_T400_rfq_declined_2026-11-27.json"))
print("nov27 declined legs_file:", dp.get("legs_file"), "exists:", os.path.exists("/workspace/master-betting/" + str(dp.get("legs_file",""))))
print("nov27 declined quotes_seen n:", len(dp.get("quotes_seen") or {}))
