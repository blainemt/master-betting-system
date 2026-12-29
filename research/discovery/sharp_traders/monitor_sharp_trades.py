#!/usr/bin/env python3
"""Zero-LLM-token live monitor of verified Polymarket sports sharps.

Reads verified_sharp_wallets.json, pulls each wallet's LIVE open positions
(/v2/positions?status=OPEN, keeping rows whose status == OPEN; settled-unredeemed
REDEEMABLE rows are excluded) and recent trades (/v2/activity?type=TRADE), then
builds per-market / per-side sharp consensus.

Outputs (research only; never places orders, never touches local DBs):
  live_sharp_consensus.json          latest snapshot
  corpus/sharp_monitor_history.jsonl  compact append-only snapshot log
  corpus/sharp_monitor_status.json   last-run status

Usage:
  python3 monitor_sharp_trades.py --once            # fetch + write snapshot
  python3 monitor_sharp_trades.py --status          # show last run status
  python3 monitor_sharp_trades.py --loop --interval 300   # optional continuous mode
"""
import argparse, json, os, sys, threading, time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from harvest_polymarket_sports_traders import classify_sport, classify_type  # noqa: E402

VERIFIED = os.path.join(HERE, "verified_sharp_wallets.json")
OUT = os.path.join(HERE, "live_sharp_consensus.json")
CORPUS = os.path.join(HERE, "corpus")
HIST = os.path.join(CORPUS, "sharp_monitor_history.jsonl")
STATUS = os.path.join(CORPUS, "sharp_monitor_status.json")
BASE = "https://data-api.polymarket.com/v2"

RECENT_TRADE_HOURS = 24
MAX_POS_PAGES = 3
TRADE_ROWS = 1000
MIN_POSITION_USDC = 100.0   # ignore dust positions when counting sharp holders
NET_BOTH_SIDES = True       # a sharp holding both sides counts only on its larger side, if net >= MIN_POSITION_USDC
WORKERS = 4
MIN_INTERVAL = 0.15

_lock = threading.Lock()
_last = [0.0]
S = requests.Session()
S.headers["User-Agent"] = "master-betting-research/1.0 (read-only)"
STATS = Counter()


def get(path, params, tries=5):
    for i in range(tries):
        with _lock:
            w = _last[0] + MIN_INTERVAL - time.time()
            if w > 0:
                time.sleep(w)
            _last[0] = time.time()
        try:
            r = S.get(BASE + path, params=params, timeout=45)
            STATS["requests"] += 1
            if r.status_code == 200:
                return r.json()
            STATS[f"http_{r.status_code}"] += 1
            if r.status_code in (429, 500, 502, 503, 504):
                ra = r.headers.get("retry-after")
                time.sleep(float(ra) if ra and ra.replace(".", "", 1).isdigit() else 1.5 * 2 ** i)
                continue
            return {"_error": r.status_code}
        except requests.RequestException:
            STATS["net_err"] += 1
            time.sleep(1.5 * 2 ** i)
    return {"_error": "retries_exhausted"}


def fetch_wallet(w):
    wallet = w["wallet"]
    rows, cursor, pages, err = [], None, 0, None
    while True:
        p = {"user": wallet, "status": "OPEN", "limit": 500, "sort_by": "TIMESTAMP"}
        if cursor:
            p["cursor"] = cursor
        d = get("/positions", p)
        if "_error" in d:
            err = d["_error"]
            break
        rows.extend(d.get("data") or [])
        pages += 1
        pg = d.get("pagination") or {}
        cursor = pg.get("next_cursor")
        if not pg.get("has_more") or not cursor or pages >= MAX_POS_PAGES:
            break
    live = [x for x in rows if x.get("status") == "OPEN" and (x.get("current_size") or 0) > 0]
    t = get("/activity", {"user": wallet, "type": "TRADE", "limit": TRADE_ROWS, "start": 1})
    trades = [] if "_error" in t else (t.get("data") or [])
    if "_error" in t and err is None:
        err = t["_error"]
    return {"wallet": wallet, "handle": w.get("handle"), "live": live, "trades": trades, "error": err,
            "redeemable_rows": sum(1 for x in rows if x.get("status") == "REDEEMABLE")}


def build(results, wallets_meta, now):
    markets = {}
    per_wallet = []
    cutoff = now - RECENT_TRADE_HOURS * 3600

    def mslot(cond, title, slug, event_slug):
        m = markets.get(cond)
        if m is None:
            sport = classify_sport(slug, title)
            m = markets[cond] = {
                "condition_id": cond, "title": title, "slug": slug, "event_slug": event_slug,
                "sport": sport, "market_type": classify_type(slug, title),
                "sides": {},
            }
        return m

    def sslot(m, outcome, idx):
        s = m["sides"].get(outcome)
        if s is None:
            s = m["sides"][outcome] = {
                "outcome": outcome, "outcome_index": idx,
                "_holders": {}, "_recent_buyers": {}, "_recent_sellers": {},
            }
        return s

    # net out wallets holding both sides of the same market
    hedged_excluded = 0
    if NET_BOTH_SIDES:
        for r in results:
            by_cond = defaultdict(list)
            for x in r["live"]:
                by_cond[x["condition_id"]].append(x)
            keep = []
            for cond, xs in by_cond.items():
                outs = defaultdict(float)
                for x in xs:
                    outs[x.get("outcome")] += x.get("entry_cost_usdc") or ((x.get("avg_price") or 0) * (x.get("current_size") or 0))
                if len(outs) <= 1:
                    keep.extend(xs)
                    continue
                best = max(outs, key=outs.get)
                net = outs[best] - sum(v for k, v in outs.items() if k != best)
                if net >= MIN_POSITION_USDC:
                    for x in xs:
                        if x.get("outcome") == best:
                            x = dict(x)
                            x["_net_note"] = round(net, 2)
                            keep.append(x)
                else:
                    hedged_excluded += 1
            r["live"] = keep

    dust_excluded = 0
    for r in results:
        wl = r["wallet"]
        live_sports = 0
        live_notional = 0.0
        for x in r["live"]:
            sport = classify_sport(x.get("slug"), x.get("title"))
            if sport == "Non-sport":
                continue
            size = x.get("current_size") or 0.0
            avg = x.get("avg_price") or 0.0
            cost = x.get("entry_cost_usdc") or (avg * size)
            if cost < MIN_POSITION_USDC:
                dust_excluded += 1
                continue
            live_sports += 1
            live_notional += cost
            m = mslot(x["condition_id"], x.get("title"), x.get("slug"), x.get("event_slug"))
            s = sslot(m, x.get("outcome"), x.get("outcome_index"))
            h = s["_holders"].setdefault(wl, {"handle": r["handle"], "shares": 0.0, "cost": 0.0, "cur_price": x.get("current_price"),
                                             "unrealized_pnl": 0.0, "first_entry_at": x.get("first_entry_at")})
            h["shares"] += size
            h["cost"] += cost
            h["unrealized_pnl"] += x.get("unrealized_pnl") or 0.0
        recent = 0
        for t in r["trades"]:
            ts = t.get("timestamp") or 0
            if ts < cutoff:
                continue
            sport = classify_sport(t.get("slug"), t.get("title"))
            if sport == "Non-sport":
                continue
            recent += 1
            m = mslot(t["condition_id"], t.get("title"), t.get("slug"), t.get("event_slug"))
            s = sslot(m, t.get("outcome"), t.get("outcome_index"))
            usd = (t.get("price") or 0.0) * (t.get("size") or 0.0)
            tgt = s["_recent_buyers"] if t.get("side") == "BUY" else s["_recent_sellers"]
            e = tgt.setdefault(wl, {"handle": r["handle"], "usd": 0.0, "shares": 0.0, "last_ts": 0})
            e["usd"] += usd
            e["shares"] += t.get("size") or 0.0
            e["last_ts"] = max(e["last_ts"], ts)
        per_wallet.append({"wallet": wl, "handle": r["handle"], "live_sports_positions": live_sports,
                           "live_entry_notional_usdc": round(live_notional, 2),
                           "recent_sports_trades_24h": recent, "error": r["error"]})

    out_markets = []
    for m in markets.values():
        sides = []
        for s in m["sides"].values():
            hs = s["_holders"]
            cost = sum(h["cost"] for h in hs.values())
            shares = sum(h["shares"] for h in hs.values())
            rb, rs = s["_recent_buyers"], s["_recent_sellers"]
            sides.append({
                "outcome": s["outcome"], "outcome_index": s["outcome_index"],
                "distinct_sharps_holding": len(hs),
                "sharp_entry_notional_usdc": round(cost, 2),
                "sharp_shares": round(shares, 2),
                "avg_entry_price": round(cost / shares, 4) if shares > 0 else None,
                "current_price": next((h["cur_price"] for h in hs.values() if h["cur_price"] is not None), None),
                "distinct_sharps_bought_24h": len(rb),
                "sharp_buy_usd_24h": round(sum(e["usd"] for e in rb.values()), 2),
                "distinct_sharps_sold_24h": len(rs),
                "sharp_sell_usd_24h": round(sum(e["usd"] for e in rs.values()), 2),
                "holders": [{"wallet": k, **{kk: (round(vv, 4) if isinstance(vv, float) else vv) for kk, vv in v.items()}} for k, v in hs.items()],
            })
        sides.sort(key=lambda s: (-s["distinct_sharps_holding"], -s["sharp_entry_notional_usdc"]))
        holders_total = sum(s["distinct_sharps_holding"] for s in sides)
        top = sides[0] if sides else None
        consensus = None
        if top and top["distinct_sharps_holding"] > 0:
            opp = sum(s["distinct_sharps_holding"] for s in sides[1:])
            consensus = {
                "side": top["outcome"],
                "sharps_on_side": top["distinct_sharps_holding"],
                "sharps_on_other_sides": opp,
                "agreement": round(top["distinct_sharps_holding"] / holders_total, 3) if holders_total else None,
                "avg_entry_price": top["avg_entry_price"],
                "notional_usdc": top["sharp_entry_notional_usdc"],
            }
        flow_top = max(sides, key=lambda s: s["distinct_sharps_bought_24h"], default=None)
        out_markets.append({
            **{k: m[k] for k in ("condition_id", "title", "slug", "event_slug", "sport", "market_type")},
            "distinct_sharps_holding_any_side": holders_total,
            "consensus": consensus,
            "recent_flow_leader_24h": ({"side": flow_top["outcome"], "distinct_sharps_bought": flow_top["distinct_sharps_bought_24h"],
                                        "buy_usd": flow_top["sharp_buy_usd_24h"]} if flow_top and flow_top["distinct_sharps_bought_24h"] else None),
            "sides": sides,
        })
    out_markets.sort(key=lambda m: (-(m["consensus"]["sharps_on_side"] if m["consensus"] else 0),
                                    -(m["consensus"]["notional_usdc"] if m["consensus"] else 0),
                                    -m["distinct_sharps_holding_any_side"],
                                    -sum(s["distinct_sharps_bought_24h"] for s in m["sides"]),
                                    -sum(s["sharp_entry_notional_usdc"] for s in m["sides"])))
    return out_markets, per_wallet, {"dust_positions_excluded": dust_excluded, "hedged_both_sides_excluded": hedged_excluded}


def run_once():
    os.makedirs(CORPUS, exist_ok=True)
    t0 = time.time()
    now = int(time.time())
    v = json.load(open(VERIFIED))
    wallets = v["wallets"]
    with ThreadPoolExecutor(WORKERS) as ex:
        results = list(ex.map(fetch_wallet, wallets))
    markets, per_wallet, excl = build(results, wallets, now)
    errors = [p for p in per_wallet if p["error"]]
    multi = [m for m in markets if m["consensus"] and m["consensus"]["sharps_on_side"] >= 2]
    snap = {
        "generated_at_utc": datetime.fromtimestamp(now, timezone.utc).isoformat(),
        "generated_at_local": datetime.fromtimestamp(now).strftime("%Y-%m-%d %H:%M:%S PT"),
        "source": "Polymarket Data API v2 /v2/positions?status=OPEN (live rows only) + /v2/activity?type=TRADE",
        "verified_wallets_tracked": len(wallets),
        "wallets_with_errors": len(errors),
        "wallets_with_live_sports_positions": sum(1 for p in per_wallet if p["live_sports_positions"] > 0),
        "live_sports_positions_total": sum(p["live_sports_positions"] for p in per_wallet),
        "markets_touched": len(markets),
        "markets_with_2plus_sharps_same_side": len(multi),
        "recent_trade_window_hours": RECENT_TRADE_HOURS,
        "min_position_usdc": MIN_POSITION_USDC,
        **excl,
        "http": dict(STATS),
        "elapsed_s": round(time.time() - t0, 1),
        "note": "Research signal only. Not wired to betting or cash-out. Sharp consensus is leaderboard-conditioned and survivorship-biased.",
        "per_wallet": per_wallet,
        "markets": markets,
    }
    tmp = OUT + ".tmp"
    with open(tmp, "w") as f:
        json.dump(snap, f, indent=1)
    os.replace(tmp, OUT)
    with open(HIST, "a") as f:
        f.write(json.dumps({"ts": now, "markets": len(markets), "multi": len(multi),
                            "live_positions": snap["live_sports_positions_total"],
                            "top": [{"title": m["title"], "consensus": m["consensus"]} for m in multi[:20]]}) + "\n")
    st = {k: snap[k] for k in ("generated_at_local", "verified_wallets_tracked", "wallets_with_errors",
                               "wallets_with_live_sports_positions", "live_sports_positions_total", "markets_touched",
                               "markets_with_2plus_sharps_same_side", "dust_positions_excluded",
                               "hedged_both_sides_excluded", "http", "elapsed_s")}
    st["ok"] = len(errors) == 0
    json.dump(st, open(STATUS, "w"), indent=1)
    print(json.dumps(st))
    for m in multi[:10]:
        c = m["consensus"]
        print(f"  {c['sharps_on_side']} sharps on '{c['side']}' (opp {c['sharps_on_other_sides']}) avg_entry={c['avg_entry_price']} "
              f"notional=${c['notional_usdc']:.0f} | {m['sport']} | {m['title']}")
    return 0 if not errors else 1


def show_status():
    if not os.path.exists(STATUS):
        print(json.dumps({"ok": False, "message": "no monitor run yet"}))
        return 1
    st = json.load(open(STATUS))
    if os.path.exists(OUT):
        st["snapshot_age_min"] = round((time.time() - os.path.getmtime(OUT)) / 60, 1)
        snap = json.load(open(OUT))
        st["top_consensus"] = [{"title": m["title"], "sport": m["sport"], **m["consensus"]}
                              for m in snap["markets"] if m["consensus"] and m["consensus"]["sharps_on_side"] >= 2][:10]
    print(json.dumps(st, indent=1))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--loop", action="store_true")
    ap.add_argument("--interval", type=int, default=300)
    a = ap.parse_args()
    if a.status:
        return show_status()
    if a.loop:
        while True:
            try:
                run_once()
            except Exception as e:  # keep looping
                print("monitor error:", e, flush=True)
            time.sleep(max(60, a.interval))
    return run_once()


if __name__ == "__main__":
    sys.exit(main())
