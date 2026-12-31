#!/usr/bin/env python3
"""
Stage 3: Deep Niche-Factor Forensics:
- Landry Shamet Dec 30, 2026 worked example (closest-defender splits, C&S vs pull-up, UTA defenders, altitude, PBP)
- Pre-holdout NBA boxscorematchupsv3 sample on 3PM/PTS YES misses
- Integer-boundary breakdown (NHL 1+ PTS vs NBA N+ continuity)
- Exact Dec 26-27 Taken vs Skipped pool comparison (ask-band controlled)
- Referee crew & Foul-environment check + named concrete examples for every causal tag
"""
import csv
import json
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path("/workspace/master-betting")
CACHE = Path("/tmp/causal_cache")

NBA_HDRS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
    "Referer": "https://www.nba.com/",
    "Origin": "https://www.nba.com",
    "Accept": "application/json",
}

def fetch_json(url, headers=NBA_HDRS, timeout=15):
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))

# ---------------------------------------------------------
# 1. Landry Shamet Dec 30, 2026 Worked Example
# ---------------------------------------------------------
print("=== 1. LANDRY SHAMET (DEC 30, 2026 — NYK @ UTA, 115-111) ===")
pbase = json.load(open(CACHE / "nba_stats/player_base.json"))["resultSets"][0]
pcs = json.load(open(CACHE / "nba_stats/pt_catchshoot.json"))["resultSets"][0]
ppu = json.load(open(CACHE / "nba_stats/pt_pullup.json"))["resultSets"][0]

shamet_id = None
for row in pbase["rowSet"]:
    d = dict(zip(pbase["headers"], row))
    if "shamet" in d["PLAYER_NAME"].lower():
        shamet_id = d["PLAYER_ID"]
        print(f"  2026-27 Season Base: GP={d['GP']}, MIN={d['MIN']}, PTS={d['PTS']}, FGA={d['FGA']}, FG%={d['FG_PCT']}, 3PM={d['FG3M']}, 3PA={d['FG3A']}, 3P%={d['FG3_PCT']}, PF={d['PF']}")
for row in pcs["rowSet"]:
    d = dict(zip(pcs["headers"], row))
    if "shamet" in d["PLAYER_NAME"].lower():
        print(f"  2026-27 Catch&Shoot: 3PM={d['CATCH_SHOOT_FG3M']}, 3PA={d['CATCH_SHOOT_FG3A']}, 3P%={d['CATCH_SHOOT_FG3_PCT']}, PTS={d['CATCH_SHOOT_PTS']}")
for row in ppu["rowSet"]:
    d = dict(zip(ppu["headers"], row))
    if "shamet" in d["PLAYER_NAME"].lower():
        print(f"  2026-27 Pull-Up:     3PM={d['PULL_UP_FG3M']}, 3PA={d['PULL_UP_FG3A']}, 3P%={d['PULL_UP_FG3_PCT']}, PTS={d['PULL_UP_PTS']}")

if shamet_id:
    try:
        sp_url = f"https://stats.nba.com/stats/playerdashptshots?DateFrom=&DateTo=&GameSegment=&LastNGames=0&LeagueID=00&Location=&Month=0&OpponentTeamID=0&Outcome=&PerMode=PerGame&Period=0&PlayerID={shamet_id}&Season=2026-27&SeasonSegment=&SeasonType=Regular+Season&TeamID=0&VsConference=&VsDivision="
        sj = fetch_json(sp_url, timeout=15)
        for rs in sj.get("resultSets", []):
            if rs["name"] in ("ClosestDefenderShooting", "ClosestDefender10ftPlusShooting", "GeneralShooting"):
                print(f"  Shamet {rs['name']}:")
                for row in rs["rowSet"]:
                    d = dict(zip(rs["headers"], row))
                    rng = d.get("CLOSE_DEF_DIST_RANGE") or d.get("SHOT_TYPE")
                    print(f"    {rng:22s}: FG3A={d.get('FG3A')}, FG3M={d.get('FG3M')}, FG3%={d.get('FG3_PCT')}, FG3A_FREQ={d.get('FG3A_FREQUENCY')}")
    except Exception as e:
        print(f"  playerdashptshots ERR: {e}")

# Check Utah Jazz wing defenders in BBall Index + CTG
bbi_path = ROOT / "data/_guardian_paid_feeds/bball_index/2026-12-26/defensive_grades_2026-12-26.csv"
print("  Utah Jazz defenders (BBall Index 2026-12-26):")
for row in csv.DictReader(open(bbi_path)):
    if (row.get("team") or "").upper() in ("UTA", "UTAH") and float(str(row.get("min") or "0").replace(",", "")) >= 200:
        print(f"    {row['player']:22s} | role={row['role_line']:38s} | grade={row['Defensive Talent Grade']} | PerimIso={row['Perimeter Isolation Defense']} ({row['Perimeter Isolation Defense pct']}) | D-LEBRON={row['D-LEBRON']}")

# Check Utah in ESPN 401910224 box score (who played big minutes for UTA?)
espn_s = fetch_json("https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event=401910224", headers={"User-Agent": "Mozilla/5.0"})
for tb in espn_s.get("boxscore", {}).get("players", []):
    if tb["team"]["abbreviation"] == "UTAH":
        print("  UTAH active rotation on Dec 30 (ESPN):")
        for grp in tb["statistics"]:
            lbls = grp["labels"]
            for ath in grp["athletes"]:
                if not ath.get("didNotPlay"):
                    st = dict(zip(lbls, ath.get("stats", [])))
                    pos = ath["athlete"].get("position", {}).get("abbreviation", "")
                    print(f"    {ath['athlete']['displayName']:22s} ({pos:2s}) MIN={st.get('MIN')} STL={st.get('STL')} BLK={st.get('BLK')} PF={st.get('PF')}")

# ---------------------------------------------------------
# 2. Pre-Holdout NBA boxscorematchupsv3 Sample (3PM YES Misses)
# ---------------------------------------------------------
print("\n=== 2. PRE-HOLDOUT NBA MATCHUP TRACKING (boxscorematchupsv3) ===")
rows = list(csv.DictReader(open(ROOT / "research/leg_veto/causal_postmortem_legs_2026-12-30.csv")))
nba_3pm_yes_miss = [r for r in rows if r["quadrant"] == "taken_miss" and r["sport"] == "NBA" and r["stat"] == "3PM" and r["side"] == "yes" and r["player_matched"]]
print(f"  Total pre-holdout NBA 3PM YES misses with matched player: {len(nba_3pm_yes_miss)}")
for r in nba_3pm_yes_miss[:12]:
    print(f"    {r['game_date']} {r['player_matched']:20s} ({r['player_team']} vs {r['opp_team']}) line={r['line']} actual={r['exp_val']} | MIN={r['actual_min']}/{r['proj_min']} | 3PT={r['fg3_made']}/{r['fg3_att']} (szn3PA={r['fg3_att_season']}, C&S={r['cs_3pa_share']}) | PF={r['fouls']} | oppTopPerim={r['opp_top_perim_name']}({r['opp_top_perim_pct']}%) | cause={r['primary_cause']}")

# Fetch NBA.com scoreboard for 4 distinct pre-holdout dates with 3PM YES misses and inspect boxscorematchupsv3
sample_dates = sorted({r["game_date"] for r in nba_3pm_yes_miss})[-4:]
for gdate in sample_dates:
    try:
        sb = fetch_json(f"https://stats.nba.com/stats/scoreboardv2?DayOffset=0&GameDate={gdate}&LeagueID=00", timeout=12)
        gh = sb["resultSets"][0]
        gmap = {}
        for rw in gh["rowSet"]:
            d = dict(zip(gh["headers"], rw))
            gmap[d["GAME_ID"]] = str(d.get("GAMECODE", ""))
        for r in nba_3pm_yes_miss:
            if r["game_date"] != gdate: continue
            ptm = r["player_team"].replace("GS","GSW").replace("NY","NYK").replace("SA","SAS").replace("NO","NOP").replace("UTAH","UTA").replace("WSH","WAS")
            gid = next((k for k, v in gmap.items() if ptm in v), None)
            if not gid: continue
            mj = fetch_json(f"https://stats.nba.com/stats/boxscorematchupsv3?GameID={gid}", timeout=12)
            bm = mj.get("boxScoreMatchups", {})
            defs = []
            for side in ("homeTeam", "awayTeam"):
                for pl in (bm.get(side, {}).get("players") or []):
                    for mu in (pl.get("matchups") or []):
                        mname = f"{mu.get('firstName','')} {mu.get('familyName','')}".strip()
                        if mname.lower() == r["player_matched"].lower():
                            st = mu.get("statistics", {})
                            pp = st.get("partialPossessions", 0) or 0
                            if pp >= 5:
                                defs.append((pp, f"{pl.get('firstName','')} {pl.get('familyName','')}", st.get("matchupThreePointersMade"), st.get("matchupThreePointersAttempted"), st.get("playerPoints")))
            defs.sort(reverse=True)
            if defs:
                top_str = ", ".join(f"{nm}({pp:.0f}poss,3PT={m3}/{a3},pts={pts})" for pp, nm, m3, a3, pts in defs[:3])
                print(f"  [MATCHUP {gdate}] {r['player_matched']} (0/{r['fg3_att']} 3PT): guarded by {top_str}")
    except Exception as e:
        print(f"  matchup {gdate} ERR: {e}")

# ---------------------------------------------------------
# 3. Integer-Boundary Split (NHL 1+ PTS vs NBA N+ Continuity)
# ---------------------------------------------------------
print("\n=== 3. EXACT-INTEGER BOUNDARY BREAKDOWN (71 TAKEN MISSES) ===")
t_miss = [r for r in rows if r["quadrant"] == "taken_miss"]
int_m = [r for r in t_miss if r["primary_cause"] == "settlement_integer_boundary"]
print("  By (sport, stat, line):", Counter((r["sport"], r["stat"], r["line"]) for r in int_m).most_common(15))

# ---------------------------------------------------------
# 4. Exact Dec 26-27 Apples-to-Apples Pool Comparison (Taken vs Skipped)
# ---------------------------------------------------------
print("\n=== 4. DEC 26-27 APPLES-TO-APPLES: TAKEN vs SKIPPED (PRE-HOLDOUT) ===")
pre_all = [json.loads(l) for l in open(ROOT / "research/leg_veto/pre_holdout_ge85.jsonl")]
taken_2627 = [r for r in pre_all if r["game_date"] in ("2026-12-26", "2026-12-27")]
sk_2627 = [r for r in rows if r["quadrant"].startswith("skipped_")]
print(f"  Dec 26-27 TAKEN (model_p>=0.85):   n={len(taken_2627):4d}, hits={sum(r['hit'] for r in taken_2627):4d} ({100*sum(r['hit'] for r in taken_2627)/len(taken_2627):.2f}%)")
print(f"  Dec 26-27 SKIPPED (all reasons):   n={len(sk_2627):4d}, hits={sum(int(r['hit']) for r in sk_2627):4d} ({100*sum(int(r['hit']) for r in sk_2627)/len(sk_2627):.2f}%)")
# Ask-band 0.85-0.95 apples-to-apples
t_band = [r for r in taken_2627 if r.get("side_ask") and 0.85 <= r["side_ask"] <= 0.95]
s_band = [r for r in sk_2627 if r["side_ask"] and 0.85 <= float(r["side_ask"]) <= 0.95]
print(f"  Dec 26-27 TAKEN (ask 0.85-0.95):   n={len(t_band):4d}, hits={sum(r['hit'] for r in t_band):4d} ({100*sum(r['hit'] for r in t_band)/len(t_band):.2f}%)")
print(f"  Dec 26-27 SKIPPED (ask 0.85-0.95): n={len(s_band):4d}, hits={sum(int(r['hit']) for r in s_band):4d} ({100*sum(int(r['hit']) for r in s_band)/len(s_band):.2f}%)")
by_sr_band = defaultdict(list)
for r in s_band: by_sr_band[r["skip_reason"]].append(r)
for sr, lst in sorted(by_sr_band.items(), key=lambda x: -len(x[1])):
    h = sum(int(r["hit"]) for r in lst)
    print(f"    ask 0.85-0.95 {sr:24s}: n={len(lst):4d} | hits={h:4d} ({100*h/len(lst):5.1f}%)")

# ---------------------------------------------------------
# 5. Referee Crew Check & Named Examples
# ---------------------------------------------------------
print("\n=== 5. NBA REFEREE CREW CHECK (TAKEN MISSES vs CONTROLS) ===")
ref_m, ref_h = Counter(), Counter()
for r in rows:
    if r["sport"] == "NBA" and r["refs"]:
        for rf in [x.strip() for x in r["refs"].split(";") if x.strip()]:
            if r["quadrant"] == "taken_miss": ref_m[rf] += 1
            elif r["quadrant"] == "taken_hit": ref_h[rf] += 1
ref_list = []
for rf in set(ref_m) | set(ref_h):
    tot = ref_m[rf] + ref_h[rf]
    if tot >= 12:
        ref_list.append((ref_m[rf]/tot, ref_m[rf], ref_h[rf], rf))
ref_list.sort(reverse=True)
print("  Highest miss-share NBA refs (n>=12):")
for rate, m, h, rf in ref_list[:6]:
    print(f"    {rf:22s}: misses={m:2d}, ctrl_hits={h:2d} ({100*rate:4.1f}% miss share)")

print("\n=== 6. CONCRETE NAMED EXAMPLES PER MAJOR CAUSE ===")
for cause in ("foul_trouble", "blowout_benched", "role_minutes_surge", "teammate_scratch_usage_shift", "pace_game_script", "cold_shooting_variance", "overtime"):
    ex = [r for r in t_miss if r["primary_cause"] == cause][:3]
    print(f"  [{cause}]:")
    for r in ex:
        print(f"    {r['game_date']} {r['sport']} {r['player_matched'] or r['game_code']} {r['stat']} {r['side'].upper()} {r['line']} (act={r['exp_val']}, ask={r['side_ask']}, mp={r['model_p']}) | MIN={r['actual_min']}/{r['proj_min']} PF={r['fouls']} margin={r['final_margin']} pace={r['game_pace']} kpT={r['kp_avg_tempo']}")

print("  [garbage_time_saved HITS]:")
for r in [x for x in rows if x["quadrant"] == "taken_hit" and x["primary_cause"] == "garbage_time_saved"][:4]:
    print(f"    {r['game_date']} {r['sport']} {r['player_matched']} {r['stat']} {r['side'].upper()} {r['line']} (act={r['exp_val']}, margin={r['final_margin']}, MIN={r['actual_min']}/{r['proj_min']})")
