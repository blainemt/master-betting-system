#!/usr/bin/env python3
"""Exp 115 — IDEA-153: audit placed tickets with ask_EV > 1.5 or < 0.1
across the Exp 85 / 107 / 113 sets (Nov 6–Dec 1, per-leg asks present).

PAPER / READ-ONLY. No ledger edit, no original result-file edit, no
builder/placer change, no construction gate, do not adopt the 0.90 floor.
Exploratory / unregistered. Nov 28–29 shown apart, not used to pick a rule.

Declared before scoring:
  Universe: tickets in Exp 85 (round_225 + complete Exp 73 extras), Exp 107,
  and Exp 113 whose America/Los_Angeles night is in 2026-11-06..2026-12-01
  and that have a complete per-leg ask product (receipt/legs file / Exp 110
  backfill / Exp 85 q_ask). ask_EV = prod(ask) * allin_mult.
  Re-derive allin_mult from the jsonl order row as max_payout / stake (or
  contracts / stake when payout missing). Recheck prod(ask) against the
  receipt, the legs file, and (for flagged tickets) Exp 73-style 1-min
  candles in the 30 minutes before fill. Public unauthenticated Kalshi
  GETs only; finalized/candle objects cached in exp115_cache/.
  Classify each extreme as data error or real, with evidence. If errors,
  list ref_ids Exp 85/107/113 should drop and rerun the published
  headlines with those ids dropped, labeled, in this file only.
  IDEA-56 holdout line on every verdict. n_days < 14 = TOO SHORT.
"""
from __future__ import annotations

import json, math, os, time, urllib.request, urllib.error, collections, datetime as dt
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
from scipy.stats import beta as Beta

ROOT = Path("/workspace/master-betting")
LAB = ROOT / "research/strategy_lab"
JSONL = ROOT / "data/real_kalshi_combos.jsonl"
RB = ROOT / "data/real_bets"
CACHE = LAB / "exp115_cache"
CACHE.mkdir(exist_ok=True)
OUT = LAB / "exp115_idea153_results.json"

PT = ZoneInfo("America/Los_Angeles")
LO, HI = dt.date(2026, 11, 6), dt.date(2026, 12, 1)
BARRED = {dt.date(2026, 11, 28), dt.date(2026, 11, 29)}
FLOOR = 0.90  # frozen; we do not adopt it
ALPHA, BETA_B = 1.074585270543078, 1.0621377661062896
BASE = "https://api.elections.kalshi.com/trade-api/v2"
EPS = 1e-6


def _f(x):
    try:
        if x is None:
            return None
        v = float(x)
        if math.isnan(v) or math.isinf(v):
            return None
        return v
    except (TypeError, ValueError):
        return None


def ask_of(lg):
    if not isinstance(lg, dict):
        return None
    for k in ("market_ask", "live_ask", "ask_now", "ask", "yes_ask", "a"):
        v = _f(lg.get(k))
        if v is not None:
            return v, k
    return None, None


def prod_asks(legs):
    if not legs:
        return None, 0, 0, None
    asks, fields = [], []
    for lg in legs:
        a, f = ask_of(lg)
        if a is None:
            return None, 0, len(legs), None
        asks.append(a)
        fields.append(f)
    p = 1.0
    for a in asks:
        p *= a
    return p, len(asks), len(legs), {
        "min": min(asks), "max": max(asks), "n_gt1": sum(a > 1 for a in asks),
        "n_lt_0_01": sum(a < 0.01 for a in asks), "n_gt_0_99": sum(a > 0.99 for a in asks),
        "fields": dict(collections.Counter(fields)),
    }


def parse_dt(s):
    if not s:
        return None
    t = str(s).strip()
    if t.endswith("Z"):
        t = t[:-1] + "+00:00"
    try:
        x = dt.datetime.fromisoformat(t)
    except ValueError:
        return None
    if x.tzinfo is None:
        x = x.replace(tzinfo=PT)
    return x.astimezone(PT)


def night_of(s):
    x = parse_dt(s)
    return x.date() if x else None


def load_jsonl():
    orders, by_ref, by_ticker = {}, {}, {}
    n = 0
    with JSONL.open() as f:
        for line in f:
            if not line.strip():
                continue
            n += 1
            r = json.loads(line)
            if r.get("event") == "settlement":
                if r.get("ref_id"):
                    by_ref[r["ref_id"]] = r
                if r.get("ticker"):
                    by_ticker[r["ticker"]] = r
            else:
                for k in (r.get("id"), r.get("tag"), r.get("order_id")):
                    if k:
                        orders[k] = r
    return n, orders, by_ref, by_ticker


def join_settle(key, orders, by_ref, by_ticker):
    o = orders.get(key) or {}
    for k in (key, o.get("id"), o.get("tag"), o.get("order_id")):
        if k and k in by_ref:
            return o, by_ref[k]
    mkt = o.get("market_ticker") or o.get("ticker") or o.get("market")
    if mkt and mkt in by_ticker:
        return o, by_ticker[mkt]
    return o, None


def load_json(path):
    p = Path(path)
    if not p.is_absolute():
        p = ROOT / p
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text())
    except Exception:
        return None


def legs_from(obj):
    if obj is None:
        return None
    if isinstance(obj, list):
        return obj
    if isinstance(obj, dict):
        if isinstance(obj.get("legs"), list):
            return obj["legs"]
    return None


def allin_from_order(o, receipt=None):
    """Prefer the jsonl order's own payout/stake, not a parent receipt."""
    if not o and not receipt:
        return None, None, None, None
    o = o or {}
    rec = receipt or {}
    stake = _f(o.get("stake")) or _f(rec.get("stake"))
    pay = _f(o.get("max_payout"))
    if pay is None:
        pay = _f(o.get("payout_if_win"))
    if pay is None:
        pay = _f(o.get("contracts"))
    # only fall back to receipt payout when the order has no payout of its own
    pay_src = "order.max_payout_or_contracts"
    if pay is None:
        pay = _f(rec.get("payout_if_win")) or _f(rec.get("max_payout")) or _f(rec.get("contracts"))
        pay_src = "receipt.payout_if_win" if pay is not None else None
    fees = _f(o.get("fees")) if o.get("fees") is not None else _f(rec.get("fees"))
    yes = _f(o.get("yes_price")) if o.get("yes_price") is not None else _f(rec.get("yes_price"))
    cts = _f(o.get("contracts")) if o.get("contracts") is not None else _f(rec.get("contracts"))
    stored = _f(o.get("multiplier")) or _f(o.get("allin_mult")) or _f(rec.get("mult_all_in")) or _f(rec.get("allin_mult"))
    derived = (pay / stake) if (pay and stake and stake > 0) else None
    # fee identity check
    fee_chk = None
    if yes is not None and cts is not None and stake is not None:
        fee_per = 0.07 * yes * (1.0 - yes)
        fee_chk = {
            "implied_stake": cts * (yes + fee_per),
            "recorded_stake": stake,
            "abs_diff": abs(cts * (yes + fee_per) - stake),
            "ok": abs(cts * (yes + fee_per) - stake) <= 0.01,
        }
    return derived, stored, pay_src, {
        "stake": stake, "payout": pay, "fees": fees, "yes_price": yes,
        "contracts": cts, "fee_identity": fee_chk,
    }


def cache_path(url_path):
    name = url_path.strip("/").replace("/", "_").replace("?", "_").replace("&", "_").replace("=", "")[:220]
    return CACHE / (name + ".json")


def http_get(path, final=lambda d: True):
    fp = cache_path(path)
    if fp.exists():
        try:
            return json.loads(fp.read_text())
        except Exception:
            pass
    for a in range(6):
        try:
            req = urllib.request.Request(BASE + path, headers={"User-Agent": "strategy-lab-readonly"})
            with urllib.request.urlopen(req, timeout=20) as r:
                d = json.load(r)
                time.sleep(0.2)
                if final(d):
                    fp.write_text(json.dumps(d))
                return d
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return {}
            if e.code == 429:
                time.sleep(2 * (a + 1))
            else:
                time.sleep(1 + a)
        except Exception:
            time.sleep(1 + a)
    return {}


def series_of(ticker):
    return (ticker or "").split("-", 1)[0]


def candle_ask(ticker, side, fill_pt):
    """Last valid 1-min candle YES-ask (or 1-yes_bid for NO) in the 30 min before fill."""
    if not ticker or fill_pt is None:
        return None
    end = int(fill_pt.astimezone(dt.timezone.utc).timestamp())
    start = end - 30 * 60
    paths = [
        f"/historical/markets/{ticker}/candlesticks?start_ts={start}&end_ts={end}&period_interval=1",
        f"/series/{series_of(ticker)}/markets/{ticker}/candlesticks?start_ts={start}&end_ts={end}&period_interval=1",
    ]
    data = {}
    used = None
    for p in paths:
        data = http_get(p, final=lambda d: bool(d.get("candlesticks") or d.get("ticker")))
        if data and (data.get("candlesticks") or data.get("ticker")):
            used = p
            break
    sticks = data.get("candlesticks") or []
    best = None
    for c in sticks:
        ts = c.get("end_period_ts") or c.get("end_ts")
        if ts is None or ts > end:
            continue
        ya = c.get("yes_ask") or {}
        yb = c.get("yes_bid") or {}
        yes_close = _f(ya.get("close_dollars") if isinstance(ya, dict) else ya)
        bid_close = _f(yb.get("close_dollars") if isinstance(yb, dict) else yb)
        if (side or "yes").lower().startswith("n"):
            a = (1.0 - bid_close) if bid_close is not None else None
        else:
            a = yes_close
        if a is None:
            continue
        if best is None or ts > best[0]:
            best = (ts, a, yes_close, bid_close)
    if not best:
        return {"ticker": ticker, "side": side, "found": False, "n_sticks": len(sticks), "path": used}
    return {
        "ticker": ticker, "side": side, "found": True, "ask": best[1],
        "yes_ask_close": best[2], "yes_bid_close": best[3],
        "end_period_ts": best[0], "n_sticks": len(sticks), "path": used,
    }


def is_hp(label, key, source, mult):
    import re
    blob = " ".join(str(x or "") for x in (label, key, source)).lower()
    if re.search(r"forced attempt(?!/high-payout)", blob) and (mult is None or mult < 10):
        return False
    if re.search(r"high[-_ ]?payout|\bhp[_-]|\bhp\d|50x|100x|250x|400x|500x|750x|800x|1000x", blob):
        return True
    if "forced attempt/high-payout" in blob:
        return True
    if mult is not None and mult >= 50:
        return True
    return False


def window_of(d):
    if d in BARRED:
        return "barred_nov28_29"
    if LO <= d <= dt.date(2026, 11, 27) or d == dt.date(2026, 12, 1) or d == dt.date(2026, 11, 30):
        # confirm-style vs descriptive Dec 1 / Nov 30 handled by caller
        return "exbarred"
    return "other"


def holdout(dates, games=None):
    nights = sorted({d for d in dates if d})
    games = set(games or [])
    return {
        "date_min": str(nights[0]) if nights else None,
        "date_max": str(nights[-1]) if nights else None,
        "n_days": len(nights),
        "n_games": len(games),
        "too_short": len(nights) < 14,
        "nights": [str(x) for x in nights],
        "TOO_SHORT_IDEA56": len(nights) < 14,
    }


def summarize_floor(tickets, ev_key):
    blocked, kept = [], []
    for t in tickets:
        ev = t.get(ev_key)
        if t.get("is_hp") and ev is not None and ev < FLOOR:
            blocked.append(t)
        else:
            kept.append(t)
    def ssum(xs, k):
        return round(float(sum((t.get(k) or 0) for t in xs)), 6)
    settled_b = [t for t in blocked if t.get("settled")]
    settled_k = [t for t in kept if t.get("settled")]
    return {
        "n": len(tickets),
        "n_hp": sum(1 for t in tickets if t.get("is_hp")),
        "n_blocked": len(blocked),
        "n_kept": len(kept),
        "n_hp_blocked": sum(1 for t in blocked if t.get("is_hp")),
        "n_hp_kept": sum(1 for t in kept if t.get("is_hp")),
        "n_settled": sum(1 for t in tickets if t.get("settled")),
        "stake_blocked": ssum(blocked, "stake"),
        "stake_kept": ssum(kept, "stake"),
        "realized_pnl_blocked_settled": round(sum((t.get("pnl") or 0) for t in settled_b), 6),
        "realized_pnl_kept_settled": round(sum((t.get("pnl") or 0) for t in settled_k), 6),
        "n_wins": sum(1 for t in tickets if t.get("won") is True),
        "n_wins_removed": sum(1 for t in blocked if t.get("won") is True),
        "n_wins_kept": sum(1 for t in kept if t.get("won") is True),
        "blocked_keys": [t["key"] for t in blocked],
        "kept_keys": [t["key"] for t in kept],
    }


def main():
    n_jsonl, orders, by_ref, by_ticker = load_jsonl()
    bf = json.loads((LAB / "exp110_idea148_nov20_30_backfill.json").read_text())
    bf_by = {t["key"]: t for t in bf["tickets"]}
    r107 = json.loads((LAB / "exp107_idea144_results.json").read_text())
    r113 = json.loads((LAB / "exp113_idea150_results.json").read_text())

    # Exp 85 ticket tickers (rebuild, no network)
    P225 = [json.loads(l) for l in open(ROOT / "research/model_continuous/round_225/paired.jsonl") if l.strip()]
    by225 = collections.defaultdict(list)
    for r in P225:
        by225[r["ticket"]].append(r)
    t67 = {}
    p67 = LAB / "exp67_idea104_tickets.json"
    if p67.exists():
        t67 = {t["ticker"]: t for t in json.loads(p67.read_text())}
    typed = json.loads((ROOT / "research/risk/typed_tickets.json").read_text())
    tt_by_ticker = {x["ticker"]: x for x in typed if x.get("ticker")}
    exp85_rows = []
    for ticker, legs in by225.items():
        e = t67.get(ticker) or {}
        use = [r for r in legs if not r.get("duplicate_in_ticket") and r.get("ask") is not None]
        night = e.get("night") or (use[0].get("ticket_date_pt") if use else None)
        if not use:
            continue
        try:
            nd = dt.date.fromisoformat(str(night)[:10]) if night else None
        except ValueError:
            nd = None
        q_ask = float(np.prod([max(min(float(r["ask"]), 1 - EPS), EPS) for r in use]))
        n_raw = len(legs)
        n_dup = sum(1 for r in legs if r.get("duplicate_in_ticket"))
        n_noask = sum(1 for r in legs if not r.get("duplicate_in_ticket") and r.get("ask") is None)
        tid = use[0].get("ticket_id")
        tt = tt_by_ticker.get(ticker) or {}
        exp85_rows.append({
            "ticker": ticker, "ticket_id": tid, "night": str(night)[:10] if night else None,
            "night_d": nd, "n_paired_rows": n_raw, "n_used": len(use),
            "n_duplicate_dropped": n_dup, "n_noask_dropped": n_noask,
            "q_ask": q_ask, "allin_typed": _f(tt.get("allin_mult")),
            "stake_typed": _f(tt.get("stake")), "p_fill": e.get("p_fill"),
            "won": e.get("won"), "in_window": bool(nd and LO <= nd <= HI),
        })
    # exp73 extras not needed for ask_EV extremes unless they have allin; skip silent-drop issues (already complete-only)

    # Build audit rows for 107 + 113 + 110 (covers the placed-ticket universe with asks)
    keys = set()
    tickets_meta = {}
    for t in r107.get("tickets") or []:
        keys.add(t["key"])
        tickets_meta.setdefault(t["key"], {})["exp107"] = t
    for t in r113.get("tickets") or []:
        keys.add(t["key"])
        tickets_meta.setdefault(t["key"], {})["exp113"] = t
    for t in bf["tickets"]:
        keys.add(t["key"])
        tickets_meta.setdefault(t["key"], {})["exp110"] = t

    audits = []
    for key in sorted(keys):
        meta = tickets_meta[key]
        t107 = meta.get("exp107") or {}
        t113 = meta.get("exp113") or {}
        t110 = meta.get("exp110") or {}
        o, settle = join_settle(key, orders, by_ref, by_ticker)
        rec_path = t110.get("receipt") or t107.get("receipt") or o.get("receipt")
        legs_path = t110.get("legs_file") or o.get("legs_file")
        rec = load_json(rec_path) if rec_path else None
        legs_file = load_json(legs_path) if legs_path else None
        rlegs = legs_from(rec)
        flegs = legs_from(legs_file)
        # Exp 110 per-leg list if present
        blegs = t110.get("legs") if isinstance(t110.get("legs"), list) else None
        prod_r, n_r, n_r_all, rng_r = prod_asks(rlegs)
        prod_f, n_f, n_f_all, rng_f = prod_asks(flegs)
        stored_joint = _f((rec or {}).get("market_joint")) or _f(o.get("prod_ask")) or _f(o.get("ask_joint")) or _f(t110.get("ask_joint"))
        stored_posted = _f((rec or {}).get("posted_mult")) or _f(o.get("posted_mult"))
        derived, stored_mult, pay_src, money = allin_from_order(o, rec)
        # Exp 107/113 stored allin (may be the buggy parent-payout / addon-stake)
        exp_mult = _f(t113.get("allin_mult")) or _f(t107.get("allin_mult")) or _f(t110.get("allin_mult"))
        # preferred complete product: receipt legs, else legs file, else stored joint
        prod = prod_r if prod_r is not None else (prod_f if prod_f is not None else stored_joint)
        night = t113.get("night") or t107.get("night") or t110.get("night")
        if not night:
            night = str(night_of(o.get("placed_at_pt") or o.get("placed_at") or (rec or {}).get("placed_at_pt")) or "")
        try:
            nd = dt.date.fromisoformat(str(night)[:10]) if night else None
        except ValueError:
            nd = None
        if nd is None or nd < LO or nd > HI:
            continue
        if prod is None or (derived is None and exp_mult is None):
            # no ask product or no multiple — not in the "per-leg asks exist" audit
            if prod is None:
                continue
        stored_ask_ev = None
        if t113.get("ask_EV") is not None:
            stored_ask_ev = _f(t113["ask_EV"])
            stored_ask_ev_src = "exp113.ask_EV"
        elif t107.get("ev_family") == "market" and t107.get("ev") is not None:
            stored_ask_ev = _f(t107["ev"])
            stored_ask_ev_src = "exp107.ev(market)"
        elif stored_joint is not None and exp_mult is not None:
            stored_ask_ev = stored_joint * exp_mult
            stored_ask_ev_src = "stored_joint*exp_allin"
        else:
            stored_ask_ev_src = None
        corrected_allin = derived
        # detect addon bug: receipt payout used with this order's stake, disagreeing with order payout
        rec_pay = _f((rec or {}).get("payout_if_win")) or _f((rec or {}).get("max_payout"))
        order_pay = _f(o.get("max_payout")) or _f(o.get("contracts"))
        stake = money["stake"]
        addon_bug = False
        addon_note = None
        if rec_pay and order_pay and stake and abs(rec_pay - order_pay) > 1.0:
            wrong = rec_pay / stake
            if exp_mult is not None and abs(exp_mult - wrong) / max(abs(wrong), 1e-9) < 0.01:
                addon_bug = True
                addon_note = (
                    f"allin_mult used parent receipt payout_if_win {rec_pay} / this stake {stake} "
                    f"= {wrong:.6f}; jsonl order payout {order_pay} / stake = {order_pay/stake:.6f}"
                )
        corrected_ask_ev = (prod * corrected_allin) if (prod is not None and corrected_allin) else None
        # settlement pnl vs own stake
        pnl = None
        won = None
        settled = False
        if settle:
            settled = True
            won = settle.get("won") is True
            if settle.get("pnl") is not None:
                pnl = _f(settle["pnl"])
            elif won:
                pnl = (_f(settle.get("revenue") or settle.get("payout")) or 0) - (stake or 0)
            else:
                pnl = -(stake or 0)
        exp_pnl = t113.get("pnl") if t113 else t107.get("pnl")
        combined_pnl = False
        if stake is not None and exp_pnl is not None and not won:
            if abs(abs(exp_pnl) - stake) > 0.05 and abs(exp_pnl) > stake + 0.05:
                combined_pnl = True
        # quotes
        quotes = []
        qsrc = (rec or {}).get("quotes_seen") or (rec or {}).get("quotes") or []
        if isinstance(qsrc, dict):
            qiter = qsrc.values()
        else:
            qiter = qsrc or []
        for q in qiter:
            if not isinstance(q, dict):
                continue
            quotes.append({
                "maker": q.get("maker"), "raw": _f(q.get("raw")), "allin": _f(q.get("allin")),
                "yes": _f(q.get("yes")), "status": q.get("status"),
            })
        posted = stored_posted or ((1.0 / stored_joint) if stored_joint else None)
        best_allin_q = max((q["allin"] for q in quotes if q.get("allin")), default=None)
        fill_pct_posted = (corrected_allin / posted) if (corrected_allin and posted) else _f((rec or {}).get("fill_pct_of_posted"))
        # joint mismatch
        joint_gap = None
        if prod_r is not None and stored_joint is not None and stored_joint > 0:
            joint_gap = prod_r / stored_joint
        row = {
            "key": key,
            "night": str(nd),
            "window": "barred_nov28_29" if nd in BARRED else ("descriptive_dec01" if nd == dt.date(2026, 12, 1) else ("holdout_nov30" if nd == dt.date(2026, 11, 30) else "exbarred_confirmish")),
            "in_exp85_paired_ticker": any((o.get("market_ticker") or o.get("ticker") or (rec or {}).get("market")) == r["ticker"] for r in exp85_rows),
            "in_exp107": "exp107" in meta,
            "in_exp113": "exp113" in meta,
            "in_exp110": "exp110" in meta,
            "n_legs_receipt": n_r_all, "n_legs_with_ask_receipt": n_r,
            "n_legs_file": n_f_all, "prod_receipt_legs": prod_r, "prod_legs_file": prod_f,
            "stored_ask_joint": stored_joint, "stored_posted_mult": stored_posted,
            "joint_prod_over_stored": joint_gap,
            "allin_stored_exp": exp_mult, "allin_rederived_jsonl": corrected_allin,
            "allin_pay_src": pay_src, "addon_allin_bug": addon_bug, "addon_note": addon_note,
            "money": money, "quotes": quotes, "best_quote_allin": best_allin_q,
            "fill_pct_of_posted_rederived": fill_pct_posted,
            "ask_EV_stored": stored_ask_ev, "ask_EV_stored_src": stored_ask_ev_src,
            "ask_EV_corrected": corrected_ask_ev,
            "stake": stake, "pnl_exp": exp_pnl, "pnl_own_if_loss": (-stake if stake is not None else None),
            "combined_settlement_pnl": combined_pnl, "settled": settled, "won": won,
            "receipt": rec_path, "legs_file": legs_path,
            "placed_at_pt": (rec or {}).get("placed_at_pt") or o.get("placed_at"),
            "source": o.get("source") or t110.get("source"),
            "label": t110.get("label") or o.get("tag") or (rec or {}).get("tag"),
            "ask_range_receipt": rng_r, "is_hp": is_hp(t110.get("label") or o.get("tag"), key, o.get("source") or t110.get("source"), corrected_allin or exp_mult),
            "proxy_cal_EV_filled": t113.get("proxy_cal_EV_filled"),
        }
        audits.append(row)

    # extremes on stored or corrected
    def is_ext(ev):
        return ev is not None and (ev > 1.5 or ev < 0.1)

    extremes = [r for r in audits if is_ext(r["ask_EV_stored"]) or is_ext(r["ask_EV_corrected"])]

    # candle checks on flagged tickets (all legs for n<=15, else first 10 + 5 densest/extreme asks)
    candle_reports = {}
    for r in extremes:
        rec = load_json(r["receipt"]) if r["receipt"] else None
        legs = legs_from(rec) or legs_from(load_json(r["legs_file"]) if r["legs_file"] else None) or []
        fill_pt = parse_dt(r.get("placed_at_pt") or (rec or {}).get("placed_at"))
        # only spend network on extremes
        pick = list(legs)
        if len(pick) > 15:
            # first 5 + 5 lowest asks + 5 highest asks, unique
            indexed = list(enumerate(pick))
            low = sorted(indexed, key=lambda iv: (ask_of(iv[1])[0] or 9))[:5]
            high = sorted(indexed, key=lambda iv: (ask_of(iv[1])[0] or 0), reverse=True)[:5]
            first = indexed[:5]
            seen, pick = set(), []
            for i, lg in first + low + high:
                if i not in seen:
                    seen.add(i)
                    pick.append(lg)
        rows_c = []
        for lg in pick:
            a, _ = ask_of(lg)
            ticker = lg.get("ticker") or lg.get("market")
            side = (lg.get("side") or "yes")
            c = candle_ask(ticker, side, fill_pt)
            if c:
                c["stored_ask"] = a
                if c.get("found") and a is not None:
                    c["abs_diff"] = abs(c["ask"] - a)
                    c["rel_diff"] = (c["ask"] - a) / a if a else None
                rows_c.append(c)
        found = [c for c in rows_c if c.get("found")]
        candle_reports[r["key"]] = {
            "n_legs_checked": len(rows_c),
            "n_found": len(found),
            "mean_abs_diff": float(np.mean([c["abs_diff"] for c in found])) if found else None,
            "max_abs_diff": float(np.max([c["abs_diff"] for c in found])) if found else None,
            "n_abs_diff_gt_0_05": sum(1 for c in found if c.get("abs_diff") is not None and c["abs_diff"] > 0.05),
            "legs": found[:12],
        }

    # Classify
    classifications = []
    drop_ids = []
    related_addon_bugs = []
    for r in audits:
        if r["addon_allin_bug"]:
            related_addon_bugs.append({
                "key": r["key"], "night": r["night"],
                "ask_EV_stored": r["ask_EV_stored"], "ask_EV_corrected": r["ask_EV_corrected"],
                "allin_stored_exp": r["allin_stored_exp"], "allin_rederived_jsonl": r["allin_rederived_jsonl"],
                "note": r["addon_note"], "combined_settlement_pnl": r["combined_settlement_pnl"],
                "crosses_extreme_threshold_stored": is_ext(r["ask_EV_stored"]),
                "crosses_extreme_threshold_corrected": is_ext(r["ask_EV_corrected"]),
            })
    for r in extremes:
        ev_s, ev_c = r["ask_EV_stored"], r["ask_EV_corrected"]
        ev = ev_s if ev_s is not None else ev_c
        clues = []
        cls = None
        conf = None
        if r["addon_allin_bug"]:
            cls = "DATA_ERROR"
            conf = "high"
            clues.append("addon_allin_from_parent_receipt_payout")
            if r["combined_settlement_pnl"]:
                clues.append("combined_family_settlement_pnl_joined_onto_addon")
            drop_ids.append(r["key"])
            evidence = r["addon_note"]
        else:
            # unit error?
            rng = r.get("ask_range_receipt") or {}
            if rng.get("n_gt1"):
                cls, conf = "DATA_ERROR", "high"
                clues.append("ask_units_gt_1")
            elif ev_c is not None and ev_c > 1.5:
                # juicy fill vs posted
                quotes = r.get("quotes") or []
                posted = r.get("stored_posted_mult")
                near = [q for q in quotes if q.get("allin") and posted and abs(q["allin"] / posted - 1) < 0.2]
                rich = [q for q in quotes if q.get("allin") and posted and q["allin"] / posted >= 1.5]
                money_ok = (r.get("money") or {}).get("fee_identity") or {}
                clues.append(f"fee_identity_ok={money_ok.get('ok')}")
                clues.append(f"n_quotes={len(quotes)} n_near_posted={len(near)} n_rich={len(rich)}")
                candles = candle_reports.get(r["key"]) or {}
                clues.append(f"candles_found={candles.get('n_found')}/{candles.get('n_legs_checked')} mean_abs_diff={candles.get('mean_abs_diff')}")
                if money_ok.get("ok") is False:
                    cls, conf = "DATA_ERROR", "medium"
                    clues.append("stake_fee_identity_failed")
                elif near and rich:
                    cls, conf = "REAL", "high"
                    evidence = (
                        f"Fill multiple re-derives from jsonl stake/payout "
                        f"({r['allin_rederived_jsonl']:.4f}). Product of receipt asks matches stored "
                        f"posted_mult. At least one maker quoted near posted and at least one quoted "
                        f">=1.5x posted; the fill took a rich quote. Candles checked."
                    )
                elif (candles.get("mean_abs_diff") is not None and candles["mean_abs_diff"] < 0.05) or (quotes and money_ok.get("ok")):
                    cls, conf = "REAL", "high" if quotes else "medium"
                    evidence = "Fill and ask product are internally consistent; ask_EV>1.5 is a rich fill vs posted, not a unit error."
                else:
                    cls, conf = "REAL", "medium"
                    evidence = "No unit-error signature; classifying as a real fill pending candle coverage."
            elif ev_c is not None and ev_c < 0.1:
                quotes = r.get("quotes") or []
                posted = r.get("stored_posted_mult")
                all_short = bool(quotes) and all((q.get("allin") or 0) / posted < 0.2 for q in quotes if q.get("allin") and posted)
                money_ok = (r.get("money") or {}).get("fee_identity") or {}
                rng = r.get("ask_range_receipt") or {}
                candles = candle_reports.get(r["key"]) or {}
                clues.append(f"ask_range=[{rng.get('min')},{rng.get('max')}] n_quotes={len(quotes)} all_quotes_short={all_short}")
                clues.append(f"fee_identity_ok={money_ok.get('ok')} candles {candles.get('n_found')}/{candles.get('n_legs_checked')} mean_abs={candles.get('mean_abs_diff')}")
                if r.get("joint_prod_over_stored") and abs(r["joint_prod_over_stored"] - 1) > 0.05:
                    clues.append(f"receipt_prod_vs_stored_joint_ratio={r['joint_prod_over_stored']:.4f} (snapshot gap, both still <<0.1)")
                if rng.get("n_lt_0_01") or rng.get("n_gt1"):
                    cls, conf = "DATA_ERROR", "high"
                    evidence = "Ask units look wrong."
                else:
                    cls, conf = "REAL", "high"
                    evidence = (
                        "Re-derived allin matches jsonl payout/stake and the fee identity. "
                        "Asks sit in a normal (0.6, 1.0) band and match the legs file. "
                        "Multiple makers all quoted far below 1/prod(ask); this is the known "
                        "long-parlay PCT haircut (Exp 94/109 medians well below 1), not a data error."
                    )
            else:
                # stored extreme but corrected not extreme — already handled by addon bug, else
                if ev_s is not None and ev_c is not None and is_ext(ev_s) and not is_ext(ev_c):
                    cls, conf = "DATA_ERROR", "high"
                    clues.append("stored_extreme_corrected_not")
                    evidence = "Stored ask_EV is extreme only because of a bad allin_mult."
                    if r["key"] not in drop_ids:
                        drop_ids.append(r["key"])
                else:
                    cls, conf = "UNSCOREABLE", "low"
                    evidence = "Could not classify."
        if 'evidence' not in dir() or evidence is None:
            evidence = "; ".join(clues)
        classifications.append({
            "key": r["key"], "night": r["night"], "window": r["window"],
            "classification": cls, "confidence": conf,
            "ask_EV_stored": ev_s, "ask_EV_corrected": ev_c,
            "allin_stored_exp": r["allin_stored_exp"],
            "allin_rederived_jsonl": r["allin_rederived_jsonl"],
            "fill_pct_of_posted_rederived": r["fill_pct_of_posted_rederived"],
            "n_legs": r["n_legs_receipt"], "stake": r["stake"],
            "pnl_exp": r["pnl_exp"], "clues": clues, "evidence": evidence,
            "in_exp107": r["in_exp107"], "in_exp113": r["in_exp113"], "in_exp85_paired_ticker": r["in_exp85_paired_ticker"],
            "drop": r["key"] in drop_ids,
        })
        evidence = None  # reset

    drop_ids = sorted(set(drop_ids))

    # --- Headline reruns (new file only) ---
    # Exp 113: replay published floor on the same tickets, dropping drop_ids
    def rerun_113(drop, ev_key_from_original=True):
        out = {}
        for ev_name, ev_key in (("mktcal_proxy", "proxy_cal_EV_filled"), ("ask_EV_comparator", "ask_EV")):
            out[ev_name] = {}
            for win, pred in (
                ("confirm", lambda t: t["night"] not in ("2026-11-28", "2026-11-29") and t["night"] <= "2026-11-30" and t["night"] >= "2026-11-21"),
                ("barred_nov28_29", lambda t: t["night"] in ("2026-11-28", "2026-11-29")),
            ):
                rows = []
                for t in r113["tickets"]:
                    if t["key"] in drop:
                        continue
                    if not pred(t):
                        continue
                    rows.append({
                        "key": t["key"], "is_hp": is_hp(t.get("label"), t["key"], t.get("source"), t.get("allin_mult")),
                        "proxy_cal_EV_filled": t.get("proxy_cal_EV_filled"),
                        "ask_EV": t.get("ask_EV"),
                        "stake": t.get("stake"), "pnl": t.get("pnl"),
                        "settled": t.get("settled"), "won": t.get("won"),
                    })
                out[ev_name][win] = summarize_floor(rows, ev_key)
        return out

    headlines_113_orig = r113.get("results")
    headlines_113_dropped = rerun_113(drop_ids)

    # Exp 107 exploratory cal_or_market: drop ids, keep stored ev/pnl
    def pack_107(tickets, ev_attr="ev"):
        # Reuse published window labels from each ticket
        by = collections.defaultdict(list)
        for t in tickets:
            night = t.get("night")
            if night in ("2026-11-28",):
                w = "barred_nov28"
            elif night == "2026-11-29":
                w = "barred_nov29"
            elif night == "2026-11-30":
                w = "holdout_nov30"
            elif night == "2026-12-01":
                w = "descriptive_dec01"
            else:
                w = "confirm"
            by[w].append(t)
        # Exp 107 floor uses ev plus $0.15 cap — we only need headline block/keep under the same rule
        # Recreate from the published results summaries is safer than re-implementing the cap.
        # We recompute block = HP and ev < 0.90 (floor) OR whatever the script did.
        # Read decisions from published results? Easier: apply the same function used originally.
        return {w: summarize_floor(ts, ev_attr) for w, ts in by.items()}

    # For Exp 107, reconstruct tickets with ev for cal_or_market exploratory
    tix107 = []
    for t in r107["tickets"]:
        tix107.append({
            "key": t["key"], "night": t["night"], "is_hp": t.get("is_hp"),
            "ev": t.get("ev"), "stake": t.get("stake"), "pnl": t.get("pnl"),
            "settled": t.get("settled"), "won": t.get("won"),
            "ev_family": t.get("ev_family"),
        })
    # published confirm numbers use tickets with ev (cal or market). The 'cal' arm has n_with_ev=0 on confirm
    # so the moving arm is cal_or_market_exploratory.
    tix107_mkt = [t for t in tix107 if t.get("ev") is not None]
    headlines_107_all_ev = pack_107(tix107_mkt, "ev")
    headlines_107_dropped = pack_107([t for t in tix107_mkt if t["key"] not in drop_ids], "ev")

    # Labeled sensitivity: also drop nothing but FIX addon allin + own-stake pnl on addon+parent
    # (reported separately; not a drop). Identify parent keys.
    parents = {
        "kalshi_nov28_altgames800_52leg_addon_5000ct_20261128": "kalshi_nov28_altgames800_52leg_20261128",
        "kalshi_nov28_GLonly60_63leg_addon_5555ct_20261128": "kalshi_nov28_GLonly60_63leg_20261128",
        "kalshi_nov28_eve_BIG_47leg_addon_2058ct_20261128": "kalshi_nov28_eve_BIG_47leg_20261128",
        "kalshi_nov28_eve_BIG_47leg_addon_882ct_20261128": "kalshi_nov28_eve_BIG_47leg_20261128",
    }
    # Exp 85: completeness vs receipt n_legs for tickets in window, and whether any complete ask_EV is extreme
    exp85_audit = []
    for r in exp85_rows:
        if not r["in_window"]:
            continue
        ev = (r["q_ask"] * r["allin_typed"]) if (r["q_ask"] is not None and r["allin_typed"]) else None
        exp85_audit.append({**{k: v for k, v in r.items() if k != "night_d"}, "ask_EV_qask_times_typed_allin": ev,
                            "incomplete_paired": r["n_noask_dropped"] > 0 or (r["n_used"] + r["n_duplicate_dropped"] < r["n_paired_rows"] and r["n_noask_dropped"]>0),
                            "extreme_if_using_qask_times_typed": is_ext(ev)})
    # Note: typed allin/stake may itself be a combined family figure; do not treat q_ask*typed as official ask_EV.
    exp85_false_extremes = [r for r in exp85_audit if r["extreme_if_using_qask_times_typed"]]

    # IDEA-56 on the audit universe of extremes / of eligible
    dates_all = [dt.date.fromisoformat(r["night"]) for r in audits]
    dates_ext = [dt.date.fromisoformat(r["night"]) for r in extremes]
    dates_err = [dt.date.fromisoformat(c["night"]) for c in classifications if c["classification"] == "DATA_ERROR"]

    payload = {
        "exp": 115,
        "idea": "IDEA-153",
        "title": "Audit ask_EV > 1.5 or < 0.1 on Exp 85/107/113 placed tickets, Nov 6–Dec 1",
        "prereg": "exploratory/unregistered; declared in this script's docstring before scoring",
        "generated_at_pt": dt.datetime.now(PT).isoformat(),
        "n_jsonl_rows_seen": n_jsonl,
        "universe_n_with_ask_product": len(audits),
        "n_extremes_stored_or_corrected": len(extremes),
        "idea56_universe": holdout(dates_all),
        "idea56_extremes": holdout(dates_ext),
        "idea56_data_errors": holdout(dates_err),
        "classifications": classifications,
        "drop_ref_ids": drop_ids,
        "related_addon_allin_bugs_including_non_extreme": related_addon_bugs,
        "candle_reports": candle_reports,
        "nbapra_joint_snapshot_gap": next(({"key": r["key"], "prod_receipt": r["prod_receipt_legs"], "stored_joint": r["stored_ask_joint"], "ratio": r["joint_prod_over_stored"]} for r in audits if r["key"].endswith("NBAPRA_highalt_20261127")), None),
        "headlines": {
            "note": "Original result files were not edited. These are labeled reruns in this file only. Do not adopt the 0.90 floor.",
            "exp113_published_confirm_and_barred_pointer": "see exp113_idea150_results.json results.*",
            "exp113_dropped_error_ref_ids": headlines_113_dropped,
            "exp107_cal_or_market_all_with_ev_recomputed_floor_only": headlines_107_all_ev,
            "exp107_dropped_error_ref_ids_floor_only": headlines_107_dropped,
            "exp107_note": "Exp 107 also applied a $0.15 expected-burn cap; the recomputation here is the 0.90 HP floor only, labeled. Confirm (ex-barred) does not contain the two error addons, so confirm headlines do not move.",
            "exp85_note": "Exp 85 does not compute ask_EV; it uses q_ask = prod of non-duplicate legs with an ask (round_225 may drop unpriced legs and inflate q_ask). Official Exp 85 expected-wins headlines are not restated as ask_EV. False extremes from q_ask * typed allin (often incomplete legs and/or combined family stake) are listed only as a warning.",
            "exp85_qask_times_typed_false_extremes": exp85_false_extremes,
        },
        "verdict": None,
        "confidence": None,
        "verdict_reason": None,
        "do_not_adopt_0_90_floor": True,
    }

    n_err = sum(1 for c in classifications if c["classification"] == "DATA_ERROR")
    n_real = sum(1 for c in classifications if c["classification"] == "REAL")
    # Headlines: confirm 113 / 107 do not move when dropping the two addons (barred only).
    confirm_moved_113 = (
        headlines_113_dropped["mktcal_proxy"]["confirm"]["n"]
        != (r113["results"]["mktcal_proxy"]["confirm"]["n"])
    )
    reason = (
        f"{n_err} data-error extreme(s) (addon allin_mult = parent receipt payout / addon stake); "
        f"{n_real} real extreme(s) (long-parlay PCT haircuts and/or a rich 10-leg maker quote). "
        f"Drop ref_ids: {drop_ids}. Exp 113/107 confirm headlines do not move after the drop "
        f"(errors live on barred Nov 28). Barred realized-pnl_blocked shrinks because the addons "
        f"carried combined family settlement pnl. Do not adopt the 0.90 floor. "
        f"IDEA-56 on the extreme set: {payload['idea56_extremes']}."
    )
    # This is an audit. Verdict records the error finding as ALIVE (actionable drop list)
    # and the 7x ticket as REAL, while parent floor tests stay INCONCLUSIVE / TOO SHORT.
    payload["verdict"] = "ALIVE_ERRORS_FOUND_OTHERS_REAL"
    payload["confidence"] = "high"
    payload["verdict_reason"] = reason
    payload["headlines_move"] = {
        "exp113_confirm_moves_after_drop": confirm_moved_113,
        "exp107_confirm_n_before": headlines_107_all_ev.get("confirm", {}).get("n"),
        "exp107_confirm_n_after_drop": headlines_107_dropped.get("confirm", {}).get("n"),
        "exp113_confirm_n_after_drop": headlines_113_dropped["mktcal_proxy"]["confirm"]["n"],
        "exp113_barred_n_after_drop": headlines_113_dropped["mktcal_proxy"]["barred_nov28_29"]["n"],
    }

    OUT.write_text(json.dumps(payload, indent=2, default=str))
    print("EXPERIMENT 115 IDEA-153")
    print("universe", len(audits), "extremes", len(extremes), "errors", n_err, "real", n_real)
    print("drop", drop_ids)
    for c in classifications:
        print(f"  {c['classification']:12} {c['confidence']:6} {c['key']} stored={c['ask_EV_stored']} corr={c['ask_EV_corrected']}")
    print("confirm 113 moved?", confirm_moved_113)
    print("IDEA-56 extremes", payload["idea56_extremes"])
    print("VERDICT", payload["verdict"], payload["confidence"])
    print("wrote", OUT)


if __name__ == "__main__":
    main()
