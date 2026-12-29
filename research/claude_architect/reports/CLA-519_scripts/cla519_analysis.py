"""CLA-519 cross-sport referee/official whistle transfer analysis (research only).

Reads only JSONL/CSV extracts written by earlier briefs plus nfl_games.csv and ESPN NCAAF summaries.
No database is opened. Every game dated 2026-12-27 or later is dropped (holdout seal).
Writes results to CLA-519_scripts/results.json and prints a text summary.

Chain measured per sport (common scale):
  L1  crew/official as-of index  -> realised whistle residual       (persistence)
  L2  realised whistle residual  -> realised total residual / tail   (oracle: perfect whistle forecast)
  L3  crew index                 -> tail-leg hit directly            (what a pre-bet feature can deliver)
  implied = L2 slope * r(L1)     (upper bound on L3 if all of the crew effect runs through whistles)
"""
import csv, glob, json, math, os, statistics as st
from collections import defaultdict

ROOT = "/workspace/master-betting"
R = ROOT + "/research/claude_architect/reports"
OUT = R + "/CLA-519_scripts"
SEAL = "2026-12-27"
res = {}


def rd(path):
    rows = []
    with open(path) as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def corr(x, y):
    n = len(x)
    if n < 3:
        return None
    mx, my = sum(x) / n, sum(y) / n
    sxx = sum((a - mx) ** 2 for a in x)
    syy = sum((b - my) ** 2 for b in y)
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    if sxx == 0 or syy == 0:
        return None
    return sxy / math.sqrt(sxx * syy)


def lp_slope(x, y):
    """Linear-probability slope of binary/continuous y on z-scored x, with OLS SE."""
    n = len(x)
    mx = sum(x) / n
    sd = math.sqrt(sum((a - mx) ** 2 for a in x) / (n - 1))
    z = [(a - mx) / sd for a in x]
    my = sum(y) / n
    b = sum(zi * (yi - my) for zi, yi in zip(z, y)) / sum(zi * zi for zi in z)
    resid = [yi - my - b * zi for zi, yi in zip(z, y)]
    s2 = sum(e * e for e in resid) / (n - 2)
    se = math.sqrt(s2 / sum(zi * zi for zi in z))
    return b, se, n


def terciles(x, y):
    srt = sorted(zip(x, y))
    n = len(srt)
    out = []
    for k in range(3):
        seg = srt[k * n // 3:(k + 1) * n // 3]
        out.append({"n": len(seg), "hit": round(sum(v for _, v in seg) / len(seg), 4),
                    "x_lo": round(seg[0][0], 3), "x_hi": round(seg[-1][0], 3)})
    return out


def r4(v):
    return None if v is None else round(v, 4)


# ---------------------------------------------------------------- NBA
nba = [g for g in rd(R + "/CLA-148_scripts/nba_crew.jsonl") if g["d"] < SEAL]
nba_r = [g for g in nba if g["nmin"] >= 10]
feat = {g["id"]: g for g in rd(R + "/CLA-085_scripts/nba_feat.jsonl") if g["d"] < SEAL}
blk = {"games": len(nba), "rated": len(nba_r)}
blk["L1_r_cw_ew"] = r4(corr([g["cw"] for g in nba_r], [g["ew"] for g in nba_r]))
blk["L1_r_ct_et"] = r4(corr([g["ct"] for g in nba_r], [g["et"] for g in nba_r]))
blk["L1_r_cw_et"] = r4(corr([g["cw"] for g in nba_r], [g["et"] for g in nba_r]))
blk["r_ew_et_all"] = r4(corr([g["ew"] for g in nba], [g["et"] for g in nba]))
blk["sd_ew"] = round(st.pstdev([g["ew"] for g in nba]), 3)
blk["sd_cw_rated"] = round(st.pstdev([g["cw"] for g in nba_r]), 3)
# tails need a close: 2026-27 games in CLA-085
j = [(g, feat[g["gid"]]) for g in nba if g["gid"] in feat]
blk["joined_close"] = len(j)
tails = {}
for X in (15, 20):
    no = [(c["ew"], 1 if f["total"] < f["ou"] + X else 0) for c, f in j]
    ye = [(c["ew"], 1 if f["total"] > f["ou"] - X else 0) for c, f in j]
    for nm, rows in (("NO_Over_close+%d" % X, no), ("YES_Over_close-%d" % X, ye)):
        b, se, n = lp_slope([a for a, _ in rows], [h for _, h in rows])
        tails[nm] = {"base": round(sum(h for _, h in rows) / n, 4), "oracle_slope_per_sd_whistle": round(b, 4),
                     "se": round(se, 4), "n": n, "terciles_by_realised_whistle": terciles([a for a, _ in rows], [h for _, h in rows])}
        jr = [(c, f) for c, f in j if c["nmin"] >= 10]
        if nm.startswith("NO"):
            yy = [1 if f["total"] < f["ou"] + X else 0 for c, f in jr]
        else:
            yy = [1 if f["total"] > f["ou"] - X else 0 for c, f in jr]
        b2, se2, n2 = lp_slope([c["cw"] for c, f in jr], yy)
        tails[nm]["crew_slope_per_sd_index"] = round(b2, 4)
        tails[nm]["crew_se"] = round(se2, 4)
        tails[nm]["crew_n"] = n2
tr = [(c["ew"], f["tres"]) for c, f in j]
blk["r_ew_total_minus_close_2026"] = r4(corr([a for a, _ in tr], [b for _, b in tr]))
blk["b_total_minus_close_per_sd_whistle"] = round(lp_slope([a for a, _ in tr], [b for _, b in tr])[0], 3)
jr = [(c, f) for c, f in j if c["nmin"] >= 10]
blk["r_cw_total_minus_close_2026"] = r4(corr([c["cw"] for c, f in jr], [f["tres"] for c, f in jr]))
blk["n_cw_total_minus_close_2026"] = len(jr)
blk["tails"] = tails
res["NBA"] = blk

# ---------------------------------------------------------------- NHL (fixed rungs, CLA-341 gz table)
gz = [g for g in rd(R + "/CLA-341_scripts/gz.jsonl") if g["d"] < SEAL and g.get("tot") is not None]
blk = {"games": len(gz)}
rated = [g for g in gz if g.get("z") is not None and g.get("y") is not None]
blk["rated"] = len(rated)
blk["L1_r_z_ppo60"] = r4(corr([g["z"] for g in rated], [g["y"] for g in rated]))
tails = {}
for nm, f in (("NO_Over_9.5", lambda g: 1 if g["tot"] <= 9 else 0), ("NO_Over_8.5", lambda g: 1 if g["tot"] <= 8 else 0),
              ("YES_Over_3.5", lambda g: 1 if g["tot"] >= 4 else 0), ("YES_Over_4.5", lambda g: 1 if g["tot"] >= 5 else 0)):
    yv = [g for g in gz if g.get("y") is not None]
    b, se, n = lp_slope([g["y"] for g in yv], [f(g) for g in yv])
    b2, se2, n2 = lp_slope([g["z"] for g in rated], [f(g) for g in rated])
    tails[nm] = {"base": round(sum(f(g) for g in yv) / n, 4), "oracle_slope_per_sd_whistle": round(b, 4), "se": round(se, 4), "n": n,
                 "terciles_by_realised_whistle": terciles([g["y"] for g in yv], [f(g) for g in yv]),
                 "crew_slope_per_sd_index": round(b2, 4), "crew_se": round(se2, 4), "crew_n": n2,
                 "terciles_by_crew_z": terciles([g["z"] for g in rated], [f(g) for g in rated])}
blk["r_ppo60_total"] = r4(corr([g["y"] for g in gz if g.get("y") is not None], [g["tot"] for g in gz if g.get("y") is not None]))
blk["tails"] = tails
nhlc = [g for g in rd(R + "/CLA-148_scripts/nhl_crew.jsonl") if g["d"] < SEAL and g["nmin"] >= 10]
blk["L1_r_cw_ew_cla148"] = r4(corr([g["cw"] for g in nhlc], [g["ew"] for g in nhlc]))
blk["L1_r_ct_et_cla148"] = r4(corr([g["ct"] for g in nhlc], [g["et"] for g in nhlc]))
blk["n_cla148_rated"] = len(nhlc)
res["NHL"] = blk

# ---------------------------------------------------------------- NCAAB
nc = [g for g in rd(R + "/CLA-148_scripts/ncaab_crew.jsonl") if g["d"] < SEAL]
ncr = [g for g in nc if g["nmin"] >= 5 and g.get("nh", 0) >= 3 and g.get("na", 0) >= 3]
f61 = {g["id"]: g for g in rd(R + "/CLA-061_scripts/feat.jsonl") if g["day"] < SEAL and g.get("ou") is not None}
blk = {"games": len(nc), "rated": len(ncr)}
blk["L1_r_cw_ew"] = r4(corr([g["cw"] for g in ncr], [g["ew"] for g in ncr]))
blk["L1_r_ct_et"] = r4(corr([g["ct"] for g in ncr], [g["et"] for g in ncr]))
blk["sd_ew"] = round(st.pstdev([g["ew"] for g in nc]), 3)
j = [(g, f61[g["gid"]]) for g in nc if g["gid"] in f61]
jr = [(c, f) for c, f in j if c["nmin"] >= 5 and c.get("nh", 0) >= 3 and c.get("na", 0) >= 3]
blk["joined_close"] = len(j)
blk["joined_close_rated"] = len(jr)
tails = {}
for X in (15, 20):
    for nm, f in (("NO_Over_close+%d" % X, lambda fr, X=X: 1 if fr["tot"] < fr["ou"] + X else 0),
                  ("YES_Over_close-%d" % X, lambda fr, X=X: 1 if fr["tot"] > fr["ou"] - X else 0)):
        b, se, n = lp_slope([c["ew"] for c, fr in j], [f(fr) for c, fr in j])
        b2, se2, n2 = lp_slope([c["cw"] for c, fr in jr], [f(fr) for c, fr in jr])
        tails[nm] = {"base": round(sum(f(fr) for c, fr in j) / n, 4), "oracle_slope_per_sd_whistle": round(b, 4), "se": round(se, 4), "n": n,
                     "terciles_by_realised_whistle": terciles([c["ew"] for c, fr in j], [f(fr) for c, fr in j]),
                     "crew_slope_per_sd_index": round(b2, 4), "crew_se": round(se2, 4), "crew_n": n2,
                     "terciles_by_crew_index": terciles([c["cw"] for c, fr in jr], [f(fr) for c, fr in jr])}
blk["r_ew_total_minus_close"] = r4(corr([c["ew"] for c, fr in j], [fr["tres"] for c, fr in j]))
blk["b_total_minus_close_per_sd_whistle"] = round(lp_slope([c["ew"] for c, fr in j], [fr["tres"] for c, fr in j])[0], 3)
blk["r_cw_total_minus_close"] = r4(corr([c["cw"] for c, fr in jr], [fr["tres"] for c, fr in jr]))
blk["tails"] = tails
res["NCAAB"] = blk

# ---------------------------------------------------------------- NFL (referee identity; new: margin vs spread, tails, season persistence)
rows = []
with open(ROOT + "/data/raw/nfl_games.csv") as fh:
    for r in csv.DictReader(fh):
        if not r["home_score"] or not r["total_line"] or not r["spread_line"]:
            continue
        if r["gameday"] >= SEAL:
            continue
        rows.append({"g": r["game_id"], "s": int(r["season"]), "d": r["gameday"], "ref": (r["referee"] or "").strip(),
                     "tot": int(r["total"]), "tl": float(r["total_line"]), "res": int(r["result"]), "sl": float(r["spread_line"]),
                     "ot": r["overtime"] == "1", "type": r["game_type"]})
rows.sort(key=lambda r: (r["d"], r["g"]))
K = 40.0
acc = defaultdict(lambda: {"n": 0, "st": 0.0, "sm": 0.0, "sa": 0.0, "so": 0.0})
lg = {"n": 0, "sa": 0.0, "so": 0.0}
recs = []
for r in rows:
    a = acc[r["ref"]] if r["ref"] else None
    tr = r["tot"] - r["tl"]
    mr = r["res"] - r["sl"]
    am = abs(r["res"]) - abs(r["sl"])  # blowout residual vs spread size
    lga = lg["sa"] / lg["n"] if lg["n"] else 0.0
    lgo = lg["so"] / lg["n"] if lg["n"] else 0.06
    if a is not None:
        n = a["n"]
        recs.append({**r, "n": n, "xt": a["st"] / (n + K), "xm": a["sm"] / (n + K),
                     "xa": (a["sa"] - n * lga) / (n + K), "xo": (a["so"] - n * lgo) / (n + K),
                     "tr": tr, "mr": mr, "am": am})
        a["n"] += 1; a["st"] += tr; a["sm"] += mr; a["sa"] += am; a["so"] += 1.0 if r["ot"] else 0.0
    lg["n"] += 1; lg["sa"] += am; lg["so"] += 1.0 if r["ot"] else 0.0
blk = {"games_with_close": len(rows), "games_with_ref": len(recs)}
ratedn = [x for x in recs if x["n"] >= 8]
blk["rated_n8"] = len(ratedn)
for key, y in (("xt", "tr"), ("xm", "mr"), ("xa", "am")):
    blk["L1_r_%s_%s" % (key, y)] = r4(corr([x[key] for x in ratedn], [x[y] for x in ratedn]))
blk["L1_r_xo_ot"] = r4(corr([x["xo"] for x in ratedn], [1.0 if x["ot"] else 0.0 for x in ratedn]))
# season-to-season referee reliability (raw mean residual, refs with >=10 games in both seasons)
per = defaultdict(lambda: defaultdict(list))
for x in recs:
    per[x["ref"]][x["s"]].append(x)
pairs = {"tr": ([], []), "mr": ([], []), "am": ([], [])}
for ref, ss in per.items():
    for s, g in ss.items():
        if s + 1 in ss and len(g) >= 10 and len(ss[s + 1]) >= 10:
            for k in pairs:
                pairs[k][0].append(sum(v[k] for v in g) / len(g))
                pairs[k][1].append(sum(v[k] for v in ss[s + 1]) / len(ss[s + 1]))
blk["season_to_season_r"] = {k: {"r": r4(corr(*v)), "pairs": len(v[0])} for k, v in pairs.items()}
# expected season-mean noise reliability: var(true)/var(observed); with 16 games and SD 13.5 noise SD of mean = 3.4
# tails: line-relative, walk-forward by season from 2006 (train on all earlier seasons, n>=8)


def logit_fit(xs, ys, iters=25):
    a = math.log(max(1e-6, sum(ys) / len(ys)) / max(1e-6, 1 - sum(ys) / len(ys)))
    b = 0.0
    for _ in range(iters):
        ga = gb = haa = hab = hbb = 0.0
        for x, y in zip(xs, ys):
            p = 1 / (1 + math.exp(-(a + b * x)))
            w = p * (1 - p)
            ga += y - p; gb += (y - p) * x
            haa += w; hab += w * x; hbb += w * x * x
        det = haa * hbb - hab * hab
        if det <= 0:
            break
        a += (hbb * ga - hab * gb) / det
        b += (haa * gb - hab * ga) / det
    return a, b


tail_defs = {
    "NO_Over_close+10": lambda x: 1 if x["tot"] < x["tl"] + 10 else 0,
    "NO_Over_close+14": lambda x: 1 if x["tot"] < x["tl"] + 14 else 0,
    "YES_Over_close-10": lambda x: 1 if x["tot"] > x["tl"] - 10 else 0,
    "YES_Over_close-14": lambda x: 1 if x["tot"] > x["tl"] - 14 else 0,
    "fav_not_lose_by_>10_vs_spread": lambda x: 1 if (x["mr"] if x["sl"] >= 0 else -x["mr"]) > -10 else 0,
    "dog_not_lose_by_>10_vs_spread": lambda x: 1 if (-x["mr"] if x["sl"] >= 0 else x["mr"]) > -10 else 0,
}
idx_for = {"NO_Over_close+10": "xt", "NO_Over_close+14": "xt", "YES_Over_close-10": "xt", "YES_Over_close-14": "xt",
           "fav_not_lose_by_>10_vs_spread": "xa", "dog_not_lose_by_>10_vs_spread": "xa"}
wf = {}
for nm, f in tail_defs.items():
    k = idx_for[nm]
    bb = bc = 0.0
    n = 0
    hits = []
    folds_better = 0
    folds = 0
    slopes = []
    for test in range(2006, 2027):
        tr_ = [x for x in ratedn if x["s"] < test]
        te_ = [x for x in ratedn if x["s"] == test]
        if len(te_) < 30:
            continue
        sd = st.pstdev([x[k] for x in tr_]) or 1.0
        p0 = sum(f(x) for x in tr_) / len(tr_)
        a, b = logit_fit([x[k] / sd for x in tr_], [f(x) for x in tr_])
        slopes.append(b)
        fb = fc = 0.0
        for x in te_:
            y = f(x)
            pc = 1 / (1 + math.exp(-(a + b * x[k] / sd)))
            fb += (y - p0) ** 2; fc += (y - pc) ** 2
            hits.append(y)
        bb += fb; bc += fc; n += len(te_)
        folds += 1
        folds_better += 1 if fc < fb else 0
    allx = [x[k] for x in ratedn]
    b1, se1, n1 = lp_slope(allx, [f(x) for x in ratedn])
    wf[nm] = {"index": k, "n_test": n, "hit": round(sum(hits) / len(hits), 4), "brier_base": round(bb / n, 5),
              "brier_crew": round(bc / n, 5), "folds": folds, "folds_crew_better": folds_better,
              "pooled_lp_slope_per_sd": round(b1, 4), "se": round(se1, 4),
              "terciles_by_index": terciles(allx, [f(x) for x in ratedn])}
blk["walk_forward_tails"] = wf
res["NFL"] = blk

# ---------------------------------------------------------------- NCAAF (no officials on disk; conference-crew proxy)
S = ROOT + "/data/raw/cfb/summary"
games = []
for fp in sorted(glob.glob(S + "/*.json")):
    if fp.endswith(".receipt.json"):
        continue
    try:
        d = json.load(open(fp))
    except Exception:
        continue
    comp = (d.get("header", {}).get("competitions") or [{}])[0]
    date = (comp.get("date") or "")[:10]
    if not date or date >= SEAL:
        continue
    if not comp.get("status", {}).get("type", {}).get("completed", False):
        continue
    teams = (d.get("boxscore") or {}).get("teams") or []
    pen = {}
    for t in teams:
        tid = t.get("team", {}).get("id")
        for s_ in t.get("statistics", []):
            if s_.get("name") == "totalPenaltiesYards":
                try:
                    c, yds = s_["displayValue"].split("-")
                    pen[tid] = (int(c), int(yds))
                except Exception:
                    pass
    cps = comp.get("competitors") or []
    if len(cps) != 2 or len(pen) != 2:
        continue
    sc = {}
    ha = {}
    for c in cps:
        tid = c.get("team", {}).get("id")
        try:
            sc[tid] = int(c.get("score"))
        except Exception:
            sc[tid] = None
        ha[c.get("homeAway")] = tid
    if None in sc.values() or "home" not in ha:
        continue
    ou = None
    for pc in d.get("pickcenter") or []:
        if pc.get("overUnder") is not None:
            ou = float(pc["overUnder"]); break
    conf_name = None
    for grp in (d.get("standings") or {}).get("groups") or []:
        conf_name = grp.get("header") or grp.get("name")
        break
    games.append({"id": os.path.basename(fp)[:-5], "d": date, "conf": bool(comp.get("conferenceCompetition")),
                  "cn": conf_name, "pen": sum(v[0] for v in pen.values()), "py": sum(v[1] for v in pen.values()),
                  "tot": sum(sc.values()), "ou": ou, "h": ha.get("home"), "a": ha.get("away"),
                  "hp": pen.get(ha.get("home"), (0, 0))[0], "ap": pen.get(ha.get("away"), (0, 0))[0]})
games.sort(key=lambda g: g["d"])
blk = {"games": len(games), "with_close": sum(1 for g in games if g["ou"] is not None),
       "date_range": [games[0]["d"], games[-1]["d"]] if games else None,
       "officials_on_disk": 0}
wc = [g for g in games if g["ou"] is not None]
if wc:
    blk["r_penalties_total_minus_close"] = r4(corr([g["pen"] for g in wc], [g["tot"] - g["ou"] for g in wc]))
    blk["b_total_minus_close_per_sd_penalties"] = round(lp_slope([g["pen"] for g in wc], [g["tot"] - g["ou"] for g in wc])[0], 3)
    for X in (14, 21):
        f = lambda g, X=X: 1 if g["tot"] < g["ou"] + X else 0
        b, se, n = lp_slope([g["pen"] for g in wc], [f(g) for g in wc])
        blk["NO_Over_close+%d_oracle" % X] = {"base": round(sum(f(g) for g in wc) / len(wc), 4), "slope_per_sd_pen": round(b, 4), "se": round(se, 4), "n": n,
                                              "terciles": terciles([g["pen"] for g in wc], [f(g) for g in wc])}
# conference proxy persistence: conference-game mean penalties in first half of dates vs second half
cg = [g for g in games if g["conf"] and g["cn"]]
mid = cg[len(cg) // 2]["d"] if cg else None
h1 = defaultdict(list); h2 = defaultdict(list)
for g in cg:
    (h1 if g["d"] < mid else h2)[g["cn"]].append(g["pen"])
ks = [k for k in h1 if len(h1[k]) >= 5 and len(h2[k]) >= 5]
blk["conference_split_half"] = {"confs": len(ks), "r": r4(corr([sum(h1[k]) / len(h1[k]) for k in ks], [sum(h2[k]) / len(h2[k]) for k in ks])) if len(ks) >= 3 else None,
                                "split_date": mid, "conf_games": len(cg)}
# team-level split-half (style persistence, which a conference proxy would confound)
th1 = defaultdict(list); th2 = defaultdict(list)
for g in games:
    for tid, p in ((g["h"], g["hp"]), (g["a"], g["ap"])):
        (th1 if g["d"] < (mid or "9") else th2)[tid].append(p)
tk = [k for k in th1 if len(th1[k]) >= 3 and len(th2[k]) >= 3]
blk["team_split_half_penalties"] = {"teams": len(tk), "r": r4(corr([sum(th1[k]) / len(th1[k]) for k in tk], [sum(th2[k]) / len(th2[k]) for k in tk])) if len(tk) >= 3 else None}
res["NCAAF"] = blk

with open(OUT + "/results.json", "w") as fh:
    json.dump(res, fh, indent=1)
print(json.dumps(res, indent=1))
