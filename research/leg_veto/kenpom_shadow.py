#!/usr/bin/env python3
"""GB-219 KenPom shadow feature for NCAAB totals (shadow only; R1 -0.90 logit stays live).

Uses existing KenPom snapshots in data/_guardian_paid_feeds/kenpom/<snapshot_date>/summary27.csv
(AdjTempo, AdjOE, AdjDE). Snapshot used for a game is the latest snapshot dated <= game date
(as-of, no lookahead). Team mapping: Kalshi event codes -> cbb_track shadow forecast abbrs ->
KenPom TeamName via normalized-name crosswalk.
KenPom expected total = AdjTempo_avg * (eff_home + eff_away) / 100,
  eff_home = AdjOE_home + AdjDE_away - AVG_EFF, AVG_EFF ~ league mean AdjOE.
Shadow only. Pre-holdout evaluation only.
"""
import csv, glob, json, math, os, re, collections
from pathlib import Path
ROOT = Path('/workspace/master-betting')
KP = ROOT / 'data/_guardian_paid_feeds/kenpom'
OUT = ROOT / 'research/leg_veto/kenpom_shadow'
OUT.mkdir(parents=True, exist_ok=True)

def norm(s):
    return re.sub(r'[^a-z0-9]', '', str(s or '').lower().replace('state', 'st'))

snaps = sorted(d.name for d in KP.iterdir() if d.is_dir())
_kp = {}
def kp_for(day):
    c = [s for s in snaps if s <= day]
    # No snapshot before 2026-12-26 exists; earlier games use the earliest snapshot and are
    # flagged lookahead_snapshot (NOT as-of).
    s = c[-1] if c else snaps[0]
    if s not in _kp:
        t = {}
        for r in csv.DictReader(open(KP / s / 'summary27.csv')):
            t[norm(r['TeamName'])] = {k: float(r[k]) for k in ('AdjTempo', 'AdjOE', 'AdjDE')}
        _kp[s] = t
    return _kp[s]

# abbr -> kenpom name via cbb forecasts names + crosswalk
cw = {}
for f in sorted(glob.glob(str(ROOT / 'research/matchup_features/cos100_paid_feeds/normalized/*/crosswalk_teams_*.csv'))):
    for r in csv.DictReader(open(f)):
        if r.get('source') == 'kenpom':
            cw[norm(r['vendor_name'])] = r['vendor_name']
            cw[norm(r.get('canonical_name'))] = r['vendor_name']

fc = {}
abbr_name = {}
for l in open(ROOT / 'research/cbb_track_2026-11-30/shadow/forecasts.jsonl'):
    try: d = json.loads(l)
    except Exception: continue
    if d.get('record_type') != 'forecast': continue
    day = d.get('pacific_date'); a = str(d.get('away_abbr') or '').upper(); h = str(d.get('home_abbr') or '').upper()
    abbr_name[a] = d.get('away'); abbr_name[h] = d.get('home')
    k = (day, a + h)
    if k not in fc or str(d.get('observed_at')) > str(fc[k].get('observed_at')):
        fc[k] = d

def kp_team(abbr, table):
    nm = abbr_name.get(abbr)
    if not nm: return None
    for cand in (norm(nm), norm(cw.get(norm(nm)))):
        if cand in table: return table[cand]
    # prefix match (school name is prefix of ESPN display)
    n = norm(nm)
    best = None
    for k in table:
        if n.startswith(k) and (best is None or len(k) > len(best)): best = k
    return table[best] if best else None

def features(day, code):
    table = kp_for(day)
    f = fc.get((day, code))
    if not table or not f: return None
    h = kp_team(str(f.get('home_abbr')).upper(), table); a = kp_team(str(f.get('away_abbr')).upper(), table)
    if not h or not a: return None
    avg_eff = sum(v['AdjOE'] for v in table.values()) / len(table)
    tempo = (h['AdjTempo'] + a['AdjTempo']) / 2
    eh = h['AdjOE'] + a['AdjDE'] - avg_eff
    ea = a['AdjOE'] + h['AdjDE'] - avg_eff
    return {'kp_total': tempo * (eh + ea) / 100, 'kp_tempo': tempo, 'kp_avg_eff': avg_eff,
            'cbb_mean_total': f.get('mean_total'), 'cbb_sd_total': f.get('sd_total')}

rows = [json.loads(l) for l in open(ROOT / 'research/leg_veto/shadow_widening/pre_holdout_unmodeled_shadow.jsonl')]
# modeled legs too: pre-holdout ge85 NCAAB totals
mod = [json.loads(l) for l in open(ROOT / 'research/leg_veto/pre_holdout_ge85.jsonl')]
legs = []
import sys
INCLUDE_SLATE = '--slate' in sys.argv
for r in mod:
    if r['sport'] == 'NCAAB' and r['market_cat'] == 'total':
        legs.append({'ticker': r['ticker'], 'side': r['side'], 'date': r['game_date'], 'hit': r['hit'], 'model_p': r['model_p'], 'src': 'modeled'})
for r in rows:
    if r['sport'] == 'ncaab' and r['stat'] == 'TOTAL':
        legs.append({'ticker': r['ticker'], 'side': r['side'], 'date': r['date'], 'hit': r['hit'], 'model_p': r['shadow_model_p'], 'src': 'unmodeled'})
if INCLUDE_SLATE:
    pool = json.load(open(ROOT / 'data/prewarm_pool/placer_compat_pool.json'))
    for l in pool['legs']:
        if l['ticker'].startswith('KXNCAAMBTOTAL'):
            legs.append({'ticker': l['ticker'], 'side': l['side'], 'date': '2026-12-31', 'hit': None, 'model_p': l.get('model_p'), 'src': 'slate_2026-12-31', 'side_ask': l.get('side_ask')})
M = {'JAN':'01','FEB':'02','MAR':'03','APR':'04','MAY':'05','JUN':'06','JUL':'07','AUG':'08','SEP':'09','OCT':'10','NOV':'11','DEC':'12'}
out = []; miss = collections.Counter()
for L in legs:
    parts = L['ticker'].split('-')
    code = parts[1][7:]
    try: n = float(parts[-1])
    except Exception: continue
    ft = features(L['date'], code)
    if not ft:
        miss['unmapped'] += 1; continue
    L.update(ft); L['line'] = n - 0.5
    L['kp_cushion'] = (ft['kp_total'] - L['line']) if L['side'] == 'yes' else (L['line'] - ft['kp_total'])
    L['lookahead_snapshot'] = L['date'] < snaps[0]
    out.append(L)
with open(OUT / 'ncaab_totals_kenpom_shadow.jsonl', 'w') as fh:
    for L in out: fh.write(json.dumps(L) + '\n')
print('legs', len(legs), 'mapped', len(out), dict(miss), 'snapshots', snaps)
for src in ('modeled', 'unmodeled', 'slate_2026-12-31'):
    for side in ('yes', 'no'):
        sub = [L for L in out if L['src'] == src and L['side'] == side]
        if not sub: continue
        print(f'-- {src} {side} n={len(sub)} hit={(sum(L["hit"] for L in sub)/len(sub) if sub[0]["hit"] is not None else float("nan")):.3f}')
        for lo, hi in ((-999, 0), (0, 8), (8, 15), (15, 25), (25, 999)):
            s = [L for L in sub if lo <= L['kp_cushion'] < hi]
            if s: print(f'   kp_cushion [{lo},{hi}) n={len(s)} hit={(sum(L["hit"] for L in s)/len(s) if s[0]["hit"] is not None else float("nan")):.3f}')
        for lo, hi in ((0, 66), (66, 69), (69, 72), (72, 99)):
            s = [L for L in sub if lo <= L['kp_tempo'] < hi]
            if s: print(f'   kp_tempo [{lo},{hi}) n={len(s)} hit={(sum(L["hit"] for L in s)/len(s) if s[0]["hit"] is not None else float("nan")):.3f}')
