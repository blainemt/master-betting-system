#!/usr/bin/env python3
"""FBQ-476 PBP parser prototype."""
import json, glob, os, pickle, time, re
from collections import defaultdict
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
T0 = time.time()

def clock_to_sec(c):
    try:
        s = str(c).strip()
        if ":" in s:
            m, ss = s.split(":")
            return int(float(m)) * 60 + float(ss)
        return float(s)
    except Exception:
        return 0.0

def parse_summary_slim(path):
    d = json.load(open(path))
    gid = str(d.get("id") or os.path.basename(path).split(".")[0])
    date = str(d.get("date") or "")[:10]
    comps = d.get("competitors") or []
    team_abbr = {}
    score_final = {}
    for c in comps:
        team_abbr[str(c.get("id"))] = c.get("abbr")
        score_final[c.get("homeAway")] = c.get("score")
    plays = d.get("plays") or []
    return gid, date, team_abbr, score_final, plays

def parse_v2_summary(path):
    d = json.load(open(path))
    gid = str(d.get("id") or d.get("header", {}).get("id") or os.path.basename(path).split(".")[0])
    date = str(d.get("header", {}).get("competitions", [{}])[0].get("date") or d.get("date") or "")[:10]
    comp = d.get("header", {}).get("competitions", [{}])[0]
    team_abbr = {}; score_final = {}
    for c in comp.get("competitors", []):
        team_abbr[str(c["team"]["id"])] = c["team"].get("abbreviation")
        score_final[c.get("homeAway")] = c.get("score")
    plays = d.get("plays") or []
    return gid, date, team_abbr, score_final, plays

# Check substitution parser from text: "X enters the game for Y"
def parse_sub_text(txt):
    m = re.match(r"(.+?) enters the game for (.+)$", str(txt).strip())
    if m:
        return m.group(1).strip(), m.group(2).strip()
    return None, None

# test first summary_slim game with subs
f = sorted(glob.glob(os.path.join(ROOT, "data/nba_factors/summary_slim/*.json")))[0]
gid, date, tabbr, sc, plays = parse_summary_slim(f)
subs = [p for p in plays if str(p.get("t", "")).lower() == "substitution"]
print("slim", gid, date, tabbr, sc, "plays", len(plays), "subs", len(subs))
for p in subs[:3]:
    print("  sub", p.get("tm"), p.get("c"), p.get("h"), p.get("a"), p.get("ath"), "|", p.get("x"), "=>", parse_sub_text(p.get("x")))

# check names by athlete json? data/nba_factors/athletes
ath = os.path.join(ROOT, "data/nba_factors/athletes")
for aid in ["4017844", "3136195"]:
    fp = os.path.join(ath, aid + ".json")
    if os.path.exists(fp):
        a = json.load(open(fp))
        print("ath", aid, a.get("displayName") or a.get("fullName") or list(a.keys())[:5])

f2 = sorted(glob.glob(os.path.join(ROOT, "data/raw/nba_v2/summary/*.json")))[0]
gid2, date2, tabbr2, sc2, plays2 = parse_v2_summary(f2)
print("v2", gid2, date2, tabbr2, sc2, "plays", len(plays2))
subs2 = [p for p in plays2 if str(p.get("type", {}).get("text", "")).lower() == "substitution"]
for p in subs2[:2]:
    print("  sub", p.get("team", {}).get("id"), p.get("period", {}).get("number"), p.get("clock", {}).get("displayValue"),
          [x["athlete"]["id"] for x in p.get("participants", [])], "|", p.get("text"))

# starter coverage for summary_slim gids in player_features
pf = pickle.load(open(os.path.join(ROOT, "data/nba_factors/player_features.pkl"), "rb"))
pf["gid"] = pf["gid"].astype(str)
gids_slim = [str(json.load(open(x)).get("id")) for x in sorted(glob.glob(os.path.join(ROOT, "data/nba_factors/summary_slim/*.json")))[:50]]
print("starter cov first50 slim gids", np.mean([g in set(pf["gid"]) for g in gids_slim]))
# starters for one gid
g = pf[(pf["gid"] == gid)]
print("pf rows for gid", len(g), g[["team", "starter", "dnp", "min"]].head(12).to_string())
print("elapsed", round(time.time() - T0, 1))
