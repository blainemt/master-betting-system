#!/usr/bin/env python3
"""Build fbq_fs_20261229_0502_0056 study script from validated FBQ-FS-0032 pipeline.

Adds: new study ID/seed, Agent37 input/output path support, tar.gz summary bundle
reader, local audit injection, KXNCAAFTEAMTOTAL alt ladder, dynamic report text.
Does not overwrite the prior untracked report (new stem).
"""
from pathlib import Path

ROOT = Path("/workspace/master-betting")
SRC = ROOT / "research/freebuff_runs/fbq_fs_20261228_1841_0032_ncaaf_blowout_garbage_time_backup_usage_alt_lines.py"
DST = ROOT / "research/freebuff_runs/fbq_fs_20261229_0502_0056_ncaaf_blowout_garbage_time_usage.py"

s = SRC.read_text()

def rep(old, new, count=1):
    global s
    n = s.count(old)
    assert n == count, f"expected {count} match(es), got {n} for:\n{old[:160]!r}"
    s = s.replace(old, new)

# R1: constants/paths block
old_block = '''STUDY = "FBQ-FS-20261228-1841-0032"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
STEM = "fbq_fs_20261228_1841_0032_ncaaf_blowout_garbage_time_backup_usage_alt_lines"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_LEDGER = HERE / f"{STEM}_variant_ledger.csv"
WORK = HERE / "fbq_fs_20261228_1841_0032_work"

GAMES_JSONL = ROOT / "data/raw/cfb/games.jsonl"
PLAYERS_JSONL = ROOT / "data/raw/cfb/players.jsonl"
SUMMARY_DIR = ROOT / "data/raw/cfb/summary"
EVENTS_PQ = ROOT / "data/odds_api_historical/events/sport=ncaaf/events.parquet"
EVENT_ODDS_GLOB = str(ROOT / "data/odds_api_historical/event_odds/sport=ncaaf/kind=close/*.parquet")
LADDER_GLOB = str(ROOT / "research/ncaaf_specialist/ladder_log/ladders_*.csv.gz")
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
FS_LEGS = HERE / "fbq732_work/fs_parlay_legs.parquet"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
QUOTE_LOG_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JSONL = ROOT / "research/forward_tracker/results.jsonl"
'''
new_block = '''STUDY = "FBQ-FS-20261229-0502-0056"
HERE = Path(__file__).resolve().parent
_A37_IN = os.environ.get("AGENT37_INPUT_DIR")
_A37_OUT = os.environ.get("AGENT37_OUTPUT_DIR")
if _A37_IN:
    _in = Path(_A37_IN)
    ROOT = _in / "input" if (_in / "input").exists() else _in
else:
    ROOT = HERE.parent.parent
OUT_BASE = Path(_A37_OUT) if _A37_OUT else HERE
FBROOT = ROOT / "research/freebuff_runs"
STEM = "fbq_fs_20261229_0502_0056_ncaaf_blowout_garbage_time_usage"
OUT_JSON = OUT_BASE / f"{STEM}.json"
OUT_MD = OUT_BASE / f"{STEM}.md"
OUT_LEDGER = OUT_BASE / f"{STEM}_variant_ledger.csv"
WORK = OUT_BASE / "fbq_fs_20261229_0502_0056_work"

GAMES_JSONL = ROOT / "data/raw/cfb/games.jsonl"
PLAYERS_JSONL = ROOT / "data/raw/cfb/players.jsonl"
SUMMARY_DIR = ROOT / "data/raw/cfb/summary"
SUMMARY_BUNDLE = ROOT / "data/raw/cfb/summary_bundle.tar.gz"
EVENTS_PQ = ROOT / "data/odds_api_historical/events/sport=ncaaf/events.parquet"
EVENT_ODDS_GLOB = str(ROOT / "data/odds_api_historical/event_odds/sport=ncaaf/kind=close/*.parquet")
LADDER_GLOB = str(ROOT / "research/ncaaf_specialist/ladder_log/ladders_*.csv.gz")
SHADOW_SIM = FBROOT / "fbq404_work/shadow_sim.parquet"
FS_LEGS = FBROOT / "fbq732_work/fs_parlay_legs.parquet"
FROZEN_EVAL = FBROOT / "frozen_evaluator.py"
BLIND_RECOMPUTE = FBROOT / "blind_recompute.py"
QUOTE_LOG_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JSONL = ROOT / "research/forward_tracker/results.jsonl"
'''
rep(old_block, new_block)

# R2: seed
rep("SEED = 20261228\n", "SEED = 20261229\n")

# R3: summary reader with tar bundle support
old_loop = '''    for f in sorted(glob.glob(str(SUMMARY_DIR / "*.json"))):
        if "receipt" in f:
            continue
        try:
            d = json.load(open(f))
        except Exception:
            continue
        ev = str(d.get("header", {}).get("id"))
'''
new_loop = '''    def _iter_summary():
        if SUMMARY_BUNDLE.exists():
            import tarfile
            with tarfile.open(SUMMARY_BUNDLE, "r:gz") as tf:
                for m in tf.getmembers():
                    if not m.isfile() or not m.name.endswith(".json") or "receipt" in m.name:
                        continue
                    try:
                        yield json.loads(tf.extractfile(m).read())
                    except Exception:
                        continue
        else:
            for f in sorted(glob.glob(str(SUMMARY_DIR / "*.json"))):
                if "receipt" in f:
                    continue
                try:
                    yield json.load(open(f))
                except Exception:
                    continue
    for d in _iter_summary():
        ev = str(d.get("header", {}).get("id"))
'''
rep(old_loop, new_loop)

# R4: audit local injection
rep('''def audit_sources():
    aud = {}
    try:
        con = __import__("duckdb").connect()
''', '''def audit_sources():
    aud_p = ROOT / "audit_local.json"
    if aud_p.exists():
        try:
            aud = json.load(open(aud_p))
            aud.setdefault("translated_main_fair_used", 0)
            aud.setdefault("maker_roi_claim", False)
            return aud
        except Exception:
            pass
    aud = {}
    try:
        con = __import__("duckdb").connect()
''')

# R5: kalshi raw filter includes teamtotal
rep('''                    if not (ln.startswith("KXNCAAFSPREAD") or ln.startswith("KXNCAAFTOTAL")):
                        continue
''', '''                    if not (ln.startswith("KXNCAAFSPREAD") or ln.startswith("KXNCAAFTOTAL")
                            or ln.startswith("KXNCAAFTEAMTOTAL")):
                        continue
''')

# R6: kalshi row building: add teamtotal branch
old_else = '''        else:
            total = g["hs"] + g["as_"]
            y = 1.0 if total > strike else 0.0
            near = abs(total - strike) <= 1.0
            rows.append(dict(ticker=ticker, gid=g["event"], event=g["event"], et_date=g["et_date"],
                             market="total", series=series, line=strike, y=y,
                             yb=bid / 100.0, ya=ask / 100.0, mid=(bid + ask) / 200.0,
                             spread_q=(ask - bid) / 100.0, team_home=False,
                             team_abbr=None, outcome_value=float(total),
                             snap_ts=ts.isoformat()))
'''
new_else = '''        elif series == "KXNCAAFTEAMTOTAL":
            code = re.sub(r"\\d+(?:\\.\\d+)?$", "", rest)
            home_codes = codes_for(home) | {home}
            away_codes = codes_for(away) | {away}
            if code in home_codes:
                is_home = True
            elif code in away_codes:
                is_home = False
            elif any(c and code.startswith(c) for c in home_codes):
                is_home = True
            elif any(c and code.startswith(c) for c in away_codes):
                is_home = False
            else:
                unmatched_side += 1
                continue
            team_score = g["hs"] if is_home else g["as_"]
            y = 1.0 if team_score > strike else 0.0
            rows.append(dict(ticker=ticker, gid=g["event"], event=g["event"], et_date=g["et_date"],
                             market="teamtotal", series=series, line=strike, y=y,
                             yb=bid / 100.0, ya=ask / 100.0, mid=(bid + ask) / 200.0,
                             spread_q=(ask - bid) / 100.0, team_home=bool(is_home),
                             team_abbr=home if is_home else away, outcome_value=float(team_score),
                             snap_ts=ts.isoformat()))
        else:
            total = g["hs"] + g["as_"]
            y = 1.0 if total > strike else 0.0
            near = abs(total - strike) <= 1.0
            rows.append(dict(ticker=ticker, gid=g["event"], event=g["event"], et_date=g["et_date"],
                             market="total", series=series, line=strike, y=y,
                             yb=bid / 100.0, ya=ask / 100.0, mid=(bid + ask) / 200.0,
                             spread_q=(ask - bid) / 100.0, team_home=False,
                             team_abbr=None, outcome_value=float(total),
                             snap_ts=ts.isoformat()))
'''
rep(old_else, new_else)

# R7: keep team-level prior features for spread + teamtotal
rep('''                k[c] = k[c].where(k["market"] == "spread", k.get(c + "_avg", k[c]))
''', '''                k[c] = k[c].where(k["market"].isin(["spread", "teamtotal"]), k.get(c + "_avg", k[c]))
''')

# R8a: mechanism markets loop
rep('''    for mk in ["spread", "total"]:
        sub = d[d["market"] == mk]
''', '''    for mk in ["spread", "total", "teamtotal"]:
        sub = d[d["market"] == mk]
''')

# R8b: prior history add team total points
rep('''    lines_tot = defaultdict(list); lines_mar = defaultdict(list)
    for g in sorted(GAMES.values(), key=lambda x: x["kickoff_utc"]):
        if not (g["completed"] and np.isfinite(g["hs"]) and np.isfinite(g["as_"])):
            continue
        total = g["hs"] + g["as_"]
        for tm in [g["home"], g["away"]]:
            lines_tot[tm].append((g["kickoff_utc"], total))
            margin = (g["hs"] - g["as_"]) if tm == g["home"] else (g["as_"] - g["hs"])
            lines_mar[tm].append((g["kickoff_utc"], margin))
''', '''    lines_tot = defaultdict(list); lines_mar = defaultdict(list); lines_tt = defaultdict(list)
    for g in sorted(GAMES.values(), key=lambda x: x["kickoff_utc"]):
        if not (g["completed"] and np.isfinite(g["hs"]) and np.isfinite(g["as_"])):
            continue
        total = g["hs"] + g["as_"]
        for tm in [g["home"], g["away"]]:
            lines_tot[tm].append((g["kickoff_utc"], total))
            margin = (g["hs"] - g["as_"]) if tm == g["home"] else (g["as_"] - g["hs"])
            lines_mar[tm].append((g["kickoff_utc"], margin))
            tpts = g["hs"] if tm == g["home"] else g["as_"]
            lines_tt[tm].append((g["kickoff_utc"], tpts))
''')

# R8c: prior_stat for teamtotal
rep('''        if r.market == "total":
            vals = []
            if h: vals.append(prev_val(lines_tot.get(h, []), ko))
            if a: vals.append(prev_val(lines_tot.get(a, []), ko))
            vals = [v for v in vals if np.isfinite(v)]
            ptot.append(float(np.mean(vals)) if vals else np.nan)
        else:
            tm = r.team_abbr
            ptot.append(prev_val(lines_mar.get(tm, []), ko) if tm else np.nan)
''', '''        if r.market == "total":
            vals = []
            if h: vals.append(prev_val(lines_tot.get(h, []), ko))
            if a: vals.append(prev_val(lines_tot.get(a, []), ko))
            vals = [v for v in vals if np.isfinite(v)]
            ptot.append(float(np.mean(vals)) if vals else np.nan)
        elif r.market == "teamtotal":
            tm = r.team_abbr
            ptot.append(prev_val(lines_tt.get(tm, []), ko) if tm else np.nan)
        else:
            tm = r.team_abbr
            ptot.append(prev_val(lines_mar.get(tm, []), ko) if tm else np.nan)
''')

# R8d: nm tests include teamtotal (all + OOS)
rep('''    for lab, sub in [("all", d), ("spread", d[d["market"] == "spread"]),
                     ("total", d[d["market"] == "total"])]:
''', '''    for lab, sub in [("all", d), ("spread", d[d["market"] == "spread"]),
                     ("total", d[d["market"] == "total"]),
                     ("teamtotal", d[d["market"] == "teamtotal"])]:
''')
rep('''        for lab, sub in [("all", test), ("spread", test[test["market"] == "spread"]),
                         ("total", test[test["market"] == "total"])]:
''', '''        for lab, sub in [("all", test), ("spread", test[test["market"] == "spread"]),
                         ("total", test[test["market"] == "total"]),
                         ("teamtotal", test[test["market"] == "teamtotal"])]:
''')

# R8e: design base_line + is_tt
rep('''            off = (dfx["line"] - np.where(dfx["market"] == "total", dfx["total_line"], dfx["spread_line"]).astype(float))
''', '''            base_line = np.where(dfx["market"] == "total", dfx["total_line"],
                                 np.where(dfx["market"] == "teamtotal",
                                          dfx["total_line"] / 2.0, dfx["spread_line"]))
            off = (dfx["line"] - base_line).astype(float)
''')
rep('''            is_tot = (dfx["market"] == "total").astype(float).to_numpy()
            return np.column_stack([lm, off, eb, pg, pb, bk, is_tot, off * eb])
''', '''            is_tot = (dfx["market"] == "total").astype(float).to_numpy()
            is_tt = (dfx["market"] == "teamtotal").astype(float).to_numpy()
            return np.column_stack([lm, off, eb, pg, pb, bk, is_tot, is_tt, off * eb])
''')

# R9: frozen eval family/guidance
rep('''                guidance=("Diagnostic real Kalshi KXNCAAFSPREAD/KXNCAAFTOTAL alts; not official "
                          "research/model_continuous/quote_time_log and research/forward_tracker/results.jsonl F3 coverage; real yes asks + exact taker fee"))
''', '''                guidance=("Diagnostic real Kalshi KXNCAAFSPREAD/KXNCAAFTOTAL/KXNCAAFTEAMTOTAL alts; not official "
                          "research/model_continuous/quote_time_log and research/forward_tracker/results.jsonl F3 coverage; real yes asks + exact taker fee"))
''')
rep("--family\", \"fbqfs0032_ncaaf_blowout_garbage_time\"", "--family\", \"fbqfs0056_ncaaf_blowout_garbage_time\"")

# R10: report title + dynamic counts
rep('''    L.append(f"# FBQ-FS-20261228-1841-0032: NCAAF blowout garbage-time usage shifts for backups vs alt lines\\n")
''', '''    n_games_total = len(GAMES)
    n_games_completed = sum(1 for g in GAMES.values() if g["completed"])
    panel_date_min = str(df["et_date"].min()); panel_date_max = str(df["et_date"].max())
    n_prop_events = int(pp["gid"].nunique()) if pp is not None and len(pp) else 0
    n_prop_dates = int(pp["et_date"].nunique()) if pp is not None and len(pp) else 0
    ev_et = pd.to_datetime(events["commence_time"], utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    n_eo_events = int(len(events)); eo_dmin = str(ev_et.min()); eo_dmax = str(ev_et.max())
    n_eo_dates = int(ev_et.nunique())
    L.append(f"# {STUDY}: NCAAF blowout garbage-time usage shifts for backups vs alt lines\\n")
''')

rep('''    L.append("- Local NCAAF data cover the 2026 season only (`data/raw/cfb/games.jsonl` 336 games, 316 completed; `data/raw/cfb/players.jsonl` 2026-10-27..2026-12-26), so fixed multi-season F1/F2 walk-forward folds cannot be run and official F3 `research/model_continuous/quote_time_log` / `research/forward_tracker/results.jsonl` has 0 NCAAF rows. Player props are main lines only (25 bowl events, 9 ET dates, 0 alternate player ladders). Any within-2026 diagnostic is single-season, bowl-heavy and non-promotable.")
''', '''    L.append(f"- Local NCAAF data cover the 2026 season only (`data/raw/cfb/games.jsonl` {n_games_total} games, {n_games_completed} completed; `data/raw/cfb/players.jsonl` panel ET {panel_date_min}..{panel_date_max}), so fixed multi-season F1/F2 walk-forward folds cannot be run and official F3 `research/model_continuous/quote_time_log` / `research/forward_tracker/results.jsonl` has 0 NCAAF rows. Player props are main lines only ({n_prop_events} bowl events, {n_prop_dates} ET dates, 0 alternate player ladders). Any within-2026 diagnostic is single-season, bowl-heavy and non-promotable.")
''')

rep('''    L.append(f"- `data/raw/cfb/games.jsonl`: rows=336, completed=316, seasons={sorted(set(g['season'] for g in GAMES.values()))}; max fit/score date={MAX_DATE}; Nov 28-29 excluded.")
''', '''    L.append(f"- `data/raw/cfb/games.jsonl`: rows={n_games_total}, completed={n_games_completed}, seasons={sorted(set(g['season'] for g in GAMES.values()))}; max fit/score date={MAX_DATE}; Nov 28-29 excluded.")
''')

rep('''    L.append(f"- event_odds close: 25 NCAAF bowl events (Dec 15-26, 9 ET dates); alternate_spreads/alternate_totals + main-line player props only.")
''', '''    L.append(f"- event_odds close: {n_eo_events} NCAAF bowl events ({eo_dmin}..{eo_dmax}, {n_eo_dates} ET dates); alternate_spreads/alternate_totals + main-line player props only.")
''')

# add Kalshi markets breakdown to report line
rep('''        L.append(f"- Kalshi real ladder legs={out['n_kalshi_legs']}, coverage={kcov.get('et_dates')} ET dates / {kcov.get('events')} games; split={kal_res.get('oos_split')}.")
''', '''        L.append(f"- Kalshi real ladder legs={out['n_kalshi_legs']}, markets={kcov.get('markets')}, coverage={kcov.get('et_dates')} ET dates / {kcov.get('events')} games; split={kal_res.get('oos_split')}.")
''')

# R11: update top docstring ID + market mention minimally
rep('''"""FBQ-FS-20261228-1841-0032: NCAAF blowout garbage-time usage shifts for backups
vs alt lines (spreads/totals) + near-miss lines and their inverse side.
''', '''"""FBQ-FS-20261229-0502-0056: NCAAF blowout garbage-time usage shifts for backups
vs alt lines (spreads/totals/team totals) + near-miss lines and their inverse side.
Refreshed from FBQ-FS-0032 pipeline with new seed, data <= 2026-12-26, and
KXNCAAFTEAMTOTAL added to the Kalshi real-ask diagnostic.
''')

DST.write_text(s)
print("wrote", DST, "bytes", len(s))
