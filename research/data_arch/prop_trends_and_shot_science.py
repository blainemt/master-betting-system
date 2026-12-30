#!/usr/bin/env python3
"""Generates ParlayScience-style NBA Shot Science + JaredRBlock-style Prop Trends + NCAAB Seasonality verification."""
import datetime as dt, os
import duckdb

ROOT = "/workspace/master-betting"
CATALOG = f"{ROOT}/data/lake/lake.duckdb"
OUT_DIR = f"{ROOT}/research/data_arch/reports"
os.makedirs(OUT_DIR, exist_ok=True)
OUT_MD = f"{OUT_DIR}/nba_shot_science_and_trends.md"
NOW_PT = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S PT")

def main():
    con = duckdb.connect(CATALOG, read_only=True)
    max_shot_s = con.execute("SELECT MAX(season) FROM gold_nba_shot_science_defenses").fetchone()[0]
    ra_torched = con.execute(f"SELECT team_name, ROUND(ra_opp_fg_pct*100,1), ra_opp_fga, ROUND(paint_opp_fg_pct*100,1), ROUND(atb3_opp_fg_pct*100,1) FROM gold_nba_shot_science_defenses WHERE season={max_shot_s} ORDER BY ra_opp_fg_pct DESC LIMIT 5").fetchall()
    atb3_torched = con.execute(f"SELECT team_name, ROUND(atb3_opp_fg_pct*100,1), atb3_opp_fga, ROUND(corner3_opp_fg_pct*100,1) FROM gold_nba_shot_science_defenses WHERE season={max_shot_s} ORDER BY atb3_opp_fg_pct DESC LIMIT 5").fetchall()
    hot_pts = con.execute("SELECT player_name, team_name, l10_avg_min, l5_min_floor, l10_pts, l10_pts_15p_hits, l10_games FROM gold_nba_prop_trends WHERE minutes_role_tier='SOLID_ROTATION' AND l10_games=10 AND l10_pts_15p_hits>=9 ORDER BY l10_pts_15p_hits DESC, l10_pts DESC LIMIT 10").fetchall()
    under_3s = con.execute("SELECT player_name, team_name, l10_avg_min, l10_fg3m, l10_3pm_u3_hits, l10_games FROM gold_nba_prop_trends WHERE minutes_role_tier='SOLID_ROTATION' AND l10_games=10 AND l10_3pm_u3_hits>=9 AND l10_fg3m>=0.5 ORDER BY l10_3pm_u3_hits DESC, l10_avg_min DESC LIMIT 10").fetchall()
    ncaab_regimes = con.execute("""
        SELECT seasonality_regime, COUNT(*)/2 AS games, ROUND(AVG(l5_tempo),2), ROUND(AVG(tempo_decay_vs_season),2), ROUND(AVG(game_total),2)
        FROM gold_ncaab_team_features
        WHERE season BETWEEN 2014 AND 2026 AND is_holdout=0 AND is_home=1 AND l5_tempo IS NOT NULL
        GROUP BY 1
        ORDER BY CASE seasonality_regime WHEN 'nov_baseline' THEN 1 WHEN 'dec1_7_under_cliff' THEN 2 WHEN 'dec8_14_over_surge' THEN 3 WHEN 'dec15_31_mid' THEN 4 WHEN 'jan1_7_fav_act1' THEN 5 WHEN 'jan8_14_over_act2' THEN 6 WHEN 'jan15_31_under_act3' THEN 7 WHEN 'feb_conf' THEN 8 ELSE 9 END
    """).fetchall()
    lines = [
        f"# NBA Shot Science, Prop Trends & NCAAB Seasonality Report ({NOW_PT})", "",
        f"## 1. NBA Shot Science — Defenses Getting Torched (Season {max_shot_s}, ParlayScience-style)",
        "### Rim / Restricted Area (Top 5 Most Vulnerable)",
        "| Team | Opp Rim FG% | Opp Rim FGA | Opp Non-RA Paint FG% | Opp ATB 3P% |",
        "|---|---:|---:|---:|---:|",
    ]
    for r in ra_torched: lines.append(f"| {r[0]} | {r[1]}% | {r[2]:.0f} | {r[3]}% | {r[4]}% |")
    lines += ["", "### Above-the-Break 3PT (Top 5 Most Vulnerable)", "| Team | Opp ATB 3P% | Opp ATB 3PA | Opp Corner 3P% |", "|---|---:|---:|---:|"]
    for r in atb3_torched: lines.append(f"| {r[0]} | {r[1]}% | {r[2]:.0f} | {r[3]}% |")
    lines += ["", "## 2. Active NBA Prop Trends (JaredRBlock-style, SOLID_ROTATION Minutes-Gated Only)", "### 15+ Points Floor Streaks (>=9/10 L10)", "| Player | Team | L10 Min | L5 Min Floor | L10 PPG | 15+ Hits (L10) |", "|---|---|---:|---:|---:|---:|"]
    for r in hot_pts: lines.append(f"| {r[0]} | {r[1]} | {r[2]} | {r[3]} | {r[4]} | {r[5]}/{r[6]} |")
    lines += ["", "### Under 3 Threes Streaks (>=9/10 L10, NO-high candidate pool)", "| Player | Team | L10 Min | L10 3PM | Under 3 Hits (L10) |", "|---|---|---:|---:|---:|"]
    for r in under_3s: lines.append(f"| {r[0]} | {r[1]} | {r[2]} | {r[3]} | {r[4]}/{r[5]} |")
    lines += ["", "## 3. NCAAB Seasonality & Tempo Decay Verification (2014-2026 Pre-Holdout)", "| Regime | Games | Avg L5 Tempo | Tempo Decay vs Season | Avg Game Total |", "|---|---:|---:|---:|---:|"]
    for r in ncaab_regimes: lines.append(f"| {r[0]} | {int(r[1]):,} | {r[2]} | {r[3]:+.2f} | {r[4]} |")
    with open(OUT_MD, "w") as f: f.write("\n".join(lines) + "\n")
    con.close()
    print("\n".join(lines))

if __name__ == "__main__":
    main()