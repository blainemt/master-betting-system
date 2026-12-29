#!/usr/bin/env python3
"""CLA-115 prototype: hash-chained pre-bet snapshot log (prebet_chain_v1), snapshot builder
(prebet_snapshot_v3) and receipt verifier. Standard library only.

Research prototype. It makes no network call, opens no database and writes only to the chain
path it is given. Record types: REQUEST -> SNAPSHOT -> FILL -> VERIFY (+ ANCHOR).

    python3 prebet_chain.py --selftest
    python3 prebet_chain.py --verify-chain <chain.jsonl>
"""
import argparse
import fcntl
import hashlib
import json
import math
import os
import re
import sys
import tempfile
from datetime import datetime, timezone

SCHEMA = "prebet_chain_v1"
SNAPSHOT_SCHEMA = "prebet_snapshot_v3"
ZERO = "0" * 64
TYPES = ("REQUEST", "SNAPSHOT", "FILL", "VERIFY", "ANCHOR")
CORE_SPORTS = ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb")
PASS, FLAG, BLOCK, UNVERIFIED = "PASS", "FLAG", "BLOCK", "UNVERIFIED"
RANK = {PASS: 0, UNVERIFIED: 1, FLAG: 2, BLOCK: 3}

# thresholds (report section 5); every one is recorded inside each snapshot
TH = {
    "quote_fresh_s": 120, "quote_hard_s": 1800, "spread_flag": 0.03, "spread_block": 0.05,
    "snapshot_to_fill_max_s": 120, "state_fresh_s": 90, "tip_imminent_s": 480,
    "stake_over_tol_frac": 0.04, "stake_under_tol_frac": 0.10, "price_drift_flag": 0.02,
    "posted_min_ratio": 1.0, "fill_min_ratio": 0.60, "dabble_legs": 16,
    "leg_cap_tickets": 2, "model_over_mid_flag": 0.02,
}

GAME_SUFFIXES = ("GAME", "SPREAD", "TOTAL", "TEAMTOTAL", "1HSPREAD", "1HTOTAL", "1QSPREAD", "1H", "1Q",
                 "F5", "WINNER", "SERIES", "2HSPREAD", "2HTOTAL")
MONTHS = {m: i + 1 for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"])}


# ----------------------------------------------------------------- canonical form and hashing
def _norm(o):
    """Canonical value: floats rounded to 6 dp, NaN/inf refused, keys as str."""
    if isinstance(o, float):
        if math.isnan(o) or math.isinf(o):
            raise ValueError("NaN/inf not allowed in a chained record")
        r = round(o, 6)
        return int(r) if r == int(r) and abs(r) < 1e15 else r
    if isinstance(o, dict):
        return {str(k): _norm(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_norm(v) for v in o]
    if o is None or isinstance(o, (str, int, bool)):
        return o
    return str(o)


def canonical(o):
    return json.dumps(_norm(o), sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def sha(o):
    return hashlib.sha256(canonical(o).encode("utf-8")).hexdigest()


def utcnow():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def parse_ts(v):
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)):
        return datetime.fromtimestamp(float(v), timezone.utc)
    s = str(v).strip().replace("Z", "+00:00")
    try:
        d = datetime.fromisoformat(s)
    except ValueError:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.astimezone(timezone.utc)


def iso(d):
    return d.strftime("%Y-%m-%dT%H:%M:%SZ") if d else None


# ----------------------------------------------------------------- the chain
def _header(rec):
    return {k: rec[k] for k in ("schema", "seq", "type", "ts_utc", "slate_date", "ticket_id",
                                "payload_sha256", "prev_hash")}


def _read_records(fh):
    fh.seek(0)
    out = []
    for line in fh.read().splitlines():
        if line.strip():
            out.append(line)
    return out


def append(chain_path, rtype, payload, ticket_id=None, slate_date=None, ts_utc=None):
    """Append one record under an exclusive file lock. Returns the record header + hash."""
    if rtype not in TYPES:
        raise ValueError("unknown record type %r" % rtype)
    payload = _norm(payload)
    fd = os.open(chain_path, os.O_RDWR | os.O_CREAT | os.O_APPEND, 0o644)
    with os.fdopen(fd, "r+", encoding="utf-8") as fh:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        try:
            lines = _read_records(fh)
            if lines:
                last = json.loads(lines[-1])
                seq, prev = int(last["seq"]), last["record_hash"]
            else:
                seq, prev = 0, ZERO
            rec = {"schema": SCHEMA, "seq": seq + 1, "type": rtype, "ts_utc": ts_utc or utcnow(),
                   "slate_date": slate_date, "ticket_id": ticket_id, "payload_sha256": sha(payload),
                   "prev_hash": prev}
            rec["record_hash"] = sha(_header(rec))
            rec["payload"] = payload
            fh.write(canonical(rec) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
            _write_head(chain_path, rec["seq"], rec["record_hash"])
        finally:
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
    return {k: v for k, v in rec.items() if k != "payload"}


def _write_head(chain_path, seq, record_hash):
    tmp = chain_path + ".head.tmp.%d" % os.getpid()
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(canonical({"seq": seq, "record_hash": record_hash}) + "\n")
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, chain_path + ".head")


def verify_chain(chain_path, expect_head=None, pins=None):
    """Full verification. pins = iterable of (seq, record_hash) held outside the chain
    (fill rows, off-box anchors); a pin that is missing or different proves rewriting."""
    bad, idx, prev, n = [], {}, ZERO, 0
    last_ts = None
    if not os.path.exists(chain_path):
        return {"ok": False, "entries": 0, "bad": [[0, "CHAIN_FILE_MISSING"]], "head": None}
    with open(chain_path, "r", encoding="utf-8") as fh:
        for raw in fh:
            raw = raw.rstrip("\n")
            if not raw.strip():
                continue
            n += 1
            try:
                rec = json.loads(raw)
            except Exception:
                bad.append([n, "UNPARSEABLE_LINE"])
                continue
            if rec.get("seq") != n:
                bad.append([n, "SEQ_GAP (line %d has seq %s)" % (n, rec.get("seq"))])
            if rec.get("prev_hash") != prev:
                bad.append([n, "PREV_HASH_MISMATCH"])
            if rec.get("type") not in TYPES or rec.get("schema") != SCHEMA:
                bad.append([n, "BAD_TYPE_OR_SCHEMA"])
            try:
                if sha(rec.get("payload")) != rec.get("payload_sha256"):
                    bad.append([n, "PAYLOAD_HASH_MISMATCH"])
                if sha(_header(rec)) != rec.get("record_hash"):
                    bad.append([n, "RECORD_HASH_MISMATCH"])
                if raw != canonical(rec):
                    bad.append([n, "NON_CANONICAL_LINE"])
            except Exception as exc:
                bad.append([n, "HASH_ERROR %s" % type(exc).__name__])
            ts = parse_ts(rec.get("ts_utc"))
            if ts is None:
                bad.append([n, "TS_MISSING"])
            elif last_ts is not None and ts < last_ts:
                bad.append([n, "TS_NOT_MONOTONIC"])
            last_ts = ts or last_ts
            p = rec.get("payload") or {}
            t = rec.get("type")
            if t == "SNAPSHOT":
                rq = p.get("request_hash")
                if rq is not None and (rq not in idx or idx[rq]["type"] != "REQUEST"):
                    bad.append([n, "SNAPSHOT_REQUEST_NOT_IN_CHAIN"])
                sup = p.get("supersedes")
                if sup is not None and (sup not in idx or idx[sup]["type"] != "SNAPSHOT"):
                    bad.append([n, "SUPERSEDES_NOT_IN_CHAIN"])
            if t == "FILL":
                sh = p.get("snapshot_hash")
                if sh not in idx or idx[sh]["type"] != "SNAPSHOT":
                    bad.append([n, "FILL_SNAPSHOT_NOT_IN_CHAIN"])
                elif idx[sh]["ticket_id"] != rec.get("ticket_id"):
                    bad.append([n, "FILL_SNAPSHOT_TICKET_MISMATCH"])
            if t == "VERIFY":
                fh_ = p.get("fill_hash")
                if fh_ not in idx or idx[fh_]["type"] != "FILL":
                    bad.append([n, "VERIFY_FILL_NOT_IN_CHAIN"])
            prev = rec.get("record_hash")
            idx[prev] = {"seq": n, "type": t, "ticket_id": rec.get("ticket_id"), "ts_utc": rec.get("ts_utc")}
    head = {"seq": n, "record_hash": prev if n else None}
    hp = chain_path + ".head"
    if expect_head is None and os.path.exists(hp):
        try:
            expect_head = json.loads(open(hp, encoding="utf-8").read())
        except Exception:
            bad.append([n, "HEAD_FILE_UNREADABLE"])
    if expect_head is not None and (expect_head.get("seq") != head["seq"]
                                    or expect_head.get("record_hash") != head["record_hash"]):
        bad.append([n, "HEAD_MISMATCH (chain truncated, extended outside the writer, or head stale)"])
    for pin in pins or []:
        ps, ph = pin
        if ph not in idx or idx[ph]["seq"] != ps:
            bad.append([ps, "PIN_NOT_FOUND (a record held outside the chain is missing or rewritten)"])
    return {"ok": not bad, "entries": n, "bad": bad, "head": head}


def load_chain(chain_path):
    out = []
    with open(chain_path, "r", encoding="utf-8") as fh:
        for raw in fh:
            if raw.strip():
                out.append(json.loads(raw))
    return out


# ----------------------------------------------------------------- leg parsing
def leg_ticker(leg):
    return str(leg.get("ticker") or leg.get("market_ticker") or "").upper()


def series_of(ticker):
    return ticker.split("-")[0] if ticker else ""


def base_series(ticker):
    s = series_of(ticker)
    return s[:-4] if s.endswith("PROT") and len(s) > 4 else s


def sport_of(leg):
    s = series_of(leg_ticker(leg))
    if s.startswith(("KXNCAAMB", "KXNCAAB", "KXNCAAWB")):
        return "ncaab"
    if s.startswith("KXNCAAF"):
        return "ncaaf"
    for p, sp in (("KXNBA", "nba"), ("KXNFL", "nfl"), ("KXNHL", "nhl"), ("KXMLB", "mlb")):
        if s.startswith(p):
            return sp
    v = str(leg.get("sport") or leg.get("league") or "").strip().lower()
    alias = {"cbb": "ncaab", "ncaamb": "ncaab", "cfb": "ncaaf", "college basketball": "ncaab",
             "college football": "ncaaf"}
    v = alias.get(v, v)
    if s:                      # a Kalshi series that is not one of the six: never trust a label over it
        return "noncore:" + s
    return v if v else "unknown"


def is_prot_series(ticker):
    s = series_of(ticker)
    return s.endswith("PROT") and len(s) > 4


def is_player_prop(leg):
    t = leg_ticker(leg)
    b = base_series(t)
    for pre in ("KXNCAAMB", "KXNCAAB", "KXNCAAF", "KXNBA", "KXNFL", "KXNHL", "KXMLB"):
        if b.startswith(pre):
            rest = b[len(pre):]
            if rest in GAME_SUFFIXES or any(rest.endswith(x) for x in ("SPREAD", "TOTAL", "GAME", "WINNER")):
                return False
            return len(t.split("-")) >= 4 or bool(leg.get("player"))
    return bool(leg.get("player")) and bool(leg.get("stat") or leg.get("market"))


def date_token(ticker):
    """'KXNBAAST-26DEC26MEMLAC-..' -> '2026-12-26' (None if absent)."""
    parts = ticker.split("-")
    if len(parts) < 2:
        return None
    m = re.match(r"^(\d{2})([A-Z]{3})(\d{2})", parts[1])
    if not m or m.group(2) not in MONTHS:
        return None
    return "20%s-%02d-%s" % (m.group(1), MONTHS[m.group(2)], m.group(3))


def game_key(leg):
    t = leg_ticker(leg)
    parts = t.split("-")
    return str(leg.get("game_key") or (parts[1] if len(parts) > 1 else "")) or None


def family_key(leg):
    """(player token, base series, side): rungs of one ladder share a family."""
    t = leg_ticker(leg)
    parts = t.split("-")
    if len(parts) < 4:
        return None
    return "%s|%s|%s" % (parts[2], base_series(t), str(leg.get("side") or "").lower())


def rung_of(leg):
    try:
        return float(leg_ticker(leg).split("-")[-1])
    except ValueError:
        v = leg.get("floor_strike")
        return float(v) if isinstance(v, (int, float)) else None


def is_safer(a_rung, b_rung, side):
    """True if rung a is safer than rung b for this side (YES n+: lower n; NO: higher n)."""
    if a_rung is None or b_rung is None:
        return False
    return a_rung < b_rung if side == "yes" else a_rung > b_rung


def _num(v):
    try:
        f = float(v)
        return None if math.isnan(f) else f
    except (TypeError, ValueError):
        return None


def _first(leg, keys):
    for k in keys:
        v = leg.get(k)
        if v is not None and v != "":
            return k, v
    return None, None


# ----------------------------------------------------------------- snapshot builder
def build_leg(leg, i, now, slate_date, ctx):
    """One immutable per-leg block: model probability, quote, timestamps, Protected status, rules."""
    t = leg_ticker(leg)
    side = str(leg.get("side") or "").lower()
    sport = sport_of(leg)
    prop = is_player_prop(leg)
    rules = []

    def rule(rid, status, detail=""):
        rules.append({"id": rid, "status": status, "detail": detail})

    # quote
    ask = _num(_first(leg, ("side_ask", "ask"))[1])
    bid = _num(_first(leg, ("side_bid", "bid"))[1])
    qk, qv = _first(leg, ("quote_ts_utc", "quote_ts", "side_ask_ts_pt", "fetched_at_utc"))
    q_ts = parse_ts(qv)
    if q_ts is None and ctx.get("quote_ts_default") is not None:
        q_ts, qk = parse_ts(ctx["quote_ts_default"]), ctx.get("quote_ts_default_source", "wave_fetch")
    mid = round((ask + bid) / 2, 6) if ask is not None and bid is not None and bid > 0 else None
    spread = round(ask - bid, 6) if ask is not None and bid is not None else None
    q_age = (now - q_ts).total_seconds() if q_ts else None
    # model probability
    ck, cv = _first(leg, ("p_cal", "model_p_cal", "cal_p", "alt_ladder_cal_p", "cal_use"))
    p_cal, p_raw = _num(cv), _num(leg.get("model_p"))
    _, cal_src = _first(leg, ("cal_source", "cal_p_source", "alt_ladder_cal_source", "cal_status"))
    _, m_src = _first(leg, ("model_source", "model_p_basis", "source"))
    twin = (ctx.get("twin_model") or {}).get("%s|%s" % (t.replace("PROT-", "-", 1), side))
    via_twin = False
    if p_cal is None and p_raw is None and twin:
        p_cal, p_raw, cal_src, m_src, via_twin = _num(twin.get("p_cal")), _num(twin.get("model_p")), \
            twin.get("cal_source"), twin.get("model_source"), True
    # timing / phase
    tk, tv = _first(leg, ("tip_ts_utc", "start_utc", "tip", "start_time", "game_time_pt"))
    tip = parse_ts(tv) or parse_ts((ctx.get("tips") or {}).get(game_key(leg)))
    st = (ctx.get("states") or {}).get(game_key(leg)) or {}
    st_ts = parse_ts(st.get("state_ts_utc"))
    flag_live = bool(leg.get("is_live") or leg.get("live") or leg.get("live_ingame"))
    if st.get("status") in ("final", "post"):
        phase = "final"
    elif st.get("status") == "in" or flag_live or (tip is not None and tip <= now):
        phase = "live"
    elif tip is not None:
        phase = "pregame"
    else:
        phase = "unknown"
    # true-probability field (CLA-097 rule: the fresh mid, capped by the model; never the ask)
    model = p_cal if p_cal is not None else p_raw
    if mid is None:
        p_true, p_src, tier = None, None, "U"
    elif phase == "live":
        lp = _num(leg.get("live_p")) if ctx.get("live_rule_cleared") else None
        p_true, p_src, tier = (min(lp, mid), "min(live_p,mid)", "L1") if lp is not None else (mid, "live_market_mid", "L0")
    elif model is not None:
        p_true, p_src = min(model, mid), "min(model,mid)"
        tier = "A" if (cal_src and str(cal_src).lower() not in ("raw", "none") and ctx.get("cal_certified")) else "B"
    else:
        p_true, p_src, tier = mid, "market_mid", "C"
    # Protected Picks status
    prot_series = is_prot_series(t)
    rs = str(leg.get("rules_secondary") or "")
    prot_text = ("designated as protected" in rs.lower()) if rs else None
    prot_flag = leg.get("protected") if leg.get("protected") is not None else leg.get("is_prot")

    # ---- leg rules
    rule("L01_CORE_SPORT", PASS if sport in CORE_SPORTS else BLOCK, sport)
    dt = date_token(t)
    rule("L02_TODAY_ONLY", PASS if dt == slate_date else (UNVERIFIED if dt is None else BLOCK),
         "ticker date %s vs slate %s" % (dt, slate_date))
    if side == "yes" and prop:
        rule("L03_YES_PROP_PROT", PASS if prot_series else BLOCK, series_of(t))
    else:
        rule("L03_YES_PROP_PROT", PASS, "not a YES player prop")
    if prot_series:
        rule("L04_PROT_TEXT", PASS if prot_text else (UNVERIFIED if prot_text is None else BLOCK),
             "rules_secondary says protected" if prot_text else "no protected wording on the market record")
    rule("L05_QUOTE_TWO_SIDED", PASS if mid is not None else BLOCK, "ask %s bid %s" % (ask, bid))
    if q_ts is None:
        rule("L06_QUOTE_FRESH", UNVERIFIED, "no quote timestamp on the leg or the wave")
    else:
        rule("L06_QUOTE_FRESH", PASS if q_age <= TH["quote_fresh_s"] else (
            FLAG if q_age <= TH["quote_hard_s"] else BLOCK), "%.0f s (%s)" % (q_age, qk))
    if spread is not None:
        rule("L07_SPREAD", BLOCK if spread >= TH["spread_block"] - 1e-9 else (
            FLAG if spread >= TH["spread_flag"] - 1e-9 else PASS), "%.2f" % spread)
    rule("L08_MODEL_P", PASS if model is not None else FLAG,
         "model via twin" if via_twin else ("present" if model is not None else "no model probability: market mid recorded, tier %s" % tier))
    if model is not None and mid is not None and model - mid > TH["model_over_mid_flag"]:
        rule("L09_MODEL_OVER_MID", FLAG, "model %.3f above mid %.3f; p_true is the mid" % (model, mid))
    rule("L10_PHASE_KNOWN", PASS if phase != "unknown" else UNVERIFIED, "phase %s tip %s" % (phase, iso(tip)))
    if phase == "live":
        age = (now - st_ts).total_seconds() if st_ts else None
        rule("L11_LIVE_STATE_FRESH", PASS if age is not None and age <= TH["state_fresh_s"] else (
            UNVERIFIED if age is None else FLAG), "state age %s s" % (None if age is None else round(age)))
    if phase == "final":
        rule("L12_NOT_FINAL", BLOCK, "game is final")
    floor = ctx.get("floor")
    if floor is not None:
        rule("L13_P_TRUE_FLOOR", UNVERIFIED if p_true is None else (PASS if p_true >= floor - 1e-9 else BLOCK),
             "p_true %s vs floor %s" % (p_true, floor))
    worst = max((r["status"] for r in rules), key=lambda s: RANK[s])
    return {
        "leg_index": i, "ticker": t, "side": side, "sport": sport, "series": series_of(t),
        "is_player_prop": prop, "game_key": game_key(leg), "family": family_key(leg), "rung": rung_of(leg),
        "title": leg.get("title") or leg.get("player"),
        "quote": {"ask": ask, "bid": bid, "mid": mid, "spread": spread, "quote_ts_utc": iso(q_ts),
                  "quote_source": qk, "quote_age_s": None if q_age is None else round(q_age, 1)},
        "model": {"p_raw": p_raw, "p_cal": p_cal, "p_cal_field": ck, "cal_source": cal_src,
                  "model_source": m_src, "generated_ts_utc": iso(parse_ts(leg.get("forecast_generated"))),
                  "via_twin": via_twin},
        "p_true": {"value": None if p_true is None else round(p_true, 6), "source": p_src, "tier": tier},
        "timing": {"tip_ts_utc": iso(tip), "tip_source": tk, "phase": phase, "state": st or None,
                   "state_ts_utc": iso(st_ts)},
        "protected": {"prot_series": prot_series, "leg_flag": prot_flag, "rules_text_protected": prot_text,
                      "rules_secondary_sha256": hashlib.sha256(rs.encode("utf-8")).hexdigest() if rs else None},
        "rules": rules, "status": worst,
    }


def build_snapshot(ticket, request_hash=None, request=None, now=None, ctx=None, supersedes=None):
    """Whole-ticket pre-bet snapshot payload. Pure function of its inputs (no I/O)."""
    ctx = dict(ctx or {})
    request = request or {}
    now = parse_ts(now) or datetime.now(timezone.utc)
    venue = str(ticket.get("venue") or "kalshi").lower()
    slate = str(ticket.get("slate_date") or request.get("slate_date") or "")
    if request.get("leg_floor") is not None:
        ctx.setdefault("floor", request["leg_floor"])
    legs = [build_leg(l, i, now, slate, ctx) for i, l in enumerate(ticket.get("legs") or [])]
    rules = []

    def rule(rid, status, detail=""):
        rules.append({"id": rid, "status": status, "detail": detail})

    stake = _num(ticket.get("stake") if ticket.get("stake") is not None else ticket.get("stake_usd"))
    rstake = _num(request.get("stake_usd"))
    if rstake is None:
        rule("T01_STAKE_USD", UNVERIFIED, "no requested stake on record")
    else:
        rule("T01_STAKE_USD", PASS if stake is not None and abs(stake - rstake) < 0.005 else BLOCK,
             "ticket $%.2f vs requested $%.2f" % (stake or 0.0, rstake))
    pp = ticket.get("protected_picks")
    yes_props = [l for l in legs if l["side"] == "yes" and l["is_player_prop"]]
    prot_legs = [l for l in legs if l["protected"]["prot_series"]]
    if venue == "kalshi":
        rule("T02_PROTECTED_PICKS_ON", PASS if pp is True else BLOCK, "ticket protected_picks=%r" % (pp,))
        missing = [l["ticker"] for l in yes_props if not l["protected"]["prot_series"]]
        rule("T03_ALL_YES_PROPS_PROT", PASS if not missing else BLOCK,
             "%d of %d YES player props on *PROT" % (len(yes_props) - len(missing), len(yes_props)))
    by_sport = {}
    for l in legs:
        by_sport[l["sport"]] = by_sport.get(l["sport"], 0) + 1
    noncore = sorted(s for s in by_sport if s not in CORE_SPORTS)
    need = [s.lower() for s in (request.get("sports_required") or [])]
    allowed = [s.lower() for s in (request.get("sports_allowed") or CORE_SPORTS)]
    lacking = [s for s in need if s not in by_sport]
    outside = sorted(s for s in by_sport if s not in allowed)
    rule("T04_SPORT_MIX", BLOCK if noncore or outside else (FLAG if lacking else PASS),
         "mix %s; non-core %s; outside request %s; requested but absent %s" % (by_sport, noncore, outside, lacking))
    live_legs = [l for l in legs if l["timing"]["phase"] == "live"]
    live_games = sorted({l["game_key"] for l in live_legs})
    unknown = [l for l in legs if l["timing"]["phase"] == "unknown"]
    pol = request.get("live_policy")            # pregame_only | live_allowed | live_only | None
    if pol is None:
        rule("T05_LIVE_POLICY", UNVERIFIED, "no live policy on record; %d live legs" % len(live_legs))
    elif pol == "pregame_only":
        rule("T05_LIVE_POLICY", BLOCK if live_legs else (UNVERIFIED if unknown else PASS),
             "%d live legs in %d games on a pregame-only request" % (len(live_legs), len(live_games)))
    elif pol == "live_only":
        rule("T05_LIVE_POLICY", PASS if legs and len(live_legs) == len(legs) else FLAG,
             "%d of %d legs live" % (len(live_legs), len(legs)))
    else:
        mx = request.get("max_live_games")
        rule("T05_LIVE_POLICY", FLAG if (mx is not None and len(live_games) > mx) else PASS,
             "%d live legs in %d games (live allowed)" % (len(live_legs), len(live_games)))
    if venue == "dabble":
        rule("T06_DABBLE_16", PASS if len(legs) == TH["dabble_legs"] else BLOCK, "%d legs" % len(legs))
    posted = 1.0
    for l in legs:
        a = l["quote"]["ask"]
        posted = posted / a if a and a > 0 else float("inf")
    posted = None if posted == float("inf") or not legs else round(posted, 4)
    target = _num(ticket.get("target_multiple") or request.get("target_multiple"))
    if target is not None and venue == "kalshi":
        ok = posted is not None and posted >= target * TH["posted_min_ratio"] - 1e-9
        rule("T07_POSTED_REACHES_TARGET", PASS if ok else FLAG,
             "product of asks pays %sx against a %sx request" % (posted, target))
    seen, dup = {}, []
    for l in legs:
        k = l["ticker"]
        if k in seen:
            dup.append(k)
        seen[k] = l["side"]
    rule("T08_NO_DUPLICATE_MARKET", PASS if not dup else BLOCK, "%d duplicated markets" % len(dup))
    expo = ctx.get("exposure") or {}          # {"ticker|side": tickets already holding it this wave}
    fam_rungs = ctx.get("family_rungs") or {}  # {family: [rung, ...]} rungs already at the cap
    bad_rung = []
    for l in legs:
        capped = fam_rungs.get(l["family"]) or []
        if any(is_safer(r, l["rung"], l["side"]) for r in capped):
            bad_rung.append(l["ticker"])
    rule("T09_SAFER_RUNG_AT_CAP", PASS if not bad_rung else BLOCK,
         "switch player, never the tighter rung: %s" % bad_rung if bad_rung else "no tighter rung behind a capped safer rung")
    over = [l["ticker"] for l in legs if expo.get("%s|%s" % (l["ticker"], l["side"]), 0) >= TH["leg_cap_tickets"]]
    rule("T10_LEG_EXPOSURE_CAP", PASS if not over else BLOCK, "%d legs already on %d tickets" % (len(over), TH["leg_cap_tickets"]))
    joint = 1.0
    for l in legs:
        v = l["p_true"]["value"]
        joint = joint * v if v is not None else float("nan")
    joint = None if (not legs or math.isnan(joint)) else round(joint, 8)
    statuses = [r["status"] for r in rules] + [l["status"] for l in legs]
    verdict = max(statuses, key=lambda s: RANK[s]) if statuses else UNVERIFIED
    return {
        "snapshot_schema": SNAPSHOT_SCHEMA, "stage": "pre_bet", "venue": venue,
        "ticket_id": ticket.get("ticket_id"), "slate_date": slate, "snapshot_ts_utc": iso(now),
        "request_hash": request_hash, "supersedes": supersedes,
        "stake_usd": stake, "target_multiple": target, "posted_multiple": posted,
        "joint_p_true_independent": joint,
        "protected_picks": {"enabled": pp, "yes_player_props": len(yes_props),
                            "yes_player_props_prot": sum(l["protected"]["prot_series"] for l in yes_props),
                            "prot_legs": len(prot_legs),
                            "prot_text_verified": sum(1 for l in prot_legs if l["protected"]["rules_text_protected"])},
        "counts": {"legs": len(legs), "by_sport": by_sport, "live_legs": len(live_legs),
                   "live_games": len(live_games), "pregame_legs": sum(l["timing"]["phase"] == "pregame" for l in legs),
                   "phase_unknown": len(unknown), "yes_legs": sum(l["side"] == "yes" for l in legs),
                   "no_legs": sum(l["side"] == "no" for l in legs)},
        "legs": legs, "rules": rules, "verdict": verdict, "thresholds": TH,
    }


# ----------------------------------------------------------------- receipt verifier
def verify_fill(request, snapshot, fill, snapshot_ts=None, prior_all_in=0.0):
    """Compare what was placed with what was requested and what was snapshotted.
    request/snapshot are payloads; fill is the placed-ticket row (data/real_kalshi_combos.jsonl shape).
    Returns {"result": MATCH | MATCH_WITH_EXCEPTIONS | MISMATCH | UNVERIFIED, "checks": [...]}."""
    request = request or {}
    checks = []

    def chk(cid, status, detail):
        checks.append({"id": cid, "status": status, "detail": detail})

    FAIL = "FAIL"
    venue = str((snapshot or {}).get("venue") or fill.get("venue") or "kalshi").lower()
    flegs = fill.get("legs") or []
    fset = {(leg_ticker(l), str(l.get("side") or "").lower()) for l in flegs}
    # R01 binding and order
    f_ts = parse_ts(fill.get("ts_utc") or fill.get("ts_pt"))
    s_ts = parse_ts(snapshot_ts or (snapshot or {}).get("snapshot_ts_utc"))
    if snapshot is None:
        chk("R01_SNAPSHOT_BOUND", FAIL, "no pre-bet snapshot bound to this fill")
    elif f_ts is None or s_ts is None:
        chk("R01_SNAPSHOT_BOUND", UNVERIFIED, "missing timestamp")
    else:
        age = (f_ts - s_ts).total_seconds()
        chk("R01_SNAPSHOT_BOUND", FAIL if age < 0 else (PASS if age <= TH["snapshot_to_fill_max_s"] else FLAG),
            "snapshot %.0f s before the fill (cap %d s)" % (age, TH["snapshot_to_fill_max_s"]))
    # R02 leg set
    if snapshot is not None:
        sset = {(l["ticker"], l["side"]) for l in snapshot.get("legs") or []}
        api_n = (fill.get("api_check") or {}).get("combo_legs")
        ok = sset == fset and (api_n is None or api_n == len(sset))
        chk("R02_LEGS_MATCH", PASS if ok else FAIL,
            "snapshot %d legs, fill %d, exchange %s; added %d, removed %d" % (
                len(sset), len(fset), api_n, len(fset - sset), len(sset - fset)))
        smap = {(l["ticker"], l["side"]): l for l in snapshot.get("legs") or []}
        moved = []
        for l in flegs:
            k = (leg_ticker(l), str(l.get("side") or "").lower())
            a = _num(_first(l, ("side_ask", "ask"))[1])
            if k in smap and a is not None and smap[k]["quote"]["ask"] is not None \
                    and abs(a - smap[k]["quote"]["ask"]) >= TH["price_drift_flag"] - 1e-9:
                moved.append("%s %.2f->%.2f" % (k[0], smap[k]["quote"]["ask"], a))
        chk("R08_PRICE_DRIFT", PASS if not moved else FLAG, "%d legs moved 2c or more: %s" % (len(moved), moved[:4]))
    # R03 stake in dollars
    rstake = _num(request.get("stake_usd"))
    all_in = _num(fill.get("all_in") if fill.get("all_in") is not None else fill.get("stake"))
    if rstake is None or all_in is None:
        chk("R03_STAKE_USD", UNVERIFIED, "requested %s, all-in %s" % (rstake, all_in))
    else:
        tot = all_in + (prior_all_in or 0.0)
        hi, lo = rstake * (1 + TH["stake_over_tol_frac"]), rstake * (1 - TH["stake_under_tol_frac"])
        st = FAIL if tot > hi + 1e-9 else (FLAG if tot < lo - 1e-9 else PASS)
        chk("R03_STAKE_USD", st, "all-in $%.2f (ticket total $%.2f) vs requested $%.2f, band $%.2f-$%.2f" % (
            all_in, tot, rstake, lo, hi))
    # R04 Protected Picks
    if venue == "kalshi":
        yes_props = [l for l in flegs if str(l.get("side") or "").lower() == "yes" and is_player_prop(l)]
        not_prot = [leg_ticker(l) for l in yes_props if not is_prot_series(leg_ticker(l))]
        n_prot = sum(is_prot_series(leg_ticker(l)) for l in flegs)
        api_prot = (fill.get("api_check") or {}).get("combo_prot")
        pp = fill.get("protected_picks")
        problems = []
        if pp is not True:
            problems.append("ticket flag %r" % (pp,))
        if not_prot:
            problems.append("%d YES player props not on *PROT" % len(not_prot))
        if api_prot is not None and api_prot != n_prot:
            problems.append("exchange lists %s PROT legs, fill row %d" % (api_prot, n_prot))
        st = FAIL if problems else (PASS if api_prot is not None else UNVERIFIED)
        chk("R04_PROTECTED_PICKS", st, "; ".join(problems) if problems else (
            "%d of %d YES player props on *PROT; exchange confirms %s PROT legs" % (len(yes_props), len(yes_props), api_prot)))
    # R05 sport mix
    mix = {}
    for l in flegs:
        s = sport_of(l)
        mix[s] = mix.get(s, 0) + 1
    noncore = sorted(s for s in mix if s not in CORE_SPORTS)
    need = [s.lower() for s in (request.get("sports_required") or [])]
    allowed = [s.lower() for s in (request.get("sports_allowed") or CORE_SPORTS)]
    lacking = [s for s in need if s not in mix]
    outside = sorted(s for s in mix if s not in allowed)
    chk("R05_SPORT_MIX", FAIL if noncore or outside else (FLAG if lacking else PASS),
        "placed mix %s; non-core %s; outside request %s; requested but absent %s" % (mix, noncore, outside, lacking))
    # R06 live games
    pol = request.get("live_policy")
    if snapshot is None or pol is None:
        chk("R06_LIVE_GAMES", UNVERIFIED, "no snapshot phase or no live policy on record")
    else:
        c = snapshot["counts"]
        if c["phase_unknown"]:
            chk("R06_LIVE_GAMES", UNVERIFIED, "%d legs with unknown phase" % c["phase_unknown"])
        elif pol == "pregame_only":
            chk("R06_LIVE_GAMES", FAIL if c["live_legs"] else PASS, "%d live legs, request was pregame only" % c["live_legs"])
        elif pol == "live_only":
            chk("R06_LIVE_GAMES", PASS if c["live_legs"] == c["legs"] else FLAG, "%d of %d legs live" % (c["live_legs"], c["legs"]))
        else:
            mn = request.get("min_live_games") or 0
            chk("R06_LIVE_GAMES", PASS if c["live_games"] >= mn else FLAG,
                "%d live legs in %d games; request allows live, asks for at least %d live games" % (c["live_legs"], c["live_games"], mn))
        dates = {date_token(leg_ticker(l)) for l in flegs} - {None}
        slate = request.get("slate_date") or snapshot.get("slate_date")
        chk("R06b_TODAY_ONLY", PASS if dates <= {slate} else FAIL, "ticker dates %s vs slate %s" % (sorted(dates), slate))
    # R07 payout request
    target = _num(request.get("target_multiple") or fill.get("target_multiple"))
    filled = _num(fill.get("filled_mult") if fill.get("filled_mult") is not None else fill.get("fill_multiple"))
    if target is None or filled is None:
        chk("R07_PAYOUT_TARGET", UNVERIFIED, "target %s filled %s" % (target, filled))
    else:
        ratio = filled / target
        exc = bool(fill.get("allow_under_target") or fill.get("under_target_override_reason"))
        st = PASS if ratio >= 1 - 1e-9 else ("EXCEPTION" if exc else FAIL)
        chk("R07_PAYOUT_TARGET", st, "filled %.2fx against %.0fx requested (%.1f%%)%s" % (
            filled, target, 100 * ratio, "; under-target exception on the row" if exc and ratio < 1 else ""))
    f2f = _num(fill.get("fill_to_fair"))
    if f2f is not None:
        chk("R07b_FILL_TO_FAIR", PASS if f2f >= TH["fill_min_ratio"] - 1e-9 else FLAG, "fill/fair %.3f vs floor %.2f" % (f2f, TH["fill_min_ratio"]))
    # R09 audit verdict
    v = (snapshot or {}).get("verdict") or fill.get("prebet_audit_verdict")
    chk("R09_PLACED_ON_VERDICT", PASS if v == PASS else (FLAG if v in (FLAG, BLOCK, UNVERIFIED) else UNVERIFIED), "pre-bet verdict %s" % v)
    if venue == "dabble":
        chk("R10_DABBLE_16", PASS if len(flegs) == TH["dabble_legs"] else FAIL, "%d legs" % len(flegs))
    st = [c["status"] for c in checks]
    result = "MISMATCH" if "FAIL" in st else ("MATCH_WITH_EXCEPTIONS" if any(s in (FLAG, "EXCEPTION") for s in st) else (
        "UNVERIFIED" if UNVERIFIED in st else "MATCH"))
    return {"result": result, "checks": checks}


# ----------------------------------------------------------------- selftest
def _demo_ticket(now):
    q = iso(now)
    tip_future, tip_past = "2026-12-27T03:30:00Z", "2026-12-27T00:10:00Z"
    prot_text = "Important Information: This Contract is designated as protected."
    legs = [
        {"ticker": "KXNBAASTPROT-26DEC26MEMLAC-MEMCBOOZER27-2", "side": "yes", "side_ask": 0.93, "side_bid": 0.91,
         "quote_ts": q, "tip": tip_future, "model_p": 0.95, "p_cal": 0.94, "cal_source": "alt_ladder_v1",
         "rules_secondary": prot_text, "protected": True},
        {"ticker": "KXNHLTOTAL-26DEC26UTALA-9", "side": "no", "side_ask": 0.95, "side_bid": 0.93, "quote_ts": q,
         "tip": tip_future},
        {"ticker": "KXNBAREB-26DEC26MEMLAC-LACIZUBAC40-16", "side": "no", "side_ask": 0.96, "side_bid": 0.95,
         "quote_ts": q, "tip": tip_future, "model_p": 0.97},
    ]
    return {"ticket_id": "DEMO_100X", "venue": "kalshi", "slate_date": "2026-12-26", "protected_picks": True,
            "stake": 5.0, "target_multiple": 1.2, "legs": legs}


def selftest():
    import multiprocessing
    results = []

    def ok(name, cond, detail=""):
        results.append((name, bool(cond), detail))

    now = parse_ts("2026-12-27T03:00:00Z")
    req = {"request_id": "REQ-DEMO", "source": "selftest", "slate_date": "2026-12-26", "venue": "kalshi",
           "stake_usd": 5.0, "target_multiple": 1.2, "live_policy": "pregame_only",
           "sports_required": ["nba", "nhl"], "sports_allowed": list(CORE_SPORTS), "protected_picks": True}
    d = tempfile.mkdtemp(prefix="cla115_selftest_")
    chain = os.path.join(d, "chain.jsonl")
    r = append(chain, "REQUEST", req, ticket_id="DEMO_100X", slate_date="2026-12-26", ts_utc="2026-12-27T02:59:00Z")
    tk = _demo_ticket(now)
    snap = build_snapshot(tk, request_hash=r["record_hash"], request=req, now=now)
    s = append(chain, "SNAPSHOT", snap, ticket_id="DEMO_100X", slate_date="2026-12-26", ts_utc="2026-12-27T03:00:00Z")
    fill = {"ticket_id": "DEMO_100X", "ts_utc": "2026-12-27T03:00:40Z", "protected_picks": True, "all_in": 4.99,
            "requested_stake": 5.0, "target_multiple": 1.2, "filled_mult": 1.21,
            "api_check": {"combo_legs": 3, "combo_prot": 1}, "legs": tk["legs"]}
    f = append(chain, "FILL", {"snapshot_hash": s["record_hash"], "request_hash": r["record_hash"], "fill": fill},
               ticket_id="DEMO_100X", slate_date="2026-12-26", ts_utc="2026-12-27T03:00:40Z")
    v = verify_fill(req, snap, fill)
    append(chain, "VERIFY", {"fill_hash": f["record_hash"], "verification": v}, ticket_id="DEMO_100X",
           slate_date="2026-12-26", ts_utc="2026-12-27T03:00:41Z")
    base = verify_chain(chain)
    ok("01 clean chain verifies (4 records)", base["ok"] and base["entries"] == 4, str(base["bad"]))
    ok("02 clean ticket snapshot verdict is FLAG, no BLOCK (unmodelled leg; posted multiple under target)",
       snap["verdict"] == FLAG, snap["verdict"])
    ok("03 clean fill MATCH_WITH_EXCEPTIONS (placed on FLAG verdict)", v["result"] == "MATCH_WITH_EXCEPTIONS", v["result"])
    ok("04 p_true = min(model, mid) on leg 0", snap["legs"][0]["p_true"]["value"] == 0.92, str(snap["legs"][0]["p_true"]))
    ok("05 unmodelled leg records the mid, tier C", snap["legs"][1]["p_true"]["tier"] == "C" and snap["legs"][1]["p_true"]["value"] == 0.94)
    lines = open(chain, encoding="utf-8").read().splitlines()

    def variant(name, new_lines, keep_head=True, expect=None, pins=None):
        p = os.path.join(d, name + ".jsonl")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write("\n".join(new_lines) + "\n")
        if keep_head:
            with open(p + ".head", "w", encoding="utf-8") as fh:
                fh.write(open(chain + ".head", encoding="utf-8").read())
        res = verify_chain(p, pins=pins)
        reasons = " ".join(b[1] for b in res["bad"])
        ok(name, (not res["ok"]) and (expect is None or expect in reasons), reasons[:140])

    # tamper 1: change one ask inside the snapshot payload, leave hashes alone
    rec = json.loads(lines[1])
    rec["payload"]["legs"][0]["quote"]["ask"] = 0.99
    variant("06 edited quote in payload is caught", [lines[0], canonical(rec)] + lines[2:], expect="PAYLOAD_HASH_MISMATCH")
    # tamper 2: change the payload and recompute that record's own hashes (forger with the code)
    rec = json.loads(lines[1])
    rec["payload"]["legs"][0]["p_true"]["value"] = 0.99
    rec["payload_sha256"] = sha(rec["payload"])
    rec["record_hash"] = sha(_header(rec))
    variant("07 re-hashed forged record breaks the next link", [lines[0], canonical(rec)] + lines[2:], expect="PREV_HASH_MISMATCH")
    variant("08 deleted middle record is caught", [lines[0]] + lines[2:], expect="SEQ_GAP")
    variant("09 truncated tail is caught by the head file", lines[:3], expect="HEAD_MISMATCH")
    variant("10 swapped order is caught", [lines[0], lines[2], lines[1], lines[3]], expect="PREV_HASH_MISMATCH")
    # tamper 6: full rewrite of the tail *and* the head file: only an outside pin catches it
    rec = json.loads(lines[3])
    rec["payload"]["verification"]["result"] = "MATCH"
    rec["payload_sha256"] = sha(rec["payload"])
    rec["record_hash"] = sha(_header(rec))
    p = os.path.join(d, "t11.jsonl")
    with open(p, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines[:3] + [canonical(rec)]) + "\n")
    _write_head(p, 4, rec["record_hash"])
    res_nopin = verify_chain(p)
    res_pin = verify_chain(p, pins=[(4, json.loads(lines[3])["record_hash"])])
    ok("11 tail+head rewrite passes without a pin (known limit)", res_nopin["ok"])
    ok("12 the same rewrite is caught by an outside pin", not res_pin["ok"], str(res_pin["bad"])[:120])
    # fill bound to a snapshot that is not in the chain
    p = os.path.join(d, "t13.jsonl")
    append(p, "FILL", {"snapshot_hash": "f" * 64, "fill": {}}, ticket_id="X", ts_utc="2026-12-27T03:00:40Z")
    ok("13 fill without a chained snapshot is caught", "FILL_SNAPSHOT_NOT_IN_CHAIN" in str(verify_chain(p)["bad"]))
    # standing-rule cases
    bad = _demo_ticket(now)
    bad["legs"][0]["ticker"] = "KXNBAAST-26DEC26MEMLAC-MEMCBOOZER27-2"          # YES prop, not PROT
    bad["legs"].append({"ticker": "KXEPLGAME-26DEC26ARSCHE-ARS", "side": "yes", "side_ask": 0.9, "side_bid": 0.88,
                        "quote_ts": iso(now), "tip": "2026-12-27T03:30:00Z", "sport": "nba"})  # mislabelled soccer
    bad["legs"].append({"ticker": "KXNBAPTSPROT-26DEC27BOSNYK-BOSJTATUM0-15", "side": "yes", "side_ask": 0.9,
                        "side_bid": 0.89, "quote_ts": iso(now), "tip": "2026-12-28T00:00:00Z"})  # next day
    bad["legs"].append({"ticker": "KXNBAPTSPROT-26DEC26DETCHI-DETCCUNNINGHAM2-20", "side": "yes", "side_ask": 0.9,
                        "side_bid": 0.84, "quote_ts": iso(now), "tip": "2026-12-27T00:10:00Z"})  # live, 6c spread
    bad["stake"] = 10.0
    bad["protected_picks"] = False
    sb = build_snapshot(bad, request=req, now=now)
    st = {r_["id"]: r_["status"] for r_ in sb["rules"]}
    lr = [{r_["id"]: r_["status"] for r_ in l["rules"]} for l in sb["legs"]]
    ok("14 non-PROT YES prop blocked", lr[0]["L03_YES_PROP_PROT"] == BLOCK and st["T03_ALL_YES_PROPS_PROT"] == BLOCK)
    ok("15 soccer blocked even when labelled nba", lr[3]["L01_CORE_SPORT"] == BLOCK and st["T04_SPORT_MIX"] == BLOCK)
    ok("16 next-day game blocked", lr[4]["L02_TODAY_ONLY"] == BLOCK)
    ok("17 live leg on a pregame-only request blocked", st["T05_LIVE_POLICY"] == BLOCK and sb["counts"]["live_legs"] == 1)
    ok("18 6c spread blocked", lr[5]["L07_SPREAD"] == BLOCK)
    ok("19 stake $10 against $5 request blocked", st["T01_STAKE_USD"] == BLOCK)
    ok("20 Protected Picks off blocked", st["T02_PROTECTED_PICKS_ON"] == BLOCK)
    # safer rung at cap -> switch player
    t2 = _demo_ticket(now)
    t2["legs"][2]["ticker"] = "KXNBAREB-26DEC26MEMLAC-LACIZUBAC40-14"       # NO 14+ (tighter than NO 16+)
    s2 = build_snapshot(t2, request=req, now=now, ctx={"family_rungs": {"LACIZUBAC40|KXNBAREB|no": [16.0]}})
    ok("21 tighter rung behind a capped safer rung blocked", {r_["id"]: r_["status"] for r_ in s2["rules"]}["T09_SAFER_RUNG_AT_CAP"] == BLOCK)
    s3 = build_snapshot(_demo_ticket(now), request=req, now=now, ctx={"family_rungs": {"LACIZUBAC40|KXNBAREB|no": [14.0]}})
    ok("22 safer rung behind a capped tighter rung allowed", {r_["id"]: r_["status"] for r_ in s3["rules"]}["T09_SAFER_RUNG_AT_CAP"] == PASS)
    # Dabble 16
    dl = [{"ticker": "", "player": "P%d" % i, "stat": "points", "sport": "nba", "side": "over", "ask": 0.6, "bid": 0.55}
          for i in range(15)]
    sd = build_snapshot({"ticket_id": "DAB", "venue": "dabble", "slate_date": "2026-12-26", "stake": 5.0, "legs": dl},
                        request={"stake_usd": 5.0}, now=now)
    ok("23 Dabble slip with 15 legs blocked", {r_["id"]: r_["status"] for r_ in sd["rules"]}["T06_DABBLE_16"] == BLOCK)
    # verifier cases
    f2 = dict(fill, all_in=9.94)
    ok("24 double fill ($9.94 on a $5 request) is a MISMATCH", verify_fill(req, snap, f2)["result"] == "MISMATCH")
    f3 = dict(fill, legs=tk["legs"][:2], api_check={"combo_legs": 2, "combo_prot": 1})
    ok("25 leg dropped after the snapshot is a MISMATCH", verify_fill(req, snap, f3)["result"] == "MISMATCH")
    f4 = dict(fill, filled_mult=0.5, allow_under_target=True)
    r4 = verify_fill(req, snap, f4)
    ok("26 under-target fill with a logged exception is MATCH_WITH_EXCEPTIONS", r4["result"] == "MATCH_WITH_EXCEPTIONS")
    f5 = dict(fill, filled_mult=0.5)
    ok("27 under-target fill with no exception is a MISMATCH", verify_fill(req, snap, f5)["result"] == "MISMATCH")
    f6 = dict(fill, api_check={"combo_legs": 3, "combo_prot": 0})
    ok("28 exchange PROT count differs from the row: MISMATCH", verify_fill(req, snap, f6)["result"] == "MISMATCH")
    ok("29 fill with no snapshot is a MISMATCH", verify_fill(req, None, fill)["result"] == "MISMATCH")
    # concurrency: 4 processes x 25 appends
    pc = os.path.join(d, "conc.jsonl")
    procs = [multiprocessing.Process(target=_conc_worker, args=(pc, w)) for w in range(4)]
    [p_.start() for p_ in procs]
    [p_.join() for p_ in procs]
    rc = verify_chain(pc)
    ok("30 100 concurrent appends from 4 processes keep one valid chain", rc["ok"] and rc["entries"] == 100, str(rc)[:120])
    n_ok = sum(1 for _, c, _ in results if c)
    for name, c, detail in results:
        print("%s  %s%s" % ("PASS" if c else "FAIL", name, "" if c else "   <- " + detail))
    print("selftest: %d of %d passed" % (n_ok, len(results)))
    return 0 if n_ok == len(results) else 1


def _conc_worker(path, w):
    for i in range(25):
        append(path, "ANCHOR", {"worker": w, "i": i})


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--verify-chain")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    if a.verify_chain:
        print(json.dumps(verify_chain(a.verify_chain), indent=1))
        return 0
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
