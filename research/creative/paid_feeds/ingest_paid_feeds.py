#!/usr/bin/env python3
"""Ingest Blaine's paid feeds into the lake as bronze, silver and gold point-in-time tables.

Raw snapshots under data/_guardian_paid_feeds/ are read only.
Bronze: every raw CSV row, tagged with source, dataset, snapshot_date, captured_at.
Silver: normalized rows from research/matchup_features/cos100_paid_feeds/normalized/<date>/ when present,
        otherwise bronze rows, with as_of_date and qualifies_for_target_date_ge = as_of_date + 1 day.
Gold: one point-in-time row per source entity per snapshot, restricted to modeling columns,
      plus a freshness report.
"""
import hashlib, json, os
from datetime import datetime, timedelta, timezone
from pathlib import Path
import duckdb

REPO = Path("/workspace/master-betting")
RAW = REPO / "data/_guardian_paid_feeds"
NORM = REPO / "research/matchup_features/cos100_paid_feeds/normalized"
LAKE = REPO / "data/lake"
SOURCES = ["kenpom", "cleaning_the_glass", "bball_index", "evolving_hockey", "pff"]
PT = timezone(timedelta(hours=-8))

def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def snapshot_dates(src):
    d = RAW / src
    if not d.exists():
        return []
    return sorted(p.name for p in d.iterdir() if p.is_dir() and len(p.name) == 10)

def main():
    con = duckdb.connect()
    con.execute("SET memory_limit='700MB'; SET threads=2;")
    bronze_dir = LAKE / "layer=bronze" / "paid_feeds"
    silver_dir = LAKE / "layer=silver" / "paid_feeds"
    gold_dir = LAKE / "layer=gold" / "paid_feeds"
    for d in (bronze_dir, silver_dir, gold_dir):
        d.mkdir(parents=True, exist_ok=True)

    report = {"built_at_pt": datetime.now(PT).isoformat(timespec="seconds"), "sources": {}}
    bronze_parts, silver_parts = [], []

    for src in SOURCES:
        info = {"snapshots": [], "bronze_rows": 0, "silver_rows": 0}
        for day in snapshot_dates(src):
            sdir = RAW / src / day
            files = sorted(p for p in sdir.glob("*.csv"))
            man = sdir / "manifest.json"
            captured = None
            if man.exists():
                try:
                    captured = json.loads(man.read_text()).get("captured_at_utc")
                except Exception:
                    captured = None
            snap = {"date": day, "files": len(files), "captured_at_utc": captured, "rows": 0}
            for f in files:
                dataset = f.stem
                out = bronze_dir / f"source={src}" / f"snapshot={day}"
                out.mkdir(parents=True, exist_ok=True)
                dest = out / f"{dataset}.parquet"
                con.execute(f"""
                    COPY (
                      SELECT '{src}' AS source, '{dataset}' AS dataset, DATE '{day}' AS snapshot_date,
                             {("'" + captured + "'") if captured else "NULL"} AS captured_at_utc,
                             '{f.name}' AS raw_file, '{sha256(f)}' AS content_sha256,
                             row_number() OVER () AS raw_row, *
                      FROM read_csv_auto('{f}', header=true, all_varchar=true)
                    ) TO '{dest}' (FORMAT PARQUET)
                """)
                n = con.execute(f"SELECT count(*) FROM '{dest}'").fetchone()[0]
                snap["rows"] += n
                bronze_parts.append(str(dest))
            info["snapshots"].append(snap)
            info["bronze_rows"] += snap["rows"]

            nd = NORM / day
            if nd.exists():
                for p in sorted(nd.glob(f"{src}__*.parquet")):
                    out = silver_dir / f"source={src}" / f"snapshot={day}"
                    out.mkdir(parents=True, exist_ok=True)
                    dest = out / p.name
                    cols = [r[0] for r in con.execute(f"DESCRIBE SELECT * FROM '{p}'").fetchall()]
                    if "as_of_date" in cols:
                        con.execute(f"COPY (SELECT * FROM '{p}') TO '{dest}' (FORMAT PARQUET)")
                    else:
                        con.execute(f"""COPY (SELECT DATE '{day}' AS as_of_date,
                            DATE '{day}' + INTERVAL 1 DAY AS qualifies_for_target_date_ge, * FROM '{p}')
                            TO '{dest}' (FORMAT PARQUET)""")
                    silver_parts.append(str(dest))
                    info["silver_rows"] += con.execute(f"SELECT count(*) FROM '{dest}'").fetchone()[0]
        if info["snapshots"]:
            info["newest_snapshot"] = info["snapshots"][-1]["date"]
            newest = datetime.strptime(info["newest_snapshot"], "%Y-%m-%d").date()
            info["age_days"] = (datetime.now(PT).date() - newest).days
        report["sources"][src] = info

    # Gold point-in-time tables
    gold = {}
    def gold_write(name, sql):
        dest = gold_dir / f"{name}.parquet"
        con.execute(f"COPY ({sql}) TO '{dest}' (FORMAT PARQUET)")
        gold[name] = con.execute(f"SELECT count(*) FROM '{dest}'").fetchone()[0]

    kp = sorted((silver_dir / "source=kenpom").glob("snapshot=*/kenpom__summary.parquet"))
    if kp:
        files = ",".join(f"'{p}'" for p in kp)
        gold_write("kenpom_team_ratings_pit", f"""
            SELECT CAST(as_of_date AS DATE) AS as_of_date,
                   CAST(qualifies_for_target_date_ge AS DATE) AS qualifies_for_target_date_ge,
                   entity_name AS team, canonical_id, canonical_name,
                   TRY_CAST(v_adjtempo AS DOUBLE) AS adj_tempo,
                   TRY_CAST(v_adjoe AS DOUBLE) AS adj_oe,
                   TRY_CAST(v_adjde AS DOUBLE) AS adj_de,
                   TRY_CAST(v_adjem AS DOUBLE) AS adj_em,
                   TRY_CAST(v_tempo AS DOUBLE) AS tempo
            FROM read_parquet([{files}], union_by_name=true)
        """)
    # four factors from kenpom offense/defense if present
    koff = sorted((silver_dir / "source=kenpom").glob("snapshot=*/kenpom__offense.parquet"))
    if koff:
        files = ",".join(f"'{p}'" for p in koff)
        cols = [r[0] for r in con.execute(f"DESCRIBE SELECT * FROM read_parquet([{files}], union_by_name=true)").fetchall()]
        gold["kenpom_offense_columns"] = [c for c in cols if c.startswith("v_")]
    kdef = sorted((silver_dir / "source=kenpom").glob("snapshot=*/kenpom__defense.parquet"))
    if koff and kdef:
        fo = ",".join(f"'{p}'" for p in koff)
        fd = ",".join(f"'{p}'" for p in kdef)
        gold_write("kenpom_four_factors_pit", f"""
            SELECT CAST(o.as_of_date AS DATE) AS as_of_date,
                   CAST(o.qualifies_for_target_date_ge AS DATE) AS qualifies_for_target_date_ge,
                   o.entity_name AS team, o.canonical_id, o.canonical_name,
                   TRY_CAST(o.v_efgpct AS DOUBLE) AS off_efg,
                   TRY_CAST(o.v_topct AS DOUBLE) AS off_to,
                   TRY_CAST(o.v_orpct AS DOUBLE) AS off_or,
                   TRY_CAST(o.v_ftrate AS DOUBLE) AS off_ftr,
                   TRY_CAST(d.v_efgpct AS DOUBLE) AS def_efg,
                   TRY_CAST(d.v_topct AS DOUBLE) AS def_to,
                   TRY_CAST(d.v_orpct AS DOUBLE) AS def_or,
                   TRY_CAST(d.v_ftrate AS DOUBLE) AS def_ftr
            FROM read_parquet([{fo}], union_by_name=true) o
            LEFT JOIN read_parquet([{fd}], union_by_name=true) d
              ON o.as_of_date = d.as_of_date AND o.entity_name = d.entity_name
        """)
    ctg = sorted((silver_dir / "source=cleaning_the_glass").glob("snapshot=*/cleaning_the_glass__league_summary.parquet"))
    if ctg:
        files = ",".join(f"'{p}'" for p in ctg)
        gold_write("ctg_team_summary_pit", f"""
            SELECT CAST(as_of_date AS DATE) AS as_of_date,
                   CAST(qualifies_for_target_date_ge AS DATE) AS qualifies_for_target_date_ge,
                   entity_name AS team, canonical_id, canonical_name, *
                   EXCLUDE (as_of_date, qualifies_for_target_date_ge)
            FROM read_parquet([{files}], union_by_name=true)
        """)
    bbi = sorted((silver_dir / "source=bball_index").glob("snapshot=*/bball_index__lebron.parquet"))
    if bbi:
        files = ",".join(f"'{p}'" for p in bbi)
        gold_write("bbi_lebron_pit", f"""
            SELECT CAST(as_of_date AS DATE) AS as_of_date,
                   CAST(qualifies_for_target_date_ge AS DATE) AS qualifies_for_target_date_ge,
                   entity_name AS player, canonical_id, canonical_name, vendor_team, *
                   EXCLUDE (as_of_date, qualifies_for_target_date_ge)
            FROM read_parquet([{files}], union_by_name=true)
        """)
    for src, prefix, name in [
        ("evolving_hockey", "evolving_hockey__", "evolving_hockey_pit"),
        ("pff", "pff__", "pff_pit"),
        ("cleaning_the_glass", "cleaning_the_glass__players_onoff", "ctg_player_onoff_pit"),
        ("bball_index", "bball_index__offensive_grades", "bbi_offensive_grades_pit"),
    ]:
        parts = sorted((silver_dir / f"source={src}").glob(f"snapshot=*/{prefix}*.parquet"))
        if parts:
            files = ",".join(chr(39)+str(q)+chr(39) for q in parts)
            gold_write(name, f"SELECT * FROM read_parquet([{files}], union_by_name=true)")
    report["gold"] = gold
    (gold_dir / "freshness.json").write_text(json.dumps(report, indent=1, default=str))
    print(json.dumps({s: {k: v for k, v in info.items() if k != "snapshots"} | {"newest": info.get("newest_snapshot"), "age_days": info.get("age_days")} for s, info in report["sources"].items()}, indent=1))
    print("gold", {k: v for k, v in gold.items() if k != "kenpom_offense_columns"})
    print("kenpom offense cols", gold.get("kenpom_offense_columns"))

if __name__ == "__main__":
    main()
