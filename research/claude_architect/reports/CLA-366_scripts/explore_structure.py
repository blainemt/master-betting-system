"""CLA-366 structure checks (no outcomes are read here). Usage: python3 -I explore_structure.py <jsonl>"""
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script folder from sys.path
import cla366_lib as L  # noqa: E402

rows = L.load_rows(sys.argv[1])
games = L.group_games(rows)
print("games with game legs", len(games))

# 1. team parsing
bad_ml = Counter()
bad_sp = Counter()
team_field_check = Counter()
for g, fam in games.items():
    teams = L.teams_string(g)
    for r in fam["ML"]:
        t = L.ticker_suffix(r["kalshi_ticker"])
        if L.other_team(teams, t) is None:
            bad_ml[(g, t)] += 1
        else:
            bt = L.backed_team_ml(r, teams)
            if r["team"]:
                team_field_check[("ML", r["side"], r["team"] == bt)] += 1
    for r in fam["Spread"]:
        t, n = L.spread_ticker_team(r["kalshi_ticker"], teams)
        if t is None:
            bad_sp[(g, L.ticker_suffix(r["kalshi_ticker"]))] += 1
        elif r["team"]:
            backed = t if r["side"] == "yes" else L.other_team(teams, t)
            team_field_check[("Spread", r["side"], r["team"] == backed)] += 1
print("unparsed ML", len(bad_ml), list(bad_ml)[:10])
print("unparsed Spread", len(bad_sp), list(bad_sp)[:10])
print("team field agrees with parsed backed team", sorted(team_field_check.items()))

# 2. quote-time structure per game
same_q = Counter()
ml_vs_leg = Counter()
for g, fam in games.items():
    qs = set(round(r["quote_minutes_before_start"], 3) for f in fam.values() for r in f)
    same_q[min(len(qs), 4)] += 1
    if fam["ML"]:
        qml = [r["quote_minutes_before_start"] for r in fam["ML"]]
        for f in ("Spread", "Total"):
            for r in fam[f]:
                q = r["quote_minutes_before_start"]
                if max(qml) + L.EPS < q:
                    ml_vs_leg[(f, L.split_of(r["date"]), "all ML quotes later than leg")] += 1
                elif min(qml) + L.EPS >= q:
                    ml_vs_leg[(f, L.split_of(r["date"]), "all ML quotes at/before leg")] += 1
                else:
                    ml_vs_leg[(f, L.split_of(r["date"]), "mixed")] += 1
print("distinct quote times per game (capped 4)", sorted(same_q.items()))
for k in sorted(ml_vs_leg):
    print(" ", k, ml_vs_leg[k])

# 3. dominant tagging counts: tight-only vs any, yes-only vs yes+no, as-of vs any-time
cnt = Counter()
for g, fam in games.items():
    teams = L.teams_string(g)
    if not fam["ML"]:
        cnt["games without ML row"] += 1
        continue
    cnt["games with ML row"] += 1
    d_any, _ = L.dominant_asof(fam["ML"], teams, -1.0, tight_only=False)
    d_tight, _ = L.dominant_asof(fam["ML"], teams, -1.0, tight_only=True)
    d_yes, _ = L.dominant_asof(fam["ML"], teams, -1.0, tight_only=True, yes_only=True)
    cnt[("any-time dominant (all widths)", d_any == "CONFLICT", d_any is None)] += 1
    cnt[("any-time dominant (tight)", d_tight == "CONFLICT", d_tight is None)] += 1
    cnt[("any-time dominant (tight, YES rows only)", d_yes == "CONFLICT", d_yes is None)] += 1
for k in sorted(cnt, key=str):
    print(" ", k, cnt[k])

# 4. ML rows per game and side mix
mlmix = Counter()
for g, fam in games.items():
    if fam["ML"]:
        mlmix[tuple(sorted((r["side"], round(r["quote_minutes_before_start"])) for r in fam["ML"]))] += 1
print("ML row mixes (top 15)", mlmix.most_common(15))

# 5. leg-level counts by direction (no outcomes)
legc = Counter()
for g, fam in games.items():
    teams = L.teams_string(g)
    for r in fam["Spread"]:
        t, n = L.spread_ticker_team(r["kalshi_ticker"], teams)
        if t is None:
            continue
        dom, mlask = L.dominant_asof(fam["ML"], teams, r["quote_minutes_before_start"])
        if dom is None:
            tag = "no as-of ML"
        elif dom == "CONFLICT":
            tag = "conflict"
        else:
            backed = t if r["side"] == "yes" else L.other_team(teams, t)
            tag = ("DOM" if backed == dom else "NON") + "_" + r["side"]
        legc[(L.split_of(r["date"]), r["sport"], tag, "tight" if L.is_tight(r) else "wide")] += 1
    for r in fam["Total"]:
        dom, mlask = L.dominant_asof(fam["ML"], teams, r["quote_minutes_before_start"])
        tag = "no as-of ML" if dom is None else "conflict" if dom == "CONFLICT" else "MLgame"
        legc[(L.split_of(r["date"]), r["sport"], "TOTAL_" + r["side"] + "_" + tag, "tight" if L.is_tight(r) else "wide")] += 1
for k in sorted(legc):
    print(" ", k, legc[k])

# 6. spread rung examples in ML games
shown = 0
for g, fam in sorted(games.items()):
    if fam["ML"] and len(fam["Spread"]) >= 3 and g.startswith("NCAAF:26NOV"):
        print(g)
        for r in fam["ML"] + sorted(fam["Spread"], key=lambda r: r["kalshi_ticker"]):
            print("   ", r["stat_family"], r["kalshi_ticker"].rsplit("-", 1)[1], r["side"], r["bid"], r["ask"], round(r["quote_minutes_before_start"], 1), "team=" + r["team"])
        shown += 1
        if shown >= 4:
            break
