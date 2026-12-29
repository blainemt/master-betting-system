"""CLA-606 extract: NBA Odds API open/close snapshots -> per-event game lines and per-player threes lines.

Read-only on data/odds_api_historical/event_odds/sport=nba/kind={open,close}/*.parquet.
Drops every event with commence_time on or after 2026-12-27 08:00Z (Dec 27 PT slate is sealed).
Outputs (beside this script):
  oa_markets.json        market x kind counts, date range
  oa_games.jsonl         one row per event: open/close consensus total, home spread, ITTs, book counts, ages
  oa_threes.jsonl        one row per event x player: open/close consensus threes line (over/under 0.5..),
                         no-vig P(over) at the main line and P(1+), P(2+), P(3+) ... from alternate ladders
"""
import glob, json, os, math
from collections import defaultdict
import pandas as pd

BASE = "/workspace/master-betting/data/odds_api_historical/event_odds/sport=nba"
OUT = os.path.dirname(os.path.abspath(__file__))
SEAL = "2026-12-27T08:00:00Z"


def am2p(a):
    if a is None or (isinstance(a, float) and math.isnan(a)):
        return None
    return 100.0 / (a + 100.0) if a > 0 else (-a) / (-a + 100.0)


def load(kind):
    fs = sorted(glob.glob(os.path.join(BASE, f"kind={kind}", "*.parquet")))
    df = pd.concat([pd.read_parquet(f) for f in fs], ignore_index=True)
    return df[df["commence_time"] < SEAL].copy()


def med(xs):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    n = len(xs)
    return xs[n // 2] if n % 2 else 0.5 * (xs[n // 2 - 1] + xs[n // 2])


def game_rows(df):
    out = {}
    for eid, g in df.groupby("event_id"):
        r = {"eid": eid, "ct": g["commence_time"].iloc[0], "home": g["home_team"].iloc[0],
             "away": g["away_team"].iloc[0], "snap": g["snapshot_ts"].max()}
        tot = g[(g.market == "totals") & (g.outcome == "Over")]
        sp = g[(g.market == "spreads") & (g.outcome == g["home_team"].iloc[0])]
        r["total"] = med(tot["point"].tolist())
        r["home_spread"] = med(sp["point"].tolist())
        r["n_tot_books"] = int(tot["bookmaker"].nunique())
        pin = g[(g.bookmaker == "pinnacle") & (g.market == "totals")]
        r["pin_total"] = med(pin[pin.outcome == "Over"]["point"].tolist()) if len(pin) else None
        r["pin_mlu"] = pin["market_last_update"].max() if len(pin) else None
        r["mlu_max"] = g[g.market.isin(["totals", "spreads"])]["market_last_update"].max()
        if r["total"] is not None and r["home_spread"] is not None:
            r["itt_home"] = r["total"] / 2 - r["home_spread"] / 2
            r["itt_away"] = r["total"] / 2 + r["home_spread"] / 2
        out[eid] = r
    return out


def threes_rows(df):
    t = df[df.market.isin(["player_threes", "player_threes_alternate"])].copy()
    out = {}
    for (eid, pl), g in t.groupby(["event_id", "player"]):
        # per book, per point: de-vig over/under pairs where both sides exist; else one-sided over prob
        lad = defaultdict(list)  # k (count needed = point+0.5) -> list of no-vig P(over)
        main = []
        for (bk, mk, pt), h in g.groupby(["bookmaker", "market", "point"]):
            ov = h[h.outcome == "Over"]["price"].tolist()
            un = h[h.outcome == "Under"]["price"].tolist()
            po = am2p(ov[0]) if ov else None
            pu = am2p(un[0]) if un else None
            k = int(round(pt + 0.5))
            if po is not None and pu is not None:
                p = po / (po + pu)
                lad[k].append(p)
                if mk == "player_threes":
                    main.append((pt, p))
            elif po is not None:
                lad[k].append(po * 0.96)  # crude one-sided margin strip, flagged by 'os'
        r = {"eid": eid, "pl": pl, "ct": g["commence_time"].iloc[0],
             "mlu_max": g["market_last_update"].max(), "nbk": int(g["bookmaker"].nunique())}
        if main:
            r["line"] = med([m[0] for m in main])
            r["p_over_main"] = med([m[1] for m in main if m[0] == r["line"]])
        r["lad"] = {str(k): round(med(v), 4) for k, v in sorted(lad.items()) if v}
        out[(eid, pl)] = r
    return out


def main():
    op, cl = load("open"), load("close")
    mk = {"open": op["market"].value_counts().to_dict(), "close": cl["market"].value_counts().to_dict(),
          "open_ct": [op["commence_time"].min(), op["commence_time"].max()],
          "close_ct": [cl["commence_time"].min(), cl["commence_time"].max()],
          "n_events_open": int(op["event_id"].nunique()), "n_events_close": int(cl["event_id"].nunique()),
          "books_close": cl["bookmaker"].value_counts().to_dict()}
    json.dump(mk, open(os.path.join(OUT, "oa_markets.json"), "w"), indent=1, default=str)
    go, gc = game_rows(op), game_rows(cl)
    with open(os.path.join(OUT, "oa_games.jsonl"), "w") as f:
        for eid in sorted(set(go) | set(gc)):
            f.write(json.dumps({"eid": eid, "open": go.get(eid), "close": gc.get(eid)}) + "\n")
    to, tc = threes_rows(op), threes_rows(cl)
    with open(os.path.join(OUT, "oa_threes.jsonl"), "w") as f:
        for key in sorted(set(to) | set(tc)):
            f.write(json.dumps({"eid": key[0], "pl": key[1], "open": to.get(key), "close": tc.get(key)}) + "\n")
    print(json.dumps({k: (v if not isinstance(v, dict) else len(v)) for k, v in mk.items()}, default=str))
    print("games", len(set(go) | set(gc)), "threes player-events", len(set(to) | set(tc)))


if __name__ == "__main__":
    main()
