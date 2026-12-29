#!/usr/bin/env python3
"""AFL-1: build compact, safe research extracts for the first Agent37 batch.
Reads only exported research parquet/jsonl/csv files. Never opens any SQLite/DB file."""
import json, os, glob, collections
import numpy as np, pandas as pd

ROOT = '/workspace/master-betting'
OUT = os.path.join(ROOT, 'research/agent37_fleet/jobs/afl1_inputs')
CORE = {'NBA', 'NFL', 'NHL', 'NCAAB', 'NCAAF', 'MLB'}
SPORT_MAP = {'nba': 'NBA', 'nfl': 'NFL', 'nhl': 'NHL', 'cbb': 'NCAAB', 'ncaab': 'NCAAB', 'cfb': 'NCAAF', 'ncaaf': 'NCAAF', 'mlb': 'MLB'}
meta = {}

# 1) Multi-season parlay legs (NBA/NFL/NHL/NCAAB)
src = os.path.join(ROOT, 'research/freebuff_runs/fs_parlay_legs.parquet')
if os.path.exists(os.path.join(OUT, 'fs_legs.parquet')) and os.environ.get('AFL1_REBUILD') != '1':
    d = pd.read_parquet(os.path.join(OUT, 'fs_legs.parquet'), columns=['sport', 'season'])
else:
    d = pd.read_parquet(src)
d = d[d.sport.isin(CORE)].copy()
keep = [c for c in d.columns if c not in ('raw_season',)]
d = d[keep]
if not (os.path.exists(os.path.join(OUT, 'fs_legs.parquet')) and os.environ.get('AFL1_REBUILD') != '1'):
    d.to_parquet(os.path.join(OUT, 'fs_legs.parquet'), index=False, compression='zstd')
meta['fs_legs'] = {'source': src, 'rows': int(len(d)), 'by_sport_season': {f'{a}|{b}': int(n) for (a, b), n in d.groupby(['sport', 'season']).size().items()}}

# 2) Existing walk-forward scored model predictions (NFL/NHL/NCAAB full; NBA only 2023-24 in-sample part)
parts = []
for f in ['fs_parlay_scored_nfl.parquet', 'fs_parlay_scored_nhl.parquet', 'fs_parlay_scored_ncaab.parquet']:
    parts.append(pd.read_parquet(os.path.join(ROOT, 'research/freebuff_runs', f)))
sc = pd.concat(parts, ignore_index=True)
cols = ['leg_id', 'sport', 'season'] + [c for c in sc.columns if c.startswith('p_')]
sc[cols].to_parquet(os.path.join(OUT, 'fs_scored.parquet'), index=False, compression='zstd')
meta['fs_scored'] = {'rows': int(len(sc)), 'by_sport_season': {f'{a}|{b}': int(n) for (a, b), n in sc.groupby(['sport', 'season']).size().items()}}

# 3) 2026-27 forward legs (secondary sanity)
f = pd.read_parquet(os.path.join(ROOT, 'research/freebuff_runs/fs_parlay_forward_legs.parquet'))
f = f[f.sport.isin(CORE)].copy()
f.to_parquet(os.path.join(OUT, 'fs_forward.parquet'), index=False, compression='zstd')
meta['fs_forward'] = {'rows': int(len(f)), 'by_sport_season': {f'{a}|{b}': int(n) for (a, b), n in f.groupby(['sport', 'season']).size().items()}}

# 4) MLB walk-forward legs 2022-2025 (CLA-086)
m = pd.read_json(os.path.join(ROOT, 'research/claude_architect/reports/CLA-086_scripts/mlb_wf_legs.jsonl'), lines=True)
m.to_parquet(os.path.join(OUT, 'mlb_wf_legs.parquet'), index=False, compression='zstd')
meta['mlb_wf_legs'] = {'rows': int(len(m)), 'by_season': {str(k): int(v) for k, v in m.groupby('s').size().items()}}

# 5) NCAAF OOF right-tail legs (CLA-083), 2026 only
n = [json.loads(l) for l in open(os.path.join(ROOT, 'research/claude_architect/reports/CLA-083_scripts/ncaaf_oof.jsonl')) if l.strip()]
n = [r for r in n if 'y' in r]
nf = pd.DataFrame([{k: r.get(k) for k in ['mk', 'rg', 'b', 'e', 'id', 'sd', 'grp', 'k', 'mu', 'y', 'p0', 'p1']} for r in n])
nf.to_parquet(os.path.join(OUT, 'ncaaf_oof.parquet'), index=False, compression='zstd')
meta['ncaaf_oof'] = {'rows': int(len(nf)), 'date_min': str(nf.sd.min()), 'date_max': str(nf.sd.max())}

# 6) Kalshi combo tickets: leg_grades rows from data/real_kalshi_combos.jsonl (later rows = corrections override)
rows = []
for l in open(os.path.join(ROOT, 'data/real_kalshi_combos.jsonl')):
    l = l.strip()
    if l:
        try: rows.append(json.loads(l))
        except Exception: pass
lg = [r for r in rows if r.get('row_type') == 'leg_grades' and r.get('ticket_type') == 'combo']
seen = {}
for r in lg:
    seen[r.get('ticker')] = r
tick_rows, leg_rows = [], []
dropped_noncore = collections.Counter()
for t, r in seen.items():
    legs = r.get('legs') or []
    sports = [SPORT_MAP.get(str(l.get('sport') or l.get('sport_from_series') or '').lower(), 'OTHER') for l in legs]
    noncore = [s for s in sports if s not in CORE]
    if noncore:
        dropped_noncore.update(noncore); continue
    dates = [str(l.get('market_ticker', '')).split('-')[1][:7] if '-' in str(l.get('market_ticker', '')) else '' for l in legs]
    tick_rows.append({'ticker': t, 'tag': r.get('tag'), 'ticket_result': r.get('ticket_result'), 'n_legs': r.get('n_legs'),
                      'n_hit': r.get('n_hit'), 'n_miss': r.get('n_miss'), 'n_void': r.get('n_void'),
                      'graded_complete': r.get('graded_complete'), 'builder_model_floor': r.get('builder_model_floor'),
                      'graded_at': r.get('graded_at'), 'n_sports': len(set(sports)), 'sports': '+'.join(sorted(set(sports)))})
    for i, (l, s) in enumerate(zip(legs, sports)):
        pa = l.get('placement_p_alt')
        leg_rows.append({'ticker': t, 'leg_idx': i, 'market_ticker': l.get('market_ticker'), 'sport': s, 'side': l.get('side'),
                         'series': l.get('series'), 'outcome': l.get('outcome'), 'side_ask': l.get('side_ask'),
                         'model_p': l.get('model_p'), 'cal_p': l.get('cal_p') if l.get('cal_p') is not None else l.get('cal_use'),
                         'placement_p_alt': (pa or {}).get('hit_prob') if isinstance(pa, dict) else None,
                         'builder_model_floor': r.get('builder_model_floor'), 'graded_at': r.get('graded_at')})
T = pd.DataFrame(tick_rows); L = pd.DataFrame(leg_rows)
T.to_parquet(os.path.join(OUT, 'kalshi_combo_tickets.parquet'), index=False)
L.to_parquet(os.path.join(OUT, 'kalshi_combo_legs.parquet'), index=False)
meta['kalshi_combos'] = {'source': 'data/real_kalshi_combos.jsonl', 'jsonl_rows': len(rows), 'leg_grades_combo_rows': len(lg),
                         'unique_combo_tickets': len(seen), 'tickets_kept_core6': int(len(T)), 'legs_kept': int(len(L)),
                         'tickets_dropped_noncore_leg_sports': dict(dropped_noncore),
                         'legs_by_sport': {k: int(v) for k, v in L.sport.value_counts().items()}}

# 7) Kalshi placement rows with posted/filled multipliers (RFQ fill haircut)
pl = []
for r in rows:
    if r.get('row_type') == 'leg_grades':
        continue
    if all(r.get(k) is None for k in ('posted_mult', 'filled_allin_mult', 'multiplier', 'fill_multiple')):
        continue
    legs = r.get('legs') if isinstance(r.get('legs'), list) else []
    legs = [l for l in legs if isinstance(l, dict)]
    if not any(l.get('sport') or l.get('sport_from_series') or l.get('series') for l in legs):
        legs = []
        for r2 in rows:  # borrow legs from another row (e.g. leg_grades) with the same combo ticker
            if (r2.get('market_ticker') or r2.get('ticker')) == (r.get('market_ticker') or r.get('ticker')) and isinstance(r2.get('legs'), list) \
               and any(isinstance(x, dict) and (x.get('sport') or x.get('sport_from_series') or x.get('series')) for x in r2['legs']):
                legs = [x for x in r2['legs'] if isinstance(x, dict)]; break
    def _sp(l):
        v = str(l.get('sport') or l.get('sport_from_series') or '').lower()
        if not v:
            ser = str(l.get('series') or l.get('market_ticker') or '').upper()
            v = 'ncaab' if ser.startswith('KXNCAAMB') else 'ncaaf' if ser.startswith('KXNCAAF') else 'nba' if ser.startswith('KXNBA') else 'nfl' if ser.startswith('KXNFL') else 'nhl' if ser.startswith('KXNHL') else 'mlb' if ser.startswith('KXMLB') else ''
        return SPORT_MAP.get(v, 'OTHER' if v else 'UNKNOWN')
    sports = sorted({_sp(l) for l in legs})
    pl.append({'key': r.get('market_ticker') or r.get('ticker') or r.get('id'), 'tag': r.get('tag'), 'mode': r.get('mode'),
               'placed_at': r.get('placed_at') or r.get('fill_pt') or r.get('ts_pt'), 'slate_date': r.get('slate_date') or r.get('date'),
               'n_legs': r.get('n_legs') or r.get('size') or r.get('leg_count') or (len(legs) if legs else None),
               'posted_mult': r.get('posted_mult'), 'multiplier': r.get('multiplier'), 'filled_allin_mult': r.get('filled_allin_mult'),
               'fill_multiple': r.get('fill_multiple'), 'fill_multiple_net': r.get('fill_multiple_net'),
               'fill_pct_of_posted': r.get('fill_pct_of_posted') or r.get('filled_pct_of_posted') or r.get('pct_of_posted'),
               'target_multiple': r.get('target_multiple'), 'model_floor': r.get('model_floor'), 'stake': r.get('stake'),
               'joint_model': r.get('joint_model'), 'model_joint_p': r.get('model_joint_p'), 'cal_joint_p': r.get('cal_joint_p'),
               'sports': '+'.join(sports) if sports else None, 'has_noncore': any(s == 'OTHER' for s in sports), 'sport_known': bool(sports) and 'UNKNOWN' not in sports})
P = pd.DataFrame(pl)
for c in P.columns:
    if P[c].dtype == object and c not in ('key', 'tag', 'mode', 'placed_at', 'slate_date', 'sports'):
        P[c] = pd.to_numeric(P[c], errors='coerce')
for c in ('key', 'tag', 'mode', 'placed_at', 'slate_date', 'sports'):
    P[c] = P[c].map(lambda v: None if v is None else str(v))
P.to_parquet(os.path.join(OUT, 'kalshi_mult_rows.parquet'), index=False)
meta['kalshi_mult_rows'] = {'rows': int(len(P)), 'unique_keys': int(P.key.nunique()), 'noncore_flagged': int(P.has_noncore.sum())}

# 8) Dabble: graded 16-leg slip legs (CLA-089 states, NBA+NHL, Oct-Dec 2026) and multi-season 2-3 leg slip sims (ess003)
dab = []
for f in ['dabble_nba_states.jsonl', 'dabble_nhl_states.jsonl']:
    x = pd.read_json(os.path.join(ROOT, 'research/claude_architect/reports/CLA-089_scripts', f), lines=True)
    dab.append(x)
D = pd.concat(dab, ignore_index=True)
D['sport'] = D.lg.str.upper()
D = D[D.sport.isin(CORE)]
D.to_parquet(os.path.join(OUT, 'dabble_graded_legs.parquet'), index=False)
meta['dabble_graded_legs'] = {'rows': int(len(D)), 'by_sport': {k: int(v) for k, v in D.sport.value_counts().items()},
                              'date_min': str(D.date.min())[:10], 'date_max': str(D.date.max())[:10]}
E = pd.read_csv(os.path.join(ROOT, 'research/freebuff_runs/ess003_dabble_slips.csv'))
E = E[E.sport.isin(CORE)]
E.to_parquet(os.path.join(OUT, 'dabble_ess003_slips.parquet'), index=False, compression='zstd')
meta['dabble_ess003'] = {'rows': int(len(E)), 'by_sport': {k: int(v) for k, v in E.sport.value_counts().items()},
                         'date_min': str(E.date.min()), 'date_max': str(E.date.max()), 'folds': {k: int(v) for k, v in E.fold.value_counts().items()}}

json.dump(meta, open(os.path.join(OUT, 'inputs_meta.json'), 'w'), indent=1, default=str)
print(json.dumps(meta, indent=1, default=str))
