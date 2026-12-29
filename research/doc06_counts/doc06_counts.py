import json, glob, os, re, math
from datetime import datetime, timezone, timedelta
from collections import Counter, defaultdict

PT = timezone(timedelta(hours=-8))

def parse_ts(val):
    if val is None or val == "" or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        v = float(val)
        if v > 1e12:
            v /= 1000.0
        if 1.6e9 < v < 2.2e9:
            return v
        return None
    s = str(val).strip()
    if not s:
        return None
    try:
        v = float(s)
        if v > 1e12:
            v /= 1000.0
        if 1.6e9 < v < 2.2e9:
            return v
    except Exception:
        pass
    # Handle Z, offsets, space
    s2 = s.replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(s2)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.timestamp()
    except Exception:
        return None

def ts_to_pt_date(ts):
    return datetime.fromtimestamp(ts, tz=PT).strftime("%Y-%m-%d")

def pctile(vals, p):
    if not vals:
        return None
    s = sorted(vals)
    idx = (p / 100.0) * (len(s) - 1)
    lo = int(math.floor(idx))
    hi = int(math.ceil(idx))
    if lo == hi:
        return s[lo]
    return s[lo] + (s[hi] - s[lo]) * (idx - lo)

def has_num(d, keys):
    for k in keys:
        v = d.get(k)
        if v is not None and v != "":
            try:
                f = float(v)
                if math.isfinite(f):
                    return True
            except Exception:
                pass
    return False

def get_leg_game_key(leg):
    for k in ("game_key", "game", "event_ticker", "event", "game_name", "matchup"):
        v = leg.get(k)
        if v:
            sv = str(v).strip()
            if sv:
                return sv
    t = str(leg.get("ticker") or leg.get("market_ticker") or "")
    parts = t.split("-")
    if len(parts) >= 2:
        return "-".join(parts[:2])
    return None

def is_pregame_ticket(rec, legs, quote_ts):
    # Check explicit live flags at ticket level
    if rec.get("live_in_game") is True or rec.get("live_ingame") is True or rec.get("in_game") is True:
        return False, "ticket_live_flag"
    if rec.get("kind") == "in-game":
        return False, "ticket_kind_ingame"
    if rec.get("in_game_legs") not in (None, 0):
        return False, "in_game_legs_gt0"
    if rec.get("live_legs") not in (None, 0) and isinstance(rec.get("live_legs"), (int, float)):
        return False, "live_legs_gt0"
    if rec.get("n_live_legs") not in (None, 0) and isinstance(rec.get("n_live_legs"), (int, float)):
        return False, "n_live_legs_gt0"
    # Check leg-level live flags / tip times
    if not isinstance(legs, list) or not legs:
        return None, "no_legs"
    saw_live_info = False
    saw_tip = False
    for lg in legs:
        if not isinstance(lg, dict):
            continue
        if lg.get("in_game") is True:
            return False, "leg_in_game_true"
        st = str(lg.get("snap_status") or "").lower()
        if st in ("in", "post", "live", "in_progress"):
            return False, "leg_snap_status_live"
        if st in ("pre", "pregame", "scheduled"):
            saw_live_info = True
        ls = str(lg.get("live_state") or "").lower()
        if ls and any(w in ls for w in ("in", "live", "q1", "q2", "q3", "q4", "half", "p1", "p2", "p3", "post", "final")):
            return False, "leg_live_state_live"
        if lg.get("mins_to_start") is not None:
            saw_live_info = True
            try:
                if float(lg["mins_to_start"]) <= 0:
                    return False, "leg_mins_to_start_le0"
            except Exception:
                pass
        tip = parse_ts(lg.get("tip") or lg.get("start_time") or lg.get("start_iso") or lg.get("start") or lg.get("tip_pt"))
        if tip is not None and quote_ts is not None:
            saw_tip = True
            if tip <= quote_ts:
                return False, "leg_tip_le_quote_ts"
    # Check ticket-level pregame_check / live_state_build / live_state_accept
    if rec.get("live") is False:
        saw_live_info = True
    if rec.get("live") is True:
        return False, "ticket_live_true"
    if saw_live_info or saw_tip:
        return True, "confirmed_pregame"
    return None, "unknown_pregame_status"

def has_leg_bid_ask(leg):
    # Check side_bid+side_ask, OR bid+ask, OR yes_bid+yes_ask, OR no_bid+no_ask, OR bid_at_place+ask_at_place
    pairs = [
        (("side_bid",), ("side_ask",)),
        (("bid",), ("ask",)),
        (("yes_bid",), ("yes_ask",)),
        (("no_bid",), ("no_ask",)),
        (("bid_at_place",), ("ask_at_place",)),
        (("yes_bid_at_place",), ("yes_ask_at_place",)),
    ]
    for bks, aks in pairs:
        if has_num(leg, bks) and has_num(leg, aks):
            return True
    return False

def get_leg_price_ts(leg, rec=None):
    # Only leg-level capture timestamps; do NOT substitute tip/injury timestamps!
    for k in ("ts_quote", "quote_ts", "price_ts", "captured_ts", "bid_ask_ts", "snap_ts", "book_ts", "fetched_at"):
        t = parse_ts(leg.get(k))
        if t is not None:
            return t, f"leg.{k}"
    if leg.get("quote_age_s") is not None:
        return "AGE:" + str(leg["quote_age_s"]), "leg.quote_age_s"
    return None, None

def get_ticket_quote_ts(rec):
    cq = rec.get("chosen_quote")
    if isinstance(cq, dict):
        t = parse_ts(cq.get("created_ts") or cq.get("updated_ts"))
        if t is not None:
            return t, "chosen_quote.created_ts"
    for k in ("chosen_quote_created_ts", "ts_rfq", "accept_ts_utc", "executed_ts", "placed_at", "placed_at_pt", "ts_pt", "ts", "fill_ts_utc", "created_time"):
        t = parse_ts(rec.get(k))
        if t is not None:
            return t, k
    return None, None

# ==============================================================================
# PART A: real_kalshi_combos.jsonl (deduplicated by ticker / rfq_id / quote_id)
# ==============================================================================
rc_rows = [json.loads(l) for l in open("/workspace/master-betting/data/real_kalshi_combos.jsonl") if l.strip()]

# Group rows by combo ticker (only rows with event in placement/fill/chosen_quote)
by_ticker = defaultdict(list)
for r in rc_rows:
    if r.get("is_correction") or r.get("row_type") == "leg_grades":
        continue
    if r.get("event") in ("settlement", "missed_legs_final_regrade", "leg_grades_update", "ev_correction", "close", "correction", "fill_reconciliation", "ticket_dead_unsettled", "combo_group"):
        continue
    t = r.get("ticker") or r.get("market_ticker") or r.get("rfq_id") or r.get("rfq")
    if not t:
        continue
    by_ticker[t].append(r)

# Merge each ticket's rows (preferring richest row with chosen_quote & legs)
merged_tickets = {}
for t, rs in by_ticker.items():
    m = {}
    for r in rs:
        for k, v in r.items():
            if v not in (None, "", [], {}) and (k not in m or m[k] in (None, "", [], {})):
                m[k] = v
            elif k == "legs" and isinstance(v, list) and len(v) > len(m.get("legs") or []):
                m[k] = v
            elif k == "chosen_quote" and isinstance(v, dict) and not isinstance(m.get("chosen_quote"), dict):
                m[k] = v
    merged_tickets[t] = m

# Also enrich from matching data/real_bets/*.json (read-only) — check ticket match by ticker / rfq_id / tag
rb_files = sorted(glob.glob("/workspace/master-betting/data/real_bets/*.json"))
rb_by_ticker = {}
rb_by_rfq = {}
rb_extra_declined = []
rb_all_quotes_count = 0
rb_all_quotes_dates = set()
rb_all_quotes_tickets = 0
rb_skipped_quotes_count = 0
rb_skipped_quotes_dates = set()
rb_skipped_quotes_tickets = 0
rb_rfq_attempts_quotes_count = 0
rb_rfq_attempts_tickets = 0
rb_rfq_attempts_dates = set()
rb_only_in_rb = []

for p in rb_files:
    bn = os.path.basename(p)
    try:
        d = json.load(open(p))
    except Exception:
        continue
    if not isinstance(d, dict):
        continue
    tk = d.get("ticker") or d.get("market_ticker") or d.get("market")
    rq = d.get("rfq_id") or (d.get("rfq") if isinstance(d.get("rfq"), str) else None)
    if tk and tk not in rb_by_ticker:
        rb_by_ticker[tk] = (bn, d)
    if rq and rq not in rb_by_rfq:
        rb_by_rfq[rq] = (bn, d)
    # Track explicit declined RFQ files
    if d.get("status") == "declined" or "rfq_declined" in bn.lower():
        rb_extra_declined.append((bn, d))
    # Track rfq_attempts
    ra = d.get("rfq_attempts")
    if isinstance(ra, list) and ra:
        rb_rfq_attempts_tickets += 1
        q_dt = parse_ts(d.get("chosen_quote", {}).get("created_ts") if isinstance(d.get("chosen_quote"), dict) else None) or parse_ts(d.get("ts_pt")) or parse_ts(d.get("slate_date"))
        if q_dt:
            rb_rfq_attempts_dates.add(ts_to_pt_date(q_dt))
        elif d.get("slate_date"):
            rb_rfq_attempts_dates.add(str(d["slate_date"])[:10])
        for a in ra:
            if isinstance(a, dict) and isinstance(a.get("quotes"), list):
                rb_rfq_attempts_quotes_count += len(a["quotes"])
    # Track skipped_quotes
    sq = d.get("skipped_quotes")
    if isinstance(sq, list) and sq:
        rb_skipped_quotes_tickets += 1
        rb_skipped_quotes_count += len(sq)
        for q in sq:
            if isinstance(q, dict):
                qt = parse_ts(q.get("created_ts"))
                if qt:
                    rb_skipped_quotes_dates.add(ts_to_pt_date(qt))
    # Track all_quotes / quotes
    aq = d.get("all_quotes") or d.get("quotes")
    if isinstance(aq, list) and aq:
        rb_all_quotes_tickets += 1
        rb_all_quotes_count += len(aq)
        for q in aq:
            if isinstance(q, dict):
                qt = parse_ts(q.get("created_ts"))
                if qt:
                    rb_all_quotes_dates.add(ts_to_pt_date(qt))
    if tk and tk not in merged_tickets and (d.get("chosen_quote") or d.get("rfq_id") or (isinstance(d.get("rfq"), str) and d.get("rfq"))):
        rb_only_in_rb.append((bn, d))

# Also count real_kalshi_combos.jsonl multi-quote fields
rc_quote_arrays = {
    "all_quotes": {"tickets": 0, "quotes": 0, "dates": set(), "tags": []},
    "quotes": {"tickets": 0, "quotes": 0, "dates": set(), "tags": []},
    "skipped_quotes": {"tickets": 0, "quotes": 0, "dates": set(), "tags": []},
    "rfq_attempts": {"tickets": 0, "quotes": 0, "dates": set(), "tags": []},
}
for t, m in merged_tickets.items():
    qts, _ = get_ticket_quote_ts(m)
    sd = ts_to_pt_date(qts) if qts else (str(m.get("slate_date"))[:10] if m.get("slate_date") else None)
    for f in ("all_quotes", "quotes", "skipped_quotes"):
        arr = m.get(f)
        if isinstance(arr, list) and arr:
            rc_quote_arrays[f]["tickets"] += 1
            rc_quote_arrays[f]["quotes"] += len(arr)
            if sd: rc_quote_arrays[f]["dates"].add(sd)
            rc_quote_arrays[f]["tags"].append(m.get("tag") or t)
            for q in arr:
                if isinstance(q, dict):
                    qt = parse_ts(q.get("created_ts"))
                    if qt: rc_quote_arrays[f]["dates"].add(ts_to_pt_date(qt))
    ra = m.get("rfq_attempts")
    if isinstance(ra, list) and ra:
        rc_quote_arrays["rfq_attempts"]["tickets"] += 1
        if sd: rc_quote_arrays["rfq_attempts"]["dates"].add(sd)
        rc_quote_arrays["rfq_attempts"]["tags"].append(m.get("tag") or t)
        for a in ra:
            if isinstance(a, dict) and isinstance(a.get("quotes"), list):
                rc_quote_arrays["rfq_attempts"]["quotes"] += len(a["quotes"])

# Merge matching real_bets fields (ONLY if missing in merged_tickets)
for t, m in merged_tickets.items():
    rb = rb_by_ticker.get(t) or rb_by_rfq.get(m.get("rfq_id") or m.get("rfq"))
    if rb:
        bn, d = rb
        m["_rb_file"] = bn
        if not m.get("legs") and d.get("legs"):
            m["legs"] = d["legs"]
        if not m.get("chosen_quote") and isinstance(d.get("chosen_quote"), dict):
            m["chosen_quote"] = d["chosen_quote"]
        # Enrich leg ts / bid / ask only if same leg count and same tickers
        rl = m.get("legs")
        bl = d.get("legs")
        if isinstance(rl, list) and isinstance(bl, list) and rl and bl and len(rl) == len(bl):
            for i in range(len(rl)):
                if isinstance(rl[i], dict) and isinstance(bl[i], dict):
                    for k, v in bl[i].items():
                        if k not in rl[i] or rl[i][k] in (None, ""):
                            rl[i][k] = v

# Check accepted ticket funnel in merged_tickets
accepted_tickets = [m for m in merged_tickets.values() if m.get("chosen_quote") or m.get("quote_id") or m.get("order_id") or m.get("placed") is True or m.get("event") in ("combo_fill", "accept_fill", "accept_fill_reconstructed", "combo_placed")]

# Also check which tickets specifically have a quote record (chosen_quote or quote_id or quote)
tickets_with_quote_obj = [m for m in merged_tickets.values() if isinstance(m.get("chosen_quote"), dict) or m.get("quote_id") or m.get("quote")]

def analyze_funnel(tickets, label):
    all_dates = set()
    f_pre = []
    f_pre_dates = set()
    pre_reasons = Counter()
    f_olpg = []
    f_olpg_dates = set()
    f_ba = []
    f_ba_dates = set()
    f_ts = []
    f_ts_dates = set()
    f_60s = []
    f_60s_dates = set()
    oldest_ages = []
    oldest_ages_source = Counter()
    n_unknown_pre = 0
    n_no_leg_ts = 0
    n_age_field_only = 0
    n_missing_ba = 0
    n_same_game = 0
    n_future_leg_ts = 0
    n_le_60 = 0
    n_gt_60 = 0
    n_no_quote_ts = 0

    for m in tickets:
        qts, qts_src = get_ticket_quote_ts(m)
        dt_str = ts_to_pt_date(qts) if qts else (str(m.get("slate_date"))[:10] if m.get("slate_date") else None)
        if dt_str:
            all_dates.add(dt_str)
        legs = m.get("legs")
        is_pre, pre_r = is_pregame_ticket(m, legs, qts)
        pre_reasons[pre_r] += 1
        if is_pre is not True:
            if is_pre is None:
                n_unknown_pre += 1
            continue
        f_pre.append(m)
        if dt_str: f_pre_dates.add(dt_str)

        # One leg per game
        gks = [get_leg_game_key(lg) for lg in legs if isinstance(lg, dict)]
        if not gks or any(g is None for g in gks) or len(gks) != len(set(gks)):
            n_same_game += 1
            continue
        f_olpg.append(m)
        if dt_str: f_olpg_dates.add(dt_str)

        # Bid AND ask for every leg
        if not all(has_leg_bid_ask(lg) for lg in legs if isinstance(lg, dict)):
            n_missing_ba += 1
            continue
        f_ba.append(m)
        if dt_str: f_ba_dates.add(dt_str)

        # Timestamp check for every leg
        if qts is None:
            n_no_quote_ts += 1
            continue
        leg_ages = []
        ok_ts = True
        used_srcs = set()
        saw_age_field = False
        for lg in legs:
            if not isinstance(lg, dict):
                continue
            lts, lsrc = get_leg_price_ts(lg, m)
            if lts is None:
                ok_ts = False
                break
            if isinstance(lts, str) and lts.startswith("AGE:"):
                try:
                    age_v = float(lts.split(":", 1)[1])
                    leg_ages.append(age_v)
                    saw_age_field = True
                    used_srcs.add(lsrc)
                except Exception:
                    ok_ts = False
                    break
            else:
                age_v = qts - lts
                leg_ages.append(age_v)
                used_srcs.add(lsrc)
        if not ok_ts or not leg_ages:
            n_no_leg_ts += 1
            continue
        f_ts.append(m)
        if dt_str: f_ts_dates.add(dt_str)
        if saw_age_field:
            n_age_field_only += 1
        oldest = max(leg_ages)
        newest_or_min = min(leg_ages)
        oldest_ages.append(oldest)
        for s in used_srcs:
            oldest_ages_source[s] += 1
        if newest_or_min < 0:
            n_future_leg_ts += 1
        # Usable: 0 <= age <= 60s for EVERY leg
        if all(0.0 <= a <= 60.0 for a in leg_ages):
            n_le_60 += 1
            f_60s.append(m)
            if dt_str: f_60s_dates.add(dt_str)
        elif oldest > 60.0:
            n_gt_60 += 1

    # Also compute oldest leg age on ALL tickets with leg ts (regardless of pregame/olpg)
    all_with_ts_ages = []
    all_with_ts_dates = set()
    for m in tickets:
        qts, _ = get_ticket_quote_ts(m)
        legs = m.get("legs")
        if qts is None or not isinstance(legs, list) or not legs:
            continue
        ages = []
        ok = True
        for lg in legs:
            if not isinstance(lg, dict): continue
            lts, _ = get_leg_price_ts(lg, m)
            if lts is None: ok = False; break
            if isinstance(lts, str) and lts.startswith("AGE:"):
                ages.append(float(lts.split(":", 1)[1]))
            else:
                ages.append(qts - lts)
        if ok and ages:
            all_with_ts_ages.append(max(ages))
            all_with_ts_dates.add(ts_to_pt_date(qts))

    def dsum(ds):
        if not ds: return {"n_dates": 0, "first": None, "last": None}
        sd = sorted(ds)
        return {"n_dates": len(sd), "first": sd[0], "last": sd[-1]}

    return {
        "label": label,
        "total": len(tickets),
        "total_dates": dsum(all_dates),
        "pregame_reasons": dict(pre_reasons),
        "after_pregame": {"n": len(f_pre), **dsum(f_pre_dates)},
        "after_one_leg_per_game": {"n": len(f_olpg), **dsum(f_olpg_dates)},
        "after_every_leg_bid_ask": {"n": len(f_ba), **dsum(f_ba_dates)},
        "after_every_leg_has_ts": {"n": len(f_ts), **dsum(f_ts_dates)},
        "after_0_to_60s": {"n": len(f_60s), **dsum(f_60s_dates)},
        "drops": {
            "unknown_pregame": n_unknown_pre,
            "same_game_dup": n_same_game,
            "missing_bid_or_ask": n_missing_ba,
            "no_quote_ts": n_no_quote_ts,
            "no_leg_ts": n_no_leg_ts,
            "leg_ts_after_quote": n_future_leg_ts,
            "oldest_gt_60s": n_gt_60,
        },
        "oldest_age_s_pre_olpg_ba_ts": {
            "n": len(oldest_ages),
            "median": round(pctile(oldest_ages, 50), 2) if oldest_ages else None,
            "p90": round(pctile(oldest_ages, 90), 2) if oldest_ages else None,
            "min": round(min(oldest_ages), 2) if oldest_ages else None,
            "max": round(max(oldest_ages), 2) if oldest_ages else None,
            "n_gt_60s": sum(1 for a in oldest_ages if a > 60),
            "n_lt_0s": sum(1 for a in oldest_ages if a < 0),
            "sources": dict(oldest_ages_source),
            "n_used_age_field": n_age_field_only,
        },
        "oldest_age_s_all_with_ts": {
            "n": len(all_with_ts_ages),
            "dates": dsum(all_with_ts_dates),
            "median": round(pctile(all_with_ts_ages, 50), 2) if all_with_ts_ages else None,
            "p90": round(pctile(all_with_ts_ages, 90), 2) if all_with_ts_ages else None,
            "min": round(min(all_with_ts_ages), 2) if all_with_ts_ages else None,
            "max": round(max(all_with_ts_ages), 2) if all_with_ts_ages else None,
            "n_gt_60s": sum(1 for a in all_with_ts_ages if a > 60),
            "n_lt_0s": sum(1 for a in all_with_ts_ages if a < 0),
        }
    }

# ==============================================================================
# PART B: live_snipe/combos_*.jsonl (early Oct 21 - Nov 2)
# ==============================================================================
ls_files = sorted(glob.glob("/workspace/master-betting/data/live_snipe/combos_*.jsonl"))
ls_stats = {"files": len(ls_files), "dates": set(), "rows_total": 0, "by_stage": Counter(), "distinct_rfqs": set(), "distinct_quotes": set(), "quotes_with_leg_bid_ask": 0, "quotes_with_leg_ts": 0}
for p in ls_files:
    rows = [json.loads(l) for l in open(p) if l.strip()]
    ls_stats["rows_total"] += len(rows)
    for r in rows:
        st = str(r.get("stage"))
        ls_stats["by_stage"][st] += 1
        t = parse_ts(r.get("ts"))
        if t:
            ls_stats["dates"].add(ts_to_pt_date(t))
        rq = r.get("rfq") or r.get("rfq_id")
        if isinstance(rq, str):
            ls_stats["distinct_rfqs"].add(rq)
        q = r.get("quote")
        if isinstance(q, dict) and q.get("id"):
            ls_stats["distinct_quotes"].add(q["id"])
        elif isinstance(q, str):
            ls_stats["distinct_quotes"].add(q)
        elif r.get("quote_id"):
            ls_stats["distinct_quotes"].add(r["quote_id"])
        legs = r.get("legs")
        if isinstance(legs, list) and legs and isinstance(legs[0], dict):
            if all(has_leg_bid_ask(lg) for lg in legs if isinstance(lg, dict)):
                ls_stats["quotes_with_leg_bid_ask"] += 1
            if all(get_leg_price_ts(lg)[0] is not None for lg in legs if isinstance(lg, dict)):
                ls_stats["quotes_with_leg_ts"] += 1

# Also check how many rfqs in live_snipe got filled vs never filled
ls_rfq_filled = set()
ls_rfq_any_quote = set()
for p in ls_files:
    for l in open(p):
        if not l.strip(): continue
        r = json.loads(l)
        rq = r.get("rfq") or r.get("rfq_id")
        if not isinstance(rq, str): continue
        if r.get("stage") in ("filled", "fill") or r.get("order_id") or r.get("placed") is True:
            ls_rfq_filled.add(rq)
        if r.get("stage") in ("quote", "quote_only", "quote_refresh", "accept_sent", "filled", "fill") or r.get("quote") or r.get("quote_id"):
            ls_rfq_any_quote.add(rq)

# ==============================================================================
# PART C: Check PREBET_RECEIPTS.jsonl + CLI refusals
# ==============================================================================
pb_path = "/workspace/master-betting/research/preflight/receipts/PREBET_RECEIPTS.jsonl"
pb_n = 0
pb_dates = set()
pb_verdicts = Counter()
if os.path.exists(pb_path):
    for l in open(pb_path):
        if not l.strip(): continue
        pb_n += 1
        r = json.loads(l)
        pb_verdicts[str(r.get("verdict") or r.get("decision") or r.get("status") or r.get("allowed"))] += 1
        t = parse_ts(r.get("ts_utc") or r.get("ts_pt") or r.get("ts"))
        if t: pb_dates.add(ts_to_pt_date(t))

# Output JSON artifact
out = {
    "meta": {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "counts_only": True,
        "markups_computed": False,
        "floors_tested": False,
        "results_opened": False,
        "protected_dbs_touched": False,
        "kalshi_api_calls": 0,
        "credits_spent": 0,
    },
    "real_kalshi_combos_merged": {
        "n_distinct_tickets": len(merged_tickets),
        "n_accepted_tickets": len(accepted_tickets),
        "n_tickets_with_quote_obj": len(tickets_with_quote_obj),
        "quote_arrays_in_rc": {
            k: {"tickets": v["tickets"], "quotes": v["quotes"], "n_dates": len(v["dates"]), "dates": sorted(v["dates"]), "tags": v["tags"][:20]}
            for k, v in rc_quote_arrays.items()
        },
        "funnel_accepted_tickets": analyze_funnel(accepted_tickets, "accepted_tickets_merged_rc_plus_rb"),
        "funnel_tickets_with_quote_obj": analyze_funnel(tickets_with_quote_obj, "tickets_with_quote_obj"),
    },
    "real_bets_extra": {
        "n_files": len(rb_files),
        "n_rfq_declined_files": len(rb_extra_declined),
        "rfq_declined_files": [
            {"file": bn, "rfq": d.get("rfq"), "rfq_at_pt": d.get("rfq_at_pt"), "quotes_seen": d.get("quotes_seen"), "n_legs": d.get("n_legs"), "reason": d.get("reason")}
            for bn, d in rb_extra_declined
        ],
        "rfq_attempts": {"tickets": rb_rfq_attempts_tickets, "quotes": rb_rfq_attempts_quotes_count, "n_dates": len(rb_rfq_attempts_dates), "dates": sorted(rb_rfq_attempts_dates)},
        "skipped_quotes": {"tickets": rb_skipped_quotes_tickets, "quotes": rb_skipped_quotes_count, "n_dates": len(rb_skipped_quotes_dates), "dates": sorted(rb_skipped_quotes_dates)},
        "all_quotes_or_quotes": {"tickets": rb_all_quotes_tickets, "quotes": rb_all_quotes_count, "n_dates": len(rb_all_quotes_dates), "dates": sorted(rb_all_quotes_dates)},
        "tickets_in_rb_only_with_quote_or_rfq": len(rb_only_in_rb),
        "tickets_in_rb_only_sample": [bn for bn, _ in rb_only_in_rb[:15]],
    },
    "live_snipe_oct21_nov02": {
        "files": ls_stats["files"],
        "rows_total": ls_stats["rows_total"],
        "by_stage": dict(ls_stats["by_stage"]),
        "n_dates": len(ls_stats["dates"]),
        "first_date": min(ls_stats["dates"]) if ls_stats["dates"] else None,
        "last_date": max(ls_stats["dates"]) if ls_stats["dates"] else None,
        "dates": sorted(ls_stats["dates"]),
        "distinct_rfqs": len(ls_stats["distinct_rfqs"]),
        "distinct_rfqs_with_any_quote": len(ls_rfq_any_quote),
        "distinct_rfqs_filled": len(ls_rfq_filled),
        "distinct_rfqs_unfilled_with_quote": len(ls_rfq_any_quote - ls_rfq_filled),
        "distinct_quotes": len(ls_stats["distinct_quotes"]),
        "rows_with_leg_bid_ask": ls_stats["quotes_with_leg_bid_ask"],
        "rows_with_leg_ts": ls_stats["quotes_with_leg_ts"],
    },
    "prebet_receipts": {
        "n_rows": pb_n,
        "verdicts": dict(pb_verdicts),
        "n_dates": len(pb_dates),
        "first_date": min(pb_dates) if pb_dates else None,
        "last_date": max(pb_dates) if pb_dates else None,
    },
}

out_path = "/workspace/master-betting/research/doc06_counts/doc06_counts_2026-12-26.json"
with open(out_path, "w") as f:
    json.dump(out, f, indent=2)

print(json.dumps(out, indent=2))
