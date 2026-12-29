#!/usr/bin/env python3
"""Step 4: forward score of FROZEN live_gauss_ncaab_v1 vs the in-game Kalshi ask, exactly per PREREG_live_gauss_ncaab_v1_forward.md
(frozen commit a8810de08). Refuses to run unless model sha256 matches FREEZE.json and candle_validation.json passed.
Primary: 5-min wall-clock grid from scheduled tip; price = last 1-min candle with end_period_ts <= T, age <= 180 s; state = last ESPN
play with wallclock <= T; keep T only if that play has period >= 1 and T is before the last play. Both sides of every rung
(YES ask = yes_ask close, NO ask = 1 - yes_bid close). Two-sided only (0 < yb <= ya < 1); degenerate side asks (<=0.01 or >=0.99)
excluded from headline, reported separately. Headline unit: first non-degenerate grid observation per (ticker, side) per game.
Metrics: d_brier, d_logloss (clip [0.001, 0.999]), model minus ask; game-clustered bootstrap 5,000 resamples, seed 20261209.
Secondary stored-quote view (T = observed_at, stored yb/ya) reported separately, never pooled. Paper only; writes only ncaab_forward/."""
import json, gzip, bisect, hashlib, math, collections, sys, importlib.util
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent; H = HERE / 'kalshi_hist'
ROOT = Path('/workspace/master-betting'); PT = ZoneInfo('America/Los_Angeles')
MD = ROOT / 'research/codex_manager/builds/2026-12-11_live_gauss_ncaab_v1'
FZ = json.loads((MD / 'FREEZE.json').read_text())
for fn, h in FZ['artifacts'].items():
    assert hashlib.sha256((MD / fn).read_bytes()).hexdigest() == h, f'sha256 mismatch {fn}'
VAL = json.loads((HERE / 'candle_validation.json').read_text())
if not VAL['decision'].startswith('PASS'): sys.exit('candle validation failed; not scoring (prereg section 3)')
spec = importlib.util.spec_from_file_location('ncaab_model', MD / 'model.py'); model = importlib.util.module_from_spec(spec); spec.loader.exec_module(model)
STEP, MAXAGE, SEED, NB = 300, 180, 20261209, 5000
CELL = {'KXNCAAMBGAME': 'ML', 'KXNCAAMBSPREAD': 'SPREAD', 'KXNCAAMBTOTAL': 'TOTAL', 'KXNCAAMBTEAMTOTAL': 'TEAMTOTAL'}
def ts(s): return datetime.fromisoformat(s.replace(' ', 'T').replace('Z', '+00:00')).timestamp()
def clk(s):
    try:
        a, b = s.split(':'); return int(a) * 60 + float(b)
    except Exception:
        try: return float(s)
        except Exception: return None
def clip(x): return min(0.999, max(0.001, x))
SAMPLE = json.loads((HERE / 'sample_games.json').read_text())['games']
skips = collections.Counter(); checks = collections.Counter(); G = {}
for gid, g in SAMPLE.items():
    s = json.loads((ROOT / f'data/cbb/summaries/{gid}.json').read_text())
    comp = s['header']['competitions'][0]
    if not comp['status']['type'].get('completed'): skips['game_not_completed'] += 1; continue
    sc = {c['homeAway']: int(c['score']) for c in comp['competitors']}
    plays = []
    for p in s.get('plays') or []:
        if not p.get('wallclock'): continue
        c = clk((p.get('clock') or {}).get('displayValue', ''))
        if c is None: continue
        plays.append((ts(p['wallclock']), int(p['period']['number']), c, int(p['homeScore']), int(p['awayScore'])))
    if not plays: skips['game_no_pbp_wallclock'] += 1; continue
    plays.sort(key=lambda x: x[0])
    # resolve Kalshi event code
    code = g['code']
    if code is None:
        live = [c for c in g['candidate_codes'] if json.loads((H / 'markets' / f'KXNCAAMBGAME-{c}.json').read_text() if (H / 'markets' / f'KXNCAAMBGAME-{c}.json').exists() else '[]')]
        if len(live) != 1: skips['game_ambiguous_kalshi_event_code'] += 1; continue
        code = live[0]
    G[gid] = dict(code=code, tip=ts(g['start_utc_capture']), plays=plays, pts=[x[0] for x in plays], final=sc,
                  pt_date=datetime.fromtimestamp(ts(g['start_utc_capture']), PT).strftime('%Y-%m-%d'), stored_live=g['stored_live'])
import re
def norm(s):
    s = (s or '').lower().replace('st.', 'state').replace('&', 'and')
    return re.sub(r'[^a-z0-9]', '', s)
TEAMMAP = collections.Counter()
def build_code2side(gid, g):
    """Kalshi team code -> ESPN home/away (prereg: home/away from the ESPN summary; code must equal the ESPN abbreviation or match
    by name). Rule: exact ESPN abbreviation, else the GAME market yes_sub_title equals an ESPN team name (normalised: lower case,
    'St.' -> 'State', punctuation dropped). Both codes must map to different sides, else the game's team-coded markets are dropped.
    (v1 of this script used Kalshi event-code order and was WRONG on neutral-site/reversed games: fixed before reporting, see notes.)"""
    s = json.loads((ROOT / f'data/cbb/summaries/{gid}.json').read_text())
    E = {c['homeAway']: c['team'] for c in s['header']['competitions'][0]['competitors']}
    mf = H / 'markets' / f"KXNCAAMBGAME-{g['code']}.json"
    ms = json.loads(mf.read_text()) if mf.exists() else []
    out = {}
    for m in ms:
        tc = m['ticker'].rsplit('-', 1)[1]
        ab = [k for k, t in E.items() if t.get('abbreviation') == tc]
        if len(ab) == 1: out[tc] = ab[0]; TEAMMAP['abbr'] += 1; continue
        sub = norm(m.get('yes_sub_title'))
        nm = [k for k, t in E.items() if sub and sub in {norm(t.get(x)) for x in ('location', 'shortDisplayName', 'displayName', 'name')}]
        if len(nm) == 1: out[tc] = nm[0]; TEAMMAP['name'] += 1; continue
        TEAMMAP['unmatched_code'] += 1
    if len(out) != 2 or len(set(out.values())) != 2:
        TEAMMAP['game_team_mapping_failed'] += 1; return {}
    return out
def side_of(code, tcode, g):
    return g['code2side'].get(tcode)
def state_at(g, T):
    i = bisect.bisect_right(g['pts'], T) - 1
    if i < 0: return None, 'pre_first_play'
    if T >= g['pts'][-1]: return None, 'after_last_play'
    w, per, c, hs, as_ = g['plays'][i]
    if per < 1: return None, 'period_lt_1'
    return {'period': per, 'clock_sec': c, 'home_score': hs, 'away_score': as_}, None
def legs_for_market(g, series, m):
    """-> (market_type, line, yes_side, team_side) or None"""
    tk, code = m['ticker'], g['code']; suf = tk.rsplit('-', 1)[1]; fs = m.get('floor_strike')
    if series == 'KXNCAAMBTOTAL':
        return ('TOTAL', float(fs) + 0.5, 'over', None) if fs is not None else None
    tcode = suf.rstrip('0123456789') if series != 'KXNCAAMBGAME' else suf
    sd = side_of(code, tcode, g)
    if sd is None: return None
    if series == 'KXNCAAMBGAME': return ('ML', None, sd, sd)
    if fs is None: return None
    return ('SPREAD' if series == 'KXNCAAMBSPREAD' else 'TEAMTOTAL', float(fs) + 0.5, sd, sd)
def outcome_yes(g, mt, line, side):
    h, a = g['final']['home'], g['final']['away']
    if mt == 'TOTAL': return 1 if h + a > line - 0.5 else 0
    mine, oth = (h, a) if side == 'home' else (a, h)
    if mt == 'ML': return 1 if mine > oth else 0
    if mt == 'SPREAD': return 1 if mine - oth > line - 0.5 else 0
    return 1 if mine > line - 0.5 else 0
def mkrow(gid, g, series, m, leg, T, st, yb, ya, age, view):
    mt, line, yside, team = leg
    p_yes = model.live_p(st, mt, line, yside)
    y_yes = outcome_yes(g, mt, line, yside)
    out = []
    for side, mp, ask, y in (('YES', p_yes, ya, y_yes), ('NO', 1 - p_yes, round(1 - yb, 4), 1 - y_yes)):
        out.append(dict(view=view, espn_id=gid, pt_date=g['pt_date'], series=series, cell=CELL[series], ticker=m['ticker'], side=side, T=T,
                        age_s=age, period=st['period'], clock_sec=st['clock_sec'], home_score=st['home_score'], away_score=st['away_score'],
                        line=line, team_side=team, model_p=mp, ask=ask, y=y,
                        degenerate=ask <= 0.01 or ask >= 0.99,
                        d_brier=(mp - y) ** 2 - (ask - y) ** 2,
                        d_logloss=-(y * math.log(clip(mp)) + (1 - y) * math.log(1 - clip(mp))) + (y * math.log(clip(ask)) + (1 - y) * math.log(1 - clip(ask)))))
    return out
rows = []; stored_rows = []; result_check = collections.Counter(); cover = collections.defaultdict(collections.Counter)
STORED = collections.defaultdict(list)
for l in gzip.open(HERE / 'stored_live_obs.jsonl.gz', 'rt'):
    r = json.loads(l); STORED[r['ticker']].append(r)
for gid, g in G.items():
    g['code2side'] = build_code2side(gid, g)
for gid, g in G.items():
    grid = []
    k = 0
    while True:
        T = g['tip'] + k * STEP
        if T >= g['pts'][-1]: break
        grid.append(T); k += 1
    for series in CELL:
        ek = f"{series}-{g['code']}"
        mf = H / 'markets' / f'{ek}.json'; cf = H / 'candles' / f'{ek}.json.gz'
        ms = json.loads(mf.read_text()) if mf.exists() else []
        if not ms: cover[gid][f'{series}_no_markets'] += 1; continue
        cs = json.load(gzip.open(cf, 'rt')) if cf.exists() else {}
        for m in ms:
            leg = legs_for_market(g, series, m)
            if leg is None: skips[f'{series}_unmapped_ticker'] += 1; continue
            # Kalshi settlement vs ESPN outcome (mapping check only; ESPN outcome is used)
            if m.get('result') in ('yes', 'no'):
                yy = outcome_yes(g, leg[0], leg[1], leg[2])
                result_check['agree' if (yy == 1) == (m['result'] == 'yes') else 'DISAGREE'] += 1
            v = sorted(cs.get(m['ticker'], [])); ends = [c[0] for c in v]
            for T in grid:
                st, why = state_at(g, T)
                if st is None: cover[gid]['T_' + why] += 1; continue
                i = bisect.bisect_right(ends, T) - 1
                if i < 0: skips['rung_no_candle_le_T'] += 1; continue
                c = v[i]; age = T - c[0]
                if age > MAXAGE: skips['rung_candle_older_180s'] += 1; continue
                yb, ya = c[1], c[2]
                if yb is None or ya is None or not (0 < yb <= ya < 1): skips['rung_not_two_sided'] += 1; continue
                rows += mkrow(gid, g, series, m, leg, T, st, yb, ya, age, 'candle_grid')
            for r in STORED.get(m['ticker'], []):
                T = ts(r['observed_at']); st, why = state_at(g, T)
                if st is None: skips['stored_' + why] += 1; continue
                yb, ya = r['yb'], r['ya']
                if yb is None or ya is None or not (0 < yb <= ya < 1): skips['stored_not_two_sided'] += 1; continue
                stored_rows += mkrow(gid, g, series, m, leg, T, st, yb, ya, 0, 'stored_quotes')
def first_obs(rs):
    seen = {}; 
    for r in sorted(rs, key=lambda r: r['T']):
        if r['degenerate']: continue
        k = (r['espn_id'], r['ticker'], r['side'])
        if k not in seen: seen[k] = r
    return list(seen.values())
def boot(rs, key):
    gids = sorted({r['espn_id'] for r in rs}); ix = {g: i for i, g in enumerate(gids)}
    s = np.zeros(len(gids)); n = np.zeros(len(gids))
    for r in rs: s[ix[r['espn_id']]] += r[key]; n[ix[r['espn_id']]] += 1
    rng = np.random.default_rng(SEED)
    idx = rng.integers(0, len(gids), size=(NB, len(gids)))
    bs = s[idx].sum(1) / n[idx].sum(1)
    return [float(np.percentile(bs, 5)), float(np.percentile(bs, 95))], [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]
def metrics(rs, gate=False):
    if not rs: return {'rows': 0, 'games': 0}
    n = len(rs); g = len({r['espn_id'] for r in rs})
    o = {'rows': n, 'games': g, 'hit_rate': sum(r['y'] for r in rs) / n, 'mean_model_p': sum(r['model_p'] for r in rs) / n,
         'mean_ask': sum(r['ask'] for r in rs) / n, 'mean_model_minus_ask': sum(r['model_p'] - r['ask'] for r in rs) / n,
         'brier_model': sum((r['model_p'] - r['y']) ** 2 for r in rs) / n, 'brier_ask': sum((r['ask'] - r['y']) ** 2 for r in rs) / n,
         'd_brier': sum(r['d_brier'] for r in rs) / n, 'd_logloss': sum(r['d_logloss'] for r in rs) / n}
    o['d_brier_ci90'], o['d_brier_ci95'] = boot(rs, 'd_brier')
    o['d_logloss_ci90'], o['d_logloss_ci95'] = boot(rs, 'd_logloss')
    if gate:
        o['gate'] = {'games_ge_30': g >= 30, 'legs_ge_150': n >= 150, 'brier_ub90_lt_0': o['d_brier_ci90'][1] < 0, 'logloss_ub90_lt_0': o['d_logloss_ci90'][1] < 0}
        o['gate']['PASS'] = all(o['gate'].values())
        o['gate']['verdict'] = 'PASS (candidate only; needs independent review)' if o['gate']['PASS'] else ('WAIT (too small)' if not (o['gate']['games_ge_30'] and o['gate']['legs_ge_150']) else 'FAIL (does not beat the ask)')
    return o
PROSPECTIVE_FROM = datetime(2026, 12, 16, 16, 17, 31, tzinfo=timezone.utc).timestamp()
def blocks(rs):
    return {'combined_forward': rs, 'dec11_15_block': [r for r in rs if G[r['espn_id']]['tip'] < PROSPECTIVE_FROM],
            'prospective_block': [r for r in rs if G[r['espn_id']]['tip'] >= PROSPECTIVE_FROM]}
out = {'rule_id': FZ['rule_id'], 'prereg': 'research/live_game/PREREG_live_gauss_ncaab_v1_forward.md @ a8810de08', 'model_sha256_ok': True,
       'candle_validation': VAL, 'games_in_sample_file': len(SAMPLE), 'games_scored_input': len(G), 'skips': dict(skips),
       'kalshi_result_vs_espn_outcome': dict(result_check), 'team_code_mapping': dict(TEAMMAP), 'n_rows_grid_all': len(rows), 'n_rows_grid_degenerate': sum(r['degenerate'] for r in rows)}
nd = [r for r in rows if not r['degenerate']]
FO = first_obs(rows)
out['headline_first_obs'] = {b: {c: metrics([r for r in rs if r['cell'] == c], gate=True) for c in ('ML', 'SPREAD', 'TOTAL', 'TEAMTOTAL')} for b, rs in blocks(FO).items()}
out['headline_first_obs_pooled_informational'] = metrics(FO)
out['descriptive_all_grid_nondegenerate'] = {c: metrics([r for r in nd if r['cell'] == c]) for c in ('ML', 'SPREAD', 'TOTAL', 'TEAMTOTAL')}
out['degenerate_asks_separate'] = {c: metrics([r for r in rows if r['degenerate'] and r['cell'] == c]) for c in ('ML', 'SPREAD', 'TOTAL', 'TEAMTOTAL')}
out['by_pt_date_first_obs'] = {d: {'games': len({r['espn_id'] for r in FO if r['pt_date'] == d}), 'legs': sum(1 for r in FO if r['pt_date'] == d)} for d in sorted({r['pt_date'] for r in FO})}
# pre-declared slices (QA-0351), all non-degenerate grid observations, descriptive only
SL = collections.OrderedDict([
 ('1_H1_home_ML_YES', lambda r: r['cell'] == 'ML' and r['period'] == 1 and r['team_side'] == 'home' and r['side'] == 'YES'),
 ('2_H1_away_ML_YES', lambda r: r['cell'] == 'ML' and r['period'] == 1 and r['team_side'] == 'away' and r['side'] == 'YES'),
 ('3_H1_spread_home_team_YES', lambda r: r['cell'] == 'SPREAD' and r['period'] == 1 and r['team_side'] == 'home' and r['side'] == 'YES'),
 ('4_H1_spread_away_team_YES', lambda r: r['cell'] == 'SPREAD' and r['period'] == 1 and r['team_side'] == 'away' and r['side'] == 'YES'),
 ('5_H2_home_ML_YES', lambda r: r['cell'] == 'ML' and r['period'] == 2 and r['team_side'] == 'home' and r['side'] == 'YES'),
 ('6_H2_away_ML_YES', lambda r: r['cell'] == 'ML' and r['period'] == 2 and r['team_side'] == 'away' and r['side'] == 'YES'),
 ('7_H2_spread_home_team_YES', lambda r: r['cell'] == 'SPREAD' and r['period'] == 2 and r['team_side'] == 'home' and r['side'] == 'YES'),
 ('8_H2_spread_away_team_YES', lambda r: r['cell'] == 'SPREAD' and r['period'] == 2 and r['team_side'] == 'away' and r['side'] == 'YES'),
 ('9_last8_OVER', lambda r: r['cell'] == 'TOTAL' and r['period'] == 2 and r['clock_sec'] <= 480 and r['side'] == 'YES'),
 ('10_last8_UNDER', lambda r: r['cell'] == 'TOTAL' and r['period'] == 2 and r['clock_sec'] <= 480 and r['side'] == 'NO')])
out['slices_all_grid_nondegenerate'] = {}
for k, f in SL.items():
    m_ = metrics([r for r in nd if f(r)])
    if k.startswith(('1_', '10_')) and m_.get('rows'):
        m_['kill_flag_QA0351'] = bool(m_['mean_model_minus_ask'] >= 0.05 and m_['hit_rate'] < m_['mean_ask'])
    out['slices_all_grid_nondegenerate'][k] = m_
# secondary stored-quote view
snd = [r for r in stored_rows if not r['degenerate']]
out['secondary_stored_quotes'] = {'first_obs': {c: metrics([r for r in first_obs(stored_rows) if r['cell'] == c]) for c in ('ML', 'SPREAD', 'TOTAL', 'TEAMTOTAL')},
                                  'all_obs_nondegenerate': {c: metrics([r for r in snd if r['cell'] == c]) for c in ('ML', 'SPREAD', 'TOTAL', 'TEAMTOTAL')},
                                  'n_rows': len(stored_rows), 'n_degenerate': len(stored_rows) - len(snd)}
out['coverage_per_game'] = {k: dict(v) for k, v in cover.items()}
out['candle_age_s'] = {'n': len(rows), 'share_zero': sum(1 for r in rows if r['age_s'] == 0) / max(1, len(rows)), 'median': sorted(r['age_s'] for r in rows)[len(rows) // 2] if rows else None}
(HERE / 'forward_score_metrics.json').write_text(json.dumps(out, indent=1, default=str) + '\n')
with gzip.open(HERE / 'forward_score_rows.jsonl.gz', 'wt') as fo:
    for r in rows + stored_rows: fo.write(json.dumps(r) + '\n')
def fmt(m):
    if not m.get('rows'): return '0 rows'
    s = (f"n={m['rows']} g={m['games']} hit={m['hit_rate']:.3f} mp={m['mean_model_p']:.3f} ask={m['mean_ask']:.3f} mp-ask={m['mean_model_minus_ask']:+.3f} "
         f"dB={m['d_brier']:+.4f} [{m['d_brier_ci90'][0]:+.4f},{m['d_brier_ci90'][1]:+.4f}] dLL={m['d_logloss']:+.4f} [{m['d_logloss_ci90'][0]:+.4f},{m['d_logloss_ci90'][1]:+.4f}]")
    if 'gate' in m: s += ' | ' + m['gate']['verdict']
    if 'kill_flag_QA0351' in m: s += f" | KILL={m['kill_flag_QA0351']}"
    return s
print('teammap', dict(TEAMMAP)); print('games', len(G), 'skips', dict(skips), 'kalshi_vs_espn', dict(result_check), 'rows', len(rows), 'degenerate', out['n_rows_grid_degenerate'], 'age', out['candle_age_s'])
for b, d in out['headline_first_obs'].items():
    print('== headline', b)
    for c, m in d.items(): print('  ', c, fmt(m))
print('== pooled (info)', fmt(out['headline_first_obs_pooled_informational']))
print('== all grid descriptive'); [print('  ', c, fmt(m)) for c, m in out['descriptive_all_grid_nondegenerate'].items()]
print('== degenerate'); [print('  ', c, fmt(m)) for c, m in out['degenerate_asks_separate'].items()]
print('== slices'); [print('  ', k, fmt(m)) for k, m in out['slices_all_grid_nondegenerate'].items()]
print('== stored first obs'); [print('  ', c, fmt(m)) for c, m in out['secondary_stored_quotes']['first_obs'].items()]
print('== stored all obs'); [print('  ', c, fmt(m)) for c, m in out['secondary_stored_quotes']['all_obs_nondegenerate'].items()]
print('by date', out['by_pt_date_first_obs'])
