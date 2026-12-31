"""CLA-968 s5:
 A. NHL goalie-pull thread (kzbz6o, new entrant rank 96): variance bound on what a team 'pull aggressiveness'
    trait could add to a pre-game tail-total leg.  Source: NHL play-by-play JSON, 600 games of 2026-27
    (research/nhl/cos050_cos051_2026-12-22/phys/pbp).  Games dated 2026-12-27 or later are skipped.
    situationCode digits = [away goalie in net, away skaters, home skaters, home goalie in net].
 B. main-line accuracy vs coverage for NBA and NFL from closing spreads (CLA-573 tg_nba / tg_nfl:
    ra = margin + closing spread, ex = expected margin; margin = ra + ex).
"""
import json, glob, math, collections, sys
import numpy as np
B = "/workspace/master-betting/"
R = B + "research/claude_architect/reports/"
def secs(t):
    try:
        m, s = t.split(":"); return int(m) * 60 + int(s)
    except Exception: return None
games = []; bad = 0
for f in sorted(glob.glob(B + "research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json")):
    try: j = json.load(open(f))
    except Exception: bad += 1; continue
    d = j.get("gameDate") or ""
    if not d or d >= "2026-12-27": continue
    h, a = j.get("homeTeam", {}), j.get("awayTeam", {})
    if h.get("score") is None or a.get("score") is None: continue
    plays = [p for p in j.get("plays", []) if p.get("situationCode") and p.get("timeInPeriod")]
    g = dict(d=d, id=j.get("id"), home=h.get("abbrev"), away=a.get("abbrev"), hs=h["score"], as_=a["score"],
             pull={"h": 0.0, "a": 0.0}, en_goal_against={"h": 0, "a": 0}, six_goal_for={"h": 0, "a": 0}, late_trail={"h": 0, "a": 0})
    hid = h.get("id")
    # running score to know who trails entering the last 5 minutes of the 3rd
    sc = {"h": 0, "a": 0}; marked = False
    p3 = [p for p in plays if p.get("periodDescriptor", {}).get("number") == 3]
    for p in plays:
        per = p.get("periodDescriptor", {}).get("number"); t = secs(p["timeInPeriod"])
        if per == 3 and t is not None and t >= 900 and not marked:
            marked = True
            if sc["h"] < sc["a"] and sc["a"] - sc["h"] <= 2: g["late_trail"]["h"] = 1
            if sc["a"] < sc["h"] and sc["h"] - sc["a"] <= 2: g["late_trail"]["a"] = 1
        if p.get("typeDescKey") == "goal" and per is not None and per <= 4:
            own = "h" if p.get("details", {}).get("eventOwnerTeamId") == hid else "a"
            code = p["situationCode"]
            if len(code) == 4 and per == 3 and t is not None and t >= 900:
                ag, hg = code[0] == "1", code[3] == "1"
                if own == "h" and not ag: g["en_goal_against"]["a"] += 1     # home scores into empty away net
                if own == "a" and not hg: g["en_goal_against"]["h"] += 1
                if own == "h" and not hg: g["six_goal_for"]["h"] += 1         # home scores with own goalie pulled
                if own == "a" and not ag: g["six_goal_for"]["a"] += 1
            sc[own] += 1
    for i in range(len(p3) - 1):
        t0, t1 = secs(p3[i]["timeInPeriod"]), secs(p3[i + 1]["timeInPeriod"]); code = p3[i]["situationCode"]
        if t0 is None or t1 is None or len(code) != 4 or t1 <= t0 or t0 < 900: continue
        if code[0] == "0": g["pull"]["a"] += t1 - t0
        if code[3] == "0": g["pull"]["h"] += t1 - t0
    if p3:
        tl = secs(p3[-1]["timeInPeriod"]); code = p3[-1]["situationCode"]
        if tl is not None and tl >= 900 and len(code) == 4 and tl < 1200:
            if code[0] == "0": g["pull"]["a"] += 1200 - tl
            if code[3] == "0": g["pull"]["h"] += 1200 - tl
    games.append(g)
print("games", len(games), "unreadable", bad, "dates", min(g["d"] for g in games), max(g["d"] for g in games))
tot = np.array([g["hs"] + g["as_"] for g in games])
pull_all = np.array([g["pull"]["h"] + g["pull"]["a"] for g in games])
eng = np.array([g["en_goal_against"]["h"] + g["en_goal_against"]["a"] for g in games]); six = np.array([g["six_goal_for"]["h"] + g["six_goal_for"]["a"] for g in games])
A = dict(games=len(games), mean_total=round(float(tot.mean()), 3), sd_total=round(float(tot.std()), 3),
         tail=dict((f"ge{k}", round(float((tot >= k).mean()), 4)) for k in (7, 8, 9, 10, 11)),
         mean_pull_secs_per_game=round(float(pull_all.mean()), 1), share_games_with_pull=round(float((pull_all > 0).mean()), 3),
         en_goals_per_game=round(float(eng.mean()), 3), six_on_five_goals_per_game=round(float(six.mean()), 3),
         goals_per_minute_net_empty=round(float((eng.sum() + six.sum()) / (pull_all.sum() / 60)), 3))
# team-game rows where the team trailed by 1-2 entering the last five minutes
tg = []
for g in games:
    for s, tm in (("h", g["home"]), ("a", g["away"])):
        if g["late_trail"][s]: tg.append(dict(d=g["d"], tm=tm, pull=g["pull"][s]))
A["trailing_team_games"] = len(tg); A["mean_pull_secs_when_trailing_late"] = round(float(np.mean([x["pull"] for x in tg])), 1)
A["sd_pull_secs_when_trailing_late_game_level"] = round(float(np.std([x["pull"] for x in tg])), 1)
A["p_team_trails_late_by_1_2"] = round(len(tg) / (2 * len(games)), 3)
byt = collections.defaultdict(list)
for x in sorted(tg, key=lambda x: x["d"]): byt[x["tm"]].append(x["pull"])
means = {t: np.mean(v) for t, v in byt.items() if len(v) >= 6}
obs_var = np.var(list(means.values())); noise = np.mean([np.var(v, ddof=1) / len(v) for t, v in byt.items() if len(v) >= 6])
true_sd = math.sqrt(max(obs_var - noise, 0.0))
h1 = []; h2 = []
for t, v in byt.items():
    if len(v) >= 8: h1.append(np.mean(v[: len(v) // 2])); h2.append(np.mean(v[len(v) // 2:]))
r = float(np.corrcoef(h1, h2)[0, 1]) if len(h1) > 3 else None
A.update(teams_with_6plus=len(means), sd_team_mean_observed=round(math.sqrt(obs_var), 1), sd_team_mean_noise=round(math.sqrt(noise), 1),
         sd_team_trait_true=round(true_sd, 1), split_half_r=(round(r, 3) if r is not None else None), split_half_teams=len(h1))
# bound: one team 1 true SD more aggressive -> extra goals per game, and shift in tail probabilities (Poisson around the observed mean)
rate = A["goals_per_minute_net_empty"]; lam = float(tot.mean())
for lab, sd_use in (("trait_sd_true", true_sd), ("trait_sd_observed_upper", math.sqrt(obs_var))):
    dl = A["p_team_trails_late_by_1_2"] * (sd_use / 60.0) * rate          # per team; both teams 1 SD high -> x2
    def pois_ge(k, l): return 1 - sum(math.exp(-l) * l ** i / math.factorial(i) for i in range(k))
    A["bound_" + lab] = dict(extra_goals_per_game_one_team=round(dl, 4), extra_goals_both_teams=round(2 * dl, 4),
                             d_p_total_ge=dict((f"ge{k}", round(100 * (pois_ge(k, lam + 2 * dl) - pois_ge(k, lam)), 3)) for k in (7, 8, 9, 10)))
# direct as-of regression: total goals on the two teams' prior mean pull seconds (when trailing late), needs 3+ prior trailing games each
prior = collections.defaultdict(list); xs = []; ys = []; tl8 = []
for g in sorted(games, key=lambda g: g["d"]):
    ph, pa = prior[g["home"]], prior[g["away"]]
    if len(ph) >= 3 and len(pa) >= 3:
        xs.append(np.mean(ph) + np.mean(pa)); ys.append(g["hs"] + g["as_"]); tl8.append(1 if g["hs"] + g["as_"] >= 8 else 0)
    for s, tm in (("h", g["home"]), ("a", g["away"])):
        if g["late_trail"][s]: prior[tm].append(g["pull"][s])
xs = np.array(xs); ys = np.array(ys); tl8 = np.array(tl8)
if len(xs) > 30:
    bx = np.polyfit(xs, ys, 1); res = ys - np.polyval(bx, xs); se = math.sqrt(res.var(ddof=2) / ((xs - xs.mean()) ** 2).sum())
    q = np.quantile(xs, [1 / 3, 2 / 3])
    A["asof_regression"] = dict(n=len(xs), slope_goals_per_100s=round(100 * bx[0], 3), se=round(100 * se, 3), z=round(bx[0] / se, 2),
                                p_ge8_low_tercile=round(float(tl8[xs <= q[0]].mean()), 4), p_ge8_high_tercile=round(float(tl8[xs > q[1]].mean()), 4),
                                n_low=int((xs <= q[0]).sum()), n_high=int((xs > q[1]).sum()))
for k, v in A.items(): print("A", k, v)
# ---------- B. main-line accuracy vs coverage, NBA and NFL
M = {}
for sp, fn in (("nba", "tg_nba.jsonl"), ("nfl", "tg_nfl.jsonl")):
    rows = [json.loads(l) for l in open(R + "CLA-573_scripts/" + fn)]
    rows = [r for r in rows if r.get("ex") is not None and r.get("ra") is not None and r["ex"] > 0 and r["d"] < "2026-12-27"]   # favourite rows only
    if sp == "nfl": rows = [r for r in rows if r["d"] >= "2016-01-01"]
    ds = sorted(r["d"] for r in rows); cut = ds[len(ds) // 2]
    for lab, gg in (("all", rows), ("early", [r for r in rows if r["d"] < cut]), ("late", [r for r in rows if r["d"] >= cut])):
        t = []
        for thr in (0.5, 2.5, 4.5, 6.5, 8.5, 10.5, 13.5):
            s = [1.0 if (r["ra"] + r["ex"]) > 0 else (0.5 if (r["ra"] + r["ex"]) == 0 else 0.0) for r in gg if r["ex"] >= thr]
            if len(s) >= 20: t.append((thr, len(s), round(len(s) / len(gg), 3), round(float(np.mean(s)), 4)))
        M[sp + "_" + lab] = dict(n=len(gg), first=ds[0] if lab != "late" else cut, table=t)
        print("B", sp, lab, len(gg), t)
json.dump(dict(A_nhl_pull=A, B_mainline_spread=M), open(R + "CLA-968_scripts/o5_nhl_pull_mainline.json", "w"), indent=1)
