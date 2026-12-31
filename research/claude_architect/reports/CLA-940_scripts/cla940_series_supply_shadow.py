"""cla940.series_supply.v1: per-series tight-supply forecast (shadow only).

NOT EXECUTED. python3 needed approval in the Claude Architect parallel runner
on 2026-12-30, so this file is a port of the jq logic in README.md (programs
A4, B2 and SH). Check it against shadow_cla940_series_supply.jsonl before use.

Input rows: one dict per tracker leg with keys
  d (slate date, YYYY-MM-DD), se (series), g (game code), a (ask), b (bid).
No database access. No orders. No network.
"""
from collections import defaultdict

FLOORS = (0.80, 0.90, 0.95)
WIDTH_CAP_C = 4        # one cap for every series (CLA-940 T1)
MIN_ASOF_DATES = 3


def quote_class(ask, bid):
    if bid is None or bid <= 0:
        return "NO_BID"
    if ask < 0.80 or ask > 0.98:
        return "OUT_OF_BAND"
    if bid < 0.30:
        return "EMPTY_BOOK"
    width_c = round(100 * (ask - bid))
    if width_c >= 8:
        return "WIDE_BB"
    if width_c >= 5:
        return "WIDE_5_7"
    return "TIGHT"


def p_use(ask, bid, model_p=None):
    qc = quote_class(ask, bid)
    if qc in ("NO_BID", "EMPTY_BOOK", "OUT_OF_BAND"):
        return None                      # block
    mid = (ask + bid) / 2
    if qc == "WIDE_BB" and model_p is not None:
        return min(model_p, mid)
    return mid                           # same rule for every series


def day_table(rows):
    """(slate, series) -> games and tight counts per ask floor."""
    games = defaultdict(set)
    tight = defaultdict(lambda: {k: 0 for k in FLOORS})
    for r in rows:
        key = (r["d"], r["se"])
        games[key].add(r["g"])
        if quote_class(r["a"], r["b"]) == "TIGHT":
            for k in FLOORS:
                if r["a"] >= k - 1e-9:
                    tight[key][k] += 1
    return {key: {"games": len(games[key]), **{k: tight[key][k] for k in FLOORS}}
            for key in games}


def supply_forecast(table, series, slate, games_today):
    """Expanding per-game rate from strictly earlier slates, times today's games."""
    hist = [v for (d, s), v in table.items() if s == series and d < slate]
    if len(hist) < MIN_ASOF_DATES:
        return None
    g = sum(v["games"] for v in hist)
    out = {"schema": "cla940.series_supply.v1", "slate_date": slate, "series": series,
           "games": games_today, "asof_dates": len(hist), "asof_games": g,
           "width_cap_c": WIDTH_CAP_C, "p_rule": "mid"}
    for k in FLOORS:
        rate = sum(v[k] for v in hist) / g
        tag = str(int(round(k * 100)))
        out["rate" + tag] = round(rate, 3)
        out["fc" + tag] = round(rate * games_today, 1)
    return out


def feed_check(forecast_row, observed_90):
    """Pre-bet check: flag a slate whose tight 90c+ supply is 30% under forecast."""
    fc = forecast_row["fc90"]
    if fc <= 0:
        return "NO_FORECAST"
    return "SUPPLY_LOW" if observed_90 < 0.7 * fc else "OK"
