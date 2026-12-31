#!/usr/bin/env python3
"""GB-218 leg evaluation: our live probability + one-line thesis for one leg."""
from __future__ import annotations

import math
import re
from datetime import datetime

from engine_base import *  # noqa

EXPECTED_MIN = {"nba": {True: 31.0, False: 19.0}, "ncaab": {True: 28.0, False: 15.0}}


def team_espn(code):
    return KALSHI_TO_ESPN.get(code, code)


def split_teams(teams_code, candidates):
    """Split 'NYKUTA' into (away, home) Kalshi codes using known team codes."""
    for i in range(2, len(teams_code) - 1):
        a, h = teams_code[:i], teams_code[i:]
        if a in candidates and h in candidates:
            return a, h
    return None, None


def period_window(league, per):
    """(start_elapsed, end_elapsed) seconds for a period market."""
    n, L = game_len(league)
    if per == "FG":
        return 0.0, total_reg_sec(league)
    if league == "ncaab":
        return {"1H": (0.0, 1200.0), "2H": (1200.0, 2400.0)}.get(per, (0.0, 2400.0))
    if league == "nhl":
        return {"1P": (0.0, 1200.0), "2P": (1200.0, 2400.0), "3P": (2400.0, 3600.0)}.get(per, (0.0, 3600.0))
    q = {"1Q": 0, "2Q": 1, "3Q": 2, "4Q": 3}
    if per in q:
        return q[per] * 720.0, (q[per] + 1) * 720.0
    if per == "1H":
        return 0.0, 1440.0
    if per == "2H":
        return 1440.0, 2880.0
    return 0.0, total_reg_sec(league)


def scores_at_elapsed(gs: GameState, target):
    """Score at the moment elapsed reaches target (or current if not reached)."""
    hs = as_ = 0
    for p in gs.plays_asof:
        per = int((p.get("period") or {}).get("number") or 1)
        t = elapsed_sec(gs.league, per, clock_to_sec((p.get("clock") or {}).get("displayValue")))
        if t > target + 0.01:
            break
        hs, as_ = int(p.get("homeScore") or 0), int(p.get("awayScore") or 0)
    return hs, as_


def game_line_eval(pl, gs: GameState, kalshi_home, kalshi_away):
    lg = gs.league
    per = pl["period"]
    start, end = period_window(lg, per)
    home_abbr = gs.teams.get("home", {}).get("abbr")
    # scores within the window
    if not gs.started:
        cur_h = cur_a = 0
        el = 0.0
    else:
        el = gs.elapsed
        if per != "FG" and el >= end:
            cur_h, cur_a = scores_at_elapsed(gs, end)
        else:
            cur_h, cur_a = gs.home_score, gs.away_score
        if per != "FG" and start > 0:
            s_h, s_a = scores_at_elapsed(gs, start)
            cur_h, cur_a = cur_h - s_h, cur_a - s_a
    done = gs.final or (per != "FG" and gs.started and el >= end) or (gs.asof is None and gs.status_state == "post")
    rem = 0.0 if done else max(0.0, end - max(el, start))
    win_len = end - start
    frac = rem / win_len if win_len else 0.0

    # remaining distribution
    if lg == "nhl":
        return nhl_line_eval(pl, gs, cur_h, cur_a, rem, done, home_abbr)
    if lg == "nba" and per == "FG":
        rs = nba_rem_stats(gs.sec_remaining if gs.started else 2880.0, gs.period if gs.started else 1)
        m_sd = max(1.0, rs["rem_margin_sd"])
        t_sd = max(1.0, rs["rem_points_sd"])
        full_pts = 228.0
    else:
        base_sd_full = {"nba": 13.5, "ncaab": 11.5}.get(lg, 13.0)
        full_pts = {"nba": 228.0, "ncaab": 145.0}.get(lg, 200.0)
        if per != "FG":
            scale = win_len / total_reg_sec(lg)
            base_sd_full *= math.sqrt(scale)
            full_pts *= scale
        m_sd = max(0.8, base_sd_full * math.sqrt(frac)) if not done else 0.0
        t_sd = max(0.8, base_sd_full * 1.45 * math.sqrt(frac)) if not done else 0.0

    # pace adjustment: points so far vs expected so far in window
    pace = 1.0
    in_win = max(0.0, min(el, end) - start)
    if gs.started and in_win > 240 and not done:
        obs = (cur_h + cur_a) / in_win
        exp = full_pts / win_len
        if exp > 0:
            pace = max(0.85, min(1.15, 1 + 0.5 * (obs / exp - 1)))

    # pregame expectation from our model projection (home margin or total)
    proj = pl.get("projection")
    kind = pl["kind"]
    home_is = None
    if kind in ("spread", "ml", "team_total"):
        tcode = pl.get("team")
        home_is = (team_espn(tcode) == home_abbr)

    res = {"rem_sec": rem, "period_done": done, "pace": round(pace, 3)}
    if kind == "spread" or kind == "ml":
        line = 0.0 if kind == "ml" else float(pl["line"])
        team_m = (cur_h - cur_a) if home_is else (cur_a - cur_h)
        drift = 0.0
        if proj is not None and per == "FG":
            try:
                pm = float(proj)  # projection is home margin in our gameline sims? verify sign below
                drift = 0.0
            except Exception:
                pass
        mu = team_m + drift
        p_yes = 1.0 if done and team_m > line else (0.0 if done else p_greater(mu, m_sd, line))
        if done:
            p_yes = 1.0 if team_m > line else 0.0
        p = side_p(p_yes, pl["side"])
        need = line - team_m
        clock = f"{fmt_clock(rem)} left" + ("" if per == "FG" else f" in {per}")
        state = "won" if (done and p >= 0.999) else ("lost" if (done and p <= 0.001) else "open")
        thesis = (f"{pl.get('team')} {'spread' if kind=='spread' else 'moneyline'} {pl['side'].upper()}: "
                  f"{pl.get('team')} margin {team_m:+d}, needs {'>' if pl['side']=='yes' else 'not >'} {line:g}, {clock}"
                  f"{' (period over)' if done else ''}; live p {p:.2f}")
        res.update(p=p, thesis=thesis, state=state, team_margin=team_m)
        return res
    if kind == "total":
        line = float(pl["line"])
        cur = cur_h + cur_a
        mu = cur + (full_pts * frac) * pace
        if proj is not None and per == "FG":
            try:
                # blend toward pregame projection early
                w = frac
                mu = cur + (float(proj) * frac) * (0.5 + 0.5 * pace) if frac > 0 else cur
            except Exception:
                pass
        if done or cur > line:
            p_yes = 1.0 if cur > line else 0.0
        else:
            p_yes = p_greater(mu, t_sd, line)
        p = side_p(p_yes, pl["side"])
        state = "open"
        if cur > line:
            state = "won" if pl["side"] == "yes" else "lost"
        elif done:
            state = "lost" if pl["side"] == "yes" else "won"
        clock = f"{fmt_clock(rem)} left" + ("" if per == "FG" else f" in {per}")
        thesis = (f"total {pl['side'].upper()} {line:g}: {cur} scored, projected final {mu:.0f}, {clock}"
                  f"{' (period over)' if done else ''}; live p {p:.2f}")
        res.update(p=p, thesis=thesis, state=state)
        return res
    if kind == "team_total":
        line = float(pl["line"])
        cur = cur_h if home_is else cur_a
        half = full_pts / 2
        mu = cur + half * frac * pace
        if proj is not None:
            try:
                mu = cur + float(proj) * frac * (win_len / total_reg_sec(lg)) * (0.5 + 0.5 * pace)
            except Exception:
                pass
        tt_sd = t_sd / math.sqrt(2) if not done else 0.0
        if done or cur > line:
            p_yes = 1.0 if cur > line else 0.0
        else:
            p_yes = p_greater(mu, tt_sd, line)
        p = side_p(p_yes, pl["side"])
        state = "open"
        if cur > line:
            state = "won" if pl["side"] == "yes" else "lost"
        elif done:
            state = "lost" if pl["side"] == "yes" else "won"
        clock = f"{fmt_clock(rem)} left" + ("" if per == "FG" else f" in {per}")
        thesis = (f"{pl.get('team')} team total {pl['side'].upper()} {line:g}: {cur} scored, projected {mu:.0f}, {clock}"
                  f"{' (period over)' if done else ''}; live p {p:.2f}")
        res.update(p=p, thesis=thesis, state=state)
        return res
    return {"p": None, "thesis": "unsupported game line", "state": "unknown"}


STAT_WORD = {"pts": "points", "reb": "rebounds", "ast": "assists", "fg3": "threes", "stl": "steals", "blk": "blocks"}


def prop_eval(pl, gs: GameState, book: PlayerBook):
    side = pl["side"]
    p = book.find(name=pl.get("player_name"), code=pl.get("player_code"))
    if p is None:
        mp = pl.get("model_p")
        if pl.get("protected") and side == "yes":
            return {"p": mp, "state": "open", "protected_dnp": True, "fallback": True,
                    "thesis": f"{pl.get('player_name')} not in the box (out/DNP); Protected Pick settles at fair value, using pregame model p {mp}"}
        return {"p": None, "state": "unknown",
                "thesis": f"player not matched in box ({pl.get('player_name') or pl.get('player_code')}); no live read"}
    s = book.state_asof(p["id"])
    stat = pl["stat"]
    k = int(pl["line_n"])
    cur = int(s.get(stat, 0))
    side = pl["side"]
    starter = p["starter"]
    role = "starter" if starter else "bench"
    name = p["name"]
    game_done = gs.final or (gs.asof is None and gs.status_state == "post")
    sec_rem = gs.sec_remaining if gs.started else total_reg_sec(gs.league)
    frac_left = frac_remaining(gs.league, sec_rem)
    mins = s["minutes"]

    # already decided by the stat
    if cur >= k:
        p_yes = 1.0
        pv = side_p(p_yes, side)
        return {"p": pv, "state": "won" if side == "yes" else "lost", "player": name,
                "thesis": f"{name} already has {cur} {STAT_WORD[stat]} (needs {k}); live p {pv:.2f}"}
    if game_done or s.get("injured_out") and False:
        pass

    exp_min = EXPECTED_MIN.get(gs.league, EXPECTED_MIN["nba"])[starter]
    # pregame expected stat from our projection, else from model_p
    lam_full = None
    if pl.get("projection") is not None:
        try:
            lam_full = float(pl["projection"])
        except Exception:
            lam_full = None
    if not lam_full or lam_full <= 0:
        mp = pl.get("model_p")
        if mp is not None:
            p_yes_pre = mp if side == "yes" else 1 - mp
            lam_full = pois_lambda_for(k, p_yes_pre)
        else:
            lam_full = float(k)
    rate_pre = lam_full / exp_min  # per minute

    # projected remaining minutes
    rem_min = exp_min * frac_left
    notes = []
    # role: bench players in close games late -> rotation tightens
    home_m = gs.home_score - gs.away_score if gs.started else 0
    margin = abs(home_m)
    period = gs.period if gs.started else 0
    n_per, _ = game_len(gs.league)
    late = period >= n_per or (gs.league == "ncaab" and period >= 2 and sec_rem < 600)
    close = margin <= 8
    blowout = margin >= 18
    if not starter and close and (late or period >= n_per - 1):
        rem_min *= 0.75
        notes.append("close game, rotation tightening")
    if starter and blowout and late:
        rem_min *= 0.6
        notes.append("blowout, starters may sit")
    if not starter and blowout and late:
        rem_min *= 1.2
        notes.append("blowout, bench may get run")
    # foul trouble
    pf = s["pf"]
    foul_limit = 6 if gs.league == "nba" else 5
    elapsed_frac = 1 - frac_left
    if pf >= foul_limit:
        rem_min = 0.0
        notes.append("fouled out")
    elif pf >= foul_limit - 1:
        rem_min *= 0.7
        notes.append(f"{pf} fouls")
    elif pf >= 2 and elapsed_frac < 0.55:
        rem_min *= 0.85
        notes.append(f"{pf} fouls early")
    elif pf >= 3 and period <= n_per - 1 and gs.league == "nba":
        rem_min *= 0.85
        notes.append(f"{pf} fouls")
    if s.get("injured_out"):
        rem_min = 0.0
        notes.append("ejected/out")
    # not yet entered and late
    if not s["entered"] and frac_left < 0.5:
        notes.append("has not entered yet")
        rem_min *= 0.6
    # observed minutes pace: if player has played less than role implies so far, trim
    if gs.started and gs.elapsed > 600:
        played_share = mins / max(1e-6, gs.elapsed / 60.0)
        exp_share = exp_min / (total_reg_sec(gs.league) / 60.0)
        if exp_share > 0:
            ratio = played_share / exp_share
            rem_min *= max(0.6, min(1.2, 0.5 + 0.5 * ratio))

    # rate: blend pregame per-minute rate with observed
    obs = cur
    prior_min = 12.0
    rate = (rate_pre * prior_min + obs) / (prior_min + mins) if (prior_min + mins) > 0 else rate_pre
    # usage: shot attempts pace for scoring stats
    if stat in ("pts", "fg3") and mins >= 6:
        att = s["fg3a"] if stat == "fg3" else s["fga"]
        if att == 0:
            rate *= 0.7
            notes.append("no shot attempts yet")
    # pace
    lam_rem = max(0.0, rate * rem_min)
    p_yes = pois_sf_ge(k - cur, lam_rem)
    if game_done:
        p_yes = 0.0
    pv = side_p(p_yes, side)
    state = "open"
    if game_done:
        state = "lost" if side == "yes" else "won"
    flags = []
    if pv <= 0.35:
        flags.append("thesis_dead")
    need = k - cur
    shot = ""
    if stat == "fg3":
        shot = f", {s['fg3']}-{s['fg3a']} from three"
    elif stat == "pts":
        shot = f", {s['fga']} FGA"
    clock = f"{fmt_clock(sec_rem)} left"
    thesis = (f"{role} {name}, {cur} {STAT_WORD[stat]}{shot}, needs {need} more with {clock}; "
              f"{mins:.0f} min played, ~{rem_min:.1f} projected"
              + (f"; {', '.join(notes)}" if notes else "")
              + ("" if s["on_court"] or game_done else "; on bench now")
              + f"; live p {pv:.2f}")
    return {"p": pv, "state": state, "thesis": thesis, "player": name, "flags": flags,
            "minutes": round(mins, 1), "rem_min": round(rem_min, 1), "stat_now": cur, "starter": starter, "pf": pf}


def nhl_line_eval(pl, gs, cur_h, cur_a, rem, done, home_abbr):
    """NHL: remaining goals ~ Poisson, league rate ~6.0 goals per 60 min, split evenly."""
    kind = pl["kind"]
    lam_tot = 0.0 if done else (6.0 / 3600.0) * rem
    home_is = None
    if kind in ("spread", "ml", "team_total"):
        home_is = (team_espn(pl.get("team")) == home_abbr)
    clock = f"{fmt_clock(rem)} left"
    fin = " (final)" if done else ""
    if kind in ("team_total", "total"):
        line = float(pl["line"])
        if kind == "team_total":
            cur = cur_h if home_is else cur_a
            lam = lam_tot * 0.5
            who = f"{pl.get('team')} team total"
        else:
            cur = cur_h + cur_a
            lam = lam_tot
            who = "NHL total"
        p_yes = 1.0 if cur > line else (0.0 if done else pois_sf_ge(int(math.floor(line)) + 1 - cur, lam))
        p = side_p(p_yes, pl["side"])
        state = "open"
        if cur > line:
            state = "won" if pl["side"] == "yes" else "lost"
        elif done:
            state = "lost" if pl["side"] == "yes" else "won"
        return {"p": p, "state": state, "thesis": f"{who} {pl['side'].upper()} {line:g}: {cur} goals, {clock}{fin}; live p {p:.2f}"}
    if kind in ("spread", "ml"):
        line = 0.0 if kind == "ml" else float(pl["line"])
        tm = (cur_h - cur_a) if home_is else (cur_a - cur_h)
        la = lam_tot * 0.5
        if done:
            p_yes = 1.0 if tm > line else 0.0
        else:
            def pois(k, l):
                return math.exp(-l) * l ** k / math.factorial(k) if l > 0 else (1.0 if k == 0 else 0.0)
            p_yes = 0.0
            for a in range(0, 12):
                for b in range(0, 12):
                    if tm + a - b > line:
                        p_yes += pois(a, la) * pois(b, la)
        p = side_p(p_yes, pl["side"])
        state = "open"
        if done:
            state = "won" if p >= 0.999 else ("lost" if p <= 0.001 else "open")
        return {"p": p, "state": state, "thesis": f"{pl.get('team')} NHL {'spread' if kind == 'spread' else 'moneyline'} {pl['side'].upper()}: margin {tm:+d}, {clock}{fin}; live p {p:.2f}"}
    return {"p": pl.get("model_p"), "state": "open", "thesis": "unsupported NHL market", "fallback": True}
