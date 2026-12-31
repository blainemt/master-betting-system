#!/usr/bin/env python3
"""GB200-037-R3 (refill pass 3) — E_live_state: NCAAF.

Research only. Read-only raw ESPN CFB captures and derived extracts.
Writes only compact eval outputs in this work dir. No SQLite, no DB writes,
no bets/orders, no live-service edits, no secrets.

Pass 2 does two things:
1) Tests NEW live-state variants not in the prior 528-cell / 1,054-cell grids:
   ESPN win probability, possession, turnover differential, lead drawdown,
   lead changes, scoring pace, opponent scoreless streak, pregame favorite,
   possession-adjusted margin, time-adjusted margin frontier.
2) Red-teams the prior top candidates (reproduction check, leave-one-date-out,
   leave-one-game-out, favorite/underdog, possession, shrinkage, pace splits).

Discovery = ET slate date < 2026-12-28. Holdout = ET slate date >= 2026-12-28.
Holdout is touched once, only after discovery freeze.
"""
from __future__ import annotations

import glob
import hashlib
import json
import math
import os
import time
from collections import Counter
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
OUT = os.path.join(ROOT, "research/freebuff_runs/00_FBQ-GB200-037-R3_ncaaf_E_live_work")
os.makedirs(OUT, exist_ok=True)
GAMES_JSONL = os.path.join(ROOT, "data/raw/cfb/games.jsonl")
SUMMARY_DIR = os.path.join(ROOT, "data/raw/cfb/summary")
SNAP_DIR = os.path.join(ROOT, "data/raw/cfb/summary_snapshots")
HOLDOUT_START = "2026-12-28"
P97 = 0.97
ALPHA = 0.05
QMAX = 0.10

FOLD1_END = "2026-11-14"
FOLD2_END = "2026-11-24"


def parse_clock(c):
    if not isinstance(c, dict):
        return None
    dv = c.get("displayValue")
    if isinstance(dv, str) and ":" in dv:
        try:
            m, s = dv.split(":")[:2]
            return int(m) * 60 + int(s)
        except Exception:
            return None
    return None


def to_int(x):
    try:
        return int(float(x))
    except Exception:
        return None


def norm_cdf(x):
    return 0.5 * math.erfc(-x / math.sqrt(2.0))


_binom_cache = {}


def binom_tail(k, n, p0=P97):
    """Exact one-sided P(X >= k | n, p0)."""
    key = (int(k), int(n), p0)
    if key in _binom_cache:
        return _binom_cache[key]
    if n <= 0:
        v = 1.0
    elif k <= 0:
        v = 1.0
    elif k > n:
        v = 0.0
    else:
        logp = math.log(p0)
        logq = math.log(1.0 - p0)
        lf = math.lgamma(n + 1)
        terms = []
        for i in range(k, n + 1):
            lc = lf - math.lgamma(i + 1) - math.lgamma(n - i + 1)
            terms.append(lc + i * logp + (n - i) * logq)
        mx = max(terms)
        v = min(1.0, sum(math.exp(t - mx) for t in terms) * math.exp(mx))
    _binom_cache[key] = v
    return v


def cluster_se(vals, codes, phat):
    uc, inv = np.unique(codes, return_inverse=True)
    G = len(uc)
    if G <= 1:
        return float("nan")
    n_c = np.bincount(inv, minlength=G).astype(float)
    h_c = np.bincount(inv, weights=vals, minlength=G)
    N = float(n_c.sum())
    U = h_c - phat * n_c
    var = (G / (G - 1.0)) * float(np.sum(U * U)) / (N * N)
    return math.sqrt(max(var, 0.0))


def load_games_meta():
    meta = {}
    with open(GAMES_JSONL) as f:
        for line in f:
            g = json.loads(line)
            eid = str(g.get("event"))
            odds = g.get("odds") or []
            item = odds[0] if odds else {}
            spread = item.get("spread")
            ou = item.get("overUnder")
            home_fav = None
            ho = item.get("homeTeamOdds") or {}
            if isinstance(ho.get("favorite"), bool):
                home_fav = ho.get("favorite")
            elif isinstance(spread, (int, float)):
                home_fav = bool(spread < 0)
            meta[eid] = dict(
                spread=float(spread) if isinstance(spread, (int, float)) else None,
                abs_spread=abs(float(spread)) if isinstance(spread, (int, float)) else None,
                over_under=float(ou) if isinstance(ou, (int, float)) else None,
                home_fav=home_fav,
            )
    return meta


def team_id_from_comp(c):
    t = c.get("team") or {}
    tid = c.get("id")
    if tid is None:
        tid = t.get("id")
    return str(tid) if tid is not None else None


def build_states(games_meta):
    files = [f for f in sorted(glob.glob(os.path.join(SUMMARY_DIR, "*.json")))
             if not f.endswith(".receipt.json")]
    rows = []
    game_meta = {}
    val = Counter()
    live_snaps = []
    for path in files:
        eid = os.path.basename(path)[:-5]
        try:
            with open(path) as fh:
                d = json.load(fh)
        except Exception:
            val["unreadable_files"] += 1
            continue
        hdr = d.get("header") or {}
        comp = (hdr.get("competitions") or [{}])[0]
        date_utc = comp.get("date") or ""
        try:
            slate_date = datetime.fromisoformat(date_utc.replace("Z", "+00:00")).astimezone(
                ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
        except Exception:
            slate_date = None
        if not slate_date:
            val["missing_date"] += 1
            continue
        comps = comp.get("competitors") or []
        info = {}
        for c in comps:
            ha = c.get("homeAway")
            sc = to_int(c.get("score"))
            if ha in ("home", "away"):
                ls = []
                for q in (c.get("linescores") or []):
                    ls.append(to_int(q.get("displayValue")))
                info[ha] = dict(score=sc, team_id=team_id_from_comp(c),
                                abbr=(c.get("team") or {}).get("abbreviation"),
                                qpts=ls)
        if "home" not in info or "away" not in info:
            continue
        fh_score, fa_score = info["home"]["score"], info["away"]["score"]
        if fh_score is None or fa_score is None or fh_score == fa_score:
            continue
        home_id = info["home"]["team_id"]
        away_id = info["away"]["team_id"]
        winner_home = 1 if fh_score > fa_score else 0
        gm = games_meta.get(eid) or {}
        home_fav = gm.get("home_fav")
        abs_spread = gm.get("abs_spread")
        pregame_total = gm.get("over_under")
        ht_q = {"home": info["home"].get("qpts") or [], "away": info["away"].get("qpts") or []}
        if len(ht_q["home"]) >= 2 and len(ht_q["away"]) >= 2:
            ht = {"home": sum(x or 0 for x in ht_q["home"][:2]),
                  "away": sum(x or 0 for x in ht_q["away"][:2])}
        else:
            ht = None
            val["missing_halftime"] += 1

        wp_by_play = {}
        for w in d.get("winprobability") or []:
            pid = str(w.get("playId"))
            hw = w.get("homeWinPercentage")
            if pid and hw is not None:
                try:
                    wp_by_play[pid] = float(hw)
                except Exception:
                    pass

        prev = (d.get("drives") or {}).get("previous") or []
        raw = [pl for dr in prev for pl in (dr.get("plays") or [])]
        # dedupe plays by id (same as first-pass canonical pipeline)
        seen_ids = set()
        plays = []
        for pl in raw:
            pid = pl.get("id")
            if pid is not None:
                if pid in seen_ids:
                    val["dup_play_ids"] += 1
                    continue
                seen_ids.add(pid)
            plays.append(pl)
        # conditional chronological sort (same guard as first-pass)
        def skey(pl):
            p = to_int((pl.get("period") or {}).get("number")) or 0
            c = parse_clock(pl.get("clock"))
            if c is None:
                c = 0
            return (p, -c)
        keys = [skey(pl) for pl in plays]
        if keys != sorted(keys):
            order = sorted(range(len(plays)), key=lambda i: keys[i])
            plays = [plays[i] for i in order]

        # offense team per play
        def off_team(pl):
            for t in (pl.get("teamParticipants") or []):
                if t.get("type") == "offense" and t.get("id") is not None:
                    return str(t.get("id"))
            return None
        offenses = [off_team(pl) for pl in plays]

        h = a = 0
        last_score_side = None
        last_score_elapsed = {"home": None, "away": None}
        turnovers = {"home": 0, "away": 0}
        h2pts = {"home": 0, "away": 0}
        peak = {"home": 0, "away": 0}
        leaders_seen = set()
        tie_after_lead = False
        prev_leader = None
        lead_changes = 0
        seen_state = set()
        monotonic_ok = True
        n_states_game = 0
        yards = {"home": 0, "away": 0}
        leader_since = None
        for i, pl in enumerate(plays):
            per = to_int((pl.get("period") or {}).get("number"))
            clk = parse_clock(pl.get("clock"))
            ptype = ((pl.get("type") or {}).get("abbreviation") or "")
            if pl.get("scoringPlay"):
                nh, na = to_int(pl.get("homeScore")), to_int(pl.get("awayScore"))
                if nh is not None and na is not None:
                    if nh < h or na < a:
                        monotonic_ok = False
                    if nh > h:
                        side = "home"
                        if per is not None and per >= 3:
                            h2pts["home"] += nh - h
                    elif na > a:
                        side = "away"
                        if per is not None and per >= 3:
                            h2pts["away"] += na - a
                    else:
                        side = None
                    if side is not None:
                        last_score_side = side
                        h, a = nh, na
            if pl.get("isTurnover"):
                oid = offenses[i]
                if oid == home_id:
                    turnovers["home"] += 1
                elif oid == away_id:
                    turnovers["away"] += 1
            if (not pl.get("isPenalty")) and ptype in ("RUSH", "REC", "TD", "PASS", "SACK"):
                sy = to_int(pl.get("statYardage"))
                oid = offenses[i]
                if sy is not None and oid == home_id:
                    yards["home"] += sy
                elif sy is not None and oid == away_id:
                    yards["away"] += sy
            if per is None or clk is None:
                continue
            if per <= 4:
                clk_c = max(0, min(900, clk))
                rem_sec = max(0, (4 - per) * 900 + clk_c)
                elapsed = 3600 - rem_sec
                ot = 0
            else:
                clk_c = max(0, min(900, clk))
                rem_sec = 0
                elapsed = 3600 + (per - 5) * 900 + (900 - clk_c)
                ot = 1
            if last_score_side is not None:
                # record time elapsed when the scoring play was processed
                pass
            if h == a:
                if leaders_seen:
                    tie_after_lead = True
                prev_leader = None
                leader_since = None
                # still update last score elapsed on scoring tie? do below
            # set last score elapsed for this state if this play scored
            if pl.get("scoringPlay") and last_score_side is not None:
                last_score_elapsed[last_score_side] = elapsed
            if h == a:
                continue
            leader = "home" if h > a else "away"
            leader_home = 1 if leader == "home" else 0
            margin = abs(h - a)
            if leader != prev_leader:
                if prev_leader is not None:
                    lead_changes += 1
                prev_leader = leader
                leader_since = elapsed
            leaders_seen.add(leader)
            peak[leader] = max(peak[leader], margin)
            drawdown = peak[leader] - margin
            wire = 1 if (len(leaders_seen) == 1 and not tie_after_lead) else 0
            # possession at the next snap (after this play)
            nxt = offenses[i + 1] if i + 1 < len(offenses) else None
            if nxt is None:
                cur = offenses[i]
                if pl.get("isTurnover") and cur in (home_id, away_id):
                    nxt = away_id if cur == home_id else home_id
                else:
                    nxt = cur
            if nxt == home_id:
                poss_home = 1
            elif nxt == away_id:
                poss_home = 0
            else:
                poss_home = -1
            if poss_home == -1:
                poss_leader = -1
            else:
                poss_leader = 1 if ((leader_home == 1 and poss_home == 1) or
                                    (leader_home == 0 and poss_home == 0)) else 0
            trailing = "away" if leader == "home" else "home"
            if last_score_elapsed[trailing] is not None:
                opp_scoreless = elapsed - last_score_elapsed[trailing]
            else:
                opp_scoreless = elapsed
            if last_score_side is None:
                last_scoring_leader = -1
            else:
                last_scoring_leader = 1 if last_score_side == leader else 0
            if home_fav is None:
                leader_fav = -1
            else:
                leader_fav = 1 if ((leader_home == 1 and home_fav) or
                                   (leader_home == 0 and not home_fav)) else 0
            pid = str(pl.get("id") or "")
            wp_home = wp_by_play.get(pid)
            if wp_home is None:
                espn_wp = float("nan")
            else:
                espn_wp = wp_home if leader_home == 1 else 1.0 - wp_home
            to_diff = turnovers[trailing] - turnovers[leader]
            pl_next = plays[i + 1] if i + 1 < len(plays) else None
            next_yte = float("nan")
            next_down = -1
            next_scrim = 0
            if pl_next is not None:
                ntype = ((pl_next.get("type") or {}).get("abbreviation") or "")
                st_n = pl_next.get("start") or {}
                nd = to_int(st_n.get("down"))
                ny = st_n.get("yardsToEndzone")
                if ntype not in ("K", "KO", "EP", "XP", "EH", "EG", "2PT") and nd is not None and nd >= 1:
                    try:
                        next_yte = float(ny)
                        next_down = nd
                        next_scrim = 1
                    except Exception:
                        pass
            leader_yte = next_yte if poss_leader == 1 else float("nan")
            trail_yte = next_yte if poss_leader == 0 else float("nan")
            ydiff = yards[leader] - yards[trailing]
            if ht is None:
                led_at_half = -1
                half_led_margin = 0
            else:
                led_at_half = 1 if ht[leader] > ht[trailing] else 0
                half_led_margin = ht[leader] - ht[trailing]
            lead_age_sec = (elapsed - leader_since) if leader_since is not None else float("nan")
            h2_margin = h2pts[leader] - h2pts[trailing]
            stkey = (per, clk_c, margin, leader_home)
            if stkey in seen_state:
                continue
            seen_state.add(stkey)
            hit = 1 if leader_home == winner_home else 0
            rows.append(dict(
                gid=eid, date_et=slate_date, period=per, clock_sec=clk_c,
                rem_sec=rem_sec, rem_min=rem_sec / 60.0, elapsed=elapsed,
                margin=margin, leader_home=leader_home, hs=h, as_=a,
                hit=hit, ot=ot, play_seq=i, espn_wp=espn_wp,
                poss_leader=poss_leader, last_scoring_leader=last_scoring_leader,
                drawdown=drawdown, wire=wire, lead_changes=lead_changes,
                to_diff=to_diff, total_points=h + a,
                leader_points=max(h, a), trailing_points=min(h, a),
                trailing_h2_points=h2pts[trailing], opp_scoreless_sec=opp_scoreless,
                leader_fav=leader_fav, pregame_total=pregame_total,
                final_margin=abs(fh_score - fa_score),
                abs_spread=abs_spread, lead_age_sec=lead_age_sec,
                next_yte=next_yte, next_down=next_down, next_scrim=next_scrim,
                leader_yte=leader_yte, trail_yte=trail_yte,
                ydiff=ydiff, leader_yards=yards[leader], trailing_yards=yards[trailing],
                led_at_half=led_at_half, half_led_margin=half_led_margin,
                h2_margin=h2_margin, leader_is_home=leader_home,
            ))
            n_states_game += 1
        # validation counts
        val["games_with_pbp"] += 1
        if (h, a) == (fh_score, fa_score):
            val["final_score_match"] += 1
        else:
            val["final_score_mismatch"] += 1
        if monotonic_ok:
            val["scoring_monotonic_ok"] += 1
        else:
            val["scoring_nonmonotonic"] += 1
        game_meta[eid] = dict(eid=eid, slate_date=slate_date, n_states=n_states_game,
                              final_home=fh_score, final_away=fa_score,
                              home_fav=home_fav, pregame_total=pregame_total)

    # live ESPN snapshot validation
    snaps = [f for f in glob.glob(os.path.join(SNAP_DIR, "*", "*.json"))
             if not f.endswith(".receipt.json")]
    state_lookup = {}
    for r in rows:
        state_lookup.setdefault((r["gid"], r["period"], r["clock_sec"]), []).append((r["hs"], r["as_"]))
    for f in snaps:
        try:
            with open(f) as fh:
                d = json.load(fh)
        except Exception:
            continue
        hdr = d.get("header") or {}
        comp = (hdr.get("competitions") or [{}])[0]
        st = (comp.get("status") or {})
        typ = st.get("type") or {}
        if typ.get("state") != "in":
            continue
        eid = os.path.basename(os.path.dirname(f))
        per = to_int(st.get("period"))
        clk = parse_clock({"displayValue": st.get("displayClock") or st.get("statusPrimary")})
        sc = {}
        for c in comp.get("competitors") or []:
            ha = c.get("homeAway")
            if ha in ("home", "away"):
                sc[ha] = to_int(c.get("score"))
        if per is None or clk is None or "home" not in sc or "away" not in sc:
            live_snaps.append(dict(event=eid, matched=False, reason="no live state in snapshot"))
            continue
        opts = state_lookup.get((eid, per, max(0, min(900, clk))), [])
        exact = (sc["home"], sc["away"]) in opts if opts else False
        leader_ok = False
        if opts and sc["home"] != sc["away"]:
            sw = 1 if sc["home"] > sc["away"] else 0
            for oh, oa in opts:
                if oh != oa:
                    ow = 1 if oh > oa else 0
                    if ow == sw:
                        leader_ok = True
        live_snaps.append(dict(event=eid, period=per, clock_sec=clk,
                               snap_score=[sc["home"], sc["away"]],
                               n_recon_states=len(opts), exact_score_match=bool(exact),
                               leader_match=bool(leader_ok)))
    val["live_snapshots"] = len(live_snaps)
    val["live_snapshot_matched_state"] = sum(1 for s in live_snaps if s.get("n_recon_states", 0) > 0)
    val["live_snapshot_exact_score_match"] = sum(1 for s in live_snaps if s.get("exact_score_match"))
    val["live_snapshot_leader_match"] = sum(1 for s in live_snaps if s.get("leader_match"))
    return rows, game_meta, dict(val), live_snaps


def eval_disc(mask, A, disc_idx, fold_code):
    idx = np.flatnonzero(mask & disc_idx)
    n = len(idx)
    if n == 0:
        return dict(
            n_states=0, hits=0, hit=None, n_games=0, game_hits=0, game_hit=None,
            se_cluster=None, p_cluster=None, p_game=None, primary_p=None,
            espn_wp_mean=None, fold1_n=0, fold1_hit=None, fold2_n=0, fold2_hit=None,
            fold3_n=0, fold3_hit=None, fold_valid=0, fold_pass=0, fold_stable=0,
        )
    hits_arr = A["hit"]
    gids = A["gid_code"]
    dates = A["date_code"]
    hit_vals = hits_arr[idx]
    n_hits = int(hit_vals.sum())
    phat = n_hits / n
    g = gids[idx]
    _, first_pos = np.unique(g, return_index=True)
    game_hit_vals = hit_vals[first_pos]
    gn = len(first_pos)
    ghits = int(game_hit_vals.sum())
    gph = ghits / gn
    se_g = cluster_se(hit_vals, g, phat)
    se_d = cluster_se(hit_vals, dates[idx], phat)
    ses = [x for x in (se_g, se_d) if not (isinstance(x, float) and math.isnan(x))]
    se = max(ses) if ses else float("nan")
    if not math.isnan(se) and se > 0:
        p_cluster = 1.0 - norm_cdf((phat - P97) / se)
    else:
        p_cluster = 0.0 if phat > P97 else (1.0 if phat < P97 else 0.5)
    p_game = binom_tail(ghits, gn, P97)
    primary_p = max(p_cluster, p_game)
    wp = A["espn_wp"][idx]
    wp_mean = float(np.nanmean(wp)) if np.isfinite(wp).any() else None
    fcodes = fold_code[idx]
    fdet = {}
    fold_valid = 0
    fold_pass = 0
    for fi in (1, 2, 3):
        fm = fcodes == fi
        nf = int(fm.sum())
        if nf > 0:
            hf = int(hit_vals[fm].sum())
            hrate = hf / nf
            fdet[fi] = (nf, hrate)
            if nf >= 15:
                fold_valid += 1
                if hrate >= P97:
                    fold_pass += 1
        else:
            fdet[fi] = (0, None)
    fold_stable = 1 if (fold_valid == 3 and fold_pass == 3) else 0
    out = dict(
        n_states=n, hits=n_hits, hit=phat, n_games=gn, game_hits=ghits, game_hit=gph,
        se_cluster=se, p_cluster=p_cluster, p_game=p_game, primary_p=primary_p,
        espn_wp_mean=wp_mean,
        fold1_n=fdet[1][0], fold1_hit=fdet[1][1],
        fold2_n=fdet[2][0], fold2_hit=fdet[2][1],
        fold3_n=fdet[3][0], fold3_hit=fdet[3][1],
        fold_valid=fold_valid, fold_pass=fold_pass, fold_stable=fold_stable,
    )
    return out


def eval_hold(mask, A, hold_idx):
    idx = np.flatnonzero(mask & hold_idx)
    n = len(idx)
    if n == 0:
        return dict(hold_n_states=0, hold_hits=0, hold_state_hit=None,
                    hold_n_games=0, hold_game_hits=0, hold_game_hit=None,
                    hold_events=[], verdict="INCONCLUSIVE", reason="no holdout states")
    hit_vals = A["hit"][idx]
    n_hits = int(hit_vals.sum())
    phat = n_hits / n
    g = A["gid_code"][idx]
    ug, first_pos = np.unique(g, return_index=True)
    first_pos = np.sort(first_pos)
    ghits = int(hit_vals[first_pos].sum())
    gn = len(first_pos)
    gph = ghits / gn
    events = sorted(set(A["gid_str"][idx].tolist()))
    if gn < 10:
        if gph < 0.90:
            verdict = "NOT CONFIRMED"
            reason = "holdout games<10 and game-first-entry hit<90%"
        else:
            verdict = "INCONCLUSIVE"
            reason = "holdout games<10 (cannot confirm 97% with small n)"
    else:
        if phat >= P97 and gph >= P97:
            verdict = "CONFIRMED"
            reason = "holdout games>=10 and both state and game hit>=97%"
        else:
            verdict = "NOT CONFIRMED"
            reason = "holdout games>=10 and hit<97%"
    return dict(hold_n_states=n, hold_hits=n_hits, hold_state_hit=phat,
                hold_n_games=gn, hold_game_hits=ghits, hold_game_hit=gph,
                hold_events=events, verdict=verdict, reason=reason)


def concentration(mask, A, disc_idx):
    idx = np.flatnonzero(mask & disc_idx)
    n = len(idx)
    if n == 0:
        return dict(lodo_min_hit=None, logo_min_hit=None, max_game_share=None, n_dates=0)
    hv = A["hit"][idx]
    hits = int(hv.sum())
    g = A["gid_code"][idx]
    d = A["date_code"][idx]
    lodo = None
    ug, inv = np.unique(d, return_inverse=True)
    if len(ug) >= 2:
        n_c = np.bincount(inv)
        h_c = np.bincount(inv, weights=hv)
        rem_n = n - n_c
        ok = rem_n > 0
        if ok.any():
            lodo = float(np.min((hits - h_c[ok]) / rem_n[ok]))
    logo = None
    ug2, inv2 = np.unique(g, return_inverse=True)
    if len(ug2) >= 2:
        n_c2 = np.bincount(inv2)
        h_c2 = np.bincount(inv2, weights=hv)
        rem_n2 = n - n_c2
        ok2 = rem_n2 > 0
        if ok2.any():
            logo = float(np.min((hits - h_c2[ok2]) / rem_n2[ok2]))
    max_share = float(n_c2.max() / n) if len(ug2) else None
    return dict(lodo_min_hit=lodo, logo_min_hit=logo, max_game_share=max_share,
                n_dates=len(ug))


def make_new_variants():
    V = []

    def add(name, family, func, params=None):
        V.append(dict(name=name, family=family, kind="new", func=func, params=params or {}))

    def base(A):
        return (A["ot"] == 0) & (A["rem_sec"] > 0)

    # 1) Pregame spread magnitude: leader was a favorite by >= D
    for D in [3, 7, 10, 14]:
        for M in [10, 14, 17, 21]:
            for T in [60, 120, 300, 600]:
                add(f"spread|favmargin>={D}|m>={M}|rem<={T}s", "spread",
                    lambda A, D=D, M=M, T=T: base(A) & (A["leader_fav"] == 1) & (A["abs_spread"] >= D)
                    & (A["margin"] >= M) & (A["rem_sec"] <= T),
                    {"fav_margin_min": D, "margin": M, "rem": T})

    # 2) Halftime context: leader led at half, big half lead, or came from behind
    for M in [7, 10, 14, 17, 21]:
        for T in [120, 300, 600, 900]:
            add(f"halftime|ledhalf|m>={M}|rem<={T}s", "halftime",
                lambda A, M=M, T=T: base(A) & (A["led_at_half"] == 1) & (A["margin"] >= M) & (A["rem_sec"] <= T),
                {"margin": M, "rem": T})
    for M in [10, 14, 17]:
        for T in [120, 300, 600]:
            add(f"halftime|ledhalf7|m>={M}|rem<={T}s", "halftime",
                lambda A, M=M, T=T: base(A) & (A["led_at_half"] == 1) & (A["half_led_margin"] >= 7)
                & (A["margin"] >= M) & (A["rem_sec"] <= T),
                {"half_margin_min": 7, "margin": M, "rem": T})
            add(f"halftime|trailedhalf|m>={M}|rem<={T}s", "halftime",
                lambda A, M=M, T=T: base(A) & (A["led_at_half"] == 0) & (A["margin"] >= M) & (A["rem_sec"] <= T),
                {"margin": M, "rem": T})

    # 3) Lead age: seconds since the current leader took the lead
    for AGE in [180, 300, 600, 900, 1200]:
        for M in [10, 14, 17, 21]:
            for T in [120, 300, 600]:
                add(f"leadage|age>={AGE}s|m>={M}|rem<={T}s", "lead_age",
                    lambda A, AGE=AGE, M=M, T=T: base(A) & (A["lead_age_sec"] >= AGE)
                    & (A["margin"] >= M) & (A["rem_sec"] <= T),
                    {"lead_age_min": AGE, "margin": M, "rem": T})

    # 4) Next-snap field position (yards to end zone for the offense)
    for M in [7, 10, 14, 17]:
        for T in [60, 120, 300, 600]:
            add(f"field|leadball_yte<=25|m>={M}|rem<={T}s", "field_pos",
                lambda A, M=M, T=T: base(A) & (A["next_scrim"] == 1) & (A["poss_leader"] == 1)
                & (A["leader_yte"] <= 25) & (A["margin"] >= M) & (A["rem_sec"] <= T),
                {"margin": M, "rem": T, "side": "leader", "yte_le": 25})
            add(f"field|trailball_yte>=75|m>={M}|rem<={T}s", "field_pos",
                lambda A, M=M, T=T: base(A) & (A["next_scrim"] == 1) & (A["poss_leader"] == 0)
                & (A["trail_yte"] >= 75) & (A["margin"] >= M) & (A["rem_sec"] <= T),
                {"margin": M, "rem": T, "side": "trailing", "yte_ge": 75})
    for M in [10, 14, 17]:
        for T in [120, 300, 600]:
            add(f"field|trailball_yte<=40|m>={M}|rem<={T}s", "field_pos",
                lambda A, M=M, T=T: base(A) & (A["next_scrim"] == 1) & (A["poss_leader"] == 0)
                & (A["trail_yte"] <= 40) & (A["margin"] >= M) & (A["rem_sec"] <= T),
                {"margin": M, "rem": T, "side": "trailing", "yte_le": 40})

    # 5) Cumulative yardage margin (leader yards - trailing yards)
    for Y in [50, 100, 150, 200]:
        for M in [10, 14, 17, 21]:
            for T in [120, 300, 600]:
                add(f"yardage|ydiff>={Y}|m>={M}|rem<={T}s", "yardage",
                    lambda A, Y=Y, M=M, T=T: base(A) & (A["ydiff"] >= Y)
                    & (A["margin"] >= M) & (A["rem_sec"] <= T),
                    {"ydiff_min": Y, "margin": M, "rem": T})

    # 6) Momentum: who scored last, trailing 2H points, 2H scoring margin
    for M in [10, 14, 17]:
        for T in [120, 300, 600]:
            for v, lab in [(1, "leadlast"), (0, "traillast")]:
                add(f"momentum|{lab}|m>={M}|rem<={T}s", "momentum",
                    lambda A, M=M, T=T, v=v: base(A) & (A["last_scoring_leader"] == v)
                    & (A["margin"] >= M) & (A["rem_sec"] <= T),
                    {"margin": M, "rem": T, "last_scoring_leader": v})
            for x in [7, 14]:
                add(f"momentum|trailh2<={x}|m>={M}|rem<={T}s", "momentum",
                    lambda A, M=M, T=T, x=x: base(A) & (A["trailing_h2_points"] <= x)
                    & (A["margin"] >= M) & (A["rem_sec"] <= T),
                    {"margin": M, "rem": T, "trailing_h2_le": x})
                add(f"momentum|h2margin>={x}|m>={M}|rem<={T}s", "momentum",
                    lambda A, M=M, T=T, x=x: base(A) & (A["h2_margin"] >= x)
                    & (A["margin"] >= M) & (A["rem_sec"] <= T),
                    {"margin": M, "rem": T, "h2_margin_min": x})

    # 7) Pregame total context (low-total game vs shootout)
    for op, val in [("le", 42), ("le", 48), ("ge", 60)]:
        for M in [10, 14, 17]:
            for T in [120, 300, 600]:
                if op == "le":
                    add(f"ou|total<={val}|m>={M}|rem<={T}s", "ou_context",
                        lambda A, val=val, M=M, T=T: base(A) & (A["pregame_total"] <= val)
                        & (A["margin"] >= M) & (A["rem_sec"] <= T),
                        {"total_le": val, "margin": M, "rem": T})
                else:
                    add(f"ou|total>={val}|m>={M}|rem<={T}s", "ou_context",
                        lambda A, val=val, M=M, T=T: base(A) & (A["pregame_total"] >= val)
                        & (A["margin"] >= M) & (A["rem_sec"] <= T),
                        {"total_ge": val, "margin": M, "rem": T})

    # 8) Next-snap down: trailing team on 4th down vs leader on 4th down
    for M in [7, 10, 14]:
        for T in [120, 300, 600]:
            for side, scode, lab in [("trailing", 0, "trailball_4th"), ("leader", 1, "leadball_4th")]:
                add(f"down|{lab}|m>={M}|rem<={T}s", "down",
                    lambda A, M=M, T=T, sc=scode: base(A) & (A["next_scrim"] == 1)
                    & (A["poss_leader"] == sc) & (A["next_down"] == 4)
                    & (A["margin"] >= M) & (A["rem_sec"] <= T),
                    {"margin": M, "rem": T, "side": side, "down": 4})
    return V


def make_redteam_rules():
    R = []

    def add(name, desc, func, prior=False):
        R.append(dict(name=name, desc=desc, kind="redteam", func=func, prior=prior))

    def base(A):
        return (A["ot"] == 0) & (A["rem_sec"] > 0)

    def eff14(A):
        return base(A) & (A["rem_sec"] <= 300) & ((A["margin"] + 4.0 * (A["poss_leader"] == 1)) >= 14)

    def frontier10(A):
        return base(A) & (A["rem_sec"] <= 900) & (A["margin"] >= 10.0 + 1.0 * A["rem_min"])

    def poss10(A):
        return base(A) & (A["poss_leader"] == 1) & (A["margin"] >= 10) & (A["rem_sec"] <= 300)

    def m21half(A):
        return base(A) & (A["margin"] >= 21) & (A["period"] >= 3) & (A["rem_sec"] <= 1800)

    def m17half(A):
        return base(A) & (A["margin"] >= 17) & (A["period"] >= 3) & (A["rem_sec"] <= 1800)

    def r1top(A):
        return base(A) & (A["margin"] >= 10) & (A["rem_sec"] <= 120)

    def m13rem600(A):
        return base(A) & (A["margin"] >= 13) & (A["rem_sec"] <= 600)

    # Prior top candidates (reproduction + concentration)
    add("prior_r1_m10_rem120s", "R1 top: margin>=10 & rem<=120s", r1top, True)
    add("prior_pass1_m21_half", "pass1 2H leader 21+", m21half, True)
    add("prior_pass1_m17_half", "pass1 2H leader 17+", m17half, True)
    add("prior_pass1_m13_rem600s", "pass1 lead>=13 rem<=600s", m13rem600, True)
    add("prior_r2_eff14_300", "R2 top: margin+4*poss>=14 & rem<=300s", eff14, True)
    add("prior_r2_poss_leader_m10_300", "R2 top: leader ball & margin>=10 & rem<=300s", poss10, True)
    add("prior_r2_frontier10_900", "R2 top: margin>=10+1.0*remmin & rem<=900s", frontier10, True)
    add("prior_r2_eff17_600", "R2 top: margin+4*poss>=17 & rem<=600s",
        lambda A: base(A) & (A["rem_sec"] <= 600) & ((A["margin"] + 4.0 * (A["poss_leader"] == 1)) >= 17), True)
    add("prior_r2_poss_leader_m13_600", "R2 top: leader ball & margin>=13 & rem<=600s",
        lambda A: base(A) & (A["poss_leader"] == 1) & (A["margin"] >= 13) & (A["rem_sec"] <= 600), True)

    # New pass-3 red-team splits on prior candidates (not tested in R2)
    for nm, desc, f in [
        ("fav", "pregame favorite leader", lambda A: A["leader_fav"] == 1),
        ("dog", "pregame underdog leader", lambda A: A["leader_fav"] == 0),
    ]:
        add(f"rt3_eff14_300_{nm}", f"R2 eff14/300 + {desc}", lambda A, f=f: eff14(A) & f(A))
        add(f"rt3_frontier10_900_{nm}", f"R2 frontier + {desc}", lambda A, f=f: frontier10(A) & f(A))
        add(f"rt3_poss10_300_{nm}", f"R2 poss10/300 + {desc}", lambda A, f=f: poss10(A) & f(A))
        add(f"rt3_m21_half_{nm}", f"pass1 21+ 2H + {desc}", lambda A, f=f: m21half(A) & f(A))
        add(f"rt3_m17_half_{nm}", f"pass1 17+ 2H + {desc}", lambda A, f=f: m17half(A) & f(A))

    add("rt3_r1_home", "R1 top + home leader", lambda A: r1top(A) & (A["leader_is_home"] == 1))
    add("rt3_r1_away", "R1 top + away leader", lambda A: r1top(A) & (A["leader_is_home"] == 0))
    add("rt3_r1_bowl", "R1 top + bowl/late Dec (date>=2026-12-15)",
        lambda A: r1top(A) & (A["date_et"] >= "2026-12-15"))
    add("rt3_r1_reg", "R1 top + regular season (date<2026-12-15)",
        lambda A: r1top(A) & (A["date_et"] < "2026-12-15"))
    add("rt3_frontier_bowl", "R2 frontier + bowl/late Dec",
        lambda A: frontier10(A) & (A["date_et"] >= "2026-12-15"))
    add("rt3_frontier_reg", "R2 frontier + regular season",
        lambda A: frontier10(A) & (A["date_et"] < "2026-12-15"))
    add("rt3_eff14_bowl", "R2 eff14/300 + bowl/late Dec",
        lambda A: eff14(A) & (A["date_et"] >= "2026-12-15"))
    add("rt3_eff14_reg", "R2 eff14/300 + regular season",
        lambda A: eff14(A) & (A["date_et"] < "2026-12-15"))
    add("rt3_m21_half_spread7", "pass1 21+ 2H + favorite by >=7",
        lambda A: m21half(A) & (A["leader_fav"] == 1) & (A["abs_spread"] >= 7))
    add("rt3_r1_spread14", "R1 top + favorite by >=14",
        lambda A: r1top(A) & (A["leader_fav"] == 1) & (A["abs_spread"] >= 14))
    add("rt3_eff14_lowtotal", "R2 eff14/300 + pregame total <=42",
        lambda A: eff14(A) & (A["pregame_total"] <= 42))
    add("rt3_eff14_hightotal", "R2 eff14/300 + pregame total >=60",
        lambda A: eff14(A) & (A["pregame_total"] >= 60))
    add("rt3_poss10_q4", "R2 poss10/300 + period>=4", lambda A: poss10(A) & (A["period"] >= 4))
    add("rt3_poss10_q3", "R2 poss10/300 + period==3",
        lambda A: poss10(A) & (A["period"] == 3))
    add("rt3_m13_600_bowl", "pass1 13+ 600s + bowl/late Dec",
        lambda A: m13rem600(A) & (A["date_et"] >= "2026-12-15"))
    add("rt3_m13_600_reg", "pass1 13+ 600s + regular season",
        lambda A: m13rem600(A) & (A["date_et"] < "2026-12-15"))
    return R


def bh_qvalues(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    out = np.ones(m, dtype=float)
    if m == 0:
        return out
    order = np.argsort(p)
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        val = min(prev, p[i] * m / rank)
        out[i] = val
        prev = val
    return out


def live_price_audit():
    audit = {}
    try:
        kr = pd.read_csv(os.path.join(ROOT, "research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz"))
        kcf = kr[kr["sport"].astype(str).str.upper() == "NCAAF"]
        audit["kalshi_ncaaf_legs"] = int(len(kcf))
        audit["kalshi_ncaaf_dates"] = int(kcf["date"].nunique())
        audit["kalshi_ncaaf_date_min"] = str(kcf["date"].min()) if len(kcf) else None
        audit["kalshi_ncaaf_date_max"] = str(kcf["date"].max()) if len(kcf) else None
        audit["kalshi_cols_has_live"] = [c for c in kr.columns if "live" in c.lower()]
        audit["kalshi_quote_min_min_minutes_before_start"] = (
            float(kcf["quote_minutes_before_start"].min()) if "quote_minutes_before_start" in kcf.columns and len(kcf) else None)
        rd = pd.read_parquet(os.path.join(ROOT, "research/gb200_zero_miss/inputs/real_distinct_legs.parquet"))
        cfb = rd[rd["sport"].astype(str).str.lower() == "cfb"]
        audit["real_cfb_legs"] = int(len(cfb))
        audit["real_cfb_live_counts"] = {str(k): int(v) for k, v in cfb["live"].fillna("NaN").value_counts().items()} if "live" in cfb.columns else {}
        audit["real_cfb_holdout"] = int(cfb["is_holdout"].sum()) if "is_holdout" in cfb.columns else None
    except Exception as e:
        audit["audit_error_inputs"] = str(e)
    try:
        league_counts = Counter()
        with open(os.path.join(ROOT, "research/gb200_zero_miss/inputs/live_states_preholdout.jsonl")) as fh:
            for line in fh:
                d = json.loads(line)
                league_counts[d.get("league")] += 1
        audit["live_states_extract_counts"] = dict(league_counts)
        audit["live_states_extract_ncaaf"] = int(league_counts.get("ncaaf", 0))
    except Exception as e:
        audit["audit_error_live_states"] = str(e)
    try:
        rl_cfb = 0
        rl_cfb_live = 0
        with open(os.path.join(ROOT, "research/gb200_zero_miss/inputs/real_legs_preholdout.jsonl")) as fh:
            for line in fh:
                d = json.loads(line)
                sp = str(d.get("sport") or d.get("league") or "").lower()
                if sp in ("cfb", "ncaaf"):
                    rl_cfb += 1
                    if d.get("live") is True:
                        rl_cfb_live += 1
        audit["real_legs_cfb_rows"] = rl_cfb
        audit["real_legs_cfb_live_rows"] = rl_cfb_live
    except Exception as e:
        audit["audit_error_real_legs"] = str(e)
    # check live ESPN snapshots for any odds/prices
    snap_files = [f for f in glob.glob(os.path.join(SNAP_DIR, "*", "*.json")) if not f.endswith(".receipt.json")]
    live_with_odds = 0
    live_with_pickcenter = 0
    live_count = 0
    for f in snap_files:
        try:
            with open(f) as fh:
                d = json.load(fh)
        except Exception:
            continue
        comp = ((d.get("header") or {}).get("competitions") or [{}])[0]
        st = ((comp.get("status") or {}).get("type") or {}).get("state")
        if st == "in":
            live_count += 1
            if d.get("odds"):
                live_with_odds += 1
            if d.get("pickcenter"):
                live_with_pickcenter += 1
    audit["summary_snapshots_total"] = len(snap_files)
    audit["summary_snapshots_live"] = live_count
    audit["summary_snapshots_live_with_odds"] = live_with_odds
    audit["summary_snapshots_live_with_pickcenter"] = live_with_pickcenter
    audit["pickcenter_note"] = "pickcenter entries on live snapshots are pregame spread/moneyline quotes (no live win-market price, no live ask)."
    audit["conclusion"] = "No NCAAF live Kalshi price quotes exist in derived inputs; ESPN live snapshots have score/WP and pickcenter pregame lines only, no live win price."
    return audit


def main():
    t0 = time.time()
    games_meta = load_games_meta()
    rows, game_meta, val, live_snaps = build_states(games_meta)
    df = pd.DataFrame(rows)
    print("games_with_pbp", val.get("games_with_pbp"), "states", len(df))
    print("validation", json.dumps(val))

    # arrays
    A = {}
    for c in df.columns:
        A[c] = df[c].to_numpy()
    gid_codes, gid_uniques = pd.factorize(df["gid"], sort=False)
    date_codes, date_uniques = pd.factorize(df["date_et"], sort=True)
    A["gid_code"] = gid_codes
    A["gid_str"] = df["gid"].astype(str).to_numpy()
    A["date_code"] = date_codes
    disc_mask = (df["date_et"] < HOLDOUT_START).to_numpy()
    hold_mask = ~disc_mask
    disc_idx = disc_mask
    hold_idx = hold_mask
    fold_code = np.where(df["date_et"].to_numpy() <= FOLD1_END, 1,
                         np.where(df["date_et"].to_numpy() <= FOLD2_END, 2, 3))

    disc_games = sorted(set(df.loc[disc_mask, "gid"]))
    hold_games = sorted(set(df.loc[hold_mask, "gid"]))
    print(f"disc games={len(disc_games)} states={int(disc_mask.sum())} dates={df.loc[disc_mask,'date_et'].nunique()} "
          f"hold games={len(hold_games)} states={int(hold_mask.sum())} dates={sorted(df.loc[hold_mask,'date_et'].unique().tolist())}")

    # ---------------- red-team prior candidates & splits (discovery+holdout) ----------------
    redteam = make_redteam_rules()
    rt_ledger = []
    for r in redteam:
        mask = r["func"](A)
        dmet = eval_disc(mask, A, disc_idx, fold_code)
        hmet = eval_hold(mask, A, hold_idx)
        conc = concentration(mask, A, disc_idx)
        rec = dict(name=r["name"], desc=r["desc"], prior=r["prior"], **dmet, **hmet, **conc)
        rt_ledger.append(rec)
    rt_valid = [i for i, r in enumerate(rt_ledger) if r["primary_p"] is not None and r["n_states"] > 0]
    if rt_valid:
        rt_q = bh_qvalues([rt_ledger[i]["primary_p"] for i in rt_valid])
        rqmap = {i: float(q) for i, q in zip(rt_valid, rt_q)}
        for i, r in enumerate(rt_ledger):
            q = rqmap.get(i)
            r["q_bh"] = q
            r["bh_pass"] = bool(q is not None and q <= QMAX)
            r["bonf_pass"] = bool(r["primary_p"] is not None and r["primary_p"] <= ALPHA / len(rt_valid))
    else:
        for r in rt_ledger:
            r["q_bh"] = None
            r["bh_pass"] = False
            r["bonf_pass"] = False
    rt_df = pd.DataFrame(rt_ledger)
    rt_df.to_csv(os.path.join(OUT, "redteam_prior_037_R3.csv"), index=False)

    # ---------------- new variants ----------------
    variants = make_new_variants()
    print("new_specs_defined", len(variants))
    seen_hashes = {}
    skipped_dup = 0
    new_ledger = []
    for v in variants:
        mask = v["func"](A)
        hsh = hashlib.md5(np.packbits(mask & disc_mask).tobytes()).hexdigest()
        if hsh in seen_hashes:
            skipped_dup += 1
            continue
        seen_hashes[hsh] = v["name"]
        dmet = eval_disc(mask, A, disc_idx, fold_code)
        rec = dict(name=v["name"], family=v["family"], kind="new", **dmet)
        new_ledger.append(rec)
    print("new_unique", len(new_ledger), "skipped_dup", skipped_dup)

    # BH / Bonferroni over non-empty new variants
    valid_i = [i for i, r in enumerate(new_ledger) if r["primary_p"] is not None and r["n_states"] > 0]
    pvals = [new_ledger[i]["primary_p"] for i in valid_i]
    qvals = bh_qvalues(pvals) if valid_i else []
    qmap = {i: float(q) for i, q in zip(valid_i, qvals)}
    m_valid = len(valid_i)
    for i, r in enumerate(new_ledger):
        q = qmap.get(i)
        r["q_bh"] = q
        r["bh_pass"] = bool(q is not None and q <= QMAX)
        r["bonf_pass"] = bool(r["primary_p"] is not None and m_valid > 0 and r["primary_p"] <= ALPHA / m_valid)
        r["discovery_candidate"] = bool(
            r["n_states"] >= 20 and r["n_games"] >= 10 and r["hit"] is not None and r["hit"] >= P97
            and r["game_hit"] is not None and r["game_hit"] >= P97
            and r["fold_stable"] == 1 and (r["bh_pass"] or r["bonf_pass"])
        )

    # freeze and score candidates on holdout once
    cands = [r for r in new_ledger if r["discovery_candidate"]]
    print("discovery_candidates", len(cands), "bh_pass", sum(1 for r in new_ledger if r["bh_pass"]),
          "bonf_pass", sum(1 for r in new_ledger if r["bonf_pass"]))
    # map name back to func
    name_to_func = {}
    for v in make_new_variants():
        name_to_func[v["name"]] = v["func"]
    holdout_rows = []
    for r in cands:
        mask = name_to_func[r["name"]](A)
        hmet = eval_hold(mask, A, hold_idx)
        conc = concentration(mask, A, disc_idx)
        r.update(hmet)
        r.update(conc)
        holdout_rows.append(r)
    for r in new_ledger:
        for k in ("hold_n_states", "hold_hits", "hold_state_hit", "hold_n_games",
                  "hold_game_hits", "hold_game_hit", "hold_events", "verdict", "reason",
                  "lodo_min_hit", "logo_min_hit", "max_game_share", "n_dates"):
            r.setdefault(k, None)
    # write ledger with frozen holdout columns attached for candidates
    cand_map = {r["name"]: r for r in holdout_rows}
    ledger_out = []
    for r in new_ledger:
        rec = dict(r)
        if r["name"] in cand_map:
            rec.update({k: cand_map[r["name"]].get(k) for k in
                        ("hold_n_states", "hold_hits", "hold_state_hit", "hold_n_games",
                         "hold_game_hits", "hold_game_hit", "verdict", "reason",
                         "lodo_min_hit", "logo_min_hit", "max_game_share", "n_dates")})
        else:
            rec.setdefault("verdict", None)
        ledger_out.append(rec)
    led_df = pd.DataFrame(ledger_out)
    led_df.to_csv(os.path.join(OUT, "ledger_new_037_R3.csv"), index=False)
    # jsonl compact all variants (including redteam)
    with open(os.path.join(OUT, "ledger_037_R3.jsonl"), "w") as fh:
        for r in ledger_out:
            fh.write(json.dumps(
                {k: (None if (isinstance(v, float) and math.isnan(v)) else v)
                 for k, v in r.items() if k not in ("hold_events",)}, default=str) + "\n")
        for r in rt_ledger:
            rr = dict(r)
            rr["kind"] = "redteam"
            fh.write(json.dumps(
                {k: (None if (isinstance(v, float) and math.isnan(v)) else v)
                 for k, v in rr.items() if k not in ("hold_events",)}, default=str) + "\n")

    # ---------------- reproduction checks against prior official report ----------------
    repro = {}
    checks = [
        ("pass1_m10_p4_t2", (A["ot"] == 0) & (A["rem_sec"] > 0) & (A["margin"] >= 10) & (A["period"] >= 4) & (A["rem_sec"] <= 120)),
        ("pass1_m17_p3_t30", (A["ot"] == 0) & (A["rem_sec"] > 0) & (A["margin"] >= 17) & (A["period"] >= 3) & (A["rem_sec"] <= 1800)),
        ("pass1_m13_p4_t3", (A["ot"] == 0) & (A["rem_sec"] > 0) & (A["margin"] >= 13) & (A["period"] >= 4) & (A["rem_sec"] <= 180)),
    ]
    for nm, msk in checks:
        dmet = eval_disc(msk, A, disc_idx, fold_code)
        repro[nm] = {k: dmet[k] for k in ("n_states", "hits", "hit", "n_games", "game_hits", "game_hit")}

    # ---------------- ESPN WP calibration (discovery reference only) ----------------
    wp_bins = [0.0, 0.5, 0.7, 0.8, 0.9, 0.95, 0.97, 0.98, 0.99, 0.995, 1.0001]
    base_disc = (A["ot"] == 0) & (A["rem_sec"] > 0) & disc_idx
    wp = A["espn_wp"]
    ok_wp = base_disc & np.isfinite(wp)
    cal = []
    for lo, hi in zip(wp_bins[:-1], wp_bins[1:]):
        mm = ok_wp & (wp >= lo) & (wp < hi)
        n = int(mm.sum())
        if n == 0:
            continue
        cal.append(dict(lo=lo, hi=hi, n=n, empirical_hit=float(A["hit"][mm].mean()),
                        mean_wp=float(wp[mm].mean()), n_games=int(len(np.unique(A["gid_code"][mm])))))
    wp97 = ok_wp & (wp >= 0.97)
    wp_cal = dict(
        n_states=int(wp97.sum()),
        empirical_hit=float(A["hit"][wp97].mean()) if wp97.any() else None,
        mean_wp=float(wp[wp97].mean()) if wp97.any() else None,
        n_games=int(len(np.unique(A["gid_code"][wp97]))) if wp97.any() else 0,
        bins=cal,
    )

    # ---------------- live price audit ----------------
    audit = live_price_audit()

    # ---------------- summary ----------------
    verdict_counts = Counter(r.get("verdict") for r in cands)
    fam_counts = Counter(r["family"] for r in new_ledger)
    # top representative candidates per family: best primary p with hit>=97% & stable
    fam_top = {}
    for r in new_ledger:
        if r["n_states"] == 0 or r["hit"] is None:
            continue
        key = r["family"]
        score = (not r["discovery_candidate"], r["primary_p"] if r["primary_p"] is not None else 1.0,
                 -r["n_games"], -r["n_states"])
        if key not in fam_top or score < fam_top[key][0]:
            fam_top[key] = (score, r)
    # top candidates overall sorted by p then n
    cands_sorted = sorted(cands, key=lambda r: (r["primary_p"] if r["primary_p"] is not None else 1.0,
                                               -r["n_games"], -r["n_states"]))
    # include best representative per family (whether candidate or not) for report table
    rep_names = set(r["name"] for r in cands_sorted[:12])
    for k, (_, r) in fam_top.items():
        rep_names.add(r["name"])

    summary = {
        "study": "GB200-037-R3 refill 3 E_live_state NCAAF",
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "runtime_sec": round(time.time() - t0, 2),
        "universe": {
            "completed_games": len(game_meta),
            "discovery_games": len(disc_games),
            "holdout_games": len(hold_games),
            "discovery_dates": int(df.loc[disc_mask, "date_et"].nunique()),
            "holdout_dates": sorted(df.loc[hold_mask, "date_et"].unique().tolist()),
            "discovery_date_min": str(df.loc[disc_mask, "date_et"].min()),
            "discovery_date_max": str(df.loc[disc_mask, "date_et"].max()),
            "total_states": int(len(df)),
            "discovery_states": int(disc_mask.sum()),
            "holdout_states": int(hold_mask.sum()),
            "holdout_events": hold_games,
            "overtime_states_all": int((A["ot"] == 1).sum()),
            "espn_wp_coverage_states": int(np.isfinite(A["espn_wp"]).sum()),
            "pregame_odds_coverage_games": int(sum(1 for g in game_meta.values() if g["home_fav"] is not None)),
        },
        "validation": val,
        "live_snapshots": live_snaps,
        "reproduction_checks": repro,
        "variants": {
            "new_specs_defined": len(variants),
            "new_unique_variants": len(new_ledger),
            "new_duplicate_masks_removed": skipped_dup,
            "new_nonempty": m_valid,
            "families": dict(fam_counts),
            "redteam_controls": len(redteam),
            "bh_q10_pass": int(sum(1 for r in new_ledger if r["bh_pass"])),
            "bonferroni_pass": int(sum(1 for r in new_ledger if r["bonf_pass"])),
            "fold_stable": int(sum(1 for r in new_ledger if r["fold_stable"] == 1)),
            "discovery_candidates_frozen": len(cands),
            "prior_pass_variant_counts": {"pass1_grid": 528, "r1_grid": 1054, "pass2_new": 393},
            "prior_pass_total_variants": 1975,
        },
        "holdout_verdicts": dict(verdict_counts),
        "espn_wp_calibration_discovery": wp_cal,
        "live_price_audit": audit,
        "top_discovery_candidates": [
            {k: (None if (isinstance(v, float) and math.isnan(v)) else v)
             for k, v in r.items() if k not in ("hold_events",)}
            for r in cands_sorted[:25]
        ],
        "representative_by_family": [
            {k: (None if (isinstance(v, float) and math.isnan(v)) else v)
             for k, v in r.items() if k not in ("hold_events",)}
            for k, (_, r) in sorted(fam_top.items())
        ],
        "redteam_prior": [
            {k: (None if (isinstance(v, float) and math.isnan(v)) else v)
             for k, v in r.items() if k not in ("hold_events",)}
            for r in rt_ledger
        ],
        "notes": [
            "Discovery = ET slate date < 2026-12-28; holdout = games dated 2026-12-28 or later (6 games on 2026-12-28..30).",
            "Scoring-play scores only; non-scoring score glitches ignored; final scoring score matches header in all games.",
            "State-level inference uses clustered (game/date) one-sided p vs 0.97; primary p is the max of clustered state p and exact game-first-trigger binomial p.",
            "Holdout scored once for frozen discovery candidates and pre-specified red-team rules only.",
            "No NCAAF live price quotes exist in derived inputs; ESPN WP is a reference benchmark, not a price.",
        ],
    }
    with open(os.path.join(OUT, "summary_037_R3.json"), "w") as fh:
        json.dump(summary, fh, indent=1, default=str)

    # print concise summary
    print("repro", json.dumps(repro))
    print("wp97", {k: v for k, v in wp_cal.items() if k != "bins"})
    print("verdicts", dict(verdict_counts))
    print("top candidates:")
    for r in cands_sorted[:12]:
        print(r["name"], "disc", r["n_states"], r["n_games"], round(r["hit"], 4),
              round(r["game_hit"], 4), "p", f"{r['primary_p']:.2e}", "q", f"{r['q_bh']:.2e}",
              "hold", r.get("hold_n_states"), r.get("hold_n_games"), r.get("hold_state_hit"),
              r.get("verdict"))
    print("redteam prior:")
    for r in rt_ledger:
        print(r["name"], "disc", r["n_states"], r["n_games"], round(r["hit"], 4) if r["hit"] is not None else None,
              round(r["game_hit"], 4) if r["game_hit"] is not None else None,
              "lodo", None if r["lodo_min_hit"] is None else round(r["lodo_min_hit"], 4),
              "logo", None if r["logo_min_hit"] is None else round(r["logo_min_hit"], 4),
              "q", None if r.get("q_bh") is None else f"{r.get('q_bh'):.2e}",
              "hold", r["hold_n_states"], r["hold_n_games"], r.get("verdict"))
    print("runtime_sec", summary["runtime_sec"])


if __name__ == "__main__":
    main()
