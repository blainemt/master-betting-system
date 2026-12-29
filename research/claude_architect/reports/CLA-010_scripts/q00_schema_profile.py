"""CLA-010 q00: schema + key profile of the 5 paid-feed snapshots (read-only CSV, no DBs).

NOT EXECUTED: the CLA-010 worker sandbox denied Python, so this script was written but never run.
The report's numbers came from shell cut/sort and hand arithmetic. Ticket C10-02 should run this
(read-only) and compare its output with report sections 1.1-1.2 before relying on either.
"""
import glob
import os
import re

import pandas as pd

ROOT = "/workspace/master-betting/data/_guardian_paid_feeds"
pd.set_option("display.width", 250)
pd.set_option("display.max_columns", 200)
pd.set_option("display.max_colwidth", 40)


def load(path):
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def prof(path, keys):
    df = load(path)
    rel = os.path.relpath(path, ROOT)
    print("=" * 110)
    print(rel, "rows", len(df), "cols", df.shape[1])
    blank = {c: int((df[c].isin(["", "NULL", "NA", "NaN"])).sum()) for c in df.columns}
    blank = {c: v for c, v in blank.items() if v}
    print("  blank/NULL counts:", blank if blank else "none")
    for k in keys:
        ks = [x for x in k if x in df.columns]
        if len(ks) != len(k):
            print("  key", k, "MISSING COLS")
            continue
        d = df.duplicated(ks, keep=False)
        print("  key", ks, "unique" if not d.any() else f"DUP rows={int(d.sum())}")
        if d.any():
            print(df.loc[d, ks + [c for c in df.columns if c not in ks][:4]].sort_values(ks).head(12).to_string(index=False))
    fmt = {}
    for c in df.columns:
        s = df[c]
        if s.str.endswith("%").any():
            fmt[c] = "pct_str"
        elif s.str.match(r"^\+\d").any():
            fmt[c] = "signed_str"
        elif s.str.match(r"^[A-F][+-]?$").any():
            fmt[c] = "letter"
    print("  special formats:", fmt if fmt else "none")
    return df


dfs = {}
for src in sorted(os.listdir(ROOT)):
    d = os.path.join(ROOT, src)
    if not os.path.isdir(d):
        continue
    print("\n\n########", src, "snapshots:", sorted(os.listdir(d)))
    for f in sorted(glob.glob(os.path.join(d, "*", "*.csv"))):
        name = os.path.basename(f)
        if src == "cleaning_the_glass":
            keys = [["Team"]] if name.startswith("league") else [["Player"], ["Player", "Team"]]
        elif src == "bball_index":
            keys = [["player_url"], ["player"], ["player", "team"]]
        elif src == "evolving_hockey":
            keys = [["Player"], ["Player", "Team"], ["Player", "Team", "Position"]]
        elif src == "pff":
            keys = [["player_id"], ["player_id", "team_name"], ["player"]]
        else:
            keys = [["TeamName"], ["Season", "TeamName"]]
        dfs[(src, name)] = prof(f, keys)

# ---- per-source details
print("\n\n######## DETAILS")
for (src, name), df in dfs.items():
    for c in ("Team", "team", "team_name", "Position", "position", "Pos", "Season", "season", "off_archetype"):
        if c in df.columns and df[c].nunique() <= 80:
            vc = df[c].value_counts()
            print(f"{src}/{name} [{c}] n={df[c].nunique()}: {dict(vc.head(45))}")


def num(s):
    return pd.to_numeric(s.str.replace("%", "", regex=False).str.replace("+", "", regex=False), errors="coerce")


print("\n\n######## EXPOSURE COLUMNS (quantiles)")
exp_cols = {
    "cleaning_the_glass": ["MIN", "MPG", "W", "L"],
    "bball_index": ["min", "age"],
    "evolving_hockey": ["GP", "TOI", "TOI_All", "TOI_EV", "FA_EV"],
    "pff": ["player_game_count", "targets", "routes", "pass_rush_opp", "snap_counts_pass_block", "dropbacks",
            "snap_counts_coverage", "attempts", "snap_counts_pass_rush", "snap_counts_offense"],
}
for (src, name), df in dfs.items():
    for c in exp_cols.get(src, []):
        if c in df.columns:
            x = num(df[c])
            print(f"{src}/{name} {c}: n={x.notna().sum()} min={x.min()} q10={x.quantile(.1):.1f} q50={x.quantile(.5):.1f} "
                  f"q90={x.quantile(.9):.1f} max={x.max()}")

print("\n\n######## CROSSWALK MATCH RATES")


def norm(s):
    import unicodedata
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = s.lower()
    s = re.sub(r"[.'`]", "", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", s)
    s = re.sub(r"[^a-z ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


ctg_p = dfs[("cleaning_the_glass", "players_offensive_overview_12_26_2026.csv")]
ctg_o = dfs[("cleaning_the_glass", "players_onoff_efficiency_12_26_2026.csv")]
bbi = dfs[("bball_index", "lebron_2026-12-26.csv")]
bbo = dfs[("bball_index", "offensive_grades_2026-12-26.csv")]
bbd = dfs[("bball_index", "defensive_grades_2026-12-26.csv")]
print("CTG overview vs onoff exact (Player,Team):",
      len(set(zip(ctg_p.Player, ctg_p.Team)) & set(zip(ctg_o.Player, ctg_o.Team))), "/", len(ctg_p), len(ctg_o))
print("BBI lebron vs off vs def player_url sets equal:", set(bbi.player_url) == set(bbo.player_url) == set(bbd.player_url))
a = set(ctg_p.Player)
b = set(bbi.player)
print("CTG->BBI exact name:", len(a & b), "/", len(a))
an = {norm(x): x for x in a}
bn = {norm(x): x for x in b}
print("CTG->BBI normalised name:", len(set(an) & set(bn)), "/", len(an), " norm collisions CTG", len(a) - len(an), "BBI", len(b) - len(bn))
miss = sorted(set(an) - set(bn))
print("  CTG unmatched after norm (first 25):", [an[m] for m in miss[:25]])
# name+team
ap = set(zip(ctg_p.Player.map(norm), ctg_p.Team))
bp = set(zip(bbi.player.map(norm), bbi.team))
print("CTG->BBI norm name+team:", len(ap & bp), "/", len(ap))
tm = sorted(set(ctg_p.Team) ^ set(bbi.team))
print("  team code symmetric diff CTG vs BBI:", tm)
both = pd.merge(ctg_p.assign(k=ctg_p.Player.map(norm)), bbi.assign(k=bbi.player.map(norm)), on="k", suffixes=("_ctg", "_bbi"))
both["dmin"] = num(both["MIN"]) - num(both["min"])
print("  CTG MIN - BBI min (matched): mean %.1f sd %.1f q05 %.1f q50 %.1f q95 %.1f" % (
    both.dmin.mean(), both.dmin.std(), both.dmin.quantile(.05), both.dmin.quantile(.5), both.dmin.quantile(.95)))
print("  team disagree among matched:", int((both.Team != both.team).sum()), "of", len(both))
print(both.loc[both.Team != both.team, ["Player", "Team", "team", "MIN", "min"]].head(15).to_string(index=False))
print("  CTG team-file names:", sorted(dfs[("cleaning_the_glass", "league_four_factors_12_26_2026.csv")].Team))
print("  CTG player-file team codes:", sorted(set(ctg_p.Team)))

g = dfs[("evolving_hockey", "EH_gar_sk_stats_regular_2026-12-26.csv")]
r = dfs[("evolving_hockey", "EH_rapm_sk_stats_ev_regular_2026-12-26.csv")]
gl = dfs[("evolving_hockey", "EH_gar_gl_stats_regular_2026-12-26.csv")]
kg = set(zip(g.Player, g.Team, g.Position))
kr = set(zip(r.Player, r.Team, r.Position))
print("EH GAR vs RAPM (Player,Team,Position):", len(kg & kr), "GAR", len(kg), "RAPM", len(kr))
print("  only GAR:", sorted(kg - kr)[:10], " only RAPM:", sorted(kr - kg)[:10])
print("  EH team codes:", sorted(set(g.Team)))
print("  EH multi-team rows (contains '/'):", int(g.Team.str.contains("/").sum()), "goalies", int(gl.Team.str.contains("/").sum()))
print("  EH Position values:", dict(g.Position.value_counts()))

pf = {n: d for (s, n), d in dfs.items() if s == "pff"}
ids = {n: set(d.player_id) for n, d in pf.items()}
for n1 in pf:
    for n2 in pf:
        if n1 < n2:
            print(f"PFF id overlap {n1} & {n2}: {len(ids[n1] & ids[n2])}")
allp = pd.concat([d[["player_id", "player", "team_name", "franchise_id", "position"]].assign(f=n) for n, d in pf.items()])
x = allp.groupby("player_id").agg(nteam=("team_name", "nunique"), nname=("player", "nunique"), npos=("position", "nunique"))
print("PFF ids with >1 team across files:", int((x.nteam > 1).sum()), " >1 name:", int((x.nname > 1).sum()), " >1 position:", int((x.npos > 1).sum()))
tf = allp.groupby("team_name").franchise_id.nunique()
print("PFF team_name -> franchise_id 1:1:", bool((tf == 1).all()), " teams:", len(tf))
print("PFF team_name/franchise:", sorted(set(zip(allp.team_name, allp.franchise_id)), key=lambda t: int(t[1])))
print("PFF dup names with different ids:", int((allp.drop_duplicates(["player_id"]).player.duplicated(keep=False)).sum()))

kp = {n: d for (s, n), d in dfs.items() if s == "kenpom"}
base = set(kp["summary27.csv"].TeamName)
for n, d in kp.items():
    print("KenPom", n, "TeamName set equal to summary:", set(d.TeamName) == base, "Season:", sorted(set(d.Season)))
print("KenPom sample names:", sorted(base)[:12], "...", [t for t in sorted(base) if "St." in t][:8], [t for t in sorted(base) if "&" in t or "'" in t or "(" in t])
