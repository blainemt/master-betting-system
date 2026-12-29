#!/usr/bin/env python3
"""Preregistered first check of hypotheses inspired by Blaine's NFL ML approach.

PREREG (frozen before looking at historical results, 2026-11-24 ~5:20 PM PT):
Data: data/game_lines.db, sport=NFL, book_or_source='nflverse', market='moneyline',
price_assumed=0, joined to game_results. These are sportsbook prices with timing
tagged source_final_unverified_close (not a verified close; not Kalshi).
Ties (home_score == away_score) dropped. One row per event_key (if duplicates,
keep first).
Splits (chronological by season, same family as mass_search G):
  discovery = season <= 2016
  validation = 2017-2020
  holdout = 2021-2025
2026 is not used (nflverse ML only through 2026-11-02 anyway; last week was the
anecdote that generated these hypotheses and must not confirm them).
Stake $1 at the posted American price. Profit = (100/|a|) if favorite wins, (a/100)
if dog wins, -1 if the bet loses.
Also report hit rate vs no-vig implied probability (sum of p_novig) and a
Poisson-binomial P(X >= wins) on each split (descriptive; primary money test is ROI).
A first-check 'hold' is ROI>0 on discovery AND validation AND holdout, n>=100 games
on discovery and n>=50 on val and holdout. This is NOT a promotion rule.

H1 Home ML: bet every home moneyline.
H2 Mid-priced dogs: bet the side whose no-vig implied p is in [0.35, 0.50).
H3 Heavy favorites: bet the side whose no-vig implied p is >= 0.85.
H4 Road favorites 70-84%: bet the away side when away no-vig p is in [0.70, 0.85).
H5 Blaine basket: bet every home ML, AND every away dog with away no-vig p in [0.35, 0.50).
   (Captures last week's 8 home picks + NYJ-style away mid-dogs; not the road favorites.)
"""
from __future__ import annotations
import json, sqlite3
from pathlib import Path
from collections import defaultdict

HERE = Path(__file__).resolve().parent
ROOT = Path("/workspace/master-betting")

def amer_p(a):
    if a is None: return None
    a = float(a)
    if a == 0: return None
    return (-a / (-a + 100.0)) if a < 0 else (100.0 / (a + 100.0))

def novig(a, b):
    pa, pb = amer_p(a), amer_p(b)
    if pa is None or pb is None or pa + pb <= 0:
        return None
    return pa / (pa + pb)

def profit(american, won):
    a = float(american)
    if not won:
        return -1.0
    return (100.0 / abs(a)) if a < 0 else (a / 100.0)

def pb_ge(ps, k):
    n = len(ps)
    dp = [1.0] + [0.0] * n
    for p in ps:
        p = max(0.0, min(1.0, float(p)))
        for s in range(n - 1, -1, -1):
            dp[s + 1] = dp[s + 1] * (1 - p) + dp[s] * p
        dp[0] *= (1 - p)
    return sum(dp[k:])

def split_of(season):
    if season <= 2016: return "discovery"
    if season <= 2020: return "validation"
    if season <= 2025: return "holdout"
    return "ignore"

def load():
    con = sqlite3.connect(f"file:{ROOT}/data/game_lines.db?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    rows = list(con.execute("""
        SELECT e.event_key, e.season, e.game_date, e.home, e.away,
               l.home_price, l.away_price, r.home_score, r.away_score,
               c.features_json
        FROM game_events e
        JOIN game_lines l ON l.event_key = e.event_key
        JOIN game_results r ON r.event_key = e.event_key
        LEFT JOIN game_context c ON c.event_key = e.event_key
        WHERE e.sport='NFL' AND l.book_or_source='nflverse' AND l.market='moneyline'
          AND l.price_assumed=0
          AND e.season BETWEEN 2006 AND 2025
        ORDER BY e.game_date, e.event_key
    """))
    # one row per event
    seen = set()
    out = []
    for r in rows:
        if r["event_key"] in seen:
            continue
        seen.add(r["event_key"])
        if r["home_score"] is None or r["away_score"] is None:
            continue
        if float(r["home_score"]) == float(r["away_score"]):
            continue
        if r["home_price"] in (None, 0) or r["away_price"] in (None, 0):
            continue
        hp, ap = float(r["home_price"]), float(r["away_price"])
        p_home = novig(hp, ap)
        p_away = novig(ap, hp)
        if p_home is None:
            continue
        home_won = float(r["home_score"]) > float(r["away_score"])
        div = None
        if r["features_json"]:
            try:
                div = json.loads(r["features_json"]).get("div_game")
                div = None if div is None else str(div) in ("1", "true", "True")
            except Exception:
                div = None
        out.append(dict(
            event_key=r["event_key"], season=int(r["season"]), game_date=r["game_date"],
            home=r["home"], away=r["away"], home_price=hp, away_price=ap,
            p_home=p_home, p_away=p_away, home_won=home_won, div=div,
            split=split_of(int(r["season"])),
        ))
    return out

def evaluate(games, pred_fn):
    """pred_fn(g) -> ('home'|'away'|None)."""
    by = {s: {"n": 0, "wins": 0, "pnl": 0.0, "staked": 0.0, "exp": 0.0, "ps": [], "hits": []}
          for s in ("discovery", "validation", "holdout")}
    for g in games:
        side = pred_fn(g)
        if not side or g["split"] not in by:
            continue
        won = g["home_won"] if side == "home" else (not g["home_won"])
        amer = g["home_price"] if side == "home" else g["away_price"]
        p = g["p_home"] if side == "home" else g["p_away"]
        b = by[g["split"]]
        b["n"] += 1
        b["wins"] += int(won)
        b["pnl"] += profit(amer, won)
        b["staked"] += 1.0
        b["exp"] += p
        b["ps"].append(p)
        b["hits"].append(int(won))
    out = {}
    for s, b in by.items():
        n = b["n"]
        roi = (b["pnl"] / b["staked"]) if b["staked"] else None
        out[s] = dict(
            n=n, wins=b["wins"], record=(f"{b['wins']}/{n}" if n else None),
            hit_rate=(round(b["wins"] / n, 4) if n else None),
            expected_wins=round(b["exp"], 2) if n else None,
            expected_rate=round(b["exp"] / n, 4) if n else None,
            p_value_ge=round(pb_ge(b["ps"], b["wins"]), 4) if n else None,
            pnl=round(b["pnl"], 2), staked=int(b["staked"]),
            roi=round(roi, 4) if roi is not None else None,
        )
    # hold criterion
    d, v, h = out["discovery"], out["validation"], out["holdout"]
    held = (
        d["n"] >= 100 and v["n"] >= 50 and h["n"] >= 50
        and d["roi"] is not None and d["roi"] > 0
        and v["roi"] is not None and v["roi"] > 0
        and h["roi"] is not None and h["roi"] > 0
    )
    out["first_check_hold"] = held
    return out

def main():
    games = load()
    print("games", len(games), Counter := {s: sum(1 for g in games if g["split"]==s) for s in ("discovery","validation","holdout")})
    hyps = {
        "H1_home_ml": dict(
            title="Bet every NFL home moneyline",
            rule="Every completed game, bet the home team at the posted American ML.",
            fn=lambda g: "home",
        ),
        "H2_mid_dogs_35_50": dict(
            title="Bet mid-priced dogs (no-vig 35-49%)",
            rule="Bet the side whose no-vig implied probability is in [0.35, 0.50).",
            fn=lambda g: "home" if 0.35 <= g["p_home"] < 0.50 else ("away" if 0.35 <= g["p_away"] < 0.50 else None),
        ),
        "H3_heavy_favs_85": dict(
            title="Bet heavy favorites (no-vig >= 85%)",
            rule="Bet the side whose no-vig implied probability is >= 0.85.",
            fn=lambda g: "home" if g["p_home"] >= 0.85 else ("away" if g["p_away"] >= 0.85 else None),
        ),
        "H4_road_favs_70_85": dict(
            title="Bet road favorites with no-vig 70-84%",
            rule="Bet the away team when away no-vig p is in [0.70, 0.85).",
            fn=lambda g: "away" if 0.70 <= g["p_away"] < 0.85 else None,
        ),
        "H5_blaine_basket": dict(
            title="Home MLs plus away mid-dogs (35-49%)",
            rule="Bet every home ML, and also every away dog with away no-vig p in [0.35, 0.50).",
            fn=lambda g: "away" if 0.35 <= g["p_away"] < 0.50 else "home",
        ),
    }
    results = {}
    for key, h in hyps.items():
        ev = evaluate(games, h["fn"])
        results[key] = dict(title=h["title"], rule=h["rule"], **ev)
        print(f"\n{key} hold={ev['first_check_hold']}")
        for s in ("discovery", "validation", "holdout"):
            r = ev[s]
            print(f"  {s:12} n={r['n']:5} {r['record']:8} hit={r['hit_rate']} exp={r['expected_rate']} "
                  f"p={r['p_value_ge']} ROI={r['roi']} pnl={r['pnl']}")
    doc = dict(
        prereg="See file header. Frozen 2026-11-24 ~5:20 PM PT before historical results were computed.",
        data="game_lines.db nflverse moneyline 2006-2025, source_final_unverified_close, ties dropped",
        splits=dict(discovery="season<=2016", validation="2017-2020", holdout="2021-2025", excluded="2026 and last week"),
        n_games=Counter,
        results=results,
        interpretation_gate="first_check_hold requires ROI>0 on all three splits with min N. Not a promotion decision.",
    )
    (HERE / "first_check.json").write_text(json.dumps(doc, indent=2))
    print("\nWrote first_check.json")

if __name__ == "__main__":
    main()
