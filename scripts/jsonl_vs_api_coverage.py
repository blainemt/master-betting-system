#!/usr/bin/env python3
"""Read-only coverage check: jsonl vs Kalshi live + historical tiers.

Prints unique jsonl tickers vs API tickets, fill-based window P&L, and a
lifetime walk from /historical/positions. Published book P&L must walk back
to fills, settlements, and historical positions — not to a sum of jsonl `pnl`.

Uses only GET requests via /tmp/kq.py. Never places, amends, or cancels.

The live portfolio endpoints only keep recent activity. /historical/cutoff
says trades and settled markets older than that timestamp live in the
historical tier. Union /historical/fills (deduped on fill_id) with
/portfolio/fills so a moving cutoff cannot silently drop tickets.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from zoneinfo import ZoneInfo

PT = ZoneInfo("America/Los_Angeles")
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_JSONL = ROOT / "data" / "real_kalshi_combos.jsonl"
# First fills for the published -$629.39 window are on 2026-09-23 (the Sep 24
# and Sep 26 no-fill tickets). This is the "Sep 26–now" window in LEDGER/Blindspots,
# including those two late-September tickets.
WINDOW_START_DEFAULT = "2026-09-23T00:00:00Z"

# Ticker-prefix labels for historical-tier events. Kalshi does not flag who
# placed a trade. These are guesses from the market family, not proof.
LOOKS_MANUAL_PREFIXES = {
    "KXWCGAME": "World Cup game; looks like a manual event bet, not a bot parlay",
    "KXWCTEAMTOTAL": "World Cup team total; looks like a manual event bet",
    "KXWCADVANCE": "World Cup advance; looks like a manual event bet",
    "KXNEXTTEAMNBA": "NBA next-team (LeBron) market; looks like a manual event bet",
    "BTCMINY": "BTC year-end market; looks like a manual event bet",
}


def D(x) -> Decimal:
    if x is None:
        return Decimal("0")
    if isinstance(x, Decimal):
        return x
    return Decimal(str(x))


def money(x, n=6) -> Decimal:
    q = Decimal(10) ** -n
    return D(x).quantize(q, rounding=ROUND_HALF_UP)


def usd(x, n=2) -> str:
    return f"${money(x, n):,.{n}f}"


def jsonl_ticker(row: dict):
    return row.get("market_ticker") or row.get("ticker") or row.get("market") or row.get("mve")


def load_jsonl(path: Path):
    rows = []
    with path.open() as f:
        for i, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as e:
                raise SystemExit(f"invalid JSONL at {path}:{i}: {e}")
    return rows


def parse_ts(ts):
    if not ts:
        return None
    if isinstance(ts, datetime):
        dt = ts
    else:
        s = str(ts)
        if s.endswith("Z"):
            s = s.replace("Z", "+00:00")
        dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def ts_iso(ts) -> str | None:
    dt = parse_ts(ts)
    return dt.isoformat() if dt else None


def label_historical_event(event_ticker: str) -> dict:
    """Guess manual vs unlabeled from the ticker family. Not an API placer field."""
    prefix = (event_ticker or "").split("-")[0]
    if prefix in LOOKS_MANUAL_PREFIXES:
        return {
            "label": "looks_manual",
            "confidence": "guess",
            "reason": LOOKS_MANUAL_PREFIXES[prefix],
        }
    return {
        "label": "unlabeled",
        "confidence": "unknown",
        "reason": (
            "No placer field on the API. KXMVE parlays are not in the current "
            "placement receipts; could be Blaine manual or an earlier bot. "
            "Do not use as model OOS evidence."
        ),
    }


def type_tickets(fills, settlements, positions, hist_market_positions=None):
    """Fill-based ticket cash flows.

    Stake = open cost + open fees.
    Held-to-expiry payout = settlement.revenue / 100 (revenue is cents).
    Mid-flight close of a long YES is booked at yes_price * count - close fee;
    a later formal settlement on a fully closed ticket is not counted again.

    Tickets that have aged out of /portfolio/settlements use
    /historical/positions market rows: all-in pnl = realized_pnl_dollars
    minus fees_paid_dollars (realized is ex-fee on this account).
    """
    by_fill = defaultdict(list)
    for f in fills:
        by_fill[f["ticker"]].append(f)
    for t in by_fill:
        by_fill[t].sort(key=lambda x: x["created_time"])

    by_sett = {}
    for s in settlements:
        if s["ticker"] in by_sett:
            raise SystemExit(f"duplicate settlement for {s['ticker']}")
        by_sett[s["ticker"]] = s

    hist_mkt = {}
    for p in hist_market_positions or []:
        hist_mkt[p["ticker"]] = p

    mpos = positions if isinstance(positions, list) else (positions.get("market_positions") or [])
    open_tickers = {p["ticker"] for p in mpos if D(p.get("position_fp") or 0) != 0}
    tickers = set(by_fill) | set(by_sett) | open_tickers | set(hist_mkt)
    out = []
    for ticker in sorted(tickers):
        fs = by_fill.get(ticker, [])
        s = by_sett.get(ticker)
        hp = hist_mkt.get(ticker)
        open_cnt = open_cost = open_fee = Decimal("0")
        close_proceeds = close_fee = close_cnt = Decimal("0")
        opened_side = None
        first = last = None
        order_ids = []
        method_hint = None

        for f in fs:
            action, side = f["action"], f["side"]
            cnt = D(f["count_fp"])
            yes = D(f["yes_price_dollars"])
            no = D(f.get("no_price_dollars") or (Decimal("1") - yes))
            fee = D(f["fee_cost"])
            ts = f["created_time"]
            first = ts if first is None else min(first, ts)
            last = ts if last is None else max(last, ts)
            if f.get("order_id"):
                order_ids.append(f["order_id"])
            if action == "buy" and side == "yes":
                opened_side = opened_side or "yes"
                open_cnt += cnt
                open_cost += money(cnt * yes)
                open_fee += fee
            elif action == "sell" and side == "no":
                if opened_side is None and open_cnt == 0:
                    opened_side = "no"
                    open_cnt += cnt
                    open_cost += money(cnt * no)
                    open_fee += fee
                else:
                    close_cnt += cnt
                    close_proceeds += money(cnt * yes)
                    close_fee += fee
            elif action == "buy" and side == "no":
                opened_side = opened_side or "no"
                open_cnt += cnt
                open_cost += money(cnt * no)
                open_fee += fee
            elif action == "sell" and side == "yes":
                close_cnt += cnt
                close_proceeds += money(cnt * yes)
                close_fee += fee
            else:
                raise SystemExit(f"unhandled fill action/side {action}/{side} on {ticker}")

        if not fs and s:
            yes_cnt, no_cnt = D(s.get("yes_count_fp") or 0), D(s.get("no_count_fp") or 0)
            yes_cost = D(s.get("yes_total_cost_dollars") or 0)
            no_cost = D(s.get("no_total_cost_dollars") or 0)
            fee = D(s.get("fee_cost") or 0)
            if yes_cnt > 0:
                opened_side = "yes"
                open_cnt, open_cost, open_fee = yes_cnt, yes_cost, fee
            elif no_cnt > 0:
                opened_side = "no"
                open_cnt, open_cost, open_fee = no_cnt, no_cost, fee
            else:
                raise SystemExit(f"unhandled no-fill settlement {ticker}")
            first = last = s.get("settled_time")
            method_hint = f"held_to_settlement_{opened_side}_no_fill"
        elif not fs and hp and D(hp.get("position_fp") or 0) == 0:
            traded = D(hp.get("total_traded_dollars") or 0)
            fee = D(hp.get("fees_paid_dollars") or 0)
            opened_side = "yes"
            open_cnt = D(1)
            open_cost, open_fee = traded, fee
            first = last = hp.get("last_updated_ts")
            method_hint = "held_to_settlement_yes_hist_position_only"

        stake = open_cost + open_fee
        payout_sett = Decimal("0")
        market_result = settled_time = None
        if s:
            market_result = s.get("market_result")
            settled_time = s.get("settled_time")
            payout_sett = money(D(s.get("revenue") or 0) / Decimal(100))

        is_open = ticker in open_tickers and s is None
        if is_open and close_cnt == 0:
            method, pnl, won, closed = "open_position", None, None, False
        elif close_cnt > 0:
            method = "close_long_yes" if opened_side == "yes" else "close_long_no"
            pnl = money((close_proceeds - close_fee) - stake)
            won, closed, is_open = bool(pnl > 0), True, False
        elif s:
            method = method_hint or f"held_to_settlement_{opened_side or 'yes'}"
            pnl = money(payout_sett - stake)
            won, closed, is_open = bool(payout_sett > 0), True, False
        elif hp and D(hp.get("position_fp") or 0) == 0:
            method = method_hint or f"held_to_settlement_{opened_side or 'yes'}_hist_position"
            realized = D(hp.get("realized_pnl_dollars") or 0)
            fees_paid = D(hp.get("fees_paid_dollars") or 0)
            pnl = money(realized - fees_paid)
            payout_sett = money(realized + open_cost)  # realized is ex-fee: payout - cost
            won, closed, is_open = bool(realized > 0), True, False
            settled_time = settled_time or hp.get("last_updated_ts")
            if first is None:
                first = last = settled_time
        else:
            method, pnl, won, closed = "unknown", None, None, False

        out.append({
            "ticker": ticker,
            "opened_side": opened_side,
            "method": method,
            "n_fills": len(fs),
            "open_cnt": float(open_cnt),
            "open_cost": float(money(open_cost)),
            "open_fee": float(money(open_fee)),
            "stake": float(money(stake)),
            "close_proceeds": float(money(close_proceeds)),
            "close_fee": float(money(close_fee)),
            "payout_sett": float(money(payout_sett)),
            "pnl": None if pnl is None else float(money(pnl)),
            "won": won,
            "closed": closed,
            "is_open": bool(is_open),
            "first": first,
            "last": last,
            "settled": settled_time,
            "market_result": market_result,
            "order_ids": order_ids,
        })
    return out


def union_by_id(primary, extra, key):
    """Concatenate lists, dropping extra rows whose `key` is already present."""
    seen = {r[key] for r in primary if r.get(key) is not None}
    out = list(primary)
    n_dup = 0
    for r in extra:
        kid = r.get(key)
        if kid is not None and kid in seen:
            n_dup += 1
            continue
        if kid is not None:
            seen.add(kid)
        out.append(r)
    return out, n_dup


def apply_fake_cutoff(data: dict, cutoff_iso: str) -> dict:
    """Simulate the historical tier moving forward.

    Rows with timestamps earlier than cutoff are taken off the live endpoints
    and appended to the historical buckets (fills, plus a synthetic
    historical_settlements list — the real API has no /historical/settlements).
    Historical positions already in the payload are left as they are.
    """
    cutoff = parse_ts(cutoff_iso)
    if cutoff is None:
        raise ValueError(f"bad cutoff: {cutoff_iso}")

    def before(ts):
        dt = parse_ts(ts)
        return dt is not None and dt < cutoff

    live_fills, moved_fills = [], []
    for f in data.get("fills") or []:
        (moved_fills if before(f.get("created_time")) else live_fills).append(f)
    hist_fills, _ = union_by_id(list(data.get("historical_fills") or []), moved_fills, "fill_id")

    live_setts, moved_setts = [], []
    for s in data.get("settlements") or []:
        (moved_setts if before(s.get("settled_time")) else live_setts).append(s)
    hist_setts, _ = union_by_id(list(data.get("historical_settlements") or []), moved_setts, "ticker")

    out = dict(data)
    out["fills"] = live_fills
    out["historical_fills"] = hist_fills
    out["settlements"] = live_setts
    out["historical_settlements"] = hist_setts
    out["fake_cutoff"] = cutoff_iso
    out["fake_cutoff_moved_fills"] = len(moved_fills)
    out["fake_cutoff_moved_settlements"] = len(moved_setts)
    return out


def historical_positions_summary(event_positions):
    rows = []
    totals = {
        "n": 0,
        "realized": Decimal("0"),
        "fees": Decimal("0"),
        "net": Decimal("0"),
        "traded": Decimal("0"),
        "wins": 0,
        "win_realized": Decimal("0"),
        "by_label": {},
    }
    winners = []
    losers = []
    for p in event_positions or []:
        realized = D(p.get("realized_pnl_dollars") or 0)
        fees = D(p.get("fees_paid_dollars") or 0)
        traded = D(p.get("total_cost_dollars") or 0)
        net = realized - fees
        lab = label_historical_event(p.get("event_ticker") or "")
        rec = {
            "event_ticker": p.get("event_ticker"),
            "realized": realized,
            "fees": fees,
            "net": net,
            "traded": traded,
            **lab,
        }
        rows.append(rec)
        totals["n"] += 1
        totals["realized"] += realized
        totals["fees"] += fees
        totals["net"] += net
        totals["traded"] += traded
        if realized > 0:
            totals["wins"] += 1
            totals["win_realized"] += realized
            winners.append(rec)
        losers.append(rec)
        bucket = totals["by_label"].setdefault(
            lab["label"],
            {"n": 0, "realized": Decimal("0"), "fees": Decimal("0"), "net": Decimal("0"), "traded": Decimal("0")},
        )
        bucket["n"] += 1
        bucket["realized"] += realized
        bucket["fees"] += fees
        bucket["net"] += net
        bucket["traded"] += traded
    winners.sort(key=lambda r: r["realized"], reverse=True)
    losers.sort(key=lambda r: r["realized"])
    totals["winners"] = winners
    totals["largest_losers"] = losers[:8]
    totals["looks_manual"] = [r for r in rows if r["label"] == "looks_manual"]
    return totals


def get_req():
    src = Path("/tmp/kq.py").read_text().split("import sys")[0]
    ns = {}
    exec(src, ns)  # noqa: S102 — existing signed helper
    return ns["req"]


def allpages(req, path, key, limit=200):
    out, cur = [], None
    for _ in range(80):
        p = path + ("&" if "?" in path else "?") + f"limit={limit}"
        if cur:
            p += "&cursor=" + cur
        st, j = req("GET", p)
        if st != 200:
            raise SystemExit(f"HTTP {st} {path} {str(j)[:300]}")
        out.extend(j.get(key) or [])
        cur = j.get("cursor") or None
        if not cur:
            break
        time.sleep(0.05)
    else:
        raise SystemExit(f"pagination overflow on {path}")
    return out


def allpages_multi(req, path, keys, limit=200):
    bags = {k: [] for k in keys}
    cur = None
    for _ in range(80):
        p = path + ("&" if "?" in path else "?") + f"limit={limit}"
        if cur:
            p += "&cursor=" + cur
        st, j = req("GET", p)
        if st != 200:
            raise SystemExit(f"HTTP {st} {path} {str(j)[:300]}")
        for k in keys:
            bags[k].extend(j.get(k) or [])
        cur = j.get("cursor") or None
        if not cur:
            break
        time.sleep(0.05)
    else:
        raise SystemExit(f"pagination overflow on {path}")
    return bags


def pull_live():
    req = get_req()

    def get(path):
        if not path.startswith("/trade-api/v2/"):
            raise SystemExit(f"refusing non-trade-api path: {path}")
        st, j = req("GET", path)
        if st != 200:
            raise SystemExit(f"HTTP {st} {path} {str(j)[:300]}")
        return j

    bal = get("/trade-api/v2/portfolio/balance")
    fills = allpages(req, "/trade-api/v2/portfolio/fills", "fills")
    settlements = allpages(req, "/trade-api/v2/portfolio/settlements", "settlements")
    orders = allpages(req, "/trade-api/v2/portfolio/orders", "orders", limit=100)
    deposits = allpages(req, "/trade-api/v2/portfolio/deposits", "deposits")
    withdrawals = allpages(req, "/trade-api/v2/portfolio/withdrawals", "withdrawals")
    pos = get("/trade-api/v2/portfolio/positions?count_filter=position&limit=200")
    resting = allpages(req, "/trade-api/v2/portfolio/orders?status=resting", "orders")
    cutoff = get("/trade-api/v2/historical/cutoff")
    hist_fills = allpages(req, "/trade-api/v2/historical/fills", "fills")
    hist_pos = allpages_multi(
        req, "/trade-api/v2/historical/positions",
        ["event_positions", "market_positions"],
    )
    return {
        "pulled_at_pt": datetime.now(PT).isoformat(timespec="seconds"),
        "balance": bal,
        "fills": fills,
        "settlements": settlements,
        "orders": orders,
        "deposits": deposits,
        "withdrawals": withdrawals,
        "positions": pos,
        "resting": resting,
        "historical_cutoff": cutoff,
        "historical_fills": hist_fills,
        "historical_event_positions": hist_pos.get("event_positions") or [],
        "historical_market_positions": hist_pos.get("market_positions") or [],
        "historical_settlements": [],
    }


def _load_json(path: Path):
    return json.loads(path.read_text())


def load_from_dir(raw_dir: Path):
    raw_dir = Path(raw_dir)

    def maybe(*names):
        for n in names:
            p = raw_dir / n
            if p.exists():
                return _load_json(p)
        return None

    pos = maybe("positions_all.json", "positions.json") or {"market_positions": []}
    return {
        "pulled_at_pt": None,
        "balance": maybe("balance.json") or {},
        "fills": maybe("fills.json") or [],
        "settlements": maybe("settlements.json") or [],
        "orders": maybe("orders.json") or [],
        "deposits": maybe("deposits.json") or [],
        "withdrawals": maybe("withdrawals.json") or [],
        "positions": pos,
        "resting": maybe("orders_resting.json") or [],
        "historical_cutoff": maybe("historical_cutoff.json", "cutoff.json") or {},
        "historical_fills": maybe("historical_fills.json") or [],
        "historical_event_positions": maybe("historical_event_positions.json") or [],
        "historical_market_positions": maybe("historical_market_positions.json") or [],
        "historical_settlements": maybe("historical_settlements.json") or [],
        "meta": maybe("pull_meta.json") or {},
    }


def capital(rows, status="applied"):
    app = [r for r in rows if r.get("status") == status]
    gross = sum(D(r.get("amount_cents") or 0) for r in app)
    fees = sum(D(r.get("fee_cents") or 0) for r in app)
    return len(app), gross / 100, fees / 100, (gross - fees) / 100


def jsonl_per_ticket_pnl(rows):
    """One realized figure per ticker: prefer a close-row pnl, else a settlement pnl.

    Post-cash-out settlement rows are stored as pnl 0 so they must not overwrite
    the close row. Rows with no pnl are ignored.
    """
    by = defaultdict(list)
    for r in rows:
        t = jsonl_ticker(r)
        if t:
            by[t].append(r)
    out = {}
    for t, evs in by.items():
        close_p = next((r.get("pnl") for r in evs if r.get("event") == "close" and r.get("pnl") is not None), None)
        sett_p = next((r.get("pnl") for r in evs if r.get("event") == "settlement" and r.get("pnl") is not None), None)
        if close_p is not None:
            out[t] = D(close_p)
        elif sett_p is not None:
            out[t] = D(sett_p)
    return out


def ticket_time(t):
    return parse_ts(t.get("first") or t.get("settled") or t.get("last"))


def in_window(t, window_start):
    dt = ticket_time(t)
    if dt is None:
        return False
    return dt >= window_start


def compute_book(data, jsonl_rows=None, window_start=WINDOW_START_DEFAULT, fake_cutoff=None):
    """Build the coverage / P&L walk. Pure; safe to call from tests."""
    if fake_cutoff:
        data = apply_fake_cutoff(data, fake_cutoff)

    window_start_dt = parse_ts(window_start)
    rows = jsonl_rows or []
    jset = set(filter(None, (jsonl_ticker(r) for r in rows)))

    live_fills = list(data.get("fills") or [])
    hist_fills = list(data.get("historical_fills") or [])
    fills, n_fill_dups = union_by_id(live_fills, hist_fills, "fill_id")
    live_setts = list(data.get("settlements") or [])
    hist_setts = list(data.get("historical_settlements") or [])
    settlements, n_sett_dups = union_by_id(live_setts, hist_setts, "ticker")
    hist_mkt = list(data.get("historical_market_positions") or [])
    hist_evt = list(data.get("historical_event_positions") or [])

    tickets = type_tickets(fills, settlements, data.get("positions") or {}, hist_mkt)
    window_tickets = [t for t in tickets if in_window(t, window_start_dt)]
    realized = [t for t in window_tickets if t["pnl"] is not None]
    opens = [t for t in tickets if t["is_open"] or (t["pnl"] is None and t in window_tickets)]
    # open tickets belong in the window account even if first is after start (they will be)
    opens = [t for t in tickets if t["is_open"]]
    aset = {t["ticker"] for t in window_tickets} | {t["ticker"] for t in opens}
    sum_pnl = sum(D(t["pnl"]) for t in realized)
    sum_stake = sum(D(t["stake"]) for t in realized)
    wins = [t for t in realized if t["won"]]
    matched = [t for t in realized if t["ticker"] in jset]
    api_only = [t for t in realized if t["ticker"] not in jset]
    hist_sum = historical_positions_summary(hist_evt)

    # Overlap: window tickers that also appear in historical market positions.
    # Their P&L is in both the window fill-based figure and hist event net.
    hist_mkt_tickers = {p["ticker"] for p in hist_mkt}
    overlap = [t for t in realized if t["ticker"] in hist_mkt_tickers]
    overlap_pnl = sum(D(t["pnl"]) for t in overlap)

    bal = data.get("balance") or {}
    cash = D(bal.get("balance_dollars") or 0)
    mark = D(bal.get("portfolio_value") or 0) / 100
    n_dep, dep_g, dep_f, dep_n = capital(data.get("deposits") or [])
    n_wd, wd_g, wd_f, wd_n = capital(data.get("withdrawals") or [])
    net_cap = dep_n - wd_g
    implied_life = (cash + mark) - net_cap
    # Lifetime realized = historical all-in + window fill-based, minus overlap.
    lifetime_pnl = hist_sum["net"] + sum_pnl - overlap_pnl
    lifetime_gap = lifetime_pnl - implied_life

    raw_jsonl_pnl = sum(D(r["pnl"]) for r in rows if r.get("pnl") is not None)
    n_jsonl_pnl = sum(1 for r in rows if r.get("pnl") is not None)
    per_ticket = jsonl_per_ticket_pnl(rows)

    return {
        "window_start": window_start,
        "fake_cutoff": fake_cutoff,
        "fake_cutoff_moved_fills": data.get("fake_cutoff_moved_fills"),
        "fake_cutoff_moved_settlements": data.get("fake_cutoff_moved_settlements"),
        "historical_cutoff": data.get("historical_cutoff") or {},
        "n_live_fills": len(live_fills),
        "n_hist_fills": len(hist_fills),
        "n_union_fills": len(fills),
        "n_hist_fills_already_in_live": n_fill_dups,
        "n_live_settlements": len(live_setts),
        "n_hist_settlements": len(hist_setts),
        "n_union_settlements": len(settlements),
        "n_settlement_dups": n_sett_dups,
        "tickets": tickets,
        "window_tickets": window_tickets,
        "window_realized": realized,
        "window_opens": opens,
        "window_ticket_set": aset,
        "window_staked": sum_stake,
        "window_pnl": sum_pnl,
        "window_wins": len(wins),
        "window_losses": len(realized) - len(wins),
        "matched_n": len(matched),
        "matched_pnl": sum(D(t["pnl"]) for t in matched),
        "api_only_n": len(api_only),
        "api_only_pnl": sum(D(t["pnl"]) for t in api_only),
        "overlap_n": len(overlap),
        "overlap_tickers": [t["ticker"] for t in overlap],
        "overlap_pnl": overlap_pnl,
        "hist": hist_sum,
        "cash": cash,
        "mark": mark,
        "open_stake": sum(D(t["stake"]) for t in opens),
        "open_cost": sum(D(t["open_cost"]) for t in opens),
        "n_dep": n_dep, "dep_gross": dep_g, "dep_fees": dep_f, "dep_net": dep_n,
        "n_wd": n_wd, "wd_gross": wd_g, "wd_fees": wd_f,
        "net_deposits": net_cap,
        "implied_lifetime": implied_life,
        "lifetime_pnl": lifetime_pnl,
        "lifetime_gap": lifetime_gap,
        "lifetime_ties_within_1": abs(lifetime_gap) <= Decimal("1"),
        "jset": jset,
        "aset": aset,
        "jsonl_rows": len(rows),
        "raw_jsonl_pnl": raw_jsonl_pnl,
        "n_jsonl_pnl": n_jsonl_pnl,
        "per_ticket_jsonl": per_ticket,
        "per_ticket_jsonl_sum": sum(per_ticket.values()),
        "n_orders": len(data.get("orders") or []),
        "n_resting": len(data.get("resting") or []),
        "n_deposits_raw": len(data.get("deposits") or []),
        "n_withdrawals_raw": len(data.get("withdrawals") or []),
    }


def report(data, jsonl_path: Path, window_start=WINDOW_START_DEFAULT, fake_cutoff=None):
    now = data.get("pulled_at_pt") or data.get("meta", {}).get("pulled_at_pt") or datetime.now(PT).isoformat(timespec="seconds")
    rows = load_jsonl(jsonl_path) if jsonl_path and Path(jsonl_path).exists() else []
    b = compute_book(data, rows, window_start=window_start, fake_cutoff=fake_cutoff)
    cutoff = b["historical_cutoff"]

    print("Kalshi jsonl vs API coverage")
    print(f"as of {now} (America/Los_Angeles)")
    print(f"jsonl file: {jsonl_path}")
    if fake_cutoff:
        print(f"FAKE CUTOFF in effect: {fake_cutoff}  "
              f"(moved fills {b['fake_cutoff_moved_fills']}, "
              f"settlements {b['fake_cutoff_moved_settlements']})")
    print()
    print("Historical cutoff (from /historical/cutoff)")
    if cutoff:
        print(f"  trades_created_ts              {cutoff.get('trades_created_ts')}")
        print(f"  market_settled_ts              {cutoff.get('market_settled_ts')}")
        print(f"  market_positions_last_updated  {cutoff.get('market_positions_last_updated_ts')}")
        print(f"  orders_updated_ts              {cutoff.get('orders_updated_ts')}")
    else:
        print("  (not in this payload)")
    print(f"  /portfolio/fills               {b['n_live_fills']}")
    print(f"  /historical/fills              {b['n_hist_fills']}  "
          f"({b['n_hist_fills_already_in_live']} also in the live set; "
          f"{b['n_hist_fills'] - b['n_hist_fills_already_in_live']} historical-only)")
    print(f"  unioned fills (deduped on fill_id)  {b['n_union_fills']}")
    print()
    print("Live account")
    print(f"  cash                 {usd(b['cash'], 4)}")
    print(f"  open mark            {usd(b['mark'], 4)}  (API portfolio_value in cents / 100)")
    print(f"  cash + mark          {usd(b['cash'] + b['mark'], 4)}")
    print(f"  open tickets         {len(b['window_opens'])}")
    for t in b["window_opens"]:
        print(f"    {t['ticker']}  all-in {usd(t['stake'], 4)}")
    print(f"  open all-in cost     {usd(b['open_stake'], 4)}  (contract cost {usd(b['open_cost'], 4)} + fees)")
    print(f"  resting orders       {b['n_resting']}")
    print()
    print("Ticket coverage (window, unioned API)")
    print(f"  window start                   {b['window_start']}")
    print(f"  jsonl lines                    {b['jsonl_rows']}")
    print(f"  jsonl unique tickers           {len(b['jset'])}")
    print(f"  API unique window tickets      {len(b['aset'])}")
    print(f"  jsonl ∩ API                    {len(b['jset'] & b['aset'])}")
    print(f"  API only                       {len(b['aset'] - b['jset'])}")
    print(f"  jsonl only                     {len(b['jset'] - b['aset'])}")
    for t in sorted(b["jset"] - b["aset"]):
        print(f"    {t}")
    print()
    print("Fill-based window book (Sep 23 fill / Sep 24 settlement through now)")
    print(f"  realized tickets     {len(b['window_realized'])}   "
          f"(wins {b['window_wins']}, losses {b['window_losses']})")
    print(f"  staked               {usd(b['window_staked'], 2)}  ({usd(b['window_staked'], 4)} unrounded)")
    print(f"  realized P&L         {usd(b['window_pnl'], 2)}  ({usd(b['window_pnl'], 4)} unrounded)")
    print(f"  jsonl-matched        {b['matched_n']} tickets, P&L {usd(b['matched_pnl'], 2)}")
    print(f"  API-only             {b['api_only_n']} tickets, P&L {usd(b['api_only_pnl'], 2)}")
    if b["overlap_n"]:
        print(f"  overlap with hist positions  {b['overlap_n']} tickets, "
              f"P&L {usd(b['overlap_pnl'], 4)}  (counted in both window and hist; "
              "subtracted once in the lifetime walk)")
        for t in b["overlap_tickers"]:
            print(f"    {t}")
    print()
    print("Historical-tier positions (/historical/positions event_positions)")
    h = b["hist"]
    print(f"  events               {h['n']}")
    print(f"  realized (ex-fee)    {usd(h['realized'], 2)}  ({usd(h['realized'], 4)} unrounded)")
    print(f"  fees                 {usd(h['fees'], 2)}  ({usd(h['fees'], 4)} unrounded)")
    print(f"  net (realized−fees)  {usd(h['net'], 2)}  ({usd(h['net'], 4)} unrounded)")
    print(f"  traded               {usd(h['traded'], 2)}")
    print(f"  winning events       {h['wins']}  realized {usd(h['win_realized'], 2)}")
    print("  largest losers (realized, ex-fee):")
    for r in h["largest_losers"][:5]:
        print(f"    {r['event_ticker']}  realized {usd(r['realized'], 2)}  "
              f"fees {usd(r['fees'], 2)}  net {usd(r['net'], 2)}  traded {usd(r['traded'], 2)}")
    print("  Labels (guess from ticker family; the API does not say who placed them):")
    for lab, bucket in h["by_label"].items():
        print(f"    {lab}: {bucket['n']} events, net {usd(bucket['net'], 2)}")
    if h["looks_manual"]:
        print("    looks_manual events:")
        for r in h["looks_manual"]:
            print(f"      {r['event_ticker']}  net {usd(r['net'], 2)}  — {r['reason']}  [{r['confidence']}]")
    print()
    print("Lifetime walk (publish this next to the window)")
    print(f"  hist net + window − overlap  {usd(b['lifetime_pnl'], 2)}  ({usd(b['lifetime_pnl'], 4)} unrounded)")
    print(f"  cash + mark − net deposits   {usd(b['implied_lifetime'], 2)}  ({usd(b['implied_lifetime'], 4)} unrounded)")
    print(f"  difference                   {usd(b['lifetime_gap'], 4)}  "
          f"{'TIES within $1' if b['lifetime_ties_within_1'] else 'DOES NOT TIE within $1'}")
    print()
    print("Jsonl pnl fields (NOT the live book)")
    print(f"  rows with pnl        {b['n_jsonl_pnl']}")
    print(f"  sum of pnl fields    {usd(b['raw_jsonl_pnl'], 2)}  ({usd(b['raw_jsonl_pnl'], 4)} unrounded)")
    print(f"  per-ticket jsonl P&L {usd(b['per_ticket_jsonl_sum'], 2)}  "
          f"({len(b['per_ticket_jsonl'])} tickers; prefers close-row pnl over a later $0 settlement)")
    print("  Do not publish book P&L from jsonl alone. Walk any published figure "
          "from live fills, settlements, and historical positions in the same paragraph.")
    print()
    print("Capital (not betting P&L)")
    print(f"  deposits applied     {b['n_dep']}  gross {usd(b['dep_gross'], 2)}  fees {usd(b['dep_fees'], 2)}  net {usd(b['dep_net'], 2)}")
    print(f"  withdrawals applied  {b['n_wd']}  {usd(b['wd_gross'], 2)}")
    print(f"  net deposits         {usd(b['net_deposits'], 2)}")
    print()
    print("API payload counts")
    print(f"  live fills {b['n_live_fills']}  hist fills {b['n_hist_fills']}  "
          f"live settlements {b['n_live_settlements']}  "
          f"hist event positions {h['n']}  "
          f"orders {b['n_orders']}  deposits {b['n_deposits_raw']}  "
          f"withdrawals {b['n_withdrawals_raw']}")
    return 0 if b["lifetime_ties_within_1"] else 2


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--jsonl", type=Path, default=DEFAULT_JSONL)
    p.add_argument("--from-dir", type=Path, help="Load a prior raw pull instead of hitting the API")
    p.add_argument("--window-start", default=WINDOW_START_DEFAULT,
                   help="UTC timestamp; window tickets are those with first fill/settlement "
                        "on or after this time (default: %(default)s)")
    p.add_argument("--fake-cutoff", default=None,
                   help="Pretend /historical/cutoff has advanced to this UTC timestamp "
                        "(e.g. 2026-11-01T00:00:00Z). Live rows before it are moved to "
                        "the historical buckets; the unioned window P&L must not change.")
    args = p.parse_args(argv)
    if args.from_dir:
        data = load_from_dir(args.from_dir)
        if data.get("meta", {}).get("pulled_at_pt"):
            data["pulled_at_pt"] = data["meta"]["pulled_at_pt"]
    else:
        data = pull_live()
    return report(data, args.jsonl, window_start=args.window_start, fake_cutoff=args.fake_cutoff)


if __name__ == "__main__":
    sys.exit(main())
