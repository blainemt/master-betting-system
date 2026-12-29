"""CLA-411 p11: 2026 QB rushing decomposition (true scramble yards vs designed runs), ladder legs by man tercile,
and Dabble QB rushing-TD legs tagged with scramble context (read-only).
"""
import json, csv, gzip, collections, math

ROOT = "/workspace/master-betting/"
D = ROOT + "research/claude_architect/reports/CLA-411_scripts/"
S317 = ROOT + "research/claude_architect/reports/CLA-317_scripts/"
B = ROOT + "data/_guardian_backfill/2026-12-26/nfl/"
mprev = json.load(open(S317 + "mctx.json"))["prev"]
sctx = json.load(open(S317 + "sctx.json"))["ctx"]


def m3(z):
    return "na" if z is None else ("man" if z >= 0.43 else ("zone" if z <= -0.43 else "mid"))


games = {g["game_id"]: g for g in csv.DictReader(open(B + "nfl_games.csv")) if g["season"] == "2026"}
# per QB-game: total rushing yards (weekly file), scramble yards and kneels (pbp)
scr = collections.Counter()
scr_n = collections.Counter()
kneel = collections.Counter()
with gzip.open(B + "play_by_play_2026.csv.gz", "rt") as f:
    for p in csv.DictReader(f):
        pid = p["rusher_id"] or p["passer_id"]
        if p["qb_scramble"] == "1" and pid:
            scr[(p["game_id"], pid)] += float(p["rushing_yards"] or 0)
            scr_n[(p["game_id"], pid)] += 1
        if p.get("qb_kneel") == "1" and p["rusher_id"]:
            kneel[(p["game_id"], p["rusher_id"])] += float(p["rushing_yards"] or 0)
rows = []
for r in csv.DictReader(open(B + "nfl_week_2026.csv")):
    if r["position"] != "QB" or r["season_type"] != "REG":
        continue
    gid = r["game_id"]
    g = games.get(gid)
    if not g or g["gameday"] >= "2026-12-27":
        continue
    att = int(r["attempts"] or 0)
    if att < 15:
        continue
    tot = float(r["rushing_yards"] or 0)
    sy = scr.get((gid, r["player_id"]), 0.0)
    c = sctx.get(gid + "|" + r["team"]) or {}
    opp = r["opponent_team"]
    mz = (mprev.get("2026|" + opp) or {}).get("z")
    rows.append(dict(gid=gid, pid=r["player_id"], nm=r["player_display_name"], tm=r["team"], opp=opp, tot=tot, scr_yds=sy,
                     scr_n=scr_n.get((gid, r["player_id"]), 0), designed=tot - sy, sbk=c.get("sbk") if c.get("eqb") == r["player_id"] else "notexp",
                     m3=m3(mz), mz=mz))
print("2026 QB games (15+ attempts):", len(rows))
print("\nShare of rung busts caused by scramble yards (designed-run yards alone stay under the rung)")
for k in (15, 20, 25, 30, 40, 50):
    over = [r for r in rows if r["tot"] >= k]
    caused = [r for r in over if r["designed"] < k]
    line = dict(rung=k, games=len(rows), over=len(over), p_over=round(len(over) / len(rows), 3), scramble_caused=len(caused),
                share=round(len(caused) / len(over), 3) if over else None)
    for t in ("zone", "mid", "man"):
        rr = [r for r in rows if r["m3"] == t]
        ov = [r for r in rr if r["tot"] >= k]
        line["p_over_" + t] = round(len(ov) / len(rr), 3) if rr else None
        line["n_" + t] = len(rr)
    print(json.dumps(line))
print("\nBy scramble bucket (expected starters): mean total / scramble / designed yards and P(over 25), P(over 40)")
for b in ("low", "mid", "high"):
    for t in ("zone", "mid", "man", "all"):
        rr = [r for r in rows if r["sbk"] == b and (t == "all" or r["m3"] == t)]
        if not rr:
            continue
        n = len(rr)
        print(b, t, "n", n, "tot", round(sum(r["tot"] for r in rr) / n, 1), "scr_yds", round(sum(r["scr_yds"] for r in rr) / n, 1),
              "scr_n", round(sum(r["scr_n"] for r in rr) / n, 2), "designed", round(sum(r["designed"] for r in rr) / n, 1),
              "P25", round(sum(r["tot"] >= 25 for r in rr) / n, 3), "P40", round(sum(r["tot"] >= 40 for r in rr) / n, 3))
json.dump(rows, open(D + "qb_rush_decomp_2026.json", "w"))

# Ladder legs (CLA-132 walk-forward, CLA-317 table): 2026 only, expected starters, by opponent man tercile
print("\nCLA-132 ladder legs, 2026 test season, by opponent man tercile (prior-season labels)")
L = [json.loads(l) for l in open(S317 + "qr_legs.jsonl")]
L = [x for x in L if x["s"] == 2026 and x.get("eq") == 1]
print("2026 expected-starter rows:", len(L), collections.Counter(x["ty"] for x in L))
for ty in sorted(set(x["ty"] for x in L)):
    for T in (0.8, 0.85, 0.9):
        for t in ("zone", "mid", "man"):
            rr = [x for x in L if x["ty"] == ty and x.get("T") == T and m3((mprev.get("2026|" + x["opp"]) or {}).get("z")) == t]
            if not rr:
                continue
            n = len(rr)
            hit = sum(x["y"] for x in rr) / n
            p = sum(x["p"] for x in rr) / n
            br = sum((x["p"] - x["y"]) ** 2 for x in rr) / n
            print(ty, T, t, "n", n, "hit", round(hit, 3), "ladder", round(p, 3), "diff_pp", round(100 * (hit - p), 1), "brier", round(br, 4))

# Dabble QB rushing-TD legs
print("\nDabble NFL QB legs with scramble context")
qbnames = set(r["nm"] for r in rows)
for l in open(D + "dabble_nfl_legs.jsonl"):
    x = json.loads(l)
    if x["player"] in qbnames:
        rr = [r for r in rows if r["nm"] == x["player"] and games[r["gid"]]["gameday"] in (x["date"],)]
        ctx = rr[0] if rr else {}
        print(x["date"], x["slip"], x["player"], x["market"], x["dside"], x["line"], x["model_p"], x["result"], x["actual"],
              "sbk", ctx.get("sbk"), "opp_man", ctx.get("m3"), "scr_n", ctx.get("scr_n"), "rush", ctx.get("tot"))
