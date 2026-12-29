#!/usr/bin/env python3
"""CLA-039 q20: NBA first-half-only appearance, token-minute and DNP-after-designation rates.

Sources (JSON/parquet only, no SQLite):
  data/nba_factors/summary_slim/*.json   2025-26 play-by-play (period, type, participant ids)
  data/raw/nba_v2/summary/*.json         2026-27 ESPN summaries (box score + play-by-play)
  research/freebuff_runs/ext007_work/nba_outcomes.parquet   multi-season player box (minutes, starter, pts/reb/ast)
  data/nba_factors/athletes/*.json       date of birth, position
  data/raw/nba_v2/injuries/*.json        ESPN injury snapshots 2026-11-25 .. 2026-12-26
Covered event (*PROT template): on court in periods 1-2, no appearance in period >=3.
"""
import bisect
import glob
import json
import os
import re
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from cla039_stats import fmt, row, table  # noqa: E402

ROOT = "/workspace/master-betting/"
OUT = []
NOEVID = {"Technical Foul", "Double Technical Foul", "Ejection", "Defensive 3-Seconds Technical", "Delay Technical"}

per = {}
games = {}
v2box = []


def feed(gid, plays):
    for p, t, ath in plays:
        if not ath or not p:
            continue
        if t == "Ejection":
            r = per.setdefault((gid, str(ath[0])), [0, 0, 0, 0, 0])
            if p <= 2:
                r[4] = 1
            continue
        if t in NOEVID:
            continue
        for a in ath:
            r = per.setdefault((gid, str(a)), [0, 0, 0, 0, 0])
            r[min(int(p), 4) - 1] = 1


for p in sorted(glob.glob(ROOT + "data/nba_factors/summary_slim/*.json")):
    try:
        o = json.load(open(p))
    except Exception:
        continue
    pl = o.get("plays") or []
    if not pl or max((x.get("p") or 0) for x in pl) < 4:
        continue
    gid = str(o.get("id"))
    games[gid] = {"date": o.get("date"), "src": "slim"}
    feed(gid, ((x.get("p"), x.get("t"), x.get("ath") or []) for x in pl))
n_slim = len(games)

for p in sorted(glob.glob(ROOT + "data/raw/nba_v2/summary/*.json")):
    try:
        o = json.load(open(p))
    except Exception:
        continue
    hdr = o.get("header") or {}
    comp = (hdr.get("competitions") or [{}])[0]
    if not ((comp.get("status") or {}).get("type") or {}).get("completed"):
        continue
    pl = o.get("plays") or []
    if not pl:
        continue
    gid = str(hdr.get("id") or os.path.basename(p)[:-5])
    games[gid] = {"date": comp.get("date"), "src": "v2"}
    feed(gid, (((x.get("period") or {}).get("number"), (x.get("type") or {}).get("text"),
                [y["athlete"]["id"] for y in (x.get("participants") or []) if y.get("athlete")]) for x in pl))
    for tb in (o.get("boxscore") or {}).get("players") or []:
        team = (tb.get("team") or {}).get("abbreviation")
        for sb in tb.get("statistics") or []:
            idx = {n: i for i, n in enumerate(sb.get("names") or sb.get("labels") or [])}
            for a in sb.get("athletes") or []:
                ath = a.get("athlete") or {}
                st = a.get("stats") or []

                def g(k):
                    try:
                        return float(st[idx[k]])
                    except Exception:
                        return np.nan
                v2box.append(dict(gid=gid, pid=str(ath.get("id")), team=team, starter=int(bool(a.get("starter"))),
                                  dnp=int(bool(a.get("didNotPlay")) or not st), reason=a.get("reason"),
                                  min=g("MIN"), pts=g("PTS"), reb=g("REB"), ast=g("AST"),
                                  pos=(ath.get("position") or {}).get("abbreviation")))
print("games with plays: slim(2025-26)=%d v2(2026-27)=%d" % (n_slim, len(games) - n_slim), flush=True)

cols = ["gid", "pid", "team", "date_et", "starter", "min", "pts", "reb", "ast"]
ext = pd.read_parquet(ROOT + "research/freebuff_runs/ext007_work/nba_outcomes.parquet", columns=cols + ["season"])
ext["gid"] = ext["gid"].astype(str)
ext["pid"] = ext["pid"].astype(str)
print("ext007 seasons:", ext["season"].value_counts().sort_index().to_dict())
vb = pd.DataFrame(v2box)
vb["date_et"] = vb["gid"].map(lambda g: (pd.Timestamp(games[g]["date"]) - pd.Timedelta(hours=5)).strftime("%Y-%m-%d"))
new = vb[(~vb["gid"].isin(set(ext["gid"]))) & (vb["dnp"] == 0) & (vb["min"] > 0)]
print("v2 box rows", len(vb), "games", vb["gid"].nunique(), "| v2 games not in ext007:", new["gid"].nunique())
L = pd.concat([ext[ext["min"] > 0][cols], new[cols]], ignore_index=True)
L["date"] = pd.to_datetime(L["date_et"].astype(str).str[:10])
L = L.sort_values(["pid", "date"]).reset_index(drop=True)
gp = L.groupby("pid")
for c in ("min", "pts", "reb", "ast"):
    L["prior_" + c] = gp[c].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
tg = L[["team", "gid", "date"]].drop_duplicates(["team", "gid"]).sort_values(["team", "date"])
tg["tidx"] = tg.groupby("team").cumcount()
tg["b2b"] = (tg.groupby("team")["date"].diff().dt.days == 1)
L = L.merge(tg[["team", "gid", "tidx", "b2b"]], on=["team", "gid"], how="left")
L = L.sort_values(["pid", "date"]).reset_index(drop=True)
gp = L.groupby("pid")
same = (gp["team"].shift(1) == L["team"]) & ((L["date"] - gp["date"].shift(1)).dt.days < 60)
L["missed"] = np.where(same, L["tidx"] - gp["tidx"].shift(1) - 1, np.nan)
L["layoff"] = np.where(L["missed"].isna(), "na", np.where(L["missed"] >= 3, "missed>=3", np.where(L["missed"] >= 1, "missed 1-2", "played prev team game")))

F = pd.DataFrame([(k[0], k[1], v[0], v[1], v[2], v[3], v[4]) for k, v in per.items()],
                 columns=["gid", "pid", "q1", "q2", "q3", "q4p", "ej1h"])
inplay = L[L["gid"].isin(set(games))]
P = inplay.merge(F, on=["gid", "pid"], how="left")
print("box rows (min>0) in play games:", len(inplay), "matched to play flags:", int(P["q1"].notna().sum()))
P = P[P["q1"].notna()].copy()
P["season"] = P["gid"].map(lambda g: "2025-26" if games[g]["src"] == "slim" else "2026-27")
P["has1"] = (P["q1"] + P["q2"] > 0) | (P["starter"] == 1)
P["has2"] = (P["q3"] + P["q4p"] > 0)
P = P[P["has1"]].copy()
P["ev_1h_only_raw"] = ~P["has2"]
P["ev_1h_only"] = (~P["has2"]) & (P["min"] <= 24)
P["ev_q1_only"] = P["ev_1h_only"] & (P["q2"] == 0) & (P["min"] <= 12)
P["ev_last_seen_q3"] = P["has2"] & (P["q4p"] == 0)
P["ev_lt10min"] = P["min"] < 10
P["ev_lt_half_min"] = P["min"] < 0.5 * P["prior_min"]
P["role"] = np.where(P["starter"] == 1, "starter", "bench")
TI = ["32+", "28-32", "24-28", "18-24", "10-18", "<10", "no_prior"]
P["tier"] = pd.cut(P["prior_min"], [-1, 10, 18, 24, 28, 32, 60], labels=["<10", "10-18", "18-24", "24-28", "28-32", "32+"]).astype(object).where(P["prior_min"].notna(), "no_prior")
ainfo = {}
for f in glob.glob(ROOT + "data/nba_factors/athletes/*.json"):
    try:
        o = json.load(open(f))
        ainfo[str(o.get("id"))] = (o.get("dateOfBirth"), (o.get("position") or {}).get("abbreviation"))
    except Exception:
        pass
vpos = vb.dropna(subset=["pos"]).drop_duplicates("pid").set_index("pid")["pos"].to_dict()


def posg(pid):
    a = vpos.get(pid) or (ainfo.get(pid) or (None, None))[1]
    if not a:
        return "unk"
    a = a.upper()
    return "C" if a == "C" else ("G" if a in ("PG", "SG", "G") else ("F" if a in ("SF", "PF", "F") else "unk"))


P["pos"] = P["pid"].map(posg)
dob = pd.to_datetime(P["pid"].map(lambda x: (ainfo.get(x) or (None, None))[0]), errors="coerce", utc=True).dt.tz_localize(None)
P["age"] = (P["date"] - dob).dt.days / 365.25
P["age_b"] = pd.cut(P["age"], [0, 24, 28, 32, 60], labels=["<24", "24-28", "28-32", "32+"]).astype(object).where(P["age"].notna(), "unknown")
P["b2b_s"] = np.where(P["b2b"].fillna(False), "B2B (2nd night)", "rest>=1d")

print("\nplayer-games entered in 1H:", len(P), P["season"].value_counts().to_dict())
print("raw 1H-only (no minutes guard): %d ; with min<=24 guard: %d" % (int(P["ev_1h_only_raw"].sum()), int(P["ev_1h_only"].sum())))
table("NBA all entered-1H", P, "role", "ev_1h_only", OUT)
table("NBA all entered-1H", P, "tier", "ev_1h_only", OUT, TI)
table("NBA all entered-1H", P, "season", "ev_1h_only", OUT)
S = P[P["starter"] == 1]
table("NBA starters", S, "tier", "ev_1h_only", OUT, TI)
table("NBA starters", S, "pos", "ev_1h_only", OUT)
table("NBA starters", S, "age_b", "ev_1h_only", OUT)
table("NBA starters", S, "b2b_s", "ev_1h_only", OUT)
table("NBA starters", S, "layoff", "ev_1h_only", OUT)
table("NBA starters", S, "season", "ev_1h_only", OUT)
C = P[P["prior_min"] >= 28]
print("\ncore (prior-10 minutes >= 28) n=", len(C))
for ev in ("ev_1h_only", "ev_q1_only", "ev_last_seen_q3", "ev_lt10min", "ev_lt_half_min"):
    table("NBA core (prior min>=28)", C, "role", ev, OUT)
table("NBA core (prior min>=28)", C, "pos", "ev_1h_only", OUT)
table("NBA core (prior min>=28)", C, "age_b", "ev_1h_only", OUT)
table("NBA core (prior min>=28)", C, "b2b_s", "ev_1h_only", OUT)
table("NBA core (prior min>=28)", C, "layoff", "ev_1h_only", OUT)
B = P[(P["starter"] == 0)]
table("NBA bench", B, "tier", "ev_1h_only", OUT, TI)
table("NBA bench", B, "tier", "ev_lt_half_min", OUT, TI)

X = P[P["ev_1h_only"] & (P["prior_min"] >= 24)]
print("\n1H-only exits among prior_min>=24: n=%d ; ejected-in-1H=%d ; minutes median=%.0f p90=%.0f" % (
    len(X), int(X["ej1h"].sum()), X["min"].median(), X["min"].quantile(0.9)))
cl = {}
for stat in ("pts", "reb", "ast"):
    for fr in (0.4, 0.5, 0.6, 0.75):
        ok = X[X["prior_" + stat] > 0]
        cl["%s>=%.2fx" % (stat, fr)] = (int((ok[stat] >= fr * ok["prior_" + stat]).sum()), len(ok))
print("share of exits that had already reached frac x prior-10 mean (k, n):", cl)
OUT.append({"title": "nba_exit_already_cleared", "rows": {k: list(v) for k, v in cl.items()}, "n_exits": len(X), "ejected": int(X["ej1h"].sum())})
P[["gid", "pid", "date_et", "team", "season", "starter", "min", "prior_min", "pos", "age", "b2b", "layoff", "ev_1h_only", "ev_1h_only_raw", "ej1h"]].to_csv(
    os.path.join(HERE, "nba_player_games.csv.gz"), index=False)

# ---------- designation analysis (2026-27, ESPN injury snapshots) ----------
try:
    snaps = []
    for f in sorted(glob.glob(ROOT + "data/raw/nba_v2/injuries/*.json")):
        try:
            o = json.load(open(f))
            ts = pd.Timestamp(o.get("timestamp"))
        except Exception:
            continue
        d = {}
        for t in o.get("injuries") or []:
            for e in t.get("injuries") or []:
                pid = None
                for l in (e.get("athlete") or {}).get("links") or []:
                    m = re.search(r"/id/(\d+)", l.get("href") or "")
                    if m:
                        pid = m.group(1)
                        break
                if pid:
                    fs = (e.get("details") or {}).get("fantasyStatus")
                    d[pid] = (e.get("status"), fs.get("abbreviation") if isinstance(fs, dict) else fs, (e.get("shortComment") or "").lower())
        if pd.notna(ts):
            snaps.append((ts, d))
    snaps.sort(key=lambda x: x[0])
    tss = [s[0] for s in snaps]
    print("\ninjury snapshots:", len(snaps), tss[0], tss[-1])

    def cat(e):
        if e is None:
            return "not_listed"
        st, fa, cm = e
        if st == "Day-To-Day":
            if any(k in cm for k in ("ruled out", "will not play", "won't play", "will miss", "is out ", "will sit")):
                return "DTD: ruled-out text"
            if any(k in cm for k in ("available", "will play", "will start", "cleared", "good to go", "will return", "is in the starting")):
                return "DTD: cleared/available text"
            if "doubtful" in cm:
                return "DTD: doubtful"
            if "questionable" in cm:
                return "DTD: questionable"
            if "probable" in cm:
                return "DTD: probable"
            return "DTD: other"
        return "OUT/%s" % fa

    rows = []
    for gid, gm in games.items():
        if gm["src"] != "v2":
            continue
        tip = pd.Timestamp(gm["date"])
        i = bisect.bisect_right(tss, tip) - 1
        if i < 0 or (tip - tss[i]) > pd.Timedelta(hours=30):
            continue
        d = snaps[i][1]
        lag = (tip - tss[i]).total_seconds() / 3600.0
        for r in vb[vb["gid"] == gid].itertuples():
            rows.append((gid, r.pid, cat(d.get(r.pid)), int(r.dnp or not (r.min > 0)), lag))
    D = pd.DataFrame(rows, columns=["gid", "pid", "cat", "dnp", "lag_h"])
    print("designation sample: games", D["gid"].nunique(), "rows", len(D), "median snapshot lag h %.1f" % D["lag_h"].median())
    pm = L.drop_duplicates(["gid", "pid"]).set_index(["gid", "pid"])["prior_min"]
    # baseline for DNP rows: last known prior from the player log
    lastpm = L.sort_values("date").groupby("pid")["prior_min"].last()
    D["prior_min"] = [pm.get((g, p), np.nan) for g, p in zip(D["gid"], D["pid"])]
    D["prior_min"] = D["prior_min"].fillna(D["pid"].map(lastpm))
    D["ev_dnp"] = D["dnp"] == 1
    R = D[D["prior_min"] >= 18]
    table("NBA rotation players (prior min>=18): DNP by pre-tip ESPN status", R, "cat", "ev_dnp", OUT)
    PL = R[R["dnp"] == 0].merge(P[["gid", "pid", "ev_1h_only", "ev_lt_half_min", "min"]], on=["gid", "pid"], how="inner")
    PL["listed"] = np.where(PL["cat"] == "not_listed", "not_listed", np.where(PL["cat"].str.startswith("DTD"), "listed day-to-day (played)", "listed OUT (played)"))
    table("NBA rotation players who played: 1H-only by pre-tip status", PL, "listed", "ev_1h_only", OUT)
    table("NBA rotation players who played: 1H-only by pre-tip status (detail)", PL, "cat", "ev_1h_only", OUT)
    table("NBA rotation players who played: minutes < 50% of baseline", PL, "listed", "ev_lt_half_min", OUT)
except Exception as ex:  # noqa
    import traceback
    traceback.print_exc()
json.dump(OUT, open(os.path.join(HERE, "out_nba.json"), "w"), indent=1, default=str)
