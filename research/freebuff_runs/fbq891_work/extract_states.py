#!/usr/bin/env python3
"""FBQ-891 state extraction: 20-second P3 bins from local NHL PBP cache.

Read-only inputs. Writes compact parquet to fbq891_work/.
"""
import glob, gzip, json, os, time
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
WORK = os.path.join(ROOT, "research", "freebuff_runs", "fbq891_work")
os.makedirs(WORK, exist_ok=True)
PBP_GLOB = os.path.join(ROOT, "research", "nightly_deep_2026-12-04", "nhl_pbp_cache", "*.json.gz")
COACH_PATH = os.path.join(ROOT, "research", "freebuff_runs", "fbq_ac1228_4_work", "inputs", "coach_timeline.json")
ET = "America/New_York"

ALIAS = {"WIN": "WPG", "WAS": "WSH", "TB": "TBL", "LA": "LAK", "SJ": "SJS",
         "NJ": "NJD", "ARI": "UTA"}
SEASON_MAP = {20232024: "2023-24", 20242025: "2024-25", 20252026: "2025-26", 20262027: "2026-27"}
TYPE_MAP = {"shot-on-goal": "sog", "missed-shot": "missed", "blocked-shot": "blocked",
            "hit": "hit", "giveaway": "give", "takeaway": "take", "faceoff": "fo", "penalty": "pen"}


def norm_team(x):
    s = str(x or "").strip().upper()
    return ALIAS.get(s, s)


def parse_clock(t):
    try:
        s = str(t)
        if ":" in s:
            m, sec = s.split(":")
            return int(m) * 60 + int(float(sec))
        return int(float(s))
    except Exception:
        return None


def et_date(ts):
    try:
        t = pd.Timestamp(ts)
        if t.tzinfo is None:
            t = t.tz_localize("UTC")
        return str(t.tz_convert(ET).date())
    except Exception:
        return None


def load_coaches():
    doc = json.load(open(COACH_PATH))
    out = {}
    for e in doc["entries"]:
        out.setdefault(e["team"], []).append((e["start"], e["end"], e["coach"]))
    return out


def coach_for(coaches, team, date):
    for s, e, c in coaches.get(team, []):
        if s <= date <= e:
            return c
    return None


def main():
    t0 = time.time()
    coaches = load_coaches()
    files = sorted(glob.glob(PBP_GLOB))
    games_rows, bin_rows = [], []
    for fi, f in enumerate(files):
        try:
            d = json.load(gzip.open(f, "rt"))
        except Exception:
            continue
        gid = str(d.get("id"))
        sn = int(d.get("season") or 0)
        season = SEASON_MAP.get(sn)
        if not season:
            continue
        date = et_date(d.get("startTimeUTC")) or str(d.get("gameDate") or "")[:10]
        ht, at = d.get("homeTeam") or {}, d.get("awayTeam") or {}
        home, away = norm_team(ht.get("abbrev")), norm_team(at.get("abbrev"))
        if not home or not away:
            continue
        hid, aid = ht.get("id"), at.get("id")
        final_h, final_a = int(ht.get("score") or 0), int(at.get("score") or 0)
        plays = d.get("plays") or []
        if not plays:
            continue
        plays = sorted(plays, key=lambda x: (int(x.get("period") or 0),
                                             int(x.get("sortOrder") or 0),
                                             parse_clock(x.get("time")) or 0))
        # Collect play events
        p_events = []   # (period, tsec, typ, side)
        goal_events = []  # dict for P3 and earlier goals for score
        pull_events = []  # (tsec, side, margin)
        last_sc = ""
        hs, as_ = 0, 0
        for p in plays:
            per = int(p.get("period") or 0)
            tsec = parse_clock(p.get("time"))
            typ = str(p.get("type") or p.get("typeDescKey") or "")
            sc = str(p.get("situationCode") or "")
            owner = p.get("owner")
            side = ""
            try:
                if owner is not None:
                    oi = int(owner)
                    side = "home" if oi == int(hid) else ("away" if oi == int(aid) else "")
            except Exception:
                side = ""
            ph, pa = p.get("homeScore"), p.get("awayScore")
            pre_h, pre_a = hs, as_
            post_h, post_a = pre_h, pre_a
            if typ == "goal":
                if ph is not None and pa is not None:
                    post_h, post_a = int(ph), int(pa)
                if (post_h, post_a) == (pre_h, pre_a) and side:
                    if side == "home":
                        post_h += 1
                    else:
                        post_a += 1
                hs, as_ = post_h, post_a
            if tsec is None:
                continue
            if per <= 3:
                p_events.append((per, float(tsec), typ, side, sc))
            if per == 3:
                if typ == "goal":
                    goal_events.append(dict(tsec=float(tsec), pre_h=pre_h, pre_a=pre_a,
                                            post_h=post_h, post_a=post_a, sc=sc, side=side))
                if len(sc) == 4 and typ != "period-start":
                    diff = pre_h - pre_a
                    if diff != 0:
                        trailing_home = diff < 0
                        trail_digit = sc[3] if trailing_home else sc[0]
                        if trail_digit == "0":
                            pull_events.append((float(tsec), "home" if trailing_home else "away", abs(diff)))
        # first pull per side with margin<=3
        first_pull = {}
        for tsec, side, margin in sorted(pull_events):
            if margin <= 3 and side not in first_pull:
                first_pull[side] = tsec
        # Build counters at bin starts
        # cumulative all-period counters, and P3 counters
        cum = {k: {"home": 0, "away": 0} for k in ["sog", "missed", "blocked", "hit", "give", "take", "fo", "pen", "plays", "goal"]}
        p3c = {k: {"home": 0, "away": 0} for k in ["sog", "missed", "blocked", "hit", "give", "take", "fo", "pen", "plays", "goal"]}
        last_goal_t = None
        last_goal_side = ""
        # sort events by period, tsec
        p_events.sort(key=lambda x: (x[0], x[1]))
        last_sc = ""
        ev_i = 0
        # pointer per bin build by walking events <= bin start; easier: iterate events alongside bins
        nev = len(p_events)
        # score at bin start maintain via goal_events sorted
        ge = sorted(goal_events, key=lambda g: g["tsec"])
        ge_i = 0
        sh, sa = 0, 0
        # Need score at start of P3 from earlier periods: process non-P3 goals via final? We'll derive from p_events goals not in goal_events by score tracking during p_events.
        # Simpler: track running score through all p_events in order; assign score to bins. But p_events only has typ/side; goals in P1/P2 also need count.
        # We'll maintain a separate running score pointer over all p_events.
        run_h, run_a = 0, 0
        # precompute score before each P3 goal via goal_events pre_h/pre_a already from cumulative hs/as at parse (we tracked through all plays)
        # At P3 bin start, find score from goal_events with tsec <= b0; if no goal yet, score at P3 start is first goal pre_h/pre_a or final minus P3 goals.
        if ge:
            p3_start_h, p3_start_a = ge[0]["pre_h"], ge[0]["pre_a"]
        else:
            p3_start_h, p3_start_a = final_h, final_a
        # We'll update score from ge; initialize p3_start
        # Note if P3 has goals, ge[0].pre is score at P3 start; if no P3 goals, final score is score at P3 start.
        # But final score includes OT goals if any; PBP final team score includes OT? likely yes. For games with OT, P3 end tied; final includes OT goal. Need handle: use P3 plays score. If no P3 goal and game OT, p3_start is not final. Better get last P3 score from plays? Let's track all goals by period and compute P3 start accurately: track goals per period from p_events.
        # Recompute score at P3 start by counting goals in periods 1,2 using p_events typ=='goal'.
        p3_start_h = sum(1 for (per, ts, typ, sd, _sc) in p_events if per < 3 and typ == "goal" and sd == "home")
        p3_start_a = sum(1 for (per, ts, typ, sd, _sc) in p_events if per < 3 and typ == "goal" and sd == "away")
        sh, sa = p3_start_h, p3_start_a
        ge_i = 0
        # sort events within P3 for counters already includes all periods; we will update cum for all events <= b0; and p3 for per==3.
        last_goal_t = None
        last_goal_side = ""
        # We'll process bins; before each bin, advance events with (per<3) or (per==3 and tsec<=b0)
        # But p_events sorted by period then tsec; so for bin b, P1/P2 events always processed once.
        for b in range(60):
            b0 = b * 20.0
            b1 = b0 + 20.0
            while ev_i < nev and (p_events[ev_i][0] < 3 or (p_events[ev_i][0] == 3 and p_events[ev_i][1] <= b0)):
                per, ts, typ, sd, sc_ev = p_events[ev_i]
                last_sc = sc_ev
                key = TYPE_MAP.get(typ, None)
                if key and sd in ("home", "away"):
                    cum[key][sd] += 1
                    if per == 3:
                        p3c[key][sd] += 1
                if typ == "goal" and sd in ("home", "away"):
                    cum["goal"][sd] += 1
                    if per == 3:
                        p3c["goal"][sd] += 1
                    last_goal_t = ts
                    last_goal_side = sd
                if typ == "shot-on-goal" or typ == "goal":
                    # count attempt (goal counts as shot attempt in SOG? we keep separate)
                    pass
                ev_i += 1
            # score at bin start: apply goals in ge with tsec <= b0
            while ge_i < len(ge) and ge[ge_i]["tsec"] < b0:
                sh, sa = ge[ge_i]["post_h"], ge[ge_i]["post_a"]
                ge_i += 1
            # goals in bin (b0, b1)
            in_bin = []
            j = ge_i
            while j < len(ge) and ge[j]["tsec"] < b1:
                if ge[j]["tsec"] >= b0:
                    in_bin.append(ge[j])
                j += 1
            # also if goal exactly at b0 already applied; good
            diff = sh - sa
            if diff < 0:
                trail_side, lead_side = "home", "away"
            elif diff > 0:
                trail_side, lead_side = "away", "home"
            else:
                trail_side = lead_side = ""
            # pulled at bin start: use most recent situationCode before bin start
            pulled_start = 0
            if trail_side and len(last_sc) == 4:
                td = last_sc[3] if trail_side == "home" else last_sc[0]
                pulled_start = int(td == "0")
            pull_in_bin = 0
            if trail_side and not pulled_start:
                if any((b0 <= ts < b1 and sd == trail_side and mg <= 3)
                       for ts, sd, mg in pull_events):
                    pull_in_bin = 1
            en_goal = trail_goal_pulled = other_goal = 0
            goal_home = goal_away = 0
            for g in in_bin:
                gdiff = g["pre_h"] - g["pre_a"]
                scorer = g["side"]
                if not scorer:
                    scorer = "home" if g["post_h"] > g["pre_h"] else "away"
                if g["post_h"] > g["pre_h"]:
                    goal_home = 1
                if g["post_a"] > g["pre_a"]:
                    goal_away = 1
                sc = g["sc"]
                if gdiff != 0 and len(sc) == 4:
                    leading = "home" if gdiff > 0 else "away"
                    trailing = "away" if gdiff > 0 else "home"
                    tdigit = sc[3] if trailing == "home" else sc[0]
                    if scorer == leading and tdigit == "0":
                        en_goal = 1
                    elif scorer == trailing and tdigit == "0":
                        trail_goal_pulled = 1
                    else:
                        other_goal = 1
                else:
                    other_goal = 1
            # counters at state
            att_h = cum["sog"]["home"] + cum["missed"]["home"] + cum["blocked"]["home"]
            att_a = cum["sog"]["away"] + cum["missed"]["away"] + cum["blocked"]["away"]
            p3_att_h = p3c["sog"]["home"] + p3c["missed"]["home"] + p3c["blocked"]["home"]
            p3_att_a = p3c["sog"]["away"] + p3c["missed"]["away"] + p3c["blocked"]["away"]
            bin_rows.append(dict(
                gid=gid, date=date, season=season, home=home, away=away,
                bin=b, rem_s=1200.0 - b0, elapsed_s=b0,
                h_score=sh, a_score=sa, total=sh + sa, margin=sh - sa,
                abs_margin=abs(diff), trail_side=trail_side, lead_side=lead_side,
                pull_start=pulled_start, pull_event=pull_in_bin,
                en_goal=en_goal, trail_goal_pulled=trail_goal_pulled, other_goal=other_goal,
                goal_home=goal_home, goal_away=goal_away,
                last_goal_age_min=(float(b0) - last_goal_t) / 60.0 if last_goal_t is not None else 20.0,
                last_goal_side=last_goal_side,
                cum_sog_h=cum["sog"]["home"], cum_sog_a=cum["sog"]["away"],
                cum_att_h=att_h, cum_att_a=att_a,
                cum_goals_h=cum["goal"]["home"], cum_goals_a=cum["goal"]["away"],
                cum_hits_h=cum["hit"]["home"], cum_hits_a=cum["hit"]["away"],
                cum_give_h=cum["give"]["home"], cum_give_a=cum["give"]["away"],
                cum_take_h=cum["take"]["home"], cum_take_a=cum["take"]["away"],
                cum_fo_h=cum["fo"]["home"], cum_fo_a=cum["fo"]["away"],
                cum_pen_h=cum["pen"]["home"], cum_pen_a=cum["pen"]["away"],
                cum_plays=sum(cum[k]["home"] + cum[k]["away"] for k in ["sog", "missed", "blocked", "hit", "give", "take", "fo", "pen", "goal"]),
                p3_sog_h=p3c["sog"]["home"], p3_sog_a=p3c["sog"]["away"],
                p3_att_h=p3_att_h, p3_att_a=p3_att_a,
                p3_goals_h=p3c["goal"]["home"], p3_goals_a=p3c["goal"]["away"],
                p3_hits_h=p3c["hit"]["home"], p3_hits_a=p3c["hit"]["away"],
                p3_give_h=p3c["give"]["home"], p3_give_a=p3c["give"]["away"],
                p3_take_h=p3c["take"]["home"], p3_take_a=p3c["take"]["away"],
                p3_pen_h=p3c["pen"]["home"], p3_pen_a=p3c["pen"]["away"],
                p3_plays=sum(p3c[k]["home"] + p3c[k]["away"] for k in ["sog", "missed", "blocked", "hit", "give", "take", "fo", "pen", "goal"]),
            ))
        games_rows.append(dict(
            gid=gid, date=date, season=season, home=home, away=away,
            final_h=final_h, final_a=final_a, total=final_h + final_a,
            margin=final_h - final_a,
            n_pull_events=len(pull_events),
            coach_home=coach_for(coaches, home, date),
            coach_away=coach_for(coaches, away, date),
        ))
        if (fi + 1) % 1000 == 0:
            print(f"parsed {fi+1}/{len(files)} games elapsed={time.time()-t0:.1f}s", flush=True)
    gdf = pd.DataFrame(games_rows)
    bdf = pd.DataFrame(bin_rows)
    gdf.to_parquet(os.path.join(WORK, "pbp_games.parquet"), index=False)
    bdf.to_parquet(os.path.join(WORK, "pbp_bins.parquet"), index=False)
    print("games", gdf.shape, "bins", bdf.shape)
    print("seasons", gdf.season.value_counts().to_dict())
    print("pull events", int(bdf.pull_event.sum()), "en bins", int(bdf.en_goal.sum()),
          "trail_pulled_goals", int(bdf.trail_goal_pulled.sum()))
    print("date range", gdf.date.min(), gdf.date.max(), "n dates", gdf.date.nunique())
    print("elapsed", time.time() - t0)


if __name__ == "__main__":
    main()
