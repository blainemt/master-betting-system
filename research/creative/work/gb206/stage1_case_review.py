
import os, re, json, duckdb
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
os.chdir(ROOT)
OUT = "research/creative/work/gb206"

ldf = pd.read_parquet(f"{OUT}/stage1_real_legs.parquet")
print(f"Loaded {len(ldf)} real leg rows ({ldf['leg_won'].sum()} won, {(~ldf['leg_won']).sum()} lost)")
print(f"Date range: {ldf['game_date'].dropna().min()} .. {ldf['game_date'].dropna().max()}")

# Deduplicate to unique (leg_ticker, side) for box-score attribution, keeping total dollar_loss_attr and exposure count
ulegs = ldf.groupby(["leg_ticker", "side"], as_index=False).agg(
    sport=("sport", "first"),
    mtype=("mtype", "first"),
    is_prot=("is_prot", "first"),
    game_key=("game_key", "first"),
    game_date=("game_date", "first"),
    teams_str=("teams_str", "first"),
    sub=("sub", "first"),
    line=("line", "first"),
    leg_won=("leg_won", "min"),  # if any lost, it lost
    n_tickets=("ticket_ticker", "nunique"),
    mean_ask=("ask", "mean"),
    mean_model_p=("model_p", "mean"),
    total_lost_dollars=("dollar_loss_attr", "sum"),
    mean_same_game_legs=("same_game_legs", "mean"),
    max_same_player_legs=("same_player_legs", "max"),
)

# Join NBA player props to lake.duckdb nba_player_box + nba_team_box + L10 rolling pre-game minutes!
dc = duckdb.connect("data/lake/lake.duckdb", read_only=True)

# Pull NBA player box from 2026-10-01 onwards with rolling L10 pre-game minutes, pts, reb, ast, 3pt
nba_pb = dc.execute("""
    WITH base AS (
        SELECT
            CAST(game_date AS VARCHAR) AS game_date,
            game_id,
            team_id,
            UPPER(REGEXP_REPLACE(athlete_display_name, '[^A-Za-z]', '', 'g')) AS name_norm,
            athlete_display_name,
            CAST(COALESCE(minutes, 0) AS DOUBLE) AS minutes,
            CAST(COALESCE(points, 0) AS DOUBLE) AS pts,
            CAST(COALESCE(rebounds, 0) AS DOUBLE) AS reb,
            CAST(COALESCE(assists, 0) AS DOUBLE) AS ast,
            CAST(COALESCE(three_point_field_goals_made, 0) AS DOUBLE) AS fg3m,
            CAST(COALESCE(three_point_field_goals_attempted, 0) AS DOUBLE) AS fg3a,
            CAST(COALESCE(field_goals_made, 0) AS DOUBLE) AS fgm,
            CAST(COALESCE(field_goals_attempted, 0) AS DOUBLE) AS fga,
            CAST(COALESCE(fouls, 0) AS DOUBLE) AS fouls,
            COALESCE(starter, false) AS starter,
            COALESCE(did_not_play, false) AS dnp
        FROM main.nba_player_box
        WHERE game_date >= DATE '2026-10-01'
    ),
    rolled AS (
        SELECT *,
            AVG(CASE WHEN minutes > 0 THEN minutes END) OVER (
                PARTITION BY athlete_display_name ORDER BY game_date, game_id
                ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING
            ) AS l10_min,
            STDDEV_SAMP(CASE WHEN minutes > 0 THEN minutes END) OVER (
                PARTITION BY athlete_display_name ORDER BY game_date, game_id
                ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING
            ) AS l10_min_sd,
            COUNT(CASE WHEN minutes > 0 THEN 1 END) OVER (
                PARTITION BY athlete_display_name ORDER BY game_date, game_id
                ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING
            ) AS l10_gp
        FROM base
    )
    SELECT r.*,
           ABS(t.margin) AS game_abs_margin,
           t.margin AS team_margin,
           t.pts + t.opp_pts AS game_total_pts,
           t.is_b2b,
           t.rest_days
    FROM rolled r
    LEFT JOIN main.gold_nba_team_features t
      ON CAST(t.game_id AS VARCHAR) = CAST(r.game_id AS VARCHAR) AND CAST(t.team_id AS VARCHAR) = CAST(r.team_id AS VARCHAR)
    WHERE r.game_date >= '2026-11-25'
""").df()

# Pull NBA team games for spread/total/ML attribution
nba_tg = dc.execute("""
    SELECT CAST(game_date AS VARCHAR) AS game_date, game_id, team_abbr, opp_team_abbr,
           is_home, pts, opp_pts, margin, pts + opp_pts AS game_total, win, rest_days, is_b2b
    FROM main.gold_nba_team_features
    WHERE game_date >= DATE '2026-11-25'
""").df()

# Pull NHL player box from 2026-10-01 onwards with rolling L10 TOI / pts / ast / goals / sog
nhl_pb = dc.execute("""
    SELECT game_date, game_id, team_abbrev, player_name,
           UPPER(REGEXP_REPLACE(player_name, '[^A-Za-z]', '', 'g')) AS name_norm,
           CAST(COALESCE(goals, 0) AS DOUBLE) AS goals,
           CAST(COALESCE(assists, 0) AS DOUBLE) AS ast,
           CAST(COALESCE(points, 0) AS DOUBLE) AS pts,
           CAST(COALESCE(shots_on_goal, 0) AS DOUBLE) AS sog,
           CAST(COALESCE(pim, 0) AS DOUBLE) AS pim
    FROM main.nhl_player_box
    WHERE game_date >= '2026-11-25'
""").df()

dc.close()

print(f"Pulled box scores: nba_pb={len(nba_pb)}, nba_tg={len(nba_tg)}, nhl_pb={len(nhl_pb)}")

# Helper to match Kalshi sub e.g. MIABADEBAYO13 -> last name + first initial
def extract_player_key(sub):
    # sub looks like MIABADEBAYO13 or LACMSTRUSSF or BOSJTATUM0
    s = re.sub(r"\d+$", "", str(sub or "").upper())
    if len(s) <= 4: return "", ""
    team = s[:3]
    rest = s[3:]
    # rest = first initial + last name
    return team, rest

# Build lookup index on nba_pb by (game_date, first_init + last_name_norm)
def make_name_key(full_name):
    parts = re.sub(r"[^A-Za-z ]", "", str(full_name or "")).upper().split()
    if len(parts) < 2: return "".join(parts)
    # Handle Jr/III/II
    if parts[-1] in ("JR", "SR", "II", "III", "IV") and len(parts) >= 3:
        last = parts[-2]
    else:
        last = parts[-1]
    return parts[0][0] + last

nba_pb["pkey"] = nba_pb["athlete_display_name"].map(make_name_key)
nhl_pb["pkey"] = nhl_pb["player_name"].map(make_name_key)

nba_lookup = {}
for row in nba_pb.itertuples(index=False):
    nba_lookup[(row.game_date, row.pkey)] = row
    # Also match without first initial (last name only, if unique)
nhl_lookup = {}
for row in nhl_pb.itertuples(index=False):
    nhl_lookup[(row.game_date, row.pkey)] = row

# Attribute NBA player prop lost legs AND won legs!
nba_props = ulegs[(ulegs["sport"] == "NBA") & (ulegs["mtype"].isin(["PTS", "REB", "AST", "3PT", "PRA"]))].copy()
matched_rows = []
for r in nba_props.itertuples(index=False):
    _, rest = extract_player_key(r.sub)
    box = nba_lookup.get((r.game_date, rest))
    if box is None and len(rest) > 4:
        # Try stripping trailing suffix F/G/C
        box = nba_lookup.get((r.game_date, rest[:-1]))
    if box is None:
        continue
    if r.mtype == "PTS": actual = box.pts
    elif r.mtype == "REB": actual = box.reb
    elif r.mtype == "AST": actual = box.ast
    elif r.mtype == "3PT": actual = box.fg3m
    elif r.mtype == "PRA": actual = box.pts + box.reb + box.ast
    else: actual = np.nan

    line = r.line if pd.notna(r.line) else np.nan
    # Kalshi "10+" means >= 10 (i.e. 9.5). Margin of clearance:
    # YES wins if actual >= line; margin = actual - line (>=0 means win, <0 means miss by |margin|)
    # NO wins if actual < line; margin = (line - 1) - actual (>=0 means win, <0 means miss by |margin|)
    if r.side == "yes":
        clearance = actual - line if pd.notna(line) else np.nan
    else:
        clearance = (line - 1.0) - actual if pd.notna(line) else np.nan

    min_ratio = (box.minutes / box.l10_min) if (pd.notna(box.l10_min) and box.l10_min > 5) else np.nan

    # Classify loss cause
    cause = "WIN"
    if not r.leg_won:
        if r.side == "yes":
            if box.dnp or box.minutes < 10:
                cause = "DNP_OR_EARLY_EXIT(<10m)"
            elif pd.notna(min_ratio) and min_ratio < 0.70 and pd.notna(box.game_abs_margin) and box.game_abs_margin >= 15:
                cause = "BLOWOUT_MINUTES_CUT"
            elif box.fouls >= 5 and (pd.notna(min_ratio) and min_ratio < 0.85):
                cause = "FOUL_TROUBLE"
            elif pd.notna(min_ratio) and min_ratio < 0.75:
                cause = "MINUTES_COLLAPSE_NON_BLOWOUT"
            elif pd.notna(clearance) and clearance >= -2:
                cause = "VARIANCE_CLOSE_MISS(1-2_units)"
            else:
                cause = "COLD_SHOOTING_OR_USAGE_DROP"
        else:
            # NO lost => player EXCEEDED the high ceiling!
            if pd.notna(min_ratio) and min_ratio > 1.15:
                cause = "NO_CEILING_BLOWN_MINUTES_SPIKE"
            elif pd.notna(clearance) and clearance >= -2:
                cause = "NO_CEILING_CLOSE_MISS(1-2_units)"
            else:
                cause = "NO_CEILING_BLOWN_EFFICIENCY_SPIKE"

    matched_rows.append(dict(
        leg_ticker=r.leg_ticker, side=r.side, mtype=r.mtype, game_date=r.game_date,
        player=box.athlete_display_name, line=line, actual=actual, clearance=clearance,
        leg_won=r.leg_won, n_tickets=r.n_tickets, total_lost_dollars=r.total_lost_dollars,
        minutes=box.minutes, l10_min=box.l10_min, l10_min_sd=box.l10_min_sd, min_ratio=min_ratio,
        fouls=box.fouls, starter=box.starter, game_abs_margin=box.game_abs_margin,
        is_b2b=box.is_b2b, rest_days=box.rest_days, cause=cause,
        mean_ask=r.mean_ask, mean_model_p=r.mean_model_p,
        same_game_legs=r.mean_same_game_legs
    ))

mdf = pd.DataFrame(matched_rows)
print(f"\nNBA Prop box-score matched: {len(mdf)}/{len(nba_props)} unique legs ({(~mdf['leg_won']).sum()} lost, {mdf['leg_won'].sum()} won)")

print("\n=== NBA PROP LOSS TAXONOMY (UNIQUE LOST LEGS + DOLLAR IMPACT) ===")
lost = mdf[~mdf["leg_won"]]
tax = lost.groupby(["side", "cause"]).agg(
    n_unique=("leg_ticker", "size"),
    n_ticket_hits=("n_tickets", "sum"),
    lost_dollars=("total_lost_dollars", "sum"),
    avg_min=("minutes", "mean"),
    avg_l10_min=("l10_min", "mean"),
    avg_clearance=("clearance", "mean"),
    avg_abs_margin=("game_abs_margin", "mean"),
).sort_values("lost_dollars", ascending=False)
tax["pct_losses"] = (100 * tax["n_unique"] / len(lost)).round(1)
print(tax.to_string())

print("\n=== WINNERS vs LOSERS: PRE-GAME & IN-GAME FEATURE COMPARISON (NBA PROPS) ===")
for side in ["yes", "no"]:
    sub = mdf[mdf["side"] == side]
    print(f"\n--- Side={side.upper()} (n={len(sub)}, win={sub['leg_won'].sum()}, loss={(~sub['leg_won']).sum()}) ---")
    comp = sub.groupby("leg_won").agg(
        n=("leg_ticker", "size"),
        l10_min=("l10_min", "mean"),
        l10_min_sd=("l10_min_sd", "mean"),
        actual_min=("minutes", "mean"),
        min_ratio=("min_ratio", "mean"),
        fouls=("fouls", "mean"),
        abs_margin=("game_abs_margin", "mean"),
        b2b_rate=("is_b2b", "mean"),
        starter_rate=("starter", "mean"),
        mean_ask=("mean_ask", "mean"),
        mean_clearance=("clearance", "mean"),
    )
    print(comp.to_string())

print("\n=== TOP 15 MOST COSTLY LOST NBA PROP LEGS (CASE REVIEW) ===")
cols_show = ["game_date", "player", "mtype", "side", "line", "actual", "minutes", "l10_min", "fouls", "game_abs_margin", "total_lost_dollars", "cause"]
print(lost.sort_values("total_lost_dollars", ascending=False)[cols_show].head(15).to_string(index=False))

# Check correlation cascades on real tickets: when a ticket loses, how often do >=2 legs from the SAME game fail?
lost_tks = ldf[~ldf["leg_won"]].groupby(["ticket_ticker", "game_key"]).size().reset_index(name="n_lost_same_game")
print("\n=== CORRELATION CASCADE ON LOST TICKETS ===")
print(lost_tks["n_lost_same_game"].value_counts().sort_index().to_string())

mdf.to_parquet(f"{OUT}/stage1_nba_props_attributed.parquet", index=False)
