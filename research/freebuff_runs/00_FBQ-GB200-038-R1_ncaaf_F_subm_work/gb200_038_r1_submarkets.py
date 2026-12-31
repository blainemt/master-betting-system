#!/usr/bin/env python3
"""GB200-038-R1 (refill pass 1): NCAAF F_submarkets.

Research only. Read-only derived extracts. Writes only under
research/freebuff_runs/00_FBQ-GB200-038-R1_ncaaf_F_subm_work/ plus the lane report.
No SQLite, no DB writes, no bets/orders, no live-service edits, no secrets.

Question: NCAAF inefficient sub-markets -- small-conference / non-conference,
wide-spread or low-liquidity contracts, obscure props, early lines vs late lines.
Tests NEW variants (schedule-join conference/division/week/kickoff, wide spread,
low-liquidity proxies, early-vs-late quote cuts) and red-teams prior candidates.
"""
from __future__ import annotations

import difflib
import json
import math
import os
import re
import unicodedata
from collections import defaultdict

import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
BASE = os.path.join(ROOT, "research", "gb200_zero_miss")
OUT = os.path.join(ROOT, "research", "freebuff_runs", "00_FBQ-GB200-038-R1_ncaaf_F_subm_work")
os.makedirs(OUT, exist_ok=True)

MIN_N = 100
MIN_FOLD_N = 15
HOLDOUT_DATE = "2026-12-28"
HOLD_Q = 0.10
ALPHA_BONF = 0.05

# ---------------------------------------------------------------------------
# stats helpers (same methodology as GB200-033-R1)
# ---------------------------------------------------------------------------

def norm_two_sided_p(z):
    if not np.isfinite(z):
        return 1.0
    return math.erfc(abs(float(z)) / math.sqrt(2.0))


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1.0 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n) / d
    return (max(0.0, c - h), min(1.0, c + h))


def cluster_test(diff, clusters):
    d = np.asarray(diff, dtype=float)
    n = len(d)
    if n == 0:
        return (float("nan"), 1.0, 0)
    s = pd.Series(d).groupby(np.asarray(clusters)).sum()
    g = len(s)
    total = float(np.sum(d))
    if g < 2:
        return (float("nan"), 1.0, int(g))
    var = float(np.sum(s.to_numpy() ** 2)) * g / (g - 1)
    if var <= 0:
        return (float("nan"), 1.0, int(g))
    z = total / math.sqrt(var)
    return (z, norm_two_sided_p(z), int(g))


def bh_q(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    if m == 0:
        return p
    order = np.argsort(p)
    q = np.empty(m)
    prev = 1.0
    for rank in range(m, 0, -1):
        idx = order[rank - 1]
        val = p[idx] * m / rank
        prev = min(prev, val)
        q[idx] = min(1.0, prev)
    return q


def fold_of(d):
    if d <= "2026-10-17":
        return "F1_2026-08-27_to_10-17"
    if d <= "2026-11-07":
        return "F2_2026-10-20_to_11-07"
    return "F3_2026-11-10_to_11-28"


def base_stats(sub, cluster_col="cluster", fold_col="fold"):
    n = int(len(sub))
    hits = float(sub["hit"].sum())
    hit = hits / n if n else np.nan
    price = float(sub["price"].mean()) if n else np.nan
    edge = hit - price if n else np.nan
    wlo, whi = wilson(hits, n)
    diff = sub["hit"].to_numpy() - sub["price"].to_numpy()
    z, p, ng = cluster_test(diff, sub[cluster_col].to_numpy())
    fold_info = {}
    for f in sorted(sub[fold_col].dropna().unique()):
        fs = sub[sub[fold_col] == f]
        if len(fs) == 0:
            continue
        fh = float(fs["hit"].mean())
        fp = float(fs["price"].mean())
        fold_info[f] = {"n": int(len(fs)), "hit": fh, "price": fp, "edge": fh - fp}
    tested = [f for f in fold_info if fold_info[f]["n"] >= MIN_FOLD_N]
    same = int(sum(1 for f in tested if np.sign(fold_info[f]["edge"]) == np.sign(edge))) if n else 0
    rec = {
        "n": n, "hits": hits, "hit": hit, "price": price, "edge": edge,
        "wilson_lo": wlo, "wilson_hi": whi, "edge_wilson_lo": wlo - price if n else np.nan,
        "clusters": ng, "games": int(sub["game"].nunique()),
        "dates": int(sub["date"].nunique()),
        "z_cluster": z, "p_cluster": p,
        "folds": fold_info,
        "fold_edges": ";".join(
            f"{f}:{fold_info[f]['edge']:+.4f}(n={fold_info[f]['n']})" for f in sorted(fold_info)),
        "folds_tested": len(tested), "folds_same_sign": same,
        "fold_ok": (len(tested) >= 2) and (same == len(tested)),
    }
    if "mid" in sub.columns:
        # cluster test vs mid as diagnostic (hit - mid)
        dm = sub["hit"].to_numpy() - sub["mid"].to_numpy()
        zm, pm, _ = cluster_test(dm, sub[cluster_col].to_numpy())
        rec["mid"] = float(sub["mid"].mean())
        rec["bid"] = float(sub["bid"].mean())
        rec["edge_mid"] = float(sub["hit"].mean() - sub["mid"].mean())
        rec["edge_bid"] = float(sub["hit"].mean() - sub["bid"].mean())
        rec["z_cluster_mid"] = zm
        rec["p_cluster_mid"] = pm
    return rec


# ---------------------------------------------------------------------------
# Load NCAAF Kalshi 85-95 universe
# ---------------------------------------------------------------------------
k = pd.read_csv(os.path.join(BASE, "inputs", "kalshi_legs_85_95.csv.gz"))
d = k[k["sport"] == "NCAAF"].copy()
d["date"] = d["date"].astype(str)
d["dt"] = pd.to_datetime(d["date"])
d["ask"] = pd.to_numeric(d["ask"], errors="coerce")
d["bid"] = pd.to_numeric(d["bid"], errors="coerce")
d["hit"] = pd.to_numeric(d["outcome_hit"], errors="coerce")
d["price"] = d["ask"]
d["mid"] = ((d["ask"] + d["bid"]) / 2).round(4)
d["width"] = (d["ask"] - d["bid"]).round(4)
d = d[d["price"].notna() & d["hit"].notna()].copy()

hold = d[d["date"] >= HOLDOUT_DATE].copy()
d = d[d["date"] < HOLDOUT_DATE].copy()

# ticker parsing
d["gamecode"] = d["kalshi_ticker"].str.split("-").str[1].str.replace(
    r"^\d{2}[A-Z]{3}\d{2}", "", regex=True)
d["legcode"] = d["kalshi_ticker"].str.split("-").str[2]
d["team_tok"] = d["legcode"].str.replace(r"\d+$", "", regex=True)
d["leg_line"] = pd.to_numeric(d["legcode"].str.extract(r"(\d+)$")[0], errors="coerce")


def team_pos(row):
    gc = str(row["gamecode"])
    tm = str(row["team_tok"])
    if row["stat_family"] == "Total" or not tm or tm == "nan":
        return "na"
    if gc.startswith(tm):
        return "away"
    if gc.endswith(tm):
        return "home"
    return "other"


d["pos"] = d.apply(team_pos, axis=1)
d["game_key"] = d["date"] + "|" + d["gamecode"].astype(str)
d["cluster"] = d["date"] + "|" + d["game"].astype(str)
d["fold"] = d["date"].map(fold_of)
d["stat_family"] = d["stat_family"].astype(str)
d["side"] = d["side"].astype(str)

# game-level features from extract
sp = d[d["stat_family"] == "Spread"].groupby("game_key")["leg_line"].max()
tt = d[d["stat_family"] == "Total"].groupby("game_key")["leg_line"].max()
d["game_spread"] = d["game_key"].map(sp)
d["game_total"] = d["game_key"].map(tt)
d.loc[d["stat_family"] == "Spread", "game_spread"] = d.loc[
    d["stat_family"] == "Spread", "game_spread"].fillna(d.loc[d["stat_family"] == "Spread", "leg_line"])
d.loc[d["stat_family"] == "Total", "game_total"] = d.loc[
    d["stat_family"] == "Total", "game_total"].fillna(d.loc[d["stat_family"] == "Total", "leg_line"])

# market availability / depth proxies per game_key
grp = d.groupby("game_key")
d["legs_game"] = grp["kalshi_ticker"].transform("size")
d["has_spread"] = grp["stat_family"].transform(lambda s: (s == "Spread").any())
d["has_total"] = grp["stat_family"].transform(lambda s: (s == "Total").any())
d["has_ml"] = grp["stat_family"].transform(lambda s: (s == "ML").any())
sp_lines = d[d["stat_family"] == "Spread"].groupby("game_key")["leg_line"].nunique()
tt_lines = d[d["stat_family"] == "Total"].groupby("game_key")["leg_line"].nunique()
d["n_spread_lines"] = d["game_key"].map(sp_lines).fillna(0).astype(int)
d["n_total_lines"] = d["game_key"].map(tt_lines).fillna(0).astype(int)
d["market_mix"] = (d["has_spread"].map({True: "S", False: ""})
                   + d["has_total"].map({True: "T", False: ""})
                   + d["has_ml"].map({True: "M", False: ""}))


# ---------------------------------------------------------------------------
# Schedule join: conference / division / week / kickoff / neutral / ranked
# ---------------------------------------------------------------------------
s = pd.read_parquet(os.path.join(ROOT, "data", "lake", "sport=ncaaf", "table=schedule", "season=2026", "part.parquet"))
s["start_utc"] = pd.to_datetime(s["start_date"], utc=True)
s["edt"] = s["start_utc"].dt.tz_convert("America/New_York")
s["edt_date"] = s["edt"].dt.strftime("%Y-%m-%d")
s["edt_hour"] = s["edt"].dt.hour


def norm_name(x):
    x = unicodedata.normalize("NFKD", str(x)).encode("ascii", "ignore").decode().upper()
    x = re.sub(r"[^A-Z0-9 ]", " ", x)
    x = re.sub(r"\b(UNIVERSITY|UNIV|COLLEGE)\b", "", x)
    return re.sub(r"\s+", " ", x).strip()


def cands(name):
    n = norm_name(name)
    ws = [w for w in n.split() if w]
    out = set()
    if not ws:
        return out
    out.add("".join(w[0] for w in ws))
    n2 = n.replace(" ", "")
    for kk in (3, 4, 5):
        out.add(n2[:kk])
        out.add(ws[0][:kk])
        out.add(ws[-1][:kk])
    if len(ws) > 1:
        ini = "".join(w[0] for w in ws[:-1])
        for kk in (2, 3, 4):
            out.add(ini + ws[-1][:kk])
            out.add(ws[0][:2] + ws[-1][:kk])
        out.add("".join(w[0] for w in ws[1:]))
    for w in ws:
        if len(w) >= 3:
            out.add(w)
    return out


# per-game ticker codes from spread/ML leg suffixes
def tcode_of(row):
    suf = str(row["kalshi_ticker"]).split("-")[-1]
    if row["stat_family"] == "Spread":
        m = re.match(r"^([A-Za-z&]+?)(\d+(?:\.\d+)?)$", suf)
        return m.group(1).upper() if m else None
    if row["stat_family"] == "ML":
        return re.sub(r"[^A-Za-z&]", "", suf).upper() or None
    return None


d["tcode"] = d.apply(tcode_of, axis=1)
gtok = d.groupby(["date", "game"])["tcode"].agg(lambda x: [str(v) for v in pd.unique(x.dropna())]).reset_index()
tok_codes = {}
for _, r in gtok.iterrows():
    tcs = r["tcode"]
    b = r["game"].replace("NCAAF:", "")[7:]
    if len(tcs) >= 2:
        c1, c2 = tcs[0], tcs[1]
    elif len(tcs) == 1:
        c1 = tcs[0]
        if b.startswith(c1):
            c2 = b[len(c1):]
        elif b.endswith(c1):
            c2 = b[:-len(c1)]
        else:
            c1, c2 = "", ""
    else:
        c1, c2 = "", ""
    tok_codes[(r["date"], r["game"])] = (c1, c2)

by_date = defaultdict(list)
for _, r in s.iterrows():
    hc = cands(r["home_team"])
    ac = cands(r["away_team"])
    by_date[r["edt_date"]].append((
        r["game_id"], r["home_team"], r["home_abbreviation"] if isinstance(r["home_abbreviation"], str) else None,
        r["away_team"], r["away_abbreviation"] if isinstance(r["away_abbreviation"], str) else None,
        hc, ac,
    ))
# precomputed normalized names for fuzzy
name_norm = {}
for dt, games in by_date.items():
    for gid, h, ha, a, aa, hc, ac in games:
        name_norm[h] = norm_name(h).replace(" ", "")
        name_norm[a] = norm_name(a).replace(" ", "")


def exmatch(code, name, abbr, cs):
    if not code:
        return 0.0
    if isinstance(abbr, str) and abbr.upper() == code:
        return 1.0
    if code in cs:
        return 0.95
    n = name_norm[name]
    if n.startswith(code) or n.endswith(code):
        return 0.90
    return 0.0


def fuzzy(code, name, cs):
    if not code:
        return 0.0
    best = 0.0
    for cc in cs:
        r = difflib.SequenceMatcher(None, code, cc).ratio()
        if r > best:
            best = r
    n = name_norm[name]
    r2 = difflib.SequenceMatcher(None, code, n[:max(len(code), 4)]).ratio()
    return max(best * 0.85, r2 * 0.75)


def match_game(date, tok, c1, c2):
    """Return (best, second, method) best=(score, gid, home, away). Tries date, then +-1 day."""
    dates = [date]
    dt0 = pd.Timestamp(date)
    for delta in (1, -1):
        dates.append((dt0 + pd.Timedelta(days=delta)).strftime("%Y-%m-%d"))
    for di, dt in enumerate(dates):
        games = by_date.get(dt, [])
        if not games:
            continue
        if c1 and c2:
            scored = []
            for gid, h, ha, a, aa, hc, ac in games:
                v1 = exmatch(c1, h, ha, hc) + exmatch(c2, a, aa, ac)
                v2 = exmatch(c1, a, aa, ac) + exmatch(c2, h, ha, hc)
                scored.append((max(v1, v2), gid, h, a))
            scored.sort(key=lambda x: x[0], reverse=True)
            if scored[0][0] >= 1.5:
                return scored[0], (scored[1] if len(scored) > 1 else None), "code_exact"
            # fuzzy fallback
            scored = []
            for gid, h, ha, a, aa, hc, ac in games:
                v1 = exmatch(c1, h, ha, hc) + exmatch(c2, a, aa, ac) + fuzzy(c1, h, hc) + fuzzy(c2, a, ac)
                v2 = exmatch(c1, a, aa, ac) + exmatch(c2, h, ha, hc) + fuzzy(c1, a, ac) + fuzzy(c2, h, hc)
                scored.append((max(v1, v2), gid, h, a))
            scored.sort(key=lambda x: x[0], reverse=True)
            if scored[0][0] >= 1.2:
                return scored[0], (scored[1] if len(scored) > 1 else None), "code_fuzzy"
        # body split exact (works for total-only and others)
        body = tok.replace("NCAAF:", "")[7:]
        scored = []
        for i in range(2, len(body) - 1):
            p1, p2 = body[:i], body[i:]
            for gid, h, ha, a, aa, hc, ac in games:
                v1 = exmatch(p1, h, ha, hc) + exmatch(p2, a, aa, ac)
                v2 = exmatch(p1, a, aa, ac) + exmatch(p2, h, ha, hc)
                scored.append((max(v1, v2), gid, h, a))
        if scored:
            scored.sort(key=lambda x: x[0], reverse=True)
            if scored[0][0] >= 1.5:
                return scored[0], (scored[1] if len(scored) > 1 else None), "body_split"
            # body fuzzy fallback (split fuzzy)
            scored = []
            for i in range(2, len(body) - 1):
                p1, p2 = body[:i], body[i:]
                for gid, h, ha, a, aa, hc, ac in games:
                    v1 = exmatch(p1, h, ha, hc) + exmatch(p2, a, aa, ac) + fuzzy(p1, h, hc) + fuzzy(p2, a, ac)
                    v2 = exmatch(p1, a, aa, ac) + exmatch(p2, h, ha, hc) + fuzzy(p1, a, ac) + fuzzy(p2, h, hc)
                    scored.append((max(v1, v2), gid, h, a))
            if scored:
                scored.sort(key=lambda x: x[0], reverse=True)
                if scored[0][0] >= 1.2:
                    return scored[0], (scored[1] if len(scored) > 1 else None), "body_fuzzy"
    return None, None, "unmatched"


tok_list = d[["date", "game"]].drop_duplicates().reset_index(drop=True)
join_rows = []
for _, r in tok_list.iterrows():
    key = (r["date"], r["game"])
    c1, c2 = tok_codes.get(key, ("", ""))
    best, second, method = match_game(r["date"], r["game"], c1, c2)
    if best is None:
        join_rows.append({"date": r["date"], "game": r["game"], "match_method": "unmatched"})
    else:
        join_rows.append({
            "date": r["date"], "game": r["game"], "match_method": method,
            "game_id": best[1], "home_team": best[2], "away_team": best[3],
            "score": round(float(best[0]), 4),
            "margin": round(float(best[0] - (second[0] if second else 0)), 4),
        })
join = pd.DataFrame(join_rows)
join.to_csv(os.path.join(OUT, "join_games_038.csv"), index=False)

# merge schedule metadata
meta = s[[
    "game_id", "edt_date", "edt_hour", "week", "conference_game", "neutral_site",
    "home_team", "away_team", "home_division", "away_division",
    "home_conference", "away_conference", "home_rank", "away_rank", "fbs_game",
]].copy()
meta["game_id"] = meta["game_id"].astype(str)
join["game_id"] = join["game_id"].astype(str)
j2 = join.merge(meta, on="game_id", how="left", suffixes=("", "_s"))
j2["date_key"] = j2["date"].astype(str) + "|" + j2["game"].astype(str)
j2["date"] = j2["date"].astype(str)
d = d.merge(j2[[
    "date", "game", "match_method", "edt_date", "edt_hour", "week", "conference_game",
    "neutral_site", "home_division", "away_division", "home_conference", "away_conference",
    "home_rank", "away_rank", "fbs_game",
]], on=["date", "game"], how="left")

P4 = {"SEC", "Big Ten", "Big 12", "ACC", "Pac-12"}
G5 = {"American Athletic", "Sun Belt", "Mid-American", "Mountain West", "Conference USA"}


def tier_of(div, conf):
    if pd.isna(div):
        return "unknown"
    if str(div).lower() != "fbs":
        return "nonFBS"
    c = str(conf)
    if c in P4:
        return "P4"
    if c in G5:
        return "G5"
    return "FBS_other"  # independents / other FBS


d["home_tier"] = [tier_of(a, b) for a, b in zip(d["home_division"], d["home_conference"])]
d["away_tier"] = [tier_of(a, b) for a, b in zip(d["away_division"], d["away_conference"])]


def conf_tier_row(ht, at):
    if ht == "unknown" or at == "unknown":
        return "unknown"
    if ht == "nonFBS" and at == "nonFBS":
        return "nonFBS_both"
    if ht == "nonFBS" or at == "nonFBS":
        return "FBS_vs_nonFBS"
    if ht == "P4" and at == "P4":
        return "P4"
    if ht == "G5" and at == "G5":
        return "G5"
    if {ht, at} == {"P4", "G5"}:
        return "P4_vs_G5"
    if "P4" in (ht, at):
        return "P4_otherFBS"
    return "G5_otherFBS"


d["conf_tier"] = [conf_tier_row(a, b) for a, b in zip(d["home_tier"], d["away_tier"])]
d["conf_game_flag"] = d["conference_game"].map({True: "yes", False: "no"}).fillna("na")
d["neutral_flag"] = d["neutral_site"].map({True: "yes", False: "no"}).fillna("na")
d["ranked_any"] = np.where(d["home_rank"].notna() | d["away_rank"].notna(), "ranked", "unranked")
wk = pd.to_numeric(d["week"], errors="coerce")
d["week_bin"] = np.select(
    [wk <= 2, wk <= 4, wk <= 8, wk <= 13],
    ["w1-2", "w3-4", "w5-8", "w9-13"], default="na")
hr = pd.to_numeric(d["edt_hour"], errors="coerce")
d["kickoff_win"] = np.select(
    [hr < 12, hr < 15, hr < 18, hr < 21],
    ["morning", "early_aft", "late_aft", "evening"], default="late_night")
d.loc[hr.isna(), "kickoff_win"] = "na"

# new submarket bins
gs = d["game_spread"]
d["spread_new"] = np.select(
    [gs <= 21, gs <= 27, gs <= 34, gs >= 35],
    ["<=21", "22-27", "28-34", ">=35"], default="na")
gt_ = d["game_total"]
d["total_new"] = np.select(
    [gt_ <= 40, gt_ <= 45, gt_ <= 50, gt_ <= 60, gt_ <= 65, gt_ <= 70, gt_ >= 71],
    ["<=40", "41-45", "46-50", "51-60", "61-65", "66-70", ">=71"], default="na")
d["legs_game_new"] = np.select(
    [d["legs_game"] <= 2, d["legs_game"] <= 4, d["legs_game"] <= 10,
     d["legs_game"] <= 20, d["legs_game"] >= 21],
    ["1-2", "3-4", "5-10", "11-20", ">=21"], default="na")
d["spread_lines_bin"] = np.select(
    [d["n_spread_lines"] <= 0, d["n_spread_lines"] == 1, d["n_spread_lines"] <= 3, d["n_spread_lines"] >= 4],
    ["none", "1", "2-3", ">=4"], default="na")
d["total_lines_bin"] = np.select(
    [d["n_total_lines"] <= 0, d["n_total_lines"] == 1, d["n_total_lines"] <= 3, d["n_total_lines"] >= 4],
    ["none", "1", "2-3", ">=4"], default="na")
mix_map = {"": "none", "S": "Spread_only", "T": "Total_only", "M": "ML_only",
           "ST": "Spread+Total", "SM": "Spread+ML", "TM": "Total+ML", "STM": "Spread+Total+ML"}
d["market_mix"] = d["market_mix"].map(mix_map).fillna("none")

qt = pd.to_numeric(d["quote_minutes_before_start"], errors="coerce")
d["qt_new"] = np.select(
    [qt <= 10, qt <= 20, qt <= 30, qt <= 45, qt <= 60, qt <= 90, qt <= 119,
     qt <= 179, qt <= 419, qt >= 420],
    ["<=10m", "11-20m", "21-30m", "31-45m", "46-60m", "61-90m", "91-119m",
     "120-179m", "180-419m", ">=420m"], default="na")
med_qt = d.groupby("date")["quote_minutes_before_start"].transform("median")
d["quote_vs_slate"] = np.where(qt > med_qt, "early_half", "late_half")
d["early_flag"] = np.where(qt >= 180, "early>=180m",
                           np.where(qt <= 30, "late<=30m", "mid"))
d["width_fine"] = np.select(
    [d["width"] <= 0.0101, d["width"] <= 0.0201, d["width"] <= 0.0501,
     d["width"] <= 0.1001, d["width"] <= 0.2501, d["width"] > 0.2501],
    ["<=1c", "2c", "3-5c", "6-10c", "11-25c", ">25c"], default="na")
d["ask_band"] = pd.cut(
    d["ask"], bins=[0.85, 0.87, 0.89, 0.91, 0.93, 0.9500001], right=False,
    labels=["[0.85,0.87)", "[0.87,0.89)", "[0.89,0.91)", "[0.91,0.93)", "[0.93,0.95]"]
).astype(str)
d["bid_bin"] = pd.cut(
    d["bid"], bins=[-0.001, 0.50, 0.70, 0.85, 1.0], right=True,
    labels=["<0.50", "0.50-0.70", "0.70-0.85", ">=0.85"]).astype(str)
d["dow_bin"] = np.select(
    [d["dt"].dt.dayofweek == 5, d["dt"].dt.dayofweek == 4],
    ["Sat", "Fri"], default="other")

# audit printouts
print("NCAAF rows pre-holdout:", len(d), "holdout rows:", len(hold))
print("dates:", d["date"].min(), "..", d["date"].max(), "dates", d["date"].nunique(),
      "games", d["game"].nunique(), "clusters", d["cluster"].nunique())
print("join tokens:", len(join), "matched:", join["game_id"].notna().sum(),
      "leg coverage:", round(float(d["match_method"].notna().mean()), 4))
print("join methods:", join["match_method"].value_counts().to_dict())
print("conf_tier legs:", d["conf_tier"].value_counts().to_dict())
print("market_mix legs:", d["market_mix"].value_counts().to_dict())
print("qt_new legs:", d["qt_new"].value_counts().to_dict())
print("conf_game legs:", d["conf_game_flag"].value_counts().to_dict())
print("player prop rows (NCAAF kalshi):", int(d["player"].notna().sum()))

# ---------------------------------------------------------------------------
# NEW variant grid
# ---------------------------------------------------------------------------
NEW = ["conf_tier", "conf_game_flag", "neutral_flag", "ranked_any", "week_bin",
       "kickoff_win", "spread_new", "total_new", "market_mix", "spread_lines_bin",
       "total_lines_bin", "legs_game_new", "qt_new", "quote_vs_slate", "early_flag"]
CORE = ["stat_family", "side", "width_fine", "ask_band", "bid_bin", "pos"]
ALLF = NEW + CORE

singles = [[f] for f in NEW]
pairs = [
    # conf_tier against new structural / market features
    *[["conf_tier", f] for f in ["conf_game_flag", "neutral_flag", "ranked_any", "week_bin",
                                 "kickoff_win", "spread_new", "total_new", "market_mix",
                                 "spread_lines_bin", "total_lines_bin", "legs_game_new",
                                 "qt_new", "quote_vs_slate", "early_flag"]],
    # quote timing against core + market
    *[["qt_new", f] for f in ["stat_family", "side", "width_fine", "ask_band", "market_mix",
                              "spread_new", "total_new", "kickoff_win", "quote_vs_slate",
                              "early_flag", "week_bin"]],
    *[["early_flag", f] for f in ["stat_family", "side", "conf_tier", "market_mix",
                                  "width_fine", "ask_band"]],
    # market availability / liquidity
    *[["market_mix", f] for f in ["stat_family", "side", "width_fine", "ask_band",
                                   "spread_new", "total_new", "bid_bin", "week_bin"]],
    *[["spread_new", f] for f in ["stat_family", "side", "width_fine", "ask_band",
                                  "conf_game_flag", "week_bin", "bid_bin"]],
    *[["total_new", f] for f in ["stat_family", "side", "width_fine", "ask_band",
                                 "conf_game_flag", "week_bin"]],
    *[["legs_game_new", f] for f in ["stat_family", "side", "conf_tier", "market_mix",
                                     "width_fine"]],
    *[["spread_lines_bin", f] for f in ["stat_family", "side", "conf_tier", "market_mix"]],
    *[["total_lines_bin", f] for f in ["stat_family", "side", "conf_tier", "market_mix"]],
    *[["kickoff_win", f] for f in ["conf_tier", "stat_family", "side"]],
    *[["week_bin", f] for f in ["conf_tier", "stat_family", "side"]],
    *[["ranked_any", f] for f in ["conf_tier", "stat_family", "side"]],
    *[["neutral_flag", f] for f in ["conf_tier", "stat_family", "side"]],
    *[["quote_vs_slate", f] for f in ["stat_family", "side", "conf_tier"]],
    *[["conf_game_flag", f] for f in ["stat_family", "side", "width_fine"]],
]
triples = [
    ["conf_tier", "stat_family", "side"],
    ["conf_tier", "stat_family", "width_fine"],
    ["conf_tier", "side", "width_fine"],
    ["conf_tier", "qt_new", "stat_family"],
    ["conf_tier", "market_mix", "side"],
    ["conf_tier", "spread_new", "side"],
    ["conf_tier", "total_new", "side"],
    ["conf_tier", "week_bin", "stat_family"],
    ["market_mix", "stat_family", "side"],
    ["market_mix", "width_fine", "side"],
    ["qt_new", "stat_family", "side"],
    ["qt_new", "stat_family", "width_fine"],
    ["qt_new", "conf_tier", "side"],
    ["spread_new", "stat_family", "side"],
    ["total_new", "stat_family", "side"],
    ["spread_lines_bin", "stat_family", "side"],
    ["kickoff_win", "conf_tier", "stat_family"],
    ["legs_game_new", "stat_family", "side"],
    ["week_bin", "conf_tier", "side"],
    ["early_flag", "stat_family", "side"],
]
quads = [
    ["conf_tier", "stat_family", "side", "width_fine"],
    ["conf_tier", "qt_new", "stat_family", "side"],
    ["market_mix", "stat_family", "side", "width_fine"],
    ["qt_new", "stat_family", "side", "width_fine"],
    ["spread_new", "stat_family", "side", "width_fine"],
]
combos = singles + pairs + triples + quads

rows = []
skipped = 0
undefined = 0
prior_dupes = 0
seen_cells = set()
for combo in combos:
    # dedupe feature combos while preserving order
    feat_key = tuple(sorted(set(combo)))
    cols = list(feat_key)
    groups = d.groupby(cols, dropna=False)
    for key, sub in groups:
        if not isinstance(key, tuple):
            key = (key,)
        if any(str(v) in ("na", "nan", "unknown", "none") for v in key):
            undefined += 1
            continue
        cell = "|".join(f"{c}={v}" for c, v in zip(cols, key))
        if cell in seen_cells:
            continue
        seen_cells.add(cell)
        # exclude exact repeats of prior 033 grid cells (legs_game 5-10 single / with stat_family)
        if "legs_game_new=5-10" in cell and set(cols) <= {"legs_game_new", "stat_family"}:
            prior_dupes += 1
            continue
        if len(sub) < MIN_N:
            skipped += 1
            continue
        rec = {"universe": "kalshi85_95_NCAAF", "family": "R1_submarkets_grid",
               "cell": cell, "depth": len(cols), "rule_features": ",".join(cols),
               "tier": "KEEP" if float(sub["hit"].mean() - sub["price"].mean()) > 0 else "AVOID",
               "_rowhash": hash(tuple(sub.index.to_numpy()))}
        rec.update(base_stats(sub))
        rows.append(rec)

# Named rules: explicit new submarket rules + red-team of earlier lane candidates
NAMED = [
    # new submarket singles/rules
    ("named:nonFBS_both", 'conf_tier=="nonFBS_both"'),
    ("named:FBS_vs_nonFBS", 'conf_tier=="FBS_vs_nonFBS"'),
    ("named:G5_both", 'conf_tier=="G5"'),
    ("named:P4_both", 'conf_tier=="P4"'),
    ("named:P4_vs_G5", 'conf_tier=="P4_vs_G5"'),
    ("named:nonconference", 'conf_game_flag=="no"'),
    ("named:conference_game", 'conf_game_flag=="yes"'),
    ("named:early_season_w1-4", 'week_bin.isin(["w1-2","w3-4"])'),
    ("named:late_season_w9-13", 'week_bin=="w9-13"'),
    ("named:neutral_site", 'neutral_flag=="yes"'),
    ("named:ranked_game", 'ranked_any=="ranked"'),
    ("named:late_night_kickoff", 'kickoff_win=="late_night"'),
    ("named:wide_spread_ge28", 'spread_new.isin(["28-34",">=35"])'),
    ("named:wide_spread_ge35", 'spread_new==">=35"'),
    ("named:high_total_ge66", 'total_new.isin(["66-70",">=71"])'),
    ("named:low_total_le40", 'total_new=="<=40"'),
    ("named:total_only_game", 'market_mix=="Total_only"'),
    ("named:no_ml_quoted", 'has_ml==False'),
    ("named:thin_game_le4", 'legs_game_new.isin(["1-2","3-4"])'),
    ("named:thin_game_le2", 'legs_game_new=="1-2"'),
    ("named:deep_game_ge11", 'legs_game_new.isin(["11-20",">=21"])'),
    ("named:thin_spread_ladder_1", 'spread_lines_bin=="1"'),
    ("named:deep_spread_ladder_ge4", 'spread_lines_bin==">=4"'),
    ("named:early_quote_ge180m", 'quote_minutes_before_start>=180'),
    ("named:early_quote_ge420m", 'quote_minutes_before_start>=420'),
    ("named:very_early_ge120m", 'quote_minutes_before_start>=120'),
    ("named:late_quote_le10m", 'quote_minutes_before_start<=10'),
    ("named:late_quote_le30m", 'quote_minutes_before_start<=30'),
    ("named:early_half_of_slate", 'quote_vs_slate=="early_half"'),
    # hypothesis combinations
    ("named:nonFBS_both|Total", 'conf_tier=="nonFBS_both" and stat_family=="Total"'),
    ("named:nonFBS_both|side=no", 'conf_tier=="nonFBS_both" and side=="no"'),
    ("named:nonFBS_both|SideSpread", 'conf_tier=="nonFBS_both" and stat_family=="Spread"'),
    ("named:nonFBS_both|wide_width>5c", 'conf_tier=="nonFBS_both" and width_fine.isin(["6-10c","11-25c",">25c"])'),
    ("named:nonFBS_both|narrow<=2c", 'conf_tier=="nonFBS_both" and width_fine.isin(["<=1c","2c"])'),
    ("named:nonFBS_both|early>=180m", 'conf_tier=="nonFBS_both" and quote_minutes_before_start>=180'),
    ("named:nonFBS_both|late<=60m", 'conf_tier=="nonFBS_both" and quote_minutes_before_start<=60'),
    ("named:FBS_vs_nonFBS|Total", 'conf_tier=="FBS_vs_nonFBS" and stat_family=="Total"'),
    ("named:FBS_vs_nonFBS|side=no", 'conf_tier=="FBS_vs_nonFBS" and side=="no"'),
    ("named:FBS_vs_nonFBS|spread_ge28", 'conf_tier=="FBS_vs_nonFBS" and spread_new.isin(["28-34",">=35"])'),
    ("named:FBS_vs_nonFBS|narrow<=2c", 'conf_tier=="FBS_vs_nonFBS" and width_fine.isin(["<=1c","2c"])'),
    ("named:FBS_vs_nonFBS|early>=180m", 'conf_tier=="FBS_vs_nonFBS" and quote_minutes_before_start>=180'),
    ("named:G5_both|Total", 'conf_tier=="G5" and stat_family=="Total"'),
    ("named:G5_both|side=no", 'conf_tier=="G5" and side=="no"'),
    ("named:nonconf|early_season", 'conf_game_flag=="no" and week_bin.isin(["w1-2","w3-4"])'),
    ("named:nonconf|Total|early>=180m", 'conf_game_flag=="no" and stat_family=="Total" and quote_minutes_before_start>=180'),
    ("named:nonconf|Total|late<=60m", 'conf_game_flag=="no" and stat_family=="Total" and quote_minutes_before_start<=60'),
    ("named:Total_only|Total", 'market_mix=="Total_only" and stat_family=="Total"'),
    ("named:thin_game_le4|side=no", 'legs_game_new.isin(["1-2","3-4"]) and side=="no"'),
    ("named:thin_spread_ladder_1|Spread", 'spread_lines_bin=="1" and stat_family=="Spread"'),
    ("named:wide_spread_ge28|side=no", 'spread_new.isin(["28-34",">=35"]) and side=="no"'),
    ("named:high_total_ge66|Total", 'total_new.isin(["66-70",">=71"]) and stat_family=="Total"'),
    ("named:low_total_le40|Total", 'total_new=="<=40" and stat_family=="Total"'),
    ("named:early>=180m|narrow<=2c", 'quote_minutes_before_start>=180 and width_fine.isin(["<=1c","2c"])'),
    ("named:early>=180m|side=no", 'quote_minutes_before_start>=180 and side=="no"'),
    ("named:early>=180m|Total", 'quote_minutes_before_start>=180 and stat_family=="Total"'),
    ("named:early>=180m|side=yes", 'quote_minutes_before_start>=180 and side=="yes"'),
    ("named:late_quote<=30m|narrow<=2c", 'quote_minutes_before_start<=30 and width_fine.isin(["<=1c","2c"])'),
    ("named:late_quote<=30m|side=no", 'quote_minutes_before_start<=30 and side=="no"'),
    ("named:late_night_kickoff|Total", 'kickoff_win=="late_night" and stat_family=="Total"'),
    ("named:weeknight_nonP4", 'dow_bin=="other" and conf_tier.isin(["G5","nonFBS_both"])'),
    # RED TEAM of prior 033/034/035 candidates (evaluated, not modified)
    ("redteam_033:spread8-14_side_no", 'game_spread>=8 and game_spread<=14 and side=="no"'),
    ("redteam_033:spread8-14_side_no_narrow<=2c", 'game_spread>=8 and game_spread<=14 and side=="no" and width_fine.isin(["<=1c","2c"])'),
    ("redteam_033:Spread_60m_w<=1c_ask.93-.95",
     'stat_family=="Spread" and quote_minutes_before_start==60 and width_fine=="<=1c" and ask>=0.93'),
    ("redteam_033:narrow<=1c_60m_nonTotal",
     'width_fine=="<=1c" and quote_minutes_before_start==60 and stat_family!="Total"'),
    ("redteam_033:ML_side_yes_60m",
     'stat_family=="ML" and side=="yes" and quote_minutes_before_start==60'),
    ("redteam_033:Total_ask.93-.95_16-45m",
     'stat_family=="Total" and ask>=0.93 and quote_minutes_before_start>15 and quote_minutes_before_start<=45'),
    ("redteam_034:mid>=.94_spread>=7",
     'mid>=0.94 and game_spread>=7'),
    ("redteam_035:width<=2c_side_no_ask>=.95",
     'width_fine.isin(["<=1c","2c"]) and side=="no" and ask>=0.95'),
    ("redteam_035:clean_core_ask>=.95",
     'width_fine.isin(["<=1c","2c"]) and stat_family!="Total" and side!="yes" and not (ask>=0.89 and ask<0.91) and ask>=0.95'),
]
# add helper flag for time_exact_60
d["time_exact_60"] = (pd.to_numeric(d["quote_minutes_before_start"], errors="coerce") == 60)
cols_now = set()
# rebuild single/pair generated cells lookup for dedupe
generated_cells = set(r["cell"] for r in rows)
for nm, expr in NAMED:
    try:
        sub = d.query(expr).copy()
    except Exception as e:
        print("named query error", nm, e)
        continue
    if len(sub) == 0:
        continue
    cell = nm
    if cell in generated_cells:
        continue
    generated_cells.add(cell)
    rec = {"universe": "kalshi85_95_NCAAF", "family": "R1_named",
           "cell": cell, "depth": 2, "rule_features": "named",
           "tier": "KEEP" if float(sub["hit"].mean() - sub["price"].mean()) > 0 else "AVOID",
           "_rowhash": hash(tuple(sub.index.to_numpy()))}
    rec.update(base_stats(sub))
    rows.append(rec)

led = pd.DataFrame(rows).drop_duplicates(subset=["cell"]).reset_index(drop=True)
rows_before_dedupe = len(led)
led = led.drop_duplicates(subset=["_rowhash"]).reset_index(drop=True)
rowset_dupes = rows_before_dedupe - len(led)
led = led.drop(columns=["_rowhash"])
m_new = len(led)
led["q_bh_new"] = bh_q(led["p_cluster"].to_numpy())
led["p_bonf_new"] = np.minimum(1.0, led["p_cluster"].to_numpy() * m_new)

# combined BH with prior NCAAF Kalshi single-leg ledgers (033 prior 336 + 033 R1 804 + 034 R1 436)
prior_ps = []
prior_files = [
    os.path.join(ROOT, "research", "freebuff_runs", "gb200_033_work", "out", "ledger_kalshi85_95_NCAAF.csv"),
    os.path.join(ROOT, "research", "freebuff_runs", "00_FBQ-GB200-033-R1_work", "ledger_new_NCAAF.csv"),
    os.path.join(ROOT, "research", "freebuff_runs", "00_FBQ-GB200-034-R1_ncaaf_B_near_work", "ledger_kalshi_new_034.csv"),
]
prior_counts = {}
for pf in prior_files:
    if os.path.exists(pf):
        pr = pd.read_csv(pf)
        if "p_cluster" in pr.columns:
            pv = pd.to_numeric(pr["p_cluster"], errors="coerce").dropna().to_numpy()
            prior_ps.append(pv)
            prior_counts[os.path.basename(pf)] = int(len(pv))
prior_m = int(sum(len(x) for x in prior_ps))
if prior_ps:
    pp = np.concatenate(prior_ps + [led["p_cluster"].to_numpy()])
    q_all = bh_q(pp)
    led["q_bh_combined"] = q_all[prior_m:]
else:
    led["q_bh_combined"] = led["q_bh_new"]
led["bh_pass_new"] = led["q_bh_new"] <= HOLD_Q
led["bh_pass_combined"] = led["q_bh_combined"] <= HOLD_Q
led["bonf_pass"] = led["p_bonf_new"] <= ALPHA_BONF
led["discovery_pass"] = led["bh_pass_new"] & led["bh_pass_combined"] & led["bonf_pass"] & led["fold_ok"]
# holdout: none in NCAAF extracts
led["holdout_n"] = 0
led["holdout_hit"] = np.nan
led["holdout_price"] = np.nan
led["verdict"] = np.where(led["discovery_pass"], "INCONCLUSIVE_NO_HOLDOUT", "NOT_CONFIRMED")
led = led.sort_values(["p_cluster", "n"], ascending=[True, False]).reset_index(drop=True)
led.to_csv(os.path.join(OUT, "ledger_new_038_NCAAF.csv"), index=False)

print("variants tested:", m_new, "skipped n<MIN_N:", skipped, "undefined cells:", undefined)
print("BH new pass:", int(led["bh_pass_new"].sum()), "BH combined pass:", int(led["bh_pass_combined"].sum()),
      "Bonferroni pass:", int(led["bonf_pass"].sum()),
      "fold_ok:", int(led["fold_ok"].sum()),
      "discovery_pass:", int(led["discovery_pass"].sum()))
print("prior combined m:", prior_counts)

# ---------------------------------------------------------------------------
# Reference submarket calibration tables (descriptive, all groups)
# ---------------------------------------------------------------------------
def slice_stats(sub, name, group_col=None):
    if len(sub) == 0:
        return None
    rec = {"slice": name}
    if group_col:
        rec["group_col"] = group_col
    rec.update(base_stats(sub))
    return rec


refs = [slice_stats(d, "ALL NCAAF kalshi 85-95 ask pregame pre-holdout")]
for col in ["conf_tier", "conf_game_flag", "neutral_flag", "ranked_any", "week_bin",
            "kickoff_win", "spread_new", "total_new", "market_mix", "spread_lines_bin",
            "total_lines_bin", "legs_game_new", "qt_new", "quote_vs_slate", "early_flag",
            "stat_family", "side", "width_fine", "ask_band", "bid_bin", "pos", "fold"]:
    for v, sub in d.groupby(col):
        if str(v) in ("na", "nan", "unknown", "none"):
            continue
        rec = slice_stats(sub, f"{col}={v}", col)
        if rec:
            refs.append(rec)
# submarket x family and submarket x side
for col in ["conf_tier", "market_mix", "qt_new", "spread_new", "total_new"]:
    for fam, sub in d.groupby([col, "stat_family"]):
        if len(sub) >= 50 and str(fam[0]) not in ("na", "nan", "unknown", "none"):
            refs.append(slice_stats(sub, f"{col}={fam[0]}|stat_family={fam[1]}", col))
    for sd, sub in d.groupby([col, "side"]):
        if len(sub) >= 50 and str(sd[0]) not in ("na", "nan", "unknown", "none"):
            refs.append(slice_stats(sub, f"{col}={sd[0]}|side={sd[1]}", col))
refdf = pd.DataFrame(refs)
refdf.to_csv(os.path.join(OUT, "reference_slices_038_NCAAF.csv"), index=False)

# early vs late dedicated comparison table
el_rows = []
for label, expr in [
    ("early>=180m", 'quote_minutes_before_start>=180'),
    ("early>=420m", 'quote_minutes_before_start>=420'),
    ("120-179m", 'quote_minutes_before_start>=120 and quote_minutes_before_start<180'),
    ("61-119m", 'quote_minutes_before_start>60 and quote_minutes_before_start<120'),
    ("46-60m", 'quote_minutes_before_start>45 and quote_minutes_before_start<=60'),
    ("31-45m", 'quote_minutes_before_start>30 and quote_minutes_before_start<=45'),
    ("21-30m", 'quote_minutes_before_start>20 and quote_minutes_before_start<=30'),
    ("<=20m", 'quote_minutes_before_start<=20'),
    ("early>=180m|nonFBS_both", 'quote_minutes_before_start>=180 and conf_tier=="nonFBS_both"'),
    ("late<=60m|nonFBS_both", 'quote_minutes_before_start<=60 and conf_tier=="nonFBS_both"'),
    ("early>=180m|FBS_vs_nonFBS", 'quote_minutes_before_start>=180 and conf_tier=="FBS_vs_nonFBS"'),
    ("late<=60m|FBS_vs_nonFBS", 'quote_minutes_before_start<=60 and conf_tier=="FBS_vs_nonFBS"'),
    ("early>=180m|P4", 'quote_minutes_before_start>=180 and conf_tier=="P4"'),
    ("late<=60m|P4", 'quote_minutes_before_start<=60 and conf_tier=="P4"'),
    ("early>=180m|Total", 'quote_minutes_before_start>=180 and stat_family=="Total"'),
    ("late<=60m|Total", 'quote_minutes_before_start<=60 and stat_family=="Total"'),
    ("early>=180m|Spread", 'quote_minutes_before_start>=180 and stat_family=="Spread"'),
    ("late<=60m|Spread", 'quote_minutes_before_start<=60 and stat_family=="Spread"'),
]:
    sub = d.query(expr)
    if len(sub) == 0:
        continue
    r = {"group": label}
    r.update(base_stats(sub))
    el_rows.append(r)
eldf = pd.DataFrame(el_rows)
eldf.to_csv(os.path.join(OUT, "early_vs_late_038_NCAAF.csv"), index=False)

# red-team table on prior candidates across new submarket cuts
redteam = []
prior_specs = [
    ("PRIOR_033_KEEP_spread8-14_side_no", 'game_spread>=8 and game_spread<=14 and side=="no"'),
    ("PRIOR_033_KEEP_Spread_60m_w<=1c_ask.93-.95",
     'stat_family=="Spread" and quote_minutes_before_start==60 and width_fine=="<=1c" and ask>=0.93'),
    ("PRIOR_033_KEEP_narrow<=1c_60m_nonTotal",
     'width_fine=="<=1c" and quote_minutes_before_start==60 and stat_family!="Total"'),
    ("PRIOR_033_KEEP_ML_side_yes_60m",
     'stat_family=="ML" and side=="yes" and quote_minutes_before_start==60'),
    ("PRIOR_033_KEEP_Total_ask.93-.95_16-45m",
     'stat_family=="Total" and ask>=0.93 and quote_minutes_before_start>15 and quote_minutes_before_start<=45'),
    ("PRIOR_034_best_mid>=.94_spread>=7", 'mid>=0.94 and game_spread>=7'),
    ("PRIOR_035_width<=2c_side_no_ask>=.95", 'width_fine.isin(["<=1c","2c"]) and side=="no" and ask>=0.95'),
    ("PRIOR_035_clean_core_ask>=.95",
     'width_fine.isin(["<=1c","2c"]) and stat_family!="Total" and side!="yes" and not (ask>=0.89 and ask<0.91) and ask>=0.95'),
]
for name, expr in prior_specs:
    full = d.query(expr)
    if len(full) == 0:
        continue
    rec = {"rule": name, "cut": "ALL"}
    rec.update(base_stats(full))
    redteam.append(rec)
    # splits
    cuts = [
        ("nonFBS_both", 'conf_tier=="nonFBS_both"'),
        ("FBS_vs_nonFBS", 'conf_tier=="FBS_vs_nonFBS"'),
        ("P4", 'conf_tier=="P4"'),
        ("G5", 'conf_tier=="G5"'),
        ("conference_game", 'conf_game_flag=="yes"'),
        ("nonconference", 'conf_game_flag=="no"'),
        ("w1-4", 'week_bin.isin(["w1-2","w3-4"])'),
        ("w5-13", 'week_bin.isin(["w5-8","w9-13"])'),
        ("early>=180m", 'quote_minutes_before_start>=180'),
        ("late<=60m", 'quote_minutes_before_start<=60'),
        ("wide_spread>=28", 'spread_new.isin(["28-34",">=35"])'),
        ("width>5c", 'width_fine.isin(["6-10c","11-25c",">25c"])'),
        ("narrow<=2c", 'width_fine.isin(["<=1c","2c"])'),
        ("total_only", 'market_mix=="Total_only"'),
    ]
    for cname, cexpr in cuts:
        sub = full.query(cexpr)
        if len(sub) < 20:
            continue
        r = {"rule": name, "cut": cname}
        r.update(base_stats(sub))
        redteam.append(r)
rtdf = pd.DataFrame(redteam)
rtdf.to_csv(os.path.join(OUT, "redteam_038_NCAAF.csv"), index=False)

# holdout audit
real = pd.read_parquet(os.path.join(BASE, "inputs", "real_distinct_legs.parquet"))
cfb = real[real["sport"] == "cfb"].copy()
rl = []
with open(os.path.join(BASE, "inputs", "real_legs_preholdout.jsonl")) as f:
    for line in f:
        r = json.loads(line)
        if str(r.get("sport", "")).lower() in ("cfb", "ncaaf"):
            rl.append(r)
rl_dates = sorted(set(str(r.get("slate_date") or r.get("date"))[:10] for r in rl))
hold_audit = {
    "kalshi_holdout_rows_ge_2026-12-28": int((k[(k["sport"] == "NCAAF")]["date"].astype(str) >= HOLDOUT_DATE).sum()),
    "real_distinct_cfb_rows": int(len(cfb)),
    "real_distinct_cfb_is_holdout_sum": int(cfb["is_holdout"].sum()) if "is_holdout" in cfb.columns else None,
    "real_distinct_cfb_max_date": str(cfb["placed_date"].max()) if len(cfb) else None,
    "real_legs_preholdout_cfb_rows": int(len(rl)),
    "real_legs_preholdout_cfb_dates": rl_dates,
    "live_states_ncaaf_rows": 0,
}
# verify live_states has no NCAAF
ls_ncaaf = 0
with open(os.path.join(BASE, "inputs", "live_states_preholdout.jsonl")) as f:
    for line in f:
        if '"ncaaf"' in line.lower() or '"cfb"' in line.lower():
            ls_ncaaf += 1
hold_audit["live_states_ncaaf_rows"] = ls_ncaaf

# top candidates summary
def row_brief(r):
    keys = ["cell", "n", "hit", "price", "edge", "edge_mid", "p_cluster", "q_bh_new",
            "p_bonf_new", "fold_edges", "folds_tested", "folds_same_sign", "fold_ok",
            "discovery_pass", "verdict", "games", "dates"]
    out = {}
    for kk in keys:
        if kk in r:
            v = r[kk]
            if isinstance(v, (float, np.floating)):
                v = round(float(v), 6)
            out[kk] = v
    return out


top_keep = led[led["edge"] > 0].sort_values("p_cluster").head(25)
top_avoid = led[led["edge"] < 0].sort_values("p_cluster").head(25)
summary = {
    "study": "GB200-038-R1 NCAAF F_submarkets (refill pass 1)",
    "research_only": True,
    "universe": {
        "kalshi_ncaaf_rows": int(len(d)), "dates": int(d["date"].nunique()),
        "date_min": str(d["date"].min()), "date_max": str(d["date"].max()),
        "games": int(d["game"].nunique()), "clusters": int(d["cluster"].nunique()),
        "holdout_rows": int(len(hold)),
        "player_prop_rows": int(d["player"].notna().sum()),
        "join_tokens": int(len(join)),
        "join_matched_tokens": int(join["game_id"].notna().sum()),
        "join_leg_coverage": round(float(d["match_method"].notna().mean()), 4),
        "join_methods": join["match_method"].value_counts().to_dict(),
        "conf_tier_legs": d["conf_tier"].value_counts().to_dict(),
        "market_mix_legs": d["market_mix"].value_counts().to_dict(),
    },
    "holdout_audit": hold_audit,
    "variants": {
        "tested": int(m_new),
        "skipped_below_MIN_N": int(skipped),
        "undefined_cells": int(undefined),
        "identical_rowset_deduped": int(rowset_dupes),
        "prior_exact_repeats_excluded": int(prior_dupes),
        "bh_pass_new": int(led["bh_pass_new"].sum()),
        "bh_pass_combined": int(led["bh_pass_combined"].sum()),
        "bonferroni_pass": int(led["bonf_pass"].sum()),
        "fold_ok": int(led["fold_ok"].sum()),
        "discovery_pass": int(led["discovery_pass"].sum()),
        "prior_ledgers_combined": prior_counts,
        "prior_m": prior_m,
    },
    "overall": row_brief(pd.Series(base_stats(d))),
    "top_keep_nominal": [row_brief(r) for _, r in top_keep.iterrows()],
    "top_avoid_nominal": [row_brief(r) for _, r in top_avoid.iterrows()],
}
with open(os.path.join(OUT, "summary_038_NCAAF.json"), "w") as f:
    json.dump(summary, f, indent=1, default=str)

print("wrote outputs to", OUT)
print("top keep:")
for _, r in top_keep.head(10).iterrows():
    print(f"  {r['cell']} n={int(r['n'])} hit={r['hit']:.4f} ask={r['price']:.4f} edge={r['edge']*100:+.2f}pp mid_edge={r['edge_mid']*100:+.2f}pp p={r['p_cluster']:.4g} q={r['q_bh_new']:.4g} folds={r['folds_same_sign']}/{r['folds_tested']}")
print("top avoid:")
for _, r in top_avoid.head(10).iterrows():
    print(f"  {r['cell']} n={int(r['n'])} hit={r['hit']:.4f} ask={r['price']:.4f} edge={r['edge']*100:+.2f}pp mid_edge={r['edge_mid']*100:+.2f}pp p={r['p_cluster']:.4g} q={r['q_bh_new']:.4g} folds={r['folds_same_sign']}/{r['folds_tested']}")
