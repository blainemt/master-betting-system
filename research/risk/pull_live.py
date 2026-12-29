"""Read-only Kalshi pull for Risk & Bankroll. GET only. Never place, cancel, or transfer.

Writes:
  research/risk/raw_live/            live /portfolio/*
  research/risk/raw_historical/      /historical/cutoff, fills, positions, orders
  research/risk/same_game_record.json  if a sweep2-style legs cache is present
      (no candle refetch; same-game-group record + D from stored asks/results)
"""
import os, sys, json, re, time
from datetime import datetime
from zoneinfo import ZoneInfo

ROOT = "/workspace/master-betting/research/risk"
LIVE_DIR = os.path.join(ROOT, "raw_live")
HIST_DIR = os.path.join(ROOT, "raw_historical")
os.makedirs(LIVE_DIR, exist_ok=True)
os.makedirs(HIST_DIR, exist_ok=True)

sys.path.insert(0, "/workspace/master-betting/research/live_snipe/nov21_50x")
for line in open("/workspace/master-betting/config.env"):
    m = re.match(r"\s*(?:export\s+)?([A-Z_0-9]+)=(.*)", line)
    if m and m.group(1).startswith("KALSHI") and m.group(1) not in os.environ:
        v = m.group(2).strip()
        if len(v) > 1 and v[0] == v[-1] and v[0] in "\"'":
            v = v[1:-1]
        os.environ[m.group(1)] = v
sys.argv = ["x"]
import kq  # noqa: E402


def get(path, retries=6):
    last = None
    for i in range(retries):
        st, body = kq.req("GET", path)
        last = (st, body)
        if st == 200:
            return body
        if st in (429, 500, 502, 503, 504):
            time.sleep(min(10, 1.5 * (i + 1)))
            continue
        raise SystemExit("HTTP %s %s %s" % (st, path, str(body)[:200]))
    raise SystemExit("retry fail %s %s" % (path, last[0]))


def allpages(path, key, extra=""):
    out, cur = [], None
    for _ in range(80):
        p = path + ("&" if "?" in path else "?") + "limit=200" + extra + (("&cursor=" + cur) if cur else "")
        j = get(p)
        out += j.get(key, []) or []
        cur = j.get("cursor") or None
        if not cur:
            break
        time.sleep(0.08)
    return out


def maybe_refresh_same_game_record():
    """Recompute the same-game-group record from a local legs cache if present.

    Does not call the Kalshi API or refetch candle asks. Looks at, in order:
      SAME_GAME_LEGS env, the Blindspots sweep2 cache, research/risk/sweep2_legs.json.
    """
    candidates = [
        os.environ.get("SAME_GAME_LEGS"),
        "/workspace/scratch/blindspots_2026-12-01/p3/sweep2_legs.json",
        os.path.join(ROOT, "sweep2_legs.json"),
    ]
    legs = next((p for p in candidates if p and os.path.isfile(p)), None)
    if not legs:
        print(json.dumps({
            "same_game_record": "skipped",
            "reason": "no legs cache (set SAME_GAME_LEGS or place sweep2_legs.json)",
        }))
        return None
    sys.path.insert(0, ROOT)
    import same_game_model as sgm  # noqa: E402
    from pathlib import Path as _P
    tickets = sgm.load_tickets(_P(legs))
    record = sgm.compute_record(tickets)
    now = datetime.now(ZoneInfo("America/Los_Angeles")).isoformat(timespec="seconds")
    record["updated_at_pt"] = now
    record["n_tickets_in_cache"] = len(tickets)
    record["source"] = legs
    outp = os.path.join(ROOT, "same_game_record.json")
    json.dump(record, open(outp, "w"), indent=2, default=str)
    open(outp, "a").write("\n")
    true = record["ticket_record_true_game"]
    sg = true["with_same_game_group"]
    print(json.dumps({
        "same_game_record": outp,
        "updated_at_pt": now,
        "D": record["overdispersion"]["D_additive_mean_shift"],
        "games": record["overdispersion"]["n_multi_leg_games"],
        "legs": record["overdispersion"]["n_unique_legs"],
        "fully_graded_priced": true["n_fully_graded_priced"],
        "wins": true["wins"],
        "expected_product_of_asks": true["expected_product_of_asks"],
        "with_same_game_group_true_key": "%s of %s (exp %s)" % (sg["wins"], sg["n"], sg["expected"]),
    }))
    return record


def main():
    now = datetime.now(ZoneInfo("America/Los_Angeles"))
    bal = get("/trade-api/v2/portfolio/balance")
    fills = allpages("/trade-api/v2/portfolio/fills", "fills")
    sett = allpages("/trade-api/v2/portfolio/settlements", "settlements")
    orders = allpages("/trade-api/v2/portfolio/orders?status=resting", "orders")
    # positions: keep first-page structure plus paginated market list
    pos = get("/trade-api/v2/portfolio/positions?count_filter=position&limit=200")
    deps = allpages("/trade-api/v2/portfolio/deposits", "deposits")
    wds = allpages("/trade-api/v2/portfolio/withdrawals", "withdrawals")

    cutoff = get("/trade-api/v2/historical/cutoff")
    hist_fills = allpages("/trade-api/v2/historical/fills", "fills")
    hist_event = allpages("/trade-api/v2/historical/positions", "event_positions")
    hist_mkt = allpages("/trade-api/v2/historical/positions", "market_positions")
    try:
        hist_orders = allpages("/trade-api/v2/historical/orders", "orders")
    except SystemExit:
        hist_orders = []

    for name, obj in [
        ("balance", bal),
        ("fills", fills),
        ("settlements", sett),
        ("resting", orders),
        ("positions", pos),
        ("deposits", deps),
        ("withdrawals", wds),
    ]:
        json.dump(obj, open(os.path.join(LIVE_DIR, name + ".json"), "w"), indent=1)

    json.dump(cutoff, open(os.path.join(HIST_DIR, "cutoff.json"), "w"), indent=1)
    json.dump(hist_fills, open(os.path.join(HIST_DIR, "hist_fills.json"), "w"), indent=1)
    json.dump({"event_positions": hist_event, "market_positions": hist_mkt},
              open(os.path.join(HIST_DIR, "hist_positions.json"), "w"), indent=1)
    json.dump(hist_orders, open(os.path.join(HIST_DIR, "hist_orders.json"), "w"), indent=1)
    meta = dict(
        pulled_at_pt=now.isoformat(timespec="seconds"),
        cutoff=cutoff,
        n_live_fills=len(fills),
        n_live_settlements=len(sett),
        n_hist_fills=len(hist_fills),
        n_hist_event_positions=len(hist_event),
        n_hist_market_positions=len(hist_mkt),
        n_hist_orders=len(hist_orders),
        method="GET only via kq.py, https://api.elections.kalshi.com /trade-api/v2",
    )
    json.dump(meta, open(os.path.join(HIST_DIR, "pull_meta.json"), "w"), indent=1)

    print(json.dumps({
        "pulled_at_pt": meta["pulled_at_pt"],
        "balance_dollars": bal.get("balance_dollars"),
        "portfolio_value_cents": bal.get("portfolio_value"),
        "n_fills": len(fills),
        "n_settlements": len(sett),
        "n_resting": len(orders),
        "cutoff": cutoff,
        "n_hist_fills": len(hist_fills),
        "n_hist_event_positions": len(hist_event),
        "n_hist_orders": len(hist_orders),
    }, default=str))
    maybe_refresh_same_game_record()


if __name__ == "__main__":
    main()
