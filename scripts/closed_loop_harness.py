#!/usr/bin/env python3
"""closed_loop_harness.py - deterministic, zero-token closed-loop model-improvement harness.

Stages
  1. Hit & miss causal attribution from data/real_kalshi_combos.jsonl -> research/closed_loop/attribution_latest.json
  2. Failure-to-hypothesis compiler -> dedup specs vs research/freebuff_runs/queue (queue via queue_lock only when not --dry-run)
  3. Unwired upgrade & promotion ledger from research/freebuff_runs/MASTER_FINDINGS.md -> state.json + PROMOTION_LEDGER.md
  4. Hard loop health & stall checks -> compact JSON summary

Usage
  python3 scripts/closed_loop_harness.py --mode status
  python3 scripts/closed_loop_harness.py --mode run --dry-run
  python3 scripts/closed_loop_harness.py --mode run            # also queues up to 2 LOOP-NNN specs
  python3 scripts/closed_loop_harness.py --mode run --set-stage FBQ-416=SHADOW_PAPER --stage-note "..."

Safety: reads only JSONL/MD/JSON text files. Never opens any SQLite DB, recorder, port, or order API.
Never touches live betting scripts. Promotion stages only move by explicit --set-stage
(except later independent KILL/overlap audits, which retire an item).
"""
import argparse, collections, datetime as dt, fcntl, json, math, os, re, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COMBOS = os.path.join(ROOT, "data", "real_kalshi_combos.jsonl")
FINDINGS = os.path.join(ROOT, "research", "freebuff_runs", "MASTER_FINDINGS.md")
QUEUE = os.path.join(ROOT, "research", "freebuff_runs", "queue", "queue.json")
OUT = os.path.join(ROOT, "research", "closed_loop")
AUTOPSY = os.path.join(ROOT, "research", "loss_autopsy", "MISS_PATTERNS.md")
STAGES = ["UNWIRED", "SHADOW_PAPER", "LIVE_DEPLOYED", "RETIRED"]
PT = dt.timezone(dt.timedelta(hours=-8))


def now_pt():
    try:
        from zoneinfo import ZoneInfo
        return dt.datetime.now(ZoneInfo("America/Los_Angeles"))
    except Exception:
        return dt.datetime.now(PT)


def atomic_write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".tmp_")
    with os.fdopen(fd, "w") as f:
        f.write(text)
    os.chmod(tmp, 0o644)
    os.replace(tmp, path)


def load_json(path, default=None):
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return default


# ----------------------------------------------------------------- leg helpers
MON = {m: i for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}
SPORTS = (("KXNCAAMB", "CBB"), ("KXNCAAWB", "WCBB"), ("KXNCAAF", "CFB"), ("KXNBA", "NBA"),
          ("KXNHL", "NHL"), ("KXNFL", "NFL"), ("KXMLB", "MLB"), ("KXWNBA", "WNBA"))
GAME_FAMS = ("moneyline", "spread", "total", "team_total", "1H", "1H_total", "1Q_spread")


def series_of(leg):
    s = leg.get("series")
    if s:
        return s.upper()
    t = leg.get("market_ticker") or leg.get("ticker") or ""
    return t.split("-")[0].upper()


def sport_of(series):
    for p, s in SPORTS:
        if series.startswith(p):
            return s
    return "OTHER"


def family_of(series):
    s = series
    prot = s.endswith("PROT")
    if prot:
        s = s[:-4]
    for p, _ in SPORTS:
        if s.startswith(p):
            s = s[len(p):]
            break
    fam = {"PTS": "points", "REB": "rebounds", "AST": "assists", "3PT": "threes", "PRA": "pts+reb+ast",
           "STL": "steals", "BLK": "blocks", "STOCK": "stl+blk", "2D": "double-double", "GOAL": "goals",
           "GAME": "moneyline", "SPREAD": "spread", "TOTAL": "total", "TEAMTOTAL": "team_total",
           "1H": "1H", "1HTOTAL": "1H_total", "1QSPREAD": "1Q_spread", "TD": "touchdown",
           "RECYDS": "rec_yds", "RSHYDS": "rush_yds", "PASSYDS": "pass_yds", "REC": "receptions"}.get(s, s.lower() or "unknown")
    return fam, prot


def leg_date(ticker):
    m = re.search(r"-(\d{2})([A-Z]{3})(\d{2})", ticker or "")
    if m and m.group(2) in MON:
        return "20%s-%02d-%s" % (m.group(1), MON[m.group(2)], m.group(3))
    return None


def game_of(ticker):
    parts = (ticker or "").split("-")
    return parts[1] if len(parts) > 1 else None


def rung_of(ticker):
    m = re.search(r"-(\d+(?:\.\d+)?)$", ticker or "")
    return float(m.group(1)) if m else None


def ask_band(a):
    if not isinstance(a, (int, float)):
        return "unknown"
    for hi, lab in ((0.60, "<0.60"), (0.75, "0.60-0.75"), (0.85, "0.75-0.85"), (0.90, "0.85-0.90"),
                    (0.95, "0.90-0.95"), (0.98, "0.95-0.98")):
        if a < hi:
            return lab
    return "0.98+"


def mult_tier(m):
    if m is None:
        return "unknown"
    for hi, lab in ((10, "<10x"), (50, "10-50x"), (150, "50-150x"), (400, "150-400x"), (800, "400-800x")):
        if m < hi:
            return lab
    return "800x+"


MISS_RE = re.compile(r"^(.*?):\s*(?:(\d+(?:\.\d+)?)\+\s*)?([A-Za-z0-9+ ]+?)\s+(YES|NO)\b(?:.*?final\s+([^)]*))?", re.I)
FAM_WORDS = [("three", "threes"), ("3p", "threes"), ("point", "points"), ("pts", "points"), ("pts+reb+ast", "pts+reb+ast"),
             ("rebound", "rebounds"), ("assist", "assists"), ("goal", "goals"), ("spread", "spread"), ("total", "total")]


def parse_miss_str(s_):
    """'Yves Missi: 4+ assists NO (result yes, final 4)' -> pseudo leg (misses only, no ticker/ask)."""
    if not isinstance(s_, str):
        return None
    m = MISS_RE.match(s_.strip())
    if not m:
        return {"player": s_[:40], "side": "", "family": "unknown", "final": None}
    stat = m.group(3).strip().lower()
    fam = next((v for k, v in FAM_WORDS if k in stat), stat.replace(" ", "_"))
    return {"player": m.group(1).strip(), "rung": float(m.group(2)) if m.group(2) else None, "family": fam,
            "side": m.group(4).lower(), "final": m.group(5)}


def leg_outcome(leg):
    o = (leg.get("outcome") or "").lower()
    if o in ("hit", "miss", "void", "unfinalized"):
        return o
    res, side = (leg.get("result") or "").lower(), (leg.get("side") or "").lower()
    if res in ("yes", "no") and side in ("yes", "no"):
        return "hit" if res == side else "miss"
    if res == "scalar":
        return "void"
    return "unfinalized"


# ----------------------------------------------------------------- Stage 1
def stage1_attribution():
    rows, bad = [], 0
    with open(COMBOS) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except Exception:
                bad += 1
    meta = {}
    for r in rows:
        t = r.get("ticker")
        if not t:
            continue
        m = meta.setdefault(t, {})
        for k in ("stake", "pnl", "won", "max_payout", "payout", "payout_if_won", "filled_allin_mult",
                  "target_multiple", "multiplier", "slate_date", "tag"):
            if r.get(k) is not None and (k not in m or k in ("won", "pnl")):
                m[k] = r[k]
    grades = {}
    for r in rows:  # later rows supersede earlier grades for the same ticket
        if r.get("row_type") == "leg_grades" and isinstance(r.get("legs"), list):
            grades[r.get("ticker")] = r
    settle_only = {}
    for r in rows:  # settlement-only tickets: missed legs only
        if r.get("event") in ("settlement", "missed_legs_final_regrade") and r.get("ticker") not in grades:
            det = r.get("missed_legs_final") or r.get("missed_legs_detail")
            if isinstance(det, list) and det and isinstance(det[0], dict):
                settle_only[r.get("ticker")] = [dict(d, outcome="miss") for d in det if isinstance(d, dict)]
            elif isinstance(r.get("missed_legs"), list):
                settle_only[r.get("ticker")] = [x for x in (parse_miss_str(s_) for s_ in r["missed_legs"]) if x]

    def tmult(t):
        m = meta.get(t, {})
        for k in ("filled_allin_mult", "target_multiple", "multiplier"):
            if isinstance(m.get(k), (int, float)) and m[k] > 0:
                return float(m[k])
        st = m.get("stake")
        for k in ("max_payout", "payout_if_won"):
            if isinstance(st, (int, float)) and st > 0 and isinstance(m.get(k), (int, float)):
                return m[k] / st
        return None

    tickets, leg_rows = [], []
    for t, g in grades.items():
        m = meta.get(t, {})
        legs = [l for l in g["legs"] if isinstance(l, dict)]
        dates = [d for d in (leg_date(l.get("market_ticker") or l.get("ticker")) for l in legs) if d]
        slate = m.get("slate_date") or (collections.Counter(dates).most_common(1)[0][0] if dates else None)
        won = (g.get("ticket_result") == "yes") if g.get("ticket_result") in ("yes", "no") else bool(m.get("won"))
        miss_games = collections.Counter()
        tl = []
        for l in legs:
            tk = l.get("market_ticker") or l.get("ticker") or ""
            ser = series_of(l)
            fam, prot = family_of(ser)
            ask = l.get("side_ask", l.get("ask"))
            ask = float(ask) if isinstance(ask, (int, float)) else None
            mp = l.get("p_cal", l.get("cal_p", l.get("model_p")))
            if mp is None and isinstance(l.get("placement_p_alt"), dict):
                mp = l["placement_p_alt"].get("hit_prob")
            rec = {"ticket": t, "slate": slate, "leg": tk, "side": (l.get("side") or "").lower(), "series": ser,
                   "sport": sport_of(ser), "family": fam, "protected": prot, "rung": rung_of(tk),
                   "game": game_of(tk), "ask": ask, "model_p": mp if isinstance(mp, (int, float)) else None,
                   "live": bool(l.get("live") or l.get("is_live") or l.get("in_game")), "outcome": leg_outcome(l),
                   "final": l.get("expiration_value"), "mult_tier": mult_tier(tmult(t))}
            tl.append(rec)
            if rec["outcome"] == "miss":
                miss_games[rec["game"]] += 1
        leg_rows.extend(tl)
        tickets.append({"ticket": t, "slate": slate, "won": bool(won), "n_legs": len(legs),
                        "n_miss": sum(1 for x in tl if x["outcome"] == "miss"),
                        "stake": m.get("stake"), "pnl": m.get("pnl"),
                        "max_misses_same_game": max(miss_games.values()) if miss_games else 0})
    for t, det in settle_only.items():
        m = meta.get(t, {})
        for l in det:
            tk = l.get("ticker") or l.get("market_ticker") or ""
            if tk:
                ser = series_of(l)
                fam, prot = family_of(ser)
            else:  # parsed from missed_legs text
                ser, prot = "", False
                fam = l.get("family") or "unknown"
                tk = "%s|%s|%s|%s" % (m.get("slate_date"), l.get("player"), fam, l.get("rung"))
            ask = l.get("side_ask")
            sp = sport_of(ser) if ser else ("NBA" if "KXMVENBA" in t else "OTHER")
            leg_rows.append({"ticket": t, "slate": m.get("slate_date") or leg_date(tk), "leg": tk,
                             "side": (l.get("side") or "").lower(), "series": ser, "sport": sport_of(ser),
                             "family": fam, "protected": prot, "rung": rung_of(tk), "game": game_of(tk),
                             "ask": float(ask) if isinstance(ask, (int, float)) else None,
                             "model_p": l.get("cal_p", l.get("model_p")), "live": False, "outcome": "miss",
                             "final": l.get("expiration_value"), "mult_tier": mult_tier(tmult(t)),
                             "misses_only_source": True})

    graded = [x for x in leg_rows if x["outcome"] in ("hit", "miss")]
    distinct = {}
    for x in graded:  # a leg reused across tickets counts once (misses-only rows never override graded)
        k = (x["leg"], x["side"])
        if k not in distinct or (distinct[k].get("misses_only_source") and not x.get("misses_only_source")):
            prev = distinct.get(k, {})
            distinct[k] = dict(x, tickets_used=prev.get("tickets_used", 0), tickets_killed=prev.get("tickets_killed", 0))
        d = distinct[k]
        d["tickets_used"] += 1
        d["tickets_killed"] += x["outcome"] == "miss"
    dl = list(distinct.values())

    def agg(items, keyfn):
        out = collections.defaultdict(lambda: {"n": 0, "hit": 0, "ask_sum": 0.0, "ask_n": 0, "model_sum": 0.0, "model_n": 0})
        for x in items:
            a = out[keyfn(x)]
            a["n"] += 1
            a["hit"] += x["outcome"] == "hit"
            if isinstance(x.get("ask"), (int, float)):
                a["ask_sum"] += x["ask"]; a["ask_n"] += 1
            if isinstance(x.get("model_p"), (int, float)):
                a["model_sum"] += x["model_p"]; a["model_n"] += 1
        res = {}
        for k, a in out.items():
            hr = a["hit"] / a["n"] if a["n"] else None
            ask = a["ask_sum"] / a["ask_n"] if a["ask_n"] else None
            res[str(k)] = {"n": a["n"], "hits": a["hit"], "misses": a["n"] - a["hit"],
                           "hit_rate": round(hr, 4) if hr is not None else None,
                           "mean_ask": round(ask, 4) if ask is not None else None,
                           "hit_minus_ask_pp": round(100 * (hr - ask), 2) if (hr is not None and ask is not None) else None,
                           "mean_model_p": round(a["model_sum"] / a["model_n"], 4) if a["model_n"] else None}
        return dict(sorted(res.items(), key=lambda kv: -kv[1]["misses"]))

    by_family_side = agg(dl, lambda x: "%s|%s|%s%s" % (x["sport"], x["family"], x["side"].upper(), "|PROT" if x["protected"] else ""))
    tl_graded = [x for x in leg_rows if x["outcome"] in ("hit", "miss") and not x.get("misses_only_source")]

    def rb(x):
        if x["family"] in GAME_FAMS:
            return "game_market|" + x["side"].upper()
        r = x["rung"]
        return ("rung<=2|" if (r is not None and r <= 2) else "rung>=3|") + x["side"].upper()

    missed = [d for d in dl if d["outcome"] == "miss"]
    poison = sorted(missed, key=lambda d: (-d["tickets_killed"], d["leg"]))[:25]
    poison_out = [{"leg": d["leg"], "side": d["side"], "slate": d["slate"], "family": "%s|%s" % (d["sport"], d["family"]),
                   "protected": d["protected"], "ask": d["ask"], "final": d["final"],
                   "tickets_used": d["tickets_used"], "tickets_killed": d["tickets_killed"]} for d in poison]

    slates = collections.defaultdict(lambda: {"tickets": 0, "tickets_won": 0, "stake": 0.0, "pnl": 0.0})
    for t in tickets:
        s = slates[t["slate"] or "unknown"]
        s["tickets"] += 1; s["tickets_won"] += t["won"]
        s["stake"] += t["stake"] or 0; s["pnl"] += t["pnl"] or 0
    # settlement-only tickets (no leg_grades yet, e.g. tonight) -> ticket counts + misses only
    so_tickets = collections.defaultdict(set)
    for x in leg_rows:
        if x.get("misses_only_source"):
            so_tickets[x["slate"] or "unknown"].add(x["ticket"])
    for sl_, ts_ in so_tickets.items():
        slates[sl_]["tickets"] += len(ts_)
        slates[sl_]["settlement_only_tickets"] = len(ts_)
    dl_by_slate = collections.defaultdict(list)
    for d in dl:
        dl_by_slate[d["slate"] or "unknown"].append(d)
    slate_out = {}
    for s, v in slates.items():
        legs = dl_by_slate.get(s, [])
        hits = [d for d in legs if d["outcome"] == "hit"]
        lp = sum(math.log(d["ask"]) for d in hits if isinstance(d["ask"], (int, float)) and 0 < d["ask"] < 1)
        slate_out[s] = dict(v, distinct_legs=len(legs), distinct_hits=len(hits), misses_only=bool(v.get("settlement_only_tickets")) and not hits,
                            distinct_leg_hit_rate=round(len(hits) / len(legs), 4) if legs else None,
                            winning_legs_multiplier_if_all_combined=round(math.exp(-lp), 1) if hits else None,
                            stake=round(v["stake"], 2), pnl=round(v["pnl"], 2))
    slate_out = dict(sorted(slate_out.items()))

    lost = [t for t in tickets if not t["won"] and t["n_miss"] > 0]
    clustered = sum(1 for t in lost if t["max_misses_same_game"] >= 2)
    reuse = collections.Counter(d["tickets_used"] for d in dl)

    losing_tickets_by_game = collections.defaultdict(set)
    for x in leg_rows:
        if x["outcome"] == "miss":
            losing_tickets_by_game[(x["slate"], x["game"])].add(x["ticket"])
    causes, cause_kills = collections.Counter(), collections.Counter()
    for d in missed:
        tags = []
        if d["protected"] and d["side"] == "yes":
            tags.append("protected_YES_prop")
        if d["live"]:
            tags.append("live_in_game_leg")
        if isinstance(d["ask"], (int, float)) and d["ask"] < 0.75:
            tags.append("low_ask_leg_lt_0.75")
        if d["side"] == "no" and d["family"] in ("points", "threes", "rebounds", "assists", "pts+reb+ast", "goals"):
            tags.append("NO_on_player_stat")
        if d["side"] == "yes" and d["family"] == "threes" and d["rung"] is not None and d["rung"] <= 2:
            tags.append("YES_low_volume_threes_1to2")
        if d["side"] == "yes" and d["family"] == "points" and d["rung"] is not None and d["rung"] >= 25:
            tags.append("YES_high_points_rung_25plus")
        if d["family"] in ("1Q_spread", "1H", "1H_total"):
            tags.append("period_market_1Q_1H")
        if d["family"] in ("moneyline", "spread"):
            tags.append("side_or_spread_leg")
        if len(losing_tickets_by_game[(d["slate"], d["game"])]) >= 3:
            tags.append("game_script_killed_3plus_tickets")
        if d["tickets_used"] >= 3:
            tags.append("reused_leg_3plus_tickets")
        if isinstance(d["model_p"], (int, float)) and isinstance(d["ask"], (int, float)) and d["model_p"] - d["ask"] > 0.03:
            tags.append("model_above_ask_3pp")
        if not tags:
            tags.append("plain_variance_miss")
        for tg in tags:
            causes[tg] += 1
            cause_kills[tg] += d["tickets_killed"]
    cause_rank = [{"cause": c, "distinct_missed_legs": n, "ticket_kills": cause_kills[c]}
                  for c, n in sorted(causes.items(), key=lambda kv: (-cause_kills[kv[0]], kv[0]))]

    graded_times = [r.get("graded_at") for r in rows if isinstance(r.get("graded_at"), str)]
    return {
        "generated_pt": now_pt().isoformat(timespec="seconds"),
        "source": os.path.relpath(COMBOS, ROOT), "rows_read": len(rows), "bad_rows": bad,
        "tickets_with_leg_grades": len(tickets), "settlement_only_tickets_misses_only": len(settle_only),
        "tickets_won": sum(t["won"] for t in tickets), "tickets_lost": sum(not t["won"] for t in tickets),
        "ticket_legs_graded": len(tl_graded),
        "ticket_leg_hit_rate": round(sum(x["outcome"] == "hit" for x in tl_graded) / len(tl_graded), 4) if tl_graded else None,
        "distinct_legs_graded": len(dl),
        "distinct_leg_hit_rate": round(sum(d["outcome"] == "hit" for d in dl) / len(dl), 4) if dl else None,
        "latest_slate": max((s for s in slate_out if re.match(r"\d{4}-", s)), default=None),
        "latest_graded_at": max(graded_times) if graded_times else None,
        "by_family_side": by_family_side,
        "by_side": agg(dl, lambda x: x["side"].upper()),
        "by_sport": agg(dl, lambda x: x["sport"]),
        "by_ask_band": agg(dl, lambda x: ask_band(x["ask"])),
        "by_live": agg(dl, lambda x: "live" if x["live"] else "pregame"),
        "by_protected": agg(dl, lambda x: ("PROT|" if x["protected"] else "STD|") + x["side"].upper()),
        "by_rung_side": agg(dl, rb),
        "by_multiplier_tier_ticket_legs": agg(tl_graded, lambda x: x["mult_tier"]),
        "bust_causes_ranked_by_ticket_kills": cause_rank,
        "poison_legs_top25": poison_out,
        "leg_reuse_distribution_distinct": {str(k): v for k, v in sorted(reuse.items())},
        "missed_legs_reused_3plus_tickets": sum(1 for d in missed if d["tickets_used"] >= 3),
        "lost_tickets_with_2plus_misses_same_game": clustered, "lost_tickets_with_misses": len(lost),
        "by_slate": slate_out,
        "loss_autopsy_file": os.path.relpath(AUTOPSY, ROOT) if os.path.exists(AUTOPSY) else None,
    }


# ----------------------------------------------------------------- Stage 2
PATTERNS = {
    "protected_YES_prop": (["prot", "protected"], "Protected-pick YES prop calibration & floor gate",
        "Protected YES props may hit below their ask; test a calibrated floor / exclusion gate on full-season walk-forward folds."),
    "live_in_game_leg": (["live", "in-game", "ingame", "in_game"], "Live in-game leg residual calibration & veto",
        "Live legs entered in-game may be miscalibrated vs pregame; test live-state residual model or veto."),
    "low_ask_leg_lt_0.75": (["low-ask", "low ask", "ask < 0.75", "sub-0.75", "ask<0.75"], "Low-ask (<0.75) leg exclusion gate",
        "Legs priced under 0.75 carry disproportionate bust risk in parlays; test exclusion / alt-rung replacement."),
    "NO_on_player_stat": (["no on low", "active-rotation no", "flip", "lowered yes", "yes alt", "no rungs", "no_orig"],
        "NO-on-player-stat -> lowered YES alt rung flip",
        "NO legs on low/mid player-stat rungs bust on the line; test flipping to lowered YES alt rungs."),
    "YES_low_volume_threes_1to2": (["1+ three", "1+ 3", "threes", "3pt", "3pm"], "Low-volume threes (1+/2+) YES bust model",
        "YES 1+/2+ threes legs bust on zero-make games; test zero-inflated / minutes-conditioned tails."),
    "YES_high_points_rung_25plus": (["high rung", "high-rung", "star point", "30+", "ceiling"], "High star-points rung ceiling risk",
        "High points rungs (25+/30+) on stars are fragile; test lowered alt rungs / ceiling filters."),
    "period_market_1Q_1H": (["1q", "first quarter", "1h", "first half", "period"], "Period (1Q/1H) market variance filter",
        "Quarter/half markets are high variance; test exclusion from multi-leg tickets."),
    "side_or_spread_leg": (["spread", "margin", "moneyline"], "Spread/margin/moneyline leg cushion calibration",
        "Side and spread legs (incl. margin NOs) can flip late; test cushion-based alt spreads."),
    "game_script_killed_3plus_tickets": (["game-script", "game script", "correlat", "partition", "poison", "disjoint"],
        "Game-script correlated leg clustering across tickets",
        "One game script kills many tickets; test disjoint game-script partitioning."),
    "reused_leg_3plus_tickets": (["reuse", "repeat", "no-repeat"], "Non-lock leg reuse cap across tickets",
        "A non-lock leg repeated across many tickets multiplies one miss; test reuse caps."),
    "model_above_ask_3pp": (["overconfiden", "shrink", "calibrat"], "Model-above-ask overconfidence shrink",
        "Legs where model exceeds ask by 3pp+ may be overconfident; test shrinkage."),
}


def queue_text_index(q):
    idx = []
    for it in q.get("items", []):
        txt = " ".join(str(it.get(k, "")) for k in ("id", "title", "domain", "prompt_file")).lower()
        pf = it.get("prompt_file")
        if pf:
            try:
                with open(os.path.join(ROOT, pf)) as f:
                    txt += " " + " ".join(f.read().lower().split("\n")[:15])
            except Exception:
                pass
        idx.append((it.get("id"), it.get("status"), txt))
    return idx


def stage2_compile(att, dry_run, max_new=2):
    q = load_json(QUEUE, {"items": []})
    idx = queue_text_index(q)
    known = {str(i) for i, _, _ in idx}
    qdir = os.path.dirname(QUEUE)
    for dp, _, fns in os.walk(qdir):
        for fn in fns:
            m = re.search(r"((?:FBQ|SLQ|GH|XRES|EXT|ESS|PPA|LOOP)-\d+)", fn)
            if fn.endswith(".txt") and m and m.group(1) not in known:
                try:
                    txt = fn.lower() + " " + " ".join(open(os.path.join(dp, fn)).read().lower().split("\n")[:15])
                except Exception:
                    continue
                idx.append((m.group(1), "spec_file_on_disk", txt))
                known.add(m.group(1))
    proposals, covered = [], []
    for c in att["bust_causes_ranked_by_ticket_kills"]:
        cause = c["cause"]
        if cause not in PATTERNS or c["distinct_missed_legs"] < 5:
            continue
        kws, title, hyp = PATTERNS[cause]
        hits = sorted({str(i) for i, st, txt in idx if any(k in txt for k in kws)})
        entry = {"cause": cause, "distinct_missed_legs": c["distinct_missed_legs"], "ticket_kills": c["ticket_kills"],
                 "title": title, "hypothesis": hyp}
        if hits:
            entry["covered_by"] = hits[:8]
            covered.append(entry)
        else:
            proposals.append(entry)
    proposals = proposals[:max_new]
    queued = enqueue(proposals) if (proposals and not dry_run) else []
    return {"dry_run": dry_run, "covered_patterns": covered, "uncovered_proposals": proposals,
            "queued_now": queued, "max_new_per_run": max_new}


def enqueue(proposals):
    sys.path.insert(0, os.path.join(ROOT, "research", "freebuff_runs"))
    import queue_lock  # canonical lock helper (fcntl on .queue.lock + .claim.lock)
    added = []
    with queue_lock.locked() as q:
        ids = [str(it.get("id", "")) for it in q.get("items", [])]
        nums = [int(m.group(1)) for i in ids for m in [re.match(r"LOOP-(\d+)$", i)] if m]
        n = max(nums) if nums else 0
        existing = {it.get("domain") for it in q.get("items", [])}
        stamp = now_pt().isoformat(timespec="seconds")
        for p in proposals:
            dom = "closed_loop_" + p["cause"]
            if dom in existing:
                continue
            n += 1
            lid = "LOOP-%03d" % n
            slug = re.sub(r"[^a-z0-9]+", "_", p["title"].lower()).strip("_")[:60]
            pf = "research/freebuff_runs/queue/%s_%s.txt" % (lid, slug)
            body = ("STUDY: %s - %s\nPRIORITY: 1 (auto-queued by scripts/closed_loop_harness.py)\n"
                    "SOURCE CAUSE: %s (distinct missed legs=%d, ticket kills=%d in data/real_kalshi_combos.jsonl)\n\n"
                    "HYPOTHESIS:\n%s\n\nMANDATORY EVALUATION PROTOCOL:\n"
                    "- Full multi-season walk-forward folds (2023-24, 2024-25, 2025-26, 2026-27 YTD); short windows only as a secondary sanity check.\n"
                    "- Game+date clustered bootstrap, BH/Holm multiplicity control, real Kalshi fill/fee net ROI on the F3 panel.\n"
                    "- Local Python/NumPy/DuckDB only; zero live wiring; no bets/APIs/secrets; no git push.\n"
                    "- Report per-leg hit rate vs ask for affected legs, ticket hit-rate impact on replayed real ticket leg pools, and verdict EDGE / DEPLOYABLE_FIX.\n"
                    % (lid, p["title"], p["cause"], p["distinct_missed_legs"], p["ticket_kills"], p["hypothesis"]))
            atomic_write(os.path.join(ROOT, pf), body)
            q["items"].append({"id": lid, "priority": 1, "status": "queued", "pillar": "closed_loop", "domain": dom,
                               "title": p["title"], "prompt_file": pf, "authored_by": "closed_loop_harness",
                               "created_pt": stamp, "source": "closed_loop_harness stage 2"})
            added.append(lid)
        if added:
            queue_lock.save(q)
    return added


# ----------------------------------------------------------------- Stage 3
ID_RE = re.compile(r"^(FBQ|SLQ|GH|XRES|EXT|ESS|PPA|MR|LOOP|COS|SL)-\d+", re.I)


# CoS-070: a finding stamped RETRACTED or SMOKE-ONLY (any case; **bold**, [brackets], hyphen/space/
# underscore variants) is not a verified promotion candidate, even if its verdict text still says
# EDGE=True / DEPLOYABLE_FIX=True. Only the section header and its own verdict lines are checked, so a
# study that merely discusses another study's retraction/smoke run is not affected.
INVALID_STAMP_RE = re.compile(r"\bRETRACTED\b|\bSMOKE[\s_-]*ONLY\b", re.I)
_ANY_ID_RE = re.compile(r"\b(?:FBQ|SLQ|GH|XRES|EXT|ESS|PPA|MR|LOOP|COS|SL)-\d+\b", re.I)


def invalid_stamp(sid, header, body_lines):
    """Return 'RETRACTED' / 'SMOKE-ONLY' if this finding's header or own verdict lines carry that stamp."""
    for l in [header] + [b for b in body_lines[1:] if re.search(r"verdict", b, re.I)]:
        m = INVALID_STAMP_RE.search(l)
        if not m:
            continue
        ids = {x.upper() for x in _ANY_ID_RE.findall(l)}
        if l is not header and ids and sid not in ids:
            continue  # verdict line about a different study
        return "RETRACTED" if m.group(0).upper() == "RETRACTED" else "SMOKE-ONLY"
    return None


def parse_findings():
    with open(FINDINGS) as f:
        L = f.read().split("\n")
    bare = re.compile(r"^(FBQ|SLQ|GH|XRES|EXT|ESS|PPA|MR|LOOP)-\d+\b.{0,40}?(VERDICT|verified|summary)", re.I)
    hdr = [(i, l) for i, l in enumerate(L) if re.match(r"#{1,3} ", l) or bare.match(l)]
    found = collections.OrderedDict()
    invalidated = set()
    for j, (i, h) in enumerate(hdr):
        end = hdr[j + 1][0] if j + 1 < len(hdr) else len(L)
        body_lines = L[i:end]
        hs = h.lstrip("# ").strip()
        m = ID_RE.match(hs)
        sid = m.group(0).upper() if m else hs[:40]
        # verdict flags: prefer explicit verdict lines; ignore lines that name a different study id
        cand = [l for l in body_lines if re.search(r"verdict", l, re.I)] or body_lines
        d = e = False
        for l in cand:
            m0 = re.match(r"\W*((?:FBQ|SLQ|GH|XRES|EXT)-\d+)", l, re.I)
            ids = {m0.group(1).upper()} if m0 else set()
            if ids and sid not in ids:
                continue
            d |= bool(re.search(r"DEPLOYABLE_FIX\s*=\s*True", l))
            e |= bool(re.search(r"\bEDGE\s*=\s*True", l))
        if not (d or e):
            continue
        if invalid_stamp(sid, h, body_lines):
            invalidated.add(sid)  # CoS-070: retracted / smoke-only -> not a promotion candidate
            continue
        body = "\n".join(body_lines).lower()
        rec = found.setdefault(sid, {"id": sid, "title": re.sub(r"\s+", " ", hs)[:140], "deployable_fix": False,
                                     "edge": False, "zero_live_wiring_noted": False, "findings_lines": []})
        rec["deployable_fix"] |= d
        rec["edge"] |= e
        rec["zero_live_wiring_noted"] |= "zero live wiring" in body or "0 live wiring" in body
        rec["findings_lines"].append(i + 1)
    for sid in invalidated:
        found.pop(sid, None)  # another section of the same id stamped it retracted / smoke-only
    return found


def audit_overrides():
    """Later independent audits (e.g. MR-77) that KILL or mark overlap."""
    ov = {}
    base = os.path.join(ROOT, "research", "model_researcher")
    for dp, _, fns in os.walk(base):
        for fn in fns:
            if fn != "REPORT.md":
                continue
            p = os.path.join(dp, fn)
            try:
                txt = open(p).read()
            except Exception:
                continue
            for line in txt.split("\n"):
                if not line.startswith("|"):
                    continue
                m = re.search(r"\*\*((?:FBQ|SLQ|GH|XRES)-\d+)", line)
                v = re.search(r"\*\*\x60?(KILL|OVERLAPS[_A-Z0-9]*|RETIRE)\x60?\*\*", line)
                if m and v:
                    ov[m.group(1)] = {"verdict": v.group(1), "source": os.path.relpath(p, ROOT)}
    return ov


def wired_in_scripts(ids):
    hits = collections.defaultdict(list)
    pats = {i: re.compile(re.escape(i).replace("\\-", "[-_]?"), re.I) for i in ids}
    for dp, dns, fns in os.walk(os.path.join(ROOT, "scripts")):
        dns[:] = [d for d in dns if d != "__pycache__"]
        for fn in fns:
            if not fn.endswith((".py", ".sh")) or fn == "closed_loop_harness.py":
                continue
            p = os.path.join(dp, fn)
            try:
                if os.path.getsize(p) > 5_000_000:
                    continue
                txt = open(p, errors="ignore").read()
            except Exception:
                continue
            for i, pt in pats.items():
                if pt.search(txt):
                    hits[i].append(os.path.relpath(p, ROOT))
    return hits


RETIRED_ABSENT = "absent_from_findings"


def stage3_ledger(state, set_stage=None, note=None):
    found = parse_findings()
    ov = audit_overrides()
    wired = wired_in_scripts(list(found))
    led = state.setdefault("ledger", {})
    stamp = now_pt().isoformat(timespec="seconds")
    for sid, rec in found.items():
        cur = led.setdefault(sid, {"stage": "UNWIRED", "history": [{"stage": "UNWIRED", "at_pt": stamp, "note": "first seen"}]})
        cur.update({k: rec[k] for k in ("title", "deployable_fix", "edge", "zero_live_wiring_noted", "findings_lines")})
        cur["script_refs"] = wired.get(sid, [])
        if sid in ov:
            cur["later_audit"] = ov[sid]
            if cur["stage"] in ("UNWIRED", "SHADOW_PAPER"):
                cur["history"].append({"stage": "RETIRED", "at_pt": stamp,
                                       "note": "later audit %s (%s)" % (ov[sid]["verdict"], ov[sid]["source"])})
                cur["stage"] = "RETIRED"
    # CoS-070: reconcile against the current findings. An entry that is no longer a verified finding
    # (downgraded to NO EDGE, removed, retracted, or smoke-only) must not stay an active candidate.
    # Only UNWIRED / SHADOW_PAPER entries are auto-retired; LIVE_DEPLOYED needs an explicit --set-stage.
    for sid, cur in led.items():
        if sid in found:
            if cur.get("stage") == "RETIRED" and cur.get("retired_reason") == RETIRED_ABSENT:
                prev = cur.pop("stage_before_retire", None) or "UNWIRED"
                cur.pop("retired_reason", None)
                cur["history"].append({"stage": prev, "at_pt": stamp,
                                       "note": "reappeared in MASTER_FINDINGS.md as a verified finding"})
                cur["stage"] = prev
            continue
        if cur.get("stage") in ("UNWIRED", "SHADOW_PAPER"):
            cur["stage_before_retire"] = cur["stage"]
            cur["history"].append({"stage": "RETIRED", "at_pt": stamp,
                                   "note": "downgraded/removed/retracted/smoke-only in MASTER_FINDINGS.md"})
            cur["stage"] = "RETIRED"
            cur["retired_reason"] = RETIRED_ABSENT
            cur["deployable_fix"] = False
            cur["edge"] = False
    if set_stage:
        sid, st = set_stage
        if st not in STAGES:
            raise SystemExit("bad stage %s" % st)
        cur = led.setdefault(sid, {"stage": "UNWIRED", "history": []})
        cur["history"].append({"stage": st, "at_pt": stamp, "note": note or "manual --set-stage"})
        cur["stage"] = st
    return led


def render_ledger(led):
    cnt = collections.Counter(v["stage"] for v in led.values())
    lines = ["# PROMOTION LEDGER (auto-generated by scripts/closed_loop_harness.py)", "",
             "Generated: %s" % now_pt().strftime("%a %b %d %Y %I:%M %p PT"), "",
             "Verified findings with DEPLOYABLE_FIX=True or EDGE=True in research/freebuff_runs/MASTER_FINDINGS.md.",
             "Stages: UNWIRED -> SHADOW_PAPER -> LIVE_DEPLOYED -> RETIRED (advance only via --set-stage ID=STAGE after the LOOP_CONTRACT.md gates pass).", "",
             "| Stage | Count |", "|---|---:|"]
    for s in STAGES:
        lines.append("| %s | %d |" % (s, cnt.get(s, 0)))
    lines += ["", "| ID | Stage | DF | EDGE | Later audit | Script refs | Title |", "|---|---|---|---|---|---|---|"]
    order = {s: i for i, s in enumerate(STAGES)}
    for sid, v in sorted(led.items(), key=lambda kv: (order.get(kv[1]["stage"], 9), kv[0])):
        lines.append("| %s | %s | %s | %s | %s | %s | %s |" % (
            sid, v["stage"], "Y" if v.get("deployable_fix") else "", "Y" if v.get("edge") else "",
            v.get("later_audit", {}).get("verdict", ""), len(v.get("script_refs", [])), v.get("title", "").replace("|", "/")))
    return "\n".join(lines) + "\n", dict(cnt)


# ----------------------------------------------------------------- Stage 4
def parse_ts(s):
    if not isinstance(s, str) or not s:
        return None
    s2 = s.replace(" PST", "-08:00").replace(" PDT", "-07:00").replace("Z", "+00:00")
    try:
        d = dt.datetime.fromisoformat(s2)
        return d if d.tzinfo else d.replace(tzinfo=PT)
    except Exception:
        return None


def stage4_health(att, led, comp):
    q = load_json(QUEUE, {"items": []})
    items = q.get("items", [])
    st = collections.Counter(i.get("status") for i in items)
    queued, target = st.get("queued", 0), q.get("min_queued_target", 20)
    findings_txt = open(FINDINGS).read()
    now = now_pt()
    stalled, unreconciled = [], []
    for it in items:
        s = it.get("status")
        if s not in ("launched", "running_opencode"):
            continue
        ts = parse_ts(it.get("claimed_pt")) or parse_ts(it.get("launched_pt")) or parse_ts(it.get("updated_pt"))
        has_finding = bool(re.search(r"^#+ *" + re.escape(str(it.get("id", "??"))), findings_txt, re.M))
        if has_finding:
            unreconciled.append(it["id"])
        elif s == "running_opencode" and ts and (now - ts).total_seconds() > 6 * 3600:
            stalled.append(it["id"])
        elif s == "launched" and ts and (now - ts).total_seconds() > 48 * 3600:
            stalled.append(it["id"])
        elif s == "launched" and not ts:
            stalled.append(it["id"])  # launched, no timestamp, no finding
    age_h = (now.timestamp() - os.path.getmtime(COMBOS)) / 3600
    cnt = collections.Counter(v["stage"] for v in led.values())
    unwired = cnt.get("UNWIRED", 0)
    alerts = []
    if queued < target:
        alerts.append("queue_depth_below_target")
    if stalled:
        alerts.append("stalled_studies")
    if age_h > 30:
        alerts.append("attribution_source_stale")
    if unwired:
        alerts.append("unwired_verified_upgrades")
    ready = [sid for sid, v in led.items() if v["stage"] == "SHADOW_PAPER" and v.get("shadow_gate_passed")]
    if ready:
        alerts.append("promotion_ready")
    return {"queue_depth_queued": queued, "queue_min_target": target, "queue_status_counts": dict(st),
            "stalled_studies": sorted(map(str, stalled)), "launched_but_finding_logged_unreconciled": len(unreconciled),
            "combos_file_age_hours": round(age_h, 2), "attribution_latest_slate": att.get("latest_slate"),
            "ledger_stage_counts": dict(cnt), "unwired_verified_upgrades": unwired,
            "promotion_ready": ready, "stage2_uncovered_proposals": [p["cause"] for p in comp["uncovered_proposals"]],
            "alerts": alerts, "alert": bool(alerts)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["status", "run"], default="status")
    ap.add_argument("--dry-run", action="store_true", help="never write to the Freebuff queue")
    ap.add_argument("--set-stage", help="ID=STAGE explicit ledger transition (run mode only)")
    ap.add_argument("--stage-note", default=None)
    a = ap.parse_args()
    write = a.mode == "run"
    state_p = os.path.join(OUT, "state.json")
    state = load_json(state_p, {}) or {}
    att = stage1_attribution()
    comp = stage2_compile(att, dry_run=a.dry_run or not write)
    ss = None
    if a.set_stage and write:
        sid, _, stg = a.set_stage.partition("=")
        ss = (sid.strip().upper(), stg.strip().upper())
    led = stage3_ledger(state, ss, a.stage_note)
    md, cnt = render_ledger(led)
    health = stage4_health(att, led, comp)
    state["last_run_pt"] = now_pt().isoformat(timespec="seconds")
    state["last_mode"] = a.mode + (" --dry-run" if a.dry_run else "")
    state["health"] = health
    state["stage2_last"] = comp
    if write:
        os.makedirs(OUT, exist_ok=True)
        lockf = open(os.path.join(OUT, ".harness.lock"), "w")
        fcntl.flock(lockf, fcntl.LOCK_EX)
        atomic_write(os.path.join(OUT, "attribution_latest.json"), json.dumps(att, indent=1) + "\n")
        atomic_write(state_p, json.dumps(state, indent=1) + "\n")
        atomic_write(os.path.join(OUT, "PROMOTION_LEDGER.md"), md)
        with open(os.path.join(OUT, "loop_runs.jsonl"), "a") as f:
            f.write(json.dumps({"at_pt": state["last_run_pt"], "mode": state["last_mode"], "alerts": health["alerts"],
                                "unwired": health["unwired_verified_upgrades"], "queued_now": comp["queued_now"]}) + "\n")
    summary = {"mode": a.mode, "dry_run": a.dry_run, "wrote_outputs": write,
               "tickets": att["tickets_with_leg_grades"], "tickets_won": att["tickets_won"],
               "distinct_leg_hit_rate": att["distinct_leg_hit_rate"], "ticket_leg_hit_rate": att["ticket_leg_hit_rate"],
               "top_bust_causes": att["bust_causes_ranked_by_ticket_kills"][:6],
               "worst_family_sides_by_misses": [{"k": k, "n": v["n"], "hit_rate": v["hit_rate"], "mean_ask": v["mean_ask"],
                                                 "hit_minus_ask_pp": v["hit_minus_ask_pp"]}
                                                for k, v in list(att["by_family_side"].items())[:6]],
               "stage2": {"covered": [c["cause"] for c in comp["covered_patterns"]], "proposals": comp["uncovered_proposals"],
                          "queued_now": comp["queued_now"]},
               "health": health}
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
