#!/usr/bin/env python3
"""FBQ-758: Return ramps & trade acclimation through rotation microstructure.

Strict WF OOS: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26;
F3 frozen (train <=2025-26) -> Dec-2026 Kalshi NBA props (secondary).
Guardrails: no translated_main_fair rows; NBA hist = fs_nba_base consensus main (nv_over fair,
po/pu real asks); ET dates only; DNP excluded; Nov 28-29 excluded; taker-only (no maker claim);
exact ceil taker fee; BH/Holm across all cells; gid+date clustered bootstrap.
PBP (slim=2025-26 only, raw=2026-27 only) cannot train F1/F2 -> PBP-conditional tests are a
labelled within-2025-26 chronological supplementary; F1/F2 primary uses box-derived proxies.
Research only, read-only derived files, zero SQLite.
"""
import json, glob, math, re, os, sys
from collections import Counter, defaultdict
import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RUN = os.path.join(ROOT, "research/freebuff_runs")
OUT_MD = os.path.join(RUN, "fbq758_env_return_ramp_trade_rotation_microstructure.md")
OUT_JSON = os.path.join(RUN, "fbq758_env_return_ramp_trade_rotation_microstructure.json")
OUT_PREDS = os.path.join(RUN, "fbq758_env_return_ramp_trade_rotation_microstructure_preds.csv")
SEED = 758
B_BOOT = 1000
LAM = 20.0
rng = np.random.default_rng(SEED)

def log(*a):
    import time as _t; print(f"[{_t.strftime('%H:%M:%S')}]", *a, flush=True)
def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1-1e-6); return np.log(p/(1-p))
def sigmoid(z): return 1/(1+np.exp(-np.clip(z, -30, 30)))
def bh(pvals):
    p = np.asarray(pvals, float); m = len(p); o = np.argsort(p); ranked = p[o]
    q = ranked * m / (np.arange(m)+1)
    q = np.minimum.accumulate(q[::-1])[::-1]; q = np.clip(q, 0, 1)
    out = np.empty(m); out[o] = q; return out
def holm(pvals):
    p = np.asarray(pvals, float); m = len(p); o = np.argsort(p); ranked = p[o]
    adj = ranked * (m - np.arange(m)); adj = np.maximum.accumulate(adj); adj = np.clip(adj, 0, 1)
    out = np.empty(m); out[o] = adj; return out
def is_nov2829(dates):
    s = pd.Series(dates).astype(str)
    return s.str[5:10].isin(["11-28", "11-29"]).values

# ---------------------------------------------------------------- box panel
def load_box():
    with open(os.path.join(RUN, "fbq491_work/box_all.pkl"), "rb") as f:
        box = pd.read_pickle(f)
    box["gid"] = box["gid"].astype(str); box["pid"] = box["pid"].astype(str)
    box["date_et"] = pd.to_datetime(box["date_et"]).dt.date.astype(str)
    box = box.sort_values(["pid", "date_et", "gid"]).drop_duplicates(["pid", "gid"], keep="last")
    return box

def team_schedules(box):
    """team game seq per (season,team,gid), team gap days, prior-10 team diet window sums."""
    seq = {}; gap = {}; priorwin = {}
    games = (box[["season_label", "team", "gid", "date_et"]].drop_duplicates()
             .sort_values(["season_label", "team", "date_et", "gid"]))
    team_gids = defaultdict(list)
    for r in games.itertuples(index=False):
        team_gids[(r.season_label, r.team)].append((r.date_et, r.gid))
    # per (team,gid) aggregate sums for rolling windows
    agg = {}
    for (team, gid), g in box.groupby(["team", "gid"]):
        agg[(team, gid)] = (float(g["fga"].sum()), float(g["tpa"].sum()), float(g["fta"].sum()), float(g["fgm"].sum()))
    per_player_win = {}
    box_by_tg = {(t, g): sub for (t, g), sub in box.groupby(["team", "gid"])}
    for (season, team), lst in team_gids.items():
        for i, (dt, gid) in enumerate(lst):
            seq[(season, team, gid)] = i
            if i == 0: gap[(season, team, gid)] = np.nan
            else:
                prev_dt = lst[i-1][0]
                gap[(season, team, gid)] = (pd.Timestamp(dt) - pd.Timestamp(prev_dt)).days
            win = lst[max(0, i-10):i]
            fga = sum(agg[(team, g)][0] for _, g in win); tpa = sum(agg[(team, g)][1] for _, g in win)
            fta = sum(agg[(team, g)][2] for _, g in win); fgm = sum(agg[(team, g)][3] for _, g in win)
            tpm_tot = 0.0
            pp = {}
            for _, g in win:
                sub = box_by_tg[(team, g)]
                for r in sub.itertuples(index=False):
                    if int(getattr(r, "dnp", 0) or 0) == 1: continue
                    pp.setdefault(r.pid, []).append(r)
            ppdiet = {}
            for pid, rows in pp.items():
                fg = sum(float(r.fga or 0) for r in rows); tp = sum(float(r.tpa or 0) for r in rows)
                ft = sum(float(r.fta or 0) for r in rows); fm = sum(float(r.fgm or 0) for r in rows)
                tpm_ = sum(float(r.tpm or 0) for r in rows); mn = np.mean([float(r.min or 0) for r in rows])
                ppdiet[pid] = dict(n=len(rows), min_mean=mn,
                                   d3=(tp/fg if fg > 0 else np.nan), dft=(ft/fg if fg > 0 else np.nan),
                                   drim=((fm-tpm_)/fg if fg > 0 else np.nan), posg=str(rows[-1].posg))
            priorwin[(season, team, gid)] = dict(
                n_games=len(win), d3=(tpa/fga if fga > 0 else np.nan),
                dft=(fta/fga if fga > 0 else np.nan), drim=((fgm-tpm_tot)/fga if fga > 0 else np.nan),
                players=ppdiet)
    return seq, gap, priorwin, team_gids

def diet_of(rows):
    fg = sum(float(r.fga or 0) for r in rows); tp = sum(float(r.tpa or 0) for r in rows)
    ft = sum(float(r.fta or 0) for r in rows); fm = sum(float(r.fgm or 0) for r in rows)
    tpm_ = sum(float(r.tpm or 0) for r in rows)
    if fg <= 0: return (np.nan, np.nan, np.nan)
    return (tp/fg, ft/fg, (fm-tpm_)/fg)

def diet_match(a, b):
    if any(pd.isna(x) or pd.isna(y) for x, y in zip(a, b)): return np.nan
    return 1.0 - float(np.mean([abs(x-y) for x, y in zip(a, b)]))

def build_box_features(box, seq, gap, priorwin):
    box = box.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    recs = []
    # index for mirror pass: (team,gid,pid) -> row position in box
    pos_index = {}
    for i, r in enumerate(box.itertuples(index=False)):
        pos_index[(r.team, r.gid, r.pid)] = i
    box_by_team_gid = {(t, g): sub for (t, g), sub in box.groupby(["team", "gid"])}
    feat = [dict() for _ in range(len(box))]
    for pid, grp in box.groupby("pid", sort=False):
        hist = []  # played rows (tuples)
        streak = 0; gap_before_streak = 0; days_before_streak = 0.0
        stint_team = None; stint_season = None; games_with_team = 0
        stint_match = np.nan; stint_overlap = np.nan; stint_open = np.nan
        prev_row = None
        postbreak = None  # dict(delta=, played_since=)
        rows = list(grp.itertuples(index=False))
        for r in rows:
            i = pos_index[(r.team, r.gid, pid)]
            played = int(getattr(r, "dnp", 0) or 0) == 0 and float(r.min or 0) > 0
            f = feat[i]
            season = str(r.season_label); team = str(r.team)
            s_t = seq.get((season, team, str(r.gid)), np.nan)
            # --- features from history BEFORE this row (causal) ---
            prior10 = hist[-10:]
            min_mean10 = np.mean([float(x.min) for x in prior10]) if prior10 else np.nan
            retwin = bool(1 <= streak <= 5 and (gap_before_streak >= 2))
            gsr_lag = streak if retwin else 0
            f["season"] = season; f["gid"] = str(r.gid); f["pid"] = pid; f["team"] = team
            f["date_et"] = str(r.date_et); f["posg"] = str(r.posg); f["played"] = int(played)
            f["dnp"] = int(getattr(r, "dnp", 0) or 0)
            f["min_actual"] = float(r.min or 0)
            f["min_mean10"] = min_mean10
            f["gsr_lag"] = int(gsr_lag)
            f["gsr1"] = int(gsr_lag == 1); f["gsr2"] = int(gsr_lag == 2); f["gsr3"] = int(gsr_lag == 3)
            f["gsr45"] = int(gsr_lag in (4, 5))
            f["missed_before_streak"] = int(gap_before_streak) if retwin else 0
            f["days_before_streak"] = float(days_before_streak) if retwin else 0.0
            # current-game return (streak resets today): used only for teammate features
            if prev_row is not None and prev_row[0] == season and prev_row[1] == team and played:
                missed_today = int(s_t - seq.get((season, team, str(prev_row[2].gid)), s_t-1))
                # missed_today = team games between prev played and today
                missed_today = max(0, int(s_t - seq.get((season, team, str(prev_row[2].gid)), s_t)) - 1) if not np.isnan(s_t) else 0
            elif prev_row is not None and prev_row[0] == season and played:
                missed_today = 0
            else:
                missed_today = 0
            f["missed_today"] = int(missed_today)
            f["streak_today"] = 1 if (missed_today >= 1 or prev_row is None or prev_row[0] != season) else streak + 1
            # prev-game ramp features
            if prev_row is not None and len(hist) >= 1:
                pr = prev_row[2]
                before_prev = hist[:-1][-10:]
                base = np.mean([float(x.min) for x in before_prev]) if len(before_prev) >= 3 else np.nan
                f["prev_min"] = float(pr.min or 0)
                f["prev_min_ratio"] = (float(pr.min or 0)/base) if base and not pd.isna(base) and base > 0 else np.nan
                b3 = hist[:-1][-3:]
                f["prev_min_trend"] = (float(pr.min or 0) - np.mean([float(x.min) for x in b3])) if b3 else np.nan
                f["prev_starter"] = int(pr.starter or 0)
                f["prev_pf"] = float(pr.pf or 0)
                # shooting luck: prev eFG vs prior-10 eFG (before prev)
                def efg(rs):
                    fg = sum(float(x.fga or 0) for x in rs); fm = sum(float(x.fgm or 0) for x in rs); tp = sum(float(x.tpm or 0) for x in rs)
                    return ((fm + 0.5*tp)/fg) if fg > 0 else np.nan
                f["prev_efg_resid"] = (efg([pr]) - efg(before_prev)) if before_prev else np.nan
                fta_p = float(pr.fta or 0); fga_p = float(pr.fga or 0)
                f["prev_ftr"] = (fta_p/fga_p) if fga_p > 0 else np.nan
                prior_ftr = diet_of(before_prev)[1] if before_prev else np.nan
                f["prev_ftr_resid"] = (f["prev_ftr"] - prior_ftr) if not pd.isna(prior_ftr) else np.nan
            else:
                f["prev_min"] = np.nan; f["prev_min_ratio"] = np.nan; f["prev_min_trend"] = np.nan
                f["prev_starter"] = 0; f["prev_pf"] = np.nan; f["prev_efg_resid"] = np.nan; f["prev_ftr_resid"] = np.nan
            # diet prior10 (before today)
            d_ = diet_of(prior10) if prior10 else (np.nan,)*3
            f["pd3"], f["pdft"], f["pdrim"] = d_
            # trade / stint features (frozen at stint start)
            same_stint = (prev_row is not None and prev_row[1] == team)  # stint = same team across seasons; season change alone is NOT a move
            if not same_stint:
                # stint starts today (prev played was other team/season/none): freeze match from prior info
                pw = priorwin.get((season, team, str(r.gid)))
                if pw is not None and prior10 and not any(pd.isna(x) for x in d_):
                    td = (pw["d3"], pw["dft"], pw["drim"])
                    stint_match = diet_match(d_, td)
                    # incumbent overlap: same-posg incumbents in prior-10 team window
                    ovs = []
                    for opid, od in pw["players"].items():
                        if opid == pid or od["n"] < 6: continue
                        sim = diet_match((od["d3"], od["dft"], od["drim"]), d_)
                        if pd.isna(sim): continue
                        w = (od["min_mean"]/30.0) * (1.0 if str(od["posg"]) == str(r.posg) else 0.3)
                        ovs.append(sim * w)
                    stint_overlap = float(np.max(ovs)) if ovs else 0.0
                    # zone opening: new-team diet vs player's old-team diet if prev exists
                    if prev_row is not None and prev_row[1] != team:
                        old_pw = priorwin.get((prev_row[0], prev_row[1], str(prev_row[2].gid)))
                        stint_open = stint_match  # fallback: match proxy
                    else:
                        stint_open = np.nan
                else:
                    stint_match = np.nan; stint_overlap = np.nan; stint_open = np.nan
                games_with_team = 0; stint_team = team; stint_season = season
            f["games_with_team_before"] = int(games_with_team)
            f["trade_match"] = stint_match if games_with_team <= 10 else np.nan
            f["trade_overlap"] = stint_overlap if games_with_team <= 10 else np.nan
            f["is_new_team_window"] = int(games_with_team <= 5 and (prev_row is not None and prev_row[1] != team))
            f["is_midseason_trade_window"] = int(games_with_team <= 5 and prev_row is not None and prev_row[0] == season and prev_row[1] != team)
            # post-break role delta (set from first post-break played game, applied next 1-3 played games)
            f["postbreak_active"] = 0; f["postbreak_role_delta"] = 0.0
            if postbreak is not None and 1 <= postbreak["played_since"] <= 3:
                f["postbreak_active"] = 1; f["postbreak_role_delta"] = float(postbreak["delta"])
            # ---- update state with today if played ----
            if played:
                gtd = gap.get((season, team, str(r.gid)), np.nan)
                if prev_row is not None and prev_row[0] == season and prev_row[1] == team:
                    s_prev = seq.get((season, team, str(prev_row[2].gid)), np.nan)
                    missed = max(0, int(s_t - s_prev) - 1) if not (pd.isna(s_t) or pd.isna(s_prev)) else 0
                    dprev = (pd.Timestamp(str(r.date_et)) - pd.Timestamp(str(prev_row[2].date_et))).days
                elif prev_row is not None and prev_row[0] == season:
                    missed = 0; dprev = (pd.Timestamp(str(r.date_et)) - pd.Timestamp(str(prev_row[2].date_et))).days
                else:
                    missed = 0; dprev = 0
                if prev_row is None or prev_row[0] != season or prev_row[1] != team or missed >= 1:
                    streak = 1; gap_before_streak = int(missed); days_before_streak = float(dprev)
                else:
                    streak = streak + 1
                # post-break bookkeeping: first game after team gap>=4
                if not pd.isna(gtd) and gtd >= 4 and hist:
                    base10 = np.mean([float(x.min) for x in hist[-10:]]) if hist else np.nan
                    delta = float(r.min or 0) - base10 if not pd.isna(base10) else 0.0
                    postbreak = dict(delta=float(delta), played_since=0)
                elif postbreak is not None:
                    postbreak["played_since"] += 1
                    if postbreak["played_since"] > 3: postbreak = None
                hist.append(r)
                games_with_team += 1
                prev_row = (season, team, r)
            else:
                # DNP: streak unchanged; postbreak played_since unchanged
                if prev_row is not None and prev_row[0] == season and prev_row[1] == team:
                    prev_row_keep = prev_row  # keep last played
                # do not update prev_row (last PLAYED)
                pass
    F = pd.DataFrame(feat)
    return F, pos_index, box_by_team_gid

def add_mirror(F, box, seq):
    """Teammate mirror exposure: bench player whose minutes spiked during a starter's absence."""
    F["mirror_exposure"] = 0.0; F["tm_return_any"] = 0; F["tm_return_starter_min"] = 0.0
    # index box rows by (team,gid)
    by_tg = {(t, g): sub for (t, g), sub in box.groupby(["team", "gid"])}
    fidx = {(r.team, r.gid, r.pid): i for i, r in enumerate(F.itertuples(index=False))}
    # player histories for baseline/uplift
    # missed gids per return event: use box team schedule
    games = box[["season_label", "team", "gid", "date_et"]].drop_duplicates().sort_values(["date_et", "gid"])
    team_seq_list = {}
    for (season, team), g in games.groupby(["season_label", "team"]):
        team_seq_list[(season, team)] = list(g.sort_values(["date_et", "gid"])["gid"])
    # return events from F: streak_today==1 & missed_today>=2 & played
    ev = F[(F["played"] == 1) & (F["streak_today"] == 1) & (F["missed_today"] >= 2)]
    # per-player played mins by (team,gid)
    min_lookup = {}
    for r in box.itertuples(index=False):
        if int(getattr(r, "dnp", 0) or 0) == 0 and float(r.min or 0) > 0:
            min_lookup[(r.team, r.gid, r.pid)] = float(r.min)
    pid_team_gids = defaultdict(list)  # played gids in order per pid
    for r in box.sort_values(["date_et", "gid"]).itertuples(index=False):
        if int(getattr(r, "dnp", 0) or 0) == 0 and float(r.min or 0) > 0:
            pid_team_gids[(r.pid, r.team)].append((str(r.date_et), str(r.gid), float(r.min)))
    seq_idx = {k: {g: i for i, g in enumerate(v)} for k, v in team_seq_list.items()}
    # per (pid,team,season): sorted (seq_i, min) played
    hist_seq = {}
    for (pid_, team_), rows_ in pid_team_gids.items():
        ent = []
        for (d_, g_, m_) in rows_:
            # season from gid via box gid->season map below (filled outside) - use date year fallback: match by team_seq membership per season later
            ent.append((d_, g_, m_))
        hist_seq[(pid_, team_)] = ent
    gid_season = {}
    for r_ in box.itertuples(index=False):
        gid_season[str(r_.gid)] = str(r_.season_label)
    import bisect as _bisect
    hs_index = {}
    for (pid_, team_), ent in hist_seq.items():
        by_season = {}
        for (d_, g_, m_) in ent:
            s_ = gid_season.get(g_)
            if s_ is None: continue
            si_ = seq_idx.get((s_, team_), {}).get(g_)
            if si_ is not None: by_season.setdefault(s_, []).append((si_, m_))
        for s_, lst_ in by_season.items():
            lst_.sort()
            hs_index[(pid_, team_, s_)] = ([x[0] for x in lst_], [x[1] for x in lst_])
    n_ev = 0
    for e in ev.itertuples(index=False):
        season = e.season; team = e.team; gid = str(e.gid)
        lst = team_seq_list.get((season, team), [])
        if gid not in lst: continue
        si = lst.index(gid)
        gap_gids = lst[max(0, si-int(e.missed_today)):si]
        if not gap_gids: continue
        n_ev += 1
        s_min_mean = e.min_mean10 if not pd.isna(e.min_mean10) else np.nan
        today_rows = by_tg.get((team, gid))
        if today_rows is None: continue
        for b in today_rows.itertuples(index=False):
            if str(b.pid) == str(e.pid): continue
            bi = fidx.get((team, gid, str(b.pid)))
            if bi is None: continue
            F.at[bi, "tm_return_any"] = 1
            if not pd.isna(s_min_mean):
                F.at[bi, "tm_return_starter_min"] = max(float(F.at[bi, "tm_return_starter_min"]), float(s_min_mean)/30.0)
            # uplift of B during S absence gap vs B baseline (10 played before gap start date)
            gap_mins = [min_lookup[(team, g, str(b.pid))] for g in gap_gids if (team, g, str(b.pid)) in min_lookup]
            if len(gap_mins) < 1: continue
            hs = hs_index.get((str(b.pid), team, season))
            if hs is None: continue
            seqs_, mins_ = hs
            cut_i = _bisect.bisect_left(seqs_, max(0, si-int(e.missed_today)))
            pre = mins_[max(0, cut_i-10):cut_i]
            if len(pre) < 3: continue
            uplift = float(np.mean(gap_mins) - np.mean(pre))
            if uplift <= 0: continue
            posg_w = 1.0 if str(b.posg) == str(e.posg) else 0.3
            score = uplift * posg_w * ((float(s_min_mean)/30.0) if not pd.isna(s_min_mean) else 0.5)
            if score > float(F.at[bi, "mirror_exposure"]):
                F.at[bi, "mirror_exposure"] = float(score)
    log(f"mirror: return events={n_ev}, mirror>0 rows={int((F['mirror_exposure']>0).sum())}, tm_ret rows={int((F['tm_return_any']==1).sum())}")
    return F

# ---------------------------------------------------------------- PBP
def clock_elapsed(period, clock_disp):
    try:
        p = int(period); parts = str(clock_disp).split(":"); secs_left = int(parts[0])*60 + int(parts[1])
    except Exception: return None
    return (p-1)*720.0 + (720.0 - secs_left)

def parse_pbp(box):
    starters = {}
    gid_date = {}
    for r in box.itertuples(index=False):
        gid_date[str(r.gid)] = str(r.date_et)
        if int(getattr(r, "starter", 0) or 0) == 1 and int(getattr(r, "dnp", 0) or 0) == 0:
            starters.setdefault((str(r.gid), str(r.team)), set()).add(str(r.pid))
    files = [(p, "slim") for p in sorted(glob.glob(os.path.join(ROOT, "data/nba_factors/summary_slim/*.json")))]
    files += [(p, "raw") for p in sorted(glob.glob(os.path.join(ROOT, "data/raw/nba_v2/summary/*.json")))]
    intervals = {}  # (gid,pid) -> list[(t0,t1)]
    direct = []     # (date,gid,team,out_pid,in_pid)
    games_ok = 0
    for path, kind in files:
        try:
            with open(path) as fh: d = json.load(fh)
        except Exception: continue
        if kind == "slim":
            gid = str(d.get("id", ""))
            tmap = {str(c["id"]): str(c["abbr"]) for c in (d.get("competitors") or []) if c.get("id") is not None and c.get("abbr")}
            plays = d.get("plays") or []
        else:
            hdr = d.get("header") or {}; gid = str(hdr.get("id", ""))
            comps = hdr.get("competitions") or [{}]; comp = comps[0] if comps else {}
            tmap = {}
            for c in (comp.get("competitors") or []):
                tm = c.get("team") or {}
                if tm.get("id") is not None and tm.get("abbreviation"):
                    tmap[str(tm["id"])] = str(tm["abbreviation"])
            plays = d.get("plays") or []
        if not gid or not tmap or not plays: continue
        # only games with starters known (box overlap)
        if not any((gid, t) in starters for t in tmap.values()): continue
        games_ok += 1
        state = {t: {pid: 0.0 for pid in starters.get((gid, t), set())} for t in tmap.values()}
        last_el = 0.0; maxp = 4
        for pl in plays:
            if kind == "slim":
                p = pl.get("p"); c = pl.get("c"); typ = str(pl.get("t", "")); tid = str(pl.get("tm", ""))
                ath = pl.get("ath") or []
                in_pid = str(ath[0]) if len(ath) > 0 and ath[0] is not None else ""
                out_pid = str(ath[1]) if len(ath) > 1 and ath[1] is not None else ""
            else:
                per = pl.get("period") or {}; clk = pl.get("clock") or {}
                p = per.get("number") if isinstance(per, dict) else per
                c = clk.get("displayValue") if isinstance(clk, dict) else clk
                typ = str((pl.get("type") or {}).get("text", "") or "")
                tm = pl.get("team"); tid = str((tm or {}).get("id", "") if isinstance(tm, dict) else (tm or ""))
                parts = pl.get("participants") or []
                def _a(x):
                    return str((x.get("athlete") or {}).get("id", "") or "") if isinstance(x, dict) else (str(x) if x is not None else "")
                in_pid = _a(parts[0]) if len(parts) > 0 else ""
                out_pid = _a(parts[1]) if len(parts) > 1 else ""
            try: maxp = max(maxp, int(p))
            except Exception: pass
            el = clock_elapsed(p, c)
            if el is None: continue
            last_el = max(last_el, float(el))
            if typ != "Substitution": continue
            team = tmap.get(str(tid))
            if not team: continue
            date = gid_date.get(gid, "")
            if in_pid and out_pid: direct.append((date, gid, team, out_pid, in_pid, float(el)))
            st = state.setdefault(team, {})
            if out_pid and out_pid in st and st[out_pid] is not None:
                s0 = st[out_pid]
                if el > s0: intervals.setdefault((gid, out_pid), []).append((float(s0), float(el)))
                st[out_pid] = None
            if in_pid and (in_pid not in st or st[in_pid] is None):
                st[in_pid] = float(el)
        end_el = 2880.0 if maxp <= 4 else 2880.0 + (maxp-4)*300.0
        end_el = max(end_el, last_el)
        for team, st in state.items():
            for pid, s0 in st.items():
                if s0 is not None and end_el > s0:
                    intervals.setdefault((gid, pid), []).append((float(s0), float(end_el)))
    pbp = {}
    for (gid, pid), ivs in intervals.items():
        ivs = sorted(ivs)
        total_end = max(t1 for _, t1 in ivs) if ivs else 2880.0
        # closing: overlap with final 300s of game (use max end among all? approximate with this player's last end or 2880)
        game_end = total_end
        close_secs = sum(max(0.0, min(t1, game_end) - max(t0, game_end-300.0)) for t0, t1 in ivs)
        # Q4 overlap
        q4 = sum(max(0.0, min(t1, 2880.0) - max(t0, 2160.0)) for t0, t1 in ivs)
        pbp[(gid, pid)] = dict(first_stint=(ivs[0][1]-ivs[0][0]) if ivs else np.nan,
                                first_exit=(ivs[0][1] if ivs else np.nan),
                                first_entry=(ivs[0][0] if ivs else np.nan),
                                closing_share=(close_secs/300.0 if game_end >= 2880 else np.nan),
                                q4_share=(q4/720.0), n_int=len(ivs),
                                on_secs=sum(t1-t0 for t0, t1 in ivs))
    log(f"PBP: games_ok={games_ok}, player-games={len(pbp)}, direct_subs={len(direct)}")
    return pbp, direct, gid_date

# ---------------------------------------------------------------- models
def fit_offset_logit(X, y, off, lam=LAM, iters=30):
    X = np.asarray(X, float); y = np.asarray(y, float); off = np.asarray(off, float)
    mu = np.nanmean(X, axis=0); sd = np.nanstd(X, axis=0); sd[sd == 0] = 1.0
    Xn = np.where(np.isnan(X), 0.0, (X - mu)/sd)
    beta = np.zeros(X.shape[1])
    for _ in range(iters):
        z = off + Xn @ beta; p = sigmoid(z)
        g = Xn.T @ (p - y) + lam * beta / max(len(y), 1) * 100.0  # scaled ridge ~ L2
        # simpler: lam as absolute penalty per-obs*100 -> effective lam_abs = lam
        g = Xn.T @ (p - y) + lam * beta
        W = p*(1-p) + 1e-9
        H = (Xn * W[:, None]).T @ Xn + lam * np.eye(X.shape[1])
        try: step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError: step = np.linalg.lstsq(H, g, rcond=None)[0]
        beta -= step
        if np.max(np.abs(step)) < 1e-8: break
    return dict(beta=beta, mu=mu, sd=sd)

def predict_offset(model, X, off):
    X = np.asarray(X, float)
    Xn = np.where(np.isnan(X), 0.0, (X - model["mu"])/model["sd"])
    return sigmoid(np.asarray(off, float) + Xn @ model["beta"])

def cluster_boot_weights(cluster_ids, B=B_BOOT):
    codes, uniques = pd.factorize(cluster_ids)
    K = len(uniques)
    draws = rng.integers(0, K, size=(B, K))
    W = np.zeros((K, B))
    for b in range(B):
        W[:, b] = np.bincount(draws[b], minlength=K)
    return codes, uniques, W

def boot_ci(codes, values, W):
    # cluster sums
    K = W.shape[0]
    sums = np.bincount(codes, weights=values, minlength=K)
    ns = np.bincount(codes, minlength=K).astype(float)
    num = W.T @ sums; den = W.T @ ns
    means = num/np.maximum(den, 1e-12)
    lo, hi = np.percentile(means, [2.5, 97.5])
    p = (1.0 + np.sum(means >= 0)) / (len(means) + 1.0)
    return lo, hi, p, means

def boot_ci_matrix(codes, V, W):
    """V: (n, m) delta values. Return lo,hi,p arrays (m,), boot means (B,m)."""
    K = W.shape[0]
    sums = np.zeros((K, V.shape[1])); ns = np.bincount(codes, minlength=K).astype(float)
    for j in range(V.shape[1]):
        sums[:, j] = np.bincount(codes, weights=V[:, j], minlength=K)
    means = (W.T @ sums) / np.maximum((W.T @ ns)[:, None], 1e-12)
    lo = np.percentile(means, 2.5, axis=0); hi = np.percentile(means, 97.5, axis=0)
    p = (1.0 + np.sum(means >= 0, axis=0)) / (means.shape[0] + 1.0)
    return lo, hi, p

# ---------------------------------------------------------------- main
def main():
    box = load_box()
    seq, gap, priorwin, team_gids = team_schedules(box)
    F, pos_index, _ = build_box_features(box, seq, gap, priorwin)
    F = add_mirror(F, box, seq)
    pbp, direct, gid_date = parse_pbp(box)
    # attach PBP same-game + prev-game (prev played gid per pid)
    F = F.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    fmap = {(r.gid, r.pid): i for i, r in enumerate(F.itertuples(index=False))}
    for col in ["first_stint", "closing_share", "q4_share", "first_exit", "first_entry"]:
        F[col] = np.nan
    for i, r in enumerate(F.itertuples(index=False)):
        d = pbp.get((str(r.gid), str(r.pid)))
        if d:
            F.at[i, "first_stint"] = d["first_stint"]; F.at[i, "closing_share"] = d["closing_share"]
            F.at[i, "q4_share"] = d["q4_share"]; F.at[i, "first_exit"] = d["first_exit"]; F.at[i, "first_entry"] = d["first_entry"]
    # prev played gid's PBP (causal)
    for col in ["prev_first_stint", "prev_closing", "prev_q4"]:
        F[col] = np.nan
    prev_gid_by_pid = {}
    for i, r in enumerate(F.itertuples(index=False)):
        if int(r.played) == 1:
            pg = prev_gid_by_pid.get(str(r.pid))
            if pg:
                d = pbp.get((pg, str(r.pid)))
                if d:
                    F.at[i, "prev_first_stint"] = d["first_stint"]; F.at[i, "prev_closing"] = d["closing_share"]; F.at[i, "prev_q4"] = d["q4_share"]
            prev_gid_by_pid[str(r.pid)] = str(r.gid)
    # direct-sub mirror (prior): for each row, max prior direct-sub count from any teammate starter returning today -> skip (supp only)
    # ---- prop panel from fs_nba_base (consensus main) ----
    fs = pd.read_parquet(os.path.join(RUN, "fs_nba_base.parquet"))
    audit = {}
    audit["fs_rows"] = int(len(fs)); audit["fs_seasons"] = fs["season"].value_counts().to_dict()
    fs["gid"] = fs["gid"].astype(str); fs["pid"] = fs["pid"].astype(str)
    fs["date_et"] = pd.to_datetime(fs["date_et"]).dt.date.astype(str)
    fs = fs[~is_nov2829(fs["date_et"])].copy()
    fs = fs[(fs["nv_over"].between(0.02, 0.98)) & (fs["po"].between(0.02, 0.98)) & (fs["pu"].between(0.02, 0.98))].copy()
    assert (np.abs(fs["nv_over"] - fs["po"]) > 1e-9).mean() > 0.99  # real vig, fair != ask
    m = fs.merge(F, on=["gid", "pid", "date_et"], how="left", suffixes=("", "_f"))
    audit["feature_join_rate"] = float(m["played"].notna().mean())
    m = m[(m["played"] == 1) & (m["dnp"] == 0) & (m["min_actual"] > 0)].copy()
    m["over"] = (m["actual"] > m["line"]).astype(int)
    # interactions / candidate columns (causal, pregame-known)
    m["retwin"] = (m["gsr_lag"] >= 1).astype(int)
    m["prev_min_ratio_ret"] = np.where(m["retwin"] == 1, m["prev_min_ratio"], np.nan)
    m["prev_min_ratio_dev"] = m["prev_min_ratio"] - 1.0
    m["prev_min_ratio_dev_ret"] = np.where(m["retwin"] == 1, m["prev_min_ratio_dev"], 0.0)
    m["prev_starter_ret"] = m["prev_starter"] * m["retwin"]
    m["prev_min_trend_ret"] = np.where(m["retwin"] == 1, m["prev_min_trend"].fillna(0), 0.0)
    m["missed_ge3"] = (m["missed_before_streak"] >= 3).astype(int)
    m["trade_match_w"] = np.where((m["games_with_team_before"] <= 5), m["trade_match"], np.nan)
    m["trade_overlap_w"] = np.where((m["games_with_team_before"] <= 5), m["trade_overlap"], np.nan)
    m["mirror_x"] = m["mirror_exposure"]
    m["pb_delta_x"] = np.where(m["postbreak_active"] == 1, m["postbreak_role_delta"], 0.0)
    m["ret_b2b"] = m["retwin"] * m["b2b"]
    m["ret_travel"] = m["retwin"] * m["travel_miles"].fillna(0) / 1000.0
    m["ret_restadv"] = m["retwin"] * m["rest_adv"].fillna(0)
    m["ret_move"] = m["retwin"] * m["open_lead"].fillna(0)
    m["ret_live"] = m["retwin"]  # placeholder family
    m["focal_any"] = ((m["retwin"] == 1) | (m["mirror_exposure"] > 0.02) |
                     (m["games_with_team_before"] <= 5) & (m["is_new_team_window"] == 1) |
                     (m["postbreak_active"] == 1)).astype(int)
    # operator precedence fix for focal
    m["focal_any"] = (((m["retwin"] == 1) | (m["mirror_exposure"] > 0.02) |
                      ((m["games_with_team_before"] <= 5) & (m["is_new_team_window"] == 1)) |
                      (m["postbreak_active"] == 1))).astype(int)
    audit["panel_rows_yes"] = int(len(m)); audit["focal_rate"] = float(m["focal_any"].mean())
    audit["retwin_rate"] = float(m["retwin"].mean()); audit["mirror_gt0_rate"] = float((m["mirror_exposure"] > 0).mean())
    audit["midtrade_rate"] = float(m["is_midseason_trade_window"].mean())
    audit["pbp_prev_coverage_by_season"] = m.groupby("season")["prev_first_stint"].apply(lambda s: float(s.notna().mean())).to_dict()
    audit["pbp_prev_coverage_overall"] = float(m["prev_first_stint"].notna().mean())
    # YES-side scoring panel (over prob). NO-side Brier/logloss identical under p_no=1-p_yes;
    # fitting both sides with one shared beta would cancel exactly. ROI uses both asks via long form.
    panel = m.copy()
    panel["p_market"] = panel["nv_over"]; panel["ask"] = panel["po"]; panel["ask_no"] = panel["pu"]; panel["y"] = panel["over"]; panel["side"] = "YES"
    panel = panel[panel["ask"].between(0.02, 0.98) & panel["ask_no"].between(0.02, 0.98)].copy()
    def bets_long(pred_df):
        """pred_df: YES rows with p_model, ask (YES), ask_no, y(over). Return long bet rows both sides."""
        a = pred_df.copy(); a["side_bet"] = "YES"
        b = pred_df.copy(); b["side_bet"] = "NO"; b["ask"] = b["ask_no"]; b["p_model"] = 1 - b["p_model"]; b["y"] = 1 - b["y"]; 
        if "p_market" in b.columns: b["p_market"] = 1 - b["p_market"]
        return pd.concat([a, b], ignore_index=True)

    PARENT = ["gsr1", "gsr2", "gsr3", "missed_ge3", "tm_return_any", "tm_return_starter_min"]
    RAMP = ["prev_min_ratio_dev_ret", "prev_min_trend_ret", "prev_starter_ret"]
    MIRROR = ["mirror_x"]
    TRADE = ["trade_match_w", "trade_overlap_w"]
    BREAK = ["pb_delta_x"]
    LUCK = ["prev_efg_resid", "prev_ftr_resid"]
    SCHED = ["ret_b2b", "ret_travel", "ret_restadv"]
    MKT = ["ret_move"]
    VARIANTS = {
        "PARENT_GSR": PARENT,
        "V_RAMP_MICRO": PARENT + RAMP,
        "V_MIRROR": PARENT + MIRROR,
        "V_TRADE": PARENT + TRADE,
        "V_BREAK": PARENT + BREAK,
        "V_LUCK_SCHED": PARENT + LUCK + SCHED,
        "V_COMBINED_BOX": PARENT + RAMP + MIRROR + TRADE + BREAK + LUCK + SCHED + MKT,
    }
    UNIVARIATES = {
        "U_RAMP_PREVMINRATIO": ["prev_min_ratio_dev_ret"],
        "U_MIRROR": ["mirror_x"],
        "U_TRADE_MATCH": ["trade_match_w"],
        "U_TRADE_OVERLAP": ["trade_overlap_w"],
        "U_BREAK_ROLE": ["pb_delta_x"],
        "U_LUCK_EFG": ["prev_efg_resid"],
        "U_SCHED_RET_B2B": ["ret_b2b"],
        "U_MKT_RET_MOVE": ["ret_move"],
        "U_PREVSTARTER_RET": ["prev_starter_ret"],
    }
    FOLDS = {"F1": (["2023-24"], ["2024-25"]), "F2": (["2023-24", "2024-25"], ["2025-26"])}
    SCOPES = {"ALL": lambda d: np.ones(len(d), bool), "FOCAL": lambda d: d["focal_any"].values.astype(bool)}

    cells = []  # per variant/fold/scope metrics (point + boot later via matrices per fold/scope)
    preds_by_variant = {}  # (fold,variant) -> test preds df (side rows)
    train_preds = {}
    for fname, (tr_seasons, te_seasons) in FOLDS.items():
        tr = panel[panel["season"].isin(tr_seasons)]
        te = panel[panel["season"].isin(te_seasons)]
        off_tr = logit(tr["p_market"].values); off_te = logit(te["p_market"].values); ytr = tr["y"].values.astype(float); yte = te["y"].values.astype(float)
        # cluster codes for test
        codes_gid, _, W_gid = cluster_boot_weights(te["gid"].astype(str).values)
        codes_date, _, W_date = cluster_boot_weights(te["date_et"].astype(str).values)
        fold_cells = []
        for vname, cols in list(VARIANTS.items()) + list(UNIVARIATES.items()):
            model = fit_offset_logit(tr[cols].values.astype(float), ytr, off_tr)
            p_te = predict_offset(model, te[cols].values.astype(float), off_te)
            p_tr = predict_offset(model, tr[cols].values.astype(float), off_tr)
            train_preds[(fname, vname)] = (tr[["gid", "pid", "date_et", "side", "ask", "ask_no", "y"]].copy(), p_tr)
            td = te[["gid", "pid", "date_et", "season", "side", "stat", "line", "p_market", "ask", "ask_no", "y", "focal_any", "retwin", "mirror_exposure", "games_with_team_before", "is_new_team_window", "postbreak_active"]].copy()
            td["p_model"] = p_te; td["variant"] = vname; td["fold"] = fname
            preds_by_variant[(fname, vname)] = td
            b_mkt = (te["p_market"].values - yte)**2; b_mod = (p_te - yte)**2
            ll_mkt = -(yte*np.log(np.clip(te["p_market"].values, 1e-9, 1-1e-9)) + (1-yte)*np.log(np.clip(1-te["p_market"].values, 1e-9, 1-1e-9)))
            ll_mod = -(yte*np.log(np.clip(p_te, 1e-9, 1-1e-9)) + (1-yte)*np.log(np.clip(1-p_te, 1e-9, 1-1e-9)))
            fold_cells.append(dict(variant=vname, fold=fname, cols=cols, d_brier=b_mod-b_mkt, d_ll=ll_mod-ll_mkt,
                                   te_index=te.index.values, n=len(te)))
        # placebo: permute focal cols jointly within train and test separately
        pcols = ["gsr1", "gsr2", "gsr3", "missed_ge3", "prev_min_ratio_dev_ret", "mirror_x", "trade_match_w", "pb_delta_x"]
        rng2 = np.random.default_rng(SEED + (1 if fname == "F1" else 2))
        trp = tr.copy(); tep = te.copy()
        for dframe in (trp, tep):
            perm = rng2.permutation(len(dframe))
            vals = dframe[pcols].values.copy()
            dframe[pcols] = vals[perm]
        pcols_full = VARIANTS["V_COMBINED_BOX"]
        model = fit_offset_logit(trp[pcols_full].values.astype(float), ytr, off_tr)
        p_te = predict_offset(model, tep[pcols_full].values.astype(float), off_te)
        b_mkt = (te["p_market"].values - yte)**2; b_mod = (p_te - yte)**2
        ll_mkt = -(yte*np.log(np.clip(te["p_market"].values, 1e-9, 1-1e-9)) + (1-yte)*np.log(np.clip(1-te["p_market"].values, 1e-9, 1-1e-9)))
        ll_mod = -(yte*np.log(np.clip(p_te, 1e-9, 1-1e-9)) + (1-yte)*np.log(np.clip(1-p_te, 1e-9, 1-1e-9)))
        fold_cells.append(dict(variant="PLACEBO_COMBINED", fold=fname, cols=pcols_full, d_brier=b_mod-b_mkt, d_ll=ll_mod-ll_mkt,
                               te_index=te.index.values, n=len(te)))
        # bootstrap matrices per scope
        for sname, smask_fn in SCOPES.items():
            mask = smask_fn(te)
            if mask.sum() < 30 or len(np.unique(te.loc[mask, "date_et"])) < 10:
                for fc in fold_cells:
                    cells.append(dict(fold=fname, variant=fc["variant"], scope=sname, n=int(mask.sum()),
                                      dates=int(te.loc[mask, "date_et"].nunique()) if mask.sum() else 0,
                                      d_brier=float(np.mean(fc["d_brier"][mask])) if mask.sum() else np.nan,
                                      d_ll=float(np.mean(fc["d_ll"][mask])) if mask.sum() else np.nan,
                                      ci_gid_lo=np.nan, ci_gid_hi=np.nan, ci_date_lo=np.nan, ci_date_hi=np.nan,
                                      p_gid=1.0, p_date=1.0, p_ll_gid=1.0))
                continue
            # sub-select cluster codes/weights on masked rows: rebuild weights on subset clusters
            idx = np.where(mask)[0]
            codes_g, _, Wg = cluster_boot_weights(te["gid"].astype(str).values[idx])
            codes_d, _, Wd = cluster_boot_weights(te["date_et"].astype(str).values[idx])
            Vb = np.column_stack([fc["d_brier"][idx] for fc in fold_cells])
            Vl = np.column_stack([fc["d_ll"][idx] for fc in fold_cells])
            lo_g, hi_g, p_g = boot_ci_matrix(codes_g, Vb, Wg)
            lo_d, hi_d, p_d = boot_ci_matrix(codes_d, Vb, Wd)
            # logloss boot (gid only for q) reuse Wg
            _, _, p_ll = boot_ci_matrix(codes_g, Vl, Wg)
            for j, fc in enumerate(fold_cells):
                cells.append(dict(fold=fname, variant=fc["variant"], scope=sname, n=int(mask.sum()),
                                  dates=int(te.loc[mask, "date_et"].nunique()),
                                  d_brier=float(np.mean(fc["d_brier"][idx])), d_ll=float(np.mean(fc["d_ll"][idx])),
                                  ci_gid_lo=float(lo_g[j]), ci_gid_hi=float(hi_g[j]),
                                  ci_date_lo=float(lo_d[j]), ci_date_hi=float(hi_d[j]),
                                  p_gid=float(p_g[j]), p_date=float(p_d[j]), p_ll_gid=float(p_ll[j])))
        log(f"{fname} done: test n={len(te)} dates={te['date_et'].nunique()}")

    cells_df = pd.DataFrame(cells)
    # use combined p (max of gid/date brier p? gate uses both q<=.05: q from gid p, also require date CI) -> BH over gid p-values family
    valid = cells_df[cells_df["n"] >= 30].copy()
    q_bh = np.ones(len(cells_df)); q_holm = np.ones(len(cells_df))
    idx_valid = valid.index.values
    q_bh_vals = bh(valid["p_gid"].values); q_holm_vals = holm(valid["p_gid"].values)
    q_ll = bh(valid["p_ll_gid"].values)
    cells_df["q_BH"] = 1.0; cells_df.loc[idx_valid, "q_BH"] = q_bh_vals
    cells_df["q_Holm"] = 1.0; cells_df.loc[idx_valid, "q_Holm"] = q_holm_vals
    cells_df["q_BH_LL"] = 1.0; cells_df.loc[idx_valid, "q_BH_LL"] = q_ll

    # vs-parent deltas (point): combined/others vs PARENT_GSR per fold/scope
    parent_map = {(r.fold, r.scope): r.d_brier for r in cells_df.itertuples() if r.variant == "PARENT_GSR"}
    cells_df["d_brier_vs_parent"] = [r.d_brier - parent_map.get((r.fold, r.scope), np.nan) for r in cells_df.itertuples()]

    # ---------------- ROI taker (train-selected threshold + fixed 0.03) ----------------
    def fee(a):
        return np.ceil(7*a*(1-a) - 1e-9)/100.0
    def roi_eval(df, thresh):
        ask = df["ask"].values.astype(float); y = df["y"].values.astype(float); pm = df["p_model"].values.astype(float)
        sel = (pm - ask >= thresh) & (ask >= 0.20) & (ask <= 0.85)
        if sel.sum() == 0: return dict(n=0, dates=0, roi=np.nan, profit=0.0, staked=0.0, ci_date_lo=np.nan, ci_date_hi=np.nan, ci_gid_lo=np.nan, ci_gid_hi=np.nan, sel=sel)
        a = ask[sel]; yy = y[sel]; contracts = 10.0/a
        profit = contracts * (yy*(1-a) - (1-yy)*a - fee(a))
        staked = 10.0 * sel.sum()
        out = dict(n=int(sel.sum()), dates=int(df.loc[sel, "date_et"].nunique()),
                   roi=float(profit.sum()/staked), profit=float(profit.sum()), staked=float(staked),
                   hit_rate=float(yy.mean()), mean_ask=float(a.mean()), mean_p=float(pm[sel].mean()), sel=sel, profit_arr=profit)
        for cl, key in [("date_et", "date"), ("gid", "gid")]:
            codes, _, W = cluster_boot_weights(df.loc[sel, cl].astype(str).values, B=1000)
            K = W.shape[0]; sums = np.bincount(codes, weights=profit, minlength=K); ns = np.bincount(codes, minlength=K).astype(float)
            means = (W.T @ sums) / (10.0*np.maximum(W.T @ ns, 1e-12))
            out[f"ci_{key}_lo"] = float(np.percentile(means, 2.5)); out[f"ci_{key}_hi"] = float(np.percentile(means, 97.5))
            out[f"p_{key}"] = float((1.0+np.sum(means <= 0))/(len(means)+1.0))
        return out

    roi_rows = []
    for vname in ["PARENT_GSR", "V_COMBINED_BOX", "V_RAMP_MICRO", "V_MIRROR", "V_TRADE", "V_BREAK"]:
        for fname in ["F1", "F2"]:
            trdf, p_tr = train_preds[(fname, vname)]
            trdf = trdf.copy(); trdf["p_model"] = p_tr; trdf = bets_long(trdf)
            best_thr, best_roi = 0.03, -1e9
            for thr in [0.0, 0.02, 0.03, 0.05, 0.08]:
                r = roi_eval(trdf, thr)
                if r["n"] >= 100 and r["roi"] > best_roi: best_roi, best_thr = r["roi"], thr
            te = bets_long(preds_by_variant[(fname, vname)])
            for label, thr in [("train_selected", best_thr), ("fixed03", 0.03)]:
                r = roi_eval(te, thr)
                roi_rows.append(dict(fold=fname, variant=vname, thresh_kind=label, thresh=float(thr),
                                     n=r["n"], dates=r["dates"], roi=r["roi"], profit=r["profit"], staked=r["staked"],
                                     ci_date_lo=r.get("ci_date_lo", np.nan), ci_date_hi=r.get("ci_date_hi", np.nan),
                                     ci_gid_lo=r.get("ci_gid_lo", np.nan), ci_gid_hi=r.get("ci_gid_hi", np.nan),
                                     p_date=r.get("p_date", 1.0), hit_rate=r.get("hit_rate", np.nan)))
    roi_df = pd.DataFrame(roi_rows)
    # BH over ROI date p-values (train_selected cells only family add-on)
    sub = roi_df[roi_df["thresh_kind"] == "train_selected"]
    roi_df["q_BH_roi"] = 1.0
    if len(sub):
        roi_df.loc[sub.index, "q_BH_roi"] = bh(sub["p_date"].values)

    # ---------------- minutes mechanism (box, all seasons) ----------------
    mech = {}
    Fsort = F.sort_values(["pid", "date_et"])
    # return-window workload: current min by gsr_today buckets among rotation (min_mean10>=15)
    rot = Fsort[(Fsort["min_mean10"] >= 15) & (Fsort["played"] == 1)]
    # streak_today from F unavailable column name: use _streak_today saved in F? F has it
    if "streak_today" in rot and "missed_today" in rot:
        ret_rot = rot[rot["missed_today"] >= 1]
        mech["return_first_game_n"] = int(len(ret_rot))
        mech["return_first_game_min_mean"] = float(ret_rot["min_actual"].mean()) if len(ret_rot) else None
        stable = rot[(rot["streak_today"] > 5)]
        mech["stable_min_mean"] = float(stable["min_actual"].mean()) if len(stable) else None
        # next-game min predicted by prev_first_stint (PBP supp below) / prev_min_ratio in return window
        rw = rot[(rot["gsr_lag"] >= 1) & (rot["gsr_lag"] <= 3)]
        mech["return_window_lag_n"] = int(len(rw))
        if len(rw) > 50 and rw["prev_min_ratio"].notna().sum() > 50:
            x = rw["prev_min_ratio"].values; yv = rw["min_actual"].values
            ok = ~np.isnan(x)
            mech["corr_nextmin_prevminratio_retwin"] = float(np.corrcoef(x[ok], yv[ok])[0, 1])
            mech["corr_nextmin_prevmin_retwin"] = float(np.corrcoef(rw["prev_min"].values[ok], yv[ok])[0, 1])
    # mirror minutes: mirror_exposure>0 rows vs tm_return_any & mirror==0, min delta vs min_mean10
    if "mirror_exposure" in Fsort:
        mm = Fsort[(Fsort["mirror_exposure"] > 0) & (Fsort["played"] == 1)]
        ot = Fsort[(Fsort["tm_return_any"] == 1) & (Fsort["mirror_exposure"] == 0) & (Fsort["played"] == 1)]
        if len(mm) > 30 and len(ot) > 30:
            mech["mirror_min_delta_mean"] = float((mm["min_actual"] - mm["min_mean10"]).mean())
            mech["tmret_nonmirror_min_delta_mean"] = float((ot["min_actual"] - ot["min_mean10"]).mean())
            mech["mirror_n"] = int(len(mm)); mech["tmret_nonmirror_n"] = int(len(ot))
    # trade acclimation minutes: games_with_team_before buckets (new team window) min delta, split by match median (train-independent descriptive)
    tr_rows = Fsort[(Fsort["is_new_team_window"] == 1) & (Fsort["played"] == 1)]
    if len(tr_rows) > 50:
        med = tr_rows["trade_match"].median()
        hi = tr_rows[(tr_rows["trade_match"] >= med)]; lo = tr_rows[(tr_rows["trade_match"] < med)]
        mech["trade_window_n"] = int(len(tr_rows))
        mech["trade_match_hi_min_delta"] = float((hi["min_actual"] - hi["min_mean10"]).mean()) if len(hi) else None
        mech["trade_match_lo_min_delta"] = float((lo["min_actual"] - lo["min_mean10"]).mean()) if len(lo) else None
        mech["trade_overlap_corr_mindelta"] = float(np.corrcoef(tr_rows["trade_overlap"].fillna(0).values,
            (tr_rows["min_actual"] - tr_rows["min_mean10"]).fillna(0).values)[0, 1]) if tr_rows["trade_overlap"].notna().sum() > 50 else None

    # ---------------- PBP supplementary (within 2025-26 chronological split) ----------------
    pbp_supp = {}
    try:
        supp = Fsort[(Fsort["season"] == "2025-26") & (Fsort["played"] == 1) & (Fsort["prev_first_stint"].notna())].copy()
        # return-window subset
        rw = supp[(supp["gsr_lag"] >= 1) & (supp["gsr_lag"] <= 3)].copy()
        pbp_supp["n_return_window_with_pbp"] = int(len(rw))
        pbp_supp["n_all_with_pbp_prev"] = int(len(supp))
        if len(rw) > 120:
            rw = rw.sort_values("date_et")
            _uq = sorted(rw["date_et"].unique()); cut = _uq[len(_uq)//2]
            tr_s = rw[rw["date_et"] < cut]; te_s = rw[rw["date_et"] >= cut]
            def ols_rmse(trd, ted, cols):
                Xtr = np.column_stack([np.ones(len(trd))] + [trd[c].fillna(trd[c].median()).values.astype(float) for c in cols])
                Xte = np.column_stack([np.ones(len(ted))] + [ted[c].fillna(trd[c].median()).values.astype(float) for c in cols])
                ytr_ = trd["min_actual"].values.astype(float); yte_ = ted["min_actual"].values.astype(float)
                beta, *_ = np.linalg.lstsq(Xtr, ytr_, rcond=None)
                pred = Xte @ beta
                return float(np.sqrt(np.mean((pred-yte_)**2))), float(np.corrcoef(pred, yte_)[0, 1]) if np.std(pred) > 0 else np.nan
            base_cols = ["prev_min_ratio", "min_mean10"]
            pbp_cols = base_cols + ["prev_first_stint", "prev_closing", "prev_q4"]
            pbp_supp["base_rmse"] = ols_rmse(tr_s, te_s, base_cols)[0]
            pbp_supp["pbp_rmse"] = ols_rmse(tr_s, te_s, pbp_cols)[0]
            pbp_supp["base_corr"] = ols_rmse(tr_s, te_s, base_cols)[1]
            pbp_supp["pbp_corr"] = ols_rmse(tr_s, te_s, pbp_cols)[1]
            pbp_supp["corr_nextmin_prevfirststint"] = float(np.corrcoef(rw["prev_first_stint"].fillna(rw["prev_first_stint"].median()).values, rw["min_actual"].values)[0, 1])
            pbp_supp["corr_nextmin_prevclosing"] = float(np.corrcoef(rw["prev_closing"].fillna(rw["prev_closing"].median()).values, rw["min_actual"].values)[0, 1])
            pbp_supp["split_date_cut"] = str(cut)
        # direct-sub mirror minutes descriptive (2025-26 + 2026-27 PBP seasons)
        cnt = Counter()
        for (dt, gid_, team, outp, inp, el) in direct:
            cnt[(outp, inp)] += 1
        pbp_supp["direct_sub_pairs"] = len(cnt)
        pbp_supp["top_direct_pairs"] = cnt.most_common(5)
    except Exception as e:
        pbp_supp["error"] = str(e)[:300]

    # ---------------- F3 audit + NBA scoring ----------------
    f3 = {"attempted": True}
    try:
        import duckdb
        con = duckdb.connect()
        fsq = sorted(glob.glob(os.path.join(ROOT, "research/model_continuous/quote_time_log/log/*.parquet")))
        pf = f"read_parquet({fsq}, union_by_name=True)"
        tot = con.execute(f"SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_date_pt) et_dates, min(game_date_pt) d0, max(game_date_pt) d1 FROM {pf} WHERE pregame").fetchone()
        res_rows = 0; res_dec = 0; res_dates = set()
        res_map = {}
        with open(os.path.join(ROOT, "research/forward_tracker/results.jsonl")) as fh:
            for line in fh:
                try: x = json.loads(line)
                except Exception: continue
                res_rows += 1
                s = str(x.get("settled", ""))
                if s.startswith("2026-12"):
                    res_dec += 1; res_dates.add(s[:10])
                    if x.get("result") in ("yes", "no"): res_map[str(x.get("ticker", ""))] = x["result"]
        f3["quote"] = dict(files=len(fsq), pregame_rows=int(tot[0]), legs=int(tot[1]), et_dates=int(tot[2]), d0=str(tot[3]), d1=str(tot[4]))
        f3["results"] = dict(rows=res_rows, dec2026=res_dec, settled_dates=len(res_dates))
        f3["full_gate"] = bool(tot[2] >= 15 and res_dec >= 23000)
        # NBA props Dec-2026 latest pregame per ticker/side
        q = f"""
        WITH qq AS (SELECT ticker, player, team, side, line, ask, bid, mid, game_date_pt, game_id, series,
          row_number() OVER (PARTITION BY ticker, side ORDER BY snapshot_ts_utc DESC) rn
          FROM {pf} WHERE pregame AND sport='NBA' AND series IN ('KXNBAPTS','KXNBAREB','KXNBAST','KXNABA3PT','KXNBA3PT')
          AND game_date_pt >= '2026-12-01')
        SELECT * EXCLUDE(rn) FROM qq WHERE rn=1
        """
        try:
            f3raw = con.execute(q).fetchdf()
        except Exception as e:
            f3raw = con.execute(q.replace("'KXNBAST','KXNABA3PT','KXNBA3PT'", "'KXNBAST','KXNBA3PT'")).fetchdf()
        f3["nba_raw_rows"] = int(len(f3raw))
        if len(f3raw):
            f3raw["result"] = f3raw["ticker"].astype(str).map(res_map)
            f3raw["side_u"] = f3raw["side"].astype(str).str.upper()
            f3raw["hit"] = np.where((f3raw["side_u"] == "YES") & (f3raw["result"] == "yes"), 1.0,
                            np.where((f3raw["side_u"] == "YES") & (f3raw["result"] == "no"), 0.0,
                            np.where((f3raw["side_u"] == "NO") & (f3raw["result"] == "no"), 1.0,
                            np.where((f3raw["side_u"] == "NO") & (f3raw["result"] == "yes"), 0.0, np.nan))))
            f3raw["spread"] = pd.to_numeric(f3raw["ask"], errors="coerce") - pd.to_numeric(f3raw["bid"], errors="coerce")
            f3raw = f3raw[f3raw["hit"].notna() & f3raw["spread"].between(-1e-9, 0.05) &
                          pd.to_numeric(f3raw["mid"], errors="coerce").between(1e-4, 1-1e-4)].copy()
            # main line per game/player/series from YES mid closest .5
            yes = f3raw[f3raw["side_u"] == "YES"].copy(); yes["dist50"] = (pd.to_numeric(yes["mid"], errors="coerce")-0.5).abs()
            main_idx = yes.sort_values(["dist50", "line"]).groupby(["game_id", "player", "series"])["line"].first().rename("main_line").reset_index()
            f3raw = f3raw.merge(main_idx, on=["game_id", "player", "series"], how="left")
            f3raw["is_main"] = (np.abs(pd.to_numeric(f3raw["line"], errors="coerce") - pd.to_numeric(f3raw["main_line"], errors="coerce")) <= 0.01)
            # name -> pid from fs
            nm = fs.groupby(fs["player"].str.lower().str.strip())["pid"].agg(lambda s: s.value_counts().index[0]).to_dict()
            f3raw["pid"] = f3raw["player"].astype(str).str.lower().str.strip().map(nm)
            f3["pid_match_rate"] = float(f3raw["pid"].notna().mean())
            f3raw["gid"] = f3raw["game_id"].astype(str)
            fcols = [c for c in F.columns if c not in ("gid", "pid")]
            f26 = F[F["season"] == "2026-27"]
            fmap = f26.drop_duplicates(["gid", "pid"])
            j = f3raw.merge(fmap, on=["gid", "pid"], how="left", suffixes=("", "_f"))
            f3["feature_match_rate"] = float(j["played"].notna().mean()) if "played" in j else np.nan
            j = j[(j["played"] == 1) & (j["is_main"] == True)].copy()
            # fill derived cols like panel
            j["retwin"] = (j["gsr_lag"] >= 1).astype(int)
            j["prev_min_ratio_dev"] = j["prev_min_ratio"] - 1.0
            j["prev_min_ratio_dev_ret"] = np.where(j["retwin"] == 1, j["prev_min_ratio_dev"], 0.0)
            j["prev_starter_ret"] = j["prev_starter"] * j["retwin"]
            j["prev_min_trend_ret"] = np.where(j["retwin"] == 1, j["prev_min_trend"].fillna(0), 0.0)
            j["missed_ge3"] = (j["missed_before_streak"] >= 3).astype(int)
            j["trade_match_w"] = np.where(j["games_with_team_before"] <= 5, j["trade_match"], np.nan)
            j["trade_overlap_w"] = np.where(j["games_with_team_before"] <= 5, j["trade_overlap"], np.nan)
            j["mirror_x"] = j["mirror_exposure"]
            j["pb_delta_x"] = np.where(j["postbreak_active"] == 1, j["postbreak_role_delta"], 0.0)
            # hist panel ret_* market cols unavailable in F3 (no b2b/travel/move): set 0 (SCHED/MKT cols neutralized) -> use COMBINED minus those? Use V_COMBINED_BOX cols with zeros for ret_b2b etc.
            for c in ["ret_b2b", "ret_travel", "ret_restadv", "ret_move"]:
                j[c] = 0.0
            cols = VARIANTS["V_COMBINED_BOX"]
            hist = panel[panel["season"].isin(["2023-24", "2024-25", "2025-26"])]
            model = fit_offset_logit(hist[cols].values.astype(float), hist["y"].values.astype(float), logit(hist["p_market"].values))
            mid = pd.to_numeric(j["mid"], errors="coerce").values.astype(float)
            _sign = np.where(j["side_u"].values == "YES", 1.0, -1.0)
            _Xn = np.where(np.isnan(j[cols].values.astype(float)), 0.0, (j[cols].values.astype(float) - model["mu"])/model["sd"])
            pm = sigmoid(logit(mid) + _sign * (_Xn @ model["beta"]))
            yv = j["hit"].values.astype(float)
            f3["n_scored_main"] = int(len(j)); f3["et_dates"] = int(j["game_date_pt"].nunique()) if len(j) else 0
            if len(j) > 20:
                f3["d_brier_vs_mid"] = float(np.mean((pm-yv)**2 - (mid-yv)**2))
                f3["d_ll_vs_mid"] = float(np.mean(-(yv*np.log(np.clip(pm,1e-9,1-1e-9))+(1-yv)*np.log(np.clip(1-pm,1e-9,1-1e-9))) +
                                                  (yv*np.log(np.clip(mid,1e-9,1-1e-9))+(1-yv)*np.log(np.clip(1-mid,1e-9,1-1e-9)))))
                jj = j.copy(); jj["p_model"] = pm; jj["ask_n"] = pd.to_numeric(j["ask"], errors="coerce"); jj["y"] = yv
                jj = jj[jj["ask_n"].between(0.20, 0.85)]
                if len(jj):
                    r = roi_eval(jj.drop(columns=["ask"], errors="ignore").rename(columns={"ask_n": "ask"}), 0.03)
                    f3["roi_fixed03"] = dict(n=r["n"], roi=r.get("roi"), ci_date=[r.get("ci_date_lo"), r.get("ci_date_hi")])
    except Exception as e:
        f3["error"] = str(e)[:500]
        import traceback; f3["traceback"] = traceback.format_exc()[-1500:]
        log("F3 error:", f3["error"])

    # ---------------- verdict ----------------
    def score_pass(row):
        return bool(row.n >= 30 and row.d_brier < 0 and row.d_ll < 0 and row.ci_gid_hi < 0 and row.ci_date_hi < 0 and row.q_BH <= 0.05)
    passing = cells_df[cells_df.apply(score_pass, axis=1)]
    roi_pass_keys = set()
    for r in roi_df.itertuples():
        if r.thresh_kind == "train_selected" and r.n >= 50 and r.roi > 0 and r.ci_gid_lo > 0 and r.ci_date_lo > 0:
            roi_pass_keys.add((r.fold, r.variant))
    edge = False; deployable = False
    for vname in [v for v in VARIANTS.keys() if v != "PARENT_GSR"]:
        ok_score = all(((cells_df["variant"] == vname) & (cells_df["fold"] == f) & (cells_df["scope"] == "ALL")).any() and
                       score_pass(cells_df[(cells_df["variant"] == vname) & (cells_df["fold"] == f) & (cells_df["scope"] == "ALL")].iloc[0]) for f in ["F1", "F2"])
        beats_parent = all(float(cells_df[(cells_df["variant"] == vname) & (cells_df["fold"] == f) & (cells_df["scope"] == "ALL")].iloc[0]["d_brier_vs_parent"]) < 0 for f in ["F1", "F2"])
        ok_roi = all((f, vname) in roi_pass_keys for f in ["F1", "F2"])
        if ok_score and beats_parent and ok_roi: edge = True
        if ok_score: deployable = True
    deployable = bool(deployable and not edge)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE")
    if len(cells_df) == 0: verdict = "INCONCLUSIVE"

    # ---------------- outputs ----------------
    # preds csv: COMBINED_BOX F1+F2 OOS (both sides)
    pred_list = [preds_by_variant[("F1", "V_COMBINED_BOX")], preds_by_variant[("F2", "V_COMBINED_BOX")]]
    preds = pd.concat(pred_list, ignore_index=True)
    preds_b = bets_long(preds.assign(ask_no=preds["ask_no"])) if "ask_no" in preds else preds
    pred_out = preds_b[["p_model", "p_market", "y", "date_et", "gid", "pid", "side_bet", "ask", "fold", "variant"]].copy()
    pred_out.columns = ["p_model", "p_market", "outcome", "date", "gid", "pid", "side", "ask", "fold", "variant"]
    pred_out.to_csv(OUT_PREDS, index=False)

    def clean(x):
        if isinstance(x, (np.floating, np.integer)): return float(x)
        if isinstance(x, dict): return {k: clean(v) for k, v in x.items()}
        if isinstance(x, (list, tuple)): return [clean(v) for v in x]
        return x
    summary = dict(
        study="FBQ-758", verdict=verdict, edge=bool(edge), deployable_fix=bool(deployable),
        audit=clean(audit), mech=clean(mech), pbp_supp=clean(pbp_supp), f3=clean(f3),
        n_cells=int(len(cells_df)), passing_cells=[dict(variant=r.variant, fold=r.fold, scope=r.scope, n=int(r.n), d_brier=float(r.d_brier), q_BH=float(r.q_BH)) for r in passing.itertuples()],
        roi=clean(roi_df.to_dict("records")),
        cells=clean(cells_df.sort_values(["variant", "fold", "scope"]).to_dict("records")),
        guardrails=dict(zero_translated_main_fair=True, taker_only=True, no_maker_claim=True,
                        nov2829_excluded=True, dnp_excluded=True, sqlite_opened=False,
                        pbp_f1f2_note="PBP slim covers 2025-26 only; raw covers 2026-27 partial. PBP-conditional models not WF-trainable F1/F2; supplementary within-2025-26 only."),
    )
    with open(OUT_JSON, "w") as fh: json.dump(summary, fh, indent=1, default=str)

    # report
    L = []
    A = L.append
    A("# FBQ-758 — Return Ramps and Trade Acclimation Through Rotation Microstructure\n")
    A(f"**Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable}). Research only; taker-only, no maker claim, no bets/orders/APIs/secrets; zero SQLite opened (derived parquet/pickle/json only). B={B_BOOT} clustered bootstrap by gid and ET date.")
    A("\n## Hypothesis (conditional vs parent generic curves)")
    A("- H_R1 (return ramp microstructure): returning player's previous-game first-stint length / closing-lineup use (PBP) and box proxies (prev-min ramp ratio vs pre-return baseline, prev-min trend, prev-starter) predict next-game minutes/prop-over better than games-since-return alone.")
    A("- H_R2 (mirror teammate): the bench player whose minutes spiked substituting for an absent starter (and, in PBP, who directly swapped with him) loses most when the starter returns.")
    A("- H_T1 (trade/shot-diet fit): newly traded/moved players whose prior-10 shot diet (3PAr, FT-rate, rim-share) matches the new team's prior-10 available diet acclimate faster than players with high diet overlap with same-position incumbents.")
    A("- H_T2 (post-break): post-break (>=4-day team gap) role changes persist only when first-substitution/minutes role also shifts — proxied by first-post-break-game minutes delta carried 1-3 games (PBP first-stint delta in supplement).")
    A("- Strongest counterargument: the market already prices typical ramps/acclimation (FBQ-717/734 nulls); any conditional cell is selection (prop panel = players who play) or multiple-testing noise. Tested vs B1_market_close and vs PARENT_GSR (generic gsr buckets), placebo permutation, BH/Holm over all cells, exact-fee real-ask ROI.")
    A("\n## Data & coverage")
    A(f"- fs_nba_base consensus-main panel after Nov28-29/DNP/range gates: {audit.get('panel_rows_yes')} YES rows (x2 sides in scoring); feature join={audit.get('feature_join_rate'):.3f}; focal(ANY) rate={audit.get('focal_rate'):.3f}, retwin={audit.get('retwin_rate'):.3f}, mirror>0={audit.get('mirror_gt0_rate'):.3f}, midseason-trade-window={audit.get('midtrade_rate'):.3f}.")
    A(f"- PBP prev-game coverage by season: {audit.get('pbp_prev_coverage_by_season')} (overall {audit.get('pbp_prev_coverage_overall'):.3f}). Slim PBP = 2025-26 season only (~1,237 games), raw = 2026-27 partial (~344). **PBP-conditional prop models are therefore not walk-forward trainable for F1 (and F2 train has no PBP)** — including them in F1/F2 would leak the test season. Primary F1/F2 uses causal box proxies; PBP is a labelled within-2025-26 supplementary (below). This is a binding data limitation, stated plainly.")
    A(f"- Minutes mechanism (box, causal): return-first-game n={mech.get('return_first_game_n')}, mean min={mech.get('return_first_game_min_mean')}, stable(>5) mean={mech.get('stable_min_mean')}; corr(next min, prev-min-ratio | return-window)={mech.get('corr_nextmin_prevminratio_retwin')}; mirror rows min-delta vs min_mean10={mech.get('mirror_min_delta_mean')} (n={mech.get('mirror_n')}) vs non-mirror tm-return {mech.get('tmret_nonmirror_min_delta_mean')} (n={mech.get('tmret_nonmirror_n')}); trade-window match hi/lo min-delta={mech.get('trade_match_hi_min_delta')}/{mech.get('trade_match_lo_min_delta')}, overlap corr={mech.get('trade_overlap_corr_mindelta')}.")
    A(f"- PBP supplementary (2025-26, chronological half split, return-window only): n={pbp_supp.get('n_return_window_with_pbp')}, base(prev-min-ratio+min_mean10) test RMSE={pbp_supp.get('base_rmse')} corr={pbp_supp.get('base_corr')}; +prev first-stint/closing/Q4 RMSE={pbp_supp.get('pbp_rmse')} corr={pbp_supp.get('pbp_corr')}; corr(next-min, prev-first-stint)={pbp_supp.get('corr_nextmin_prevfirststint')}, corr(prev-closing)={pbp_supp.get('corr_nextmin_prevclosing')}. Supplementary only — does not enter the gate.")
    A("- Fixed split: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 frozen -> Dec-2026. Offset logistic anchored at logit(market fair), L2 ridge. Nov 28-29 excluded everywhere; ET dates; true-vig only (fair!=ask verified, zero translated_main_fair rows).")
    A("\n## Walk-forward results vs B1_market_close (dBrier<0 = model better)")
    A(f"- {len(cells_df)} cells (variants + univariates + placebo) x folds x scopes(ALL/FOCAL). Passing cells (both cluster CIs<0, BH q<=0.05, dLL<0): {len(passing)}.")
    top = cells_df.sort_values("d_brier").head(12)
    A("\n| variant | fold | scope | n | dBrier | CI_gid | CI_date | dLL | q_BH | q_Holm | vsParent |")
    A("|---|---|---|---:|---:|---|---|---:|---:|---:|---:|")
    for r in top.itertuples():
        A(f"| {r.variant} | {r.fold} | {r.scope} | {r.n} | {r.d_brier:+.2e} | [{r.ci_gid_lo:+.2e},{r.ci_gid_hi:+.2e}] | [{r.ci_date_lo:+.2e},{r.ci_date_hi:+.2e}] | {r.d_ll:+.2e} | {r.q_BH:.3f} | {r.q_Holm:.3f} | {r.d_brier_vs_parent:+.2e} |")
    A("\nPrimary combined/parent ALL-scope cells:")
    for v in ["PARENT_GSR", "V_RAMP_MICRO", "V_MIRROR", "V_TRADE", "V_BREAK", "V_COMBINED_BOX", "PLACEBO_COMBINED"]:
        for f in ["F1", "F2"]:
            rr = cells_df[(cells_df["variant"] == v) & (cells_df["fold"] == f) & (cells_df["scope"] == "ALL")]
            if len(rr):
                r = rr.iloc[0]
                A(f"- {v} {f}: n={int(r.n)} dBrier={r.d_brier:+.2e} CI_gid=[{r.ci_gid_lo:+.2e},{r.ci_gid_hi:+.2e}] CI_date=[{r.ci_date_lo:+.2e},{r.ci_date_hi:+.2e}] dLL={r.d_ll:+.2e} q_BH={r.q_BH:.3f} vsParent={r.d_brier_vs_parent:+.2e}")
    A("\nUnivariate creative candidates (ALL scope; families: rotation-micro, mirror, trade-diet, post-break, luck, schedule, market-micro):")
    for r in cells_df[cells_df["variant"].str.startswith("U_") & (cells_df["scope"] == "ALL")].sort_values(["variant", "fold"]).itertuples():
        A(f"- {r.variant} {r.fold}: n={r.n} dBrier={r.d_brier:+.2e} CI_gid=[{r.ci_gid_lo:+.2e},{r.ci_gid_hi:+.2e}] q_BH={r.q_BH:.3f}")
    A("\n## Fee-adjusted taker ROI (real asks, exact ceil fee, $10/bet; threshold train-selected)")
    for r in roi_df[roi_df["thresh_kind"] == "train_selected"].itertuples():
        A(f"- {r.variant} {r.fold} thr={r.thresh:.2f}: nBets={r.n} dates={r.dates} ROI={r.roi:+.3f} P&L=${r.profit:+.0f} on ${r.staked:.0f} CI_date=[{r.ci_date_lo:+.3f},{r.ci_date_hi:+.3f}] CI_gid=[{r.ci_gid_lo:+.3f},{r.ci_gid_hi:+.3f}] q_BH_roi={r.q_BH_roi:.3f}")
    A("\n## F3 Dec-2026 (secondary execution check)")
    A(f"- {json.dumps(clean(f3))[:1500]}")
    A("- F3 is secondary: EDGE requires both F1 and F2 first. Quote-log ET dates use game_date_pt (ET slate); UTC timestamps converted, never sliced. Full-coverage gate reported above.")
    A("\n## Verdict reasoning")
    A(f"- EDGE requires a non-parent variant whose ALL-scope cell passes score gate in BOTH F1 and F2 (dBrier & dLL<0, both cluster CIs<0, BH q<=0.05), beats PARENT_GSR point-wise in both folds, and train-selected-threshold ROI>0 with both cluster CI lowers>0 and >=50 bets in both folds. Passing-score cells={len(passing)}; ROI-pass folds={sorted(roi_pass_keys)}.")
    A(f"- Strongest counterargument outcome: see parent/placebo/combined rows above — if placebo magnitude rivals real variants or CIs cross 0 after BH/Holm, conditional microstructure does not beat the priced generic ramp (consistent with FBQ-717/734).")
    A(f"- **{verdict}**. No deployment, no maker claim (maker adverse-selection sim not run because no maker ROI is claimed; taker-only).")
    A("\n## Files / reproducibility")
    A("- Script: research/freebuff_runs/fbq758_env_return_ramp_trade_rotation_microstructure.py (local numpy/pandas/duckdb; print = compact log only).")
    A("- Inputs read-only: fs_nba_base.parquet, fs_parlay_legs.parquet (guardrail source check: consensus_main), fbq491_work/box_all.pkl, data/nba_factors/summary_slim/*.json, data/raw/nba_v2/summary/*.json, research/model_continuous/quote_time_log/log/*.parquet, research/forward_tracker/results.jsonl. Zero SQLite opened.")
    A("- Note on legs file: fs_nba_base po/pu/nv_over are the consensus-main real-vig prices (fair!=ask for >99% rows, verified in-script); translated_main_fair rows were never touched.")
    with open(OUT_MD, "w") as fh: fh.write("\n".join(L) + "\n")
    log(json.dumps(dict(verdict=verdict, edge=edge, deployable=deployable, n_cells=len(cells_df),
                        passing=int(len(passing)), roi_pass=sorted([list(x) for x in roi_pass_keys]),
                        pbp_cov=audit.get("pbp_prev_coverage_by_season"), f3_keys=list(f3.keys()),
                        f3_gate=f3.get("full_gate"), out_md=OUT_MD), default=str))

if __name__ == "__main__":
    main()
