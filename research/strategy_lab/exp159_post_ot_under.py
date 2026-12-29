"""Exp 159: scout-2026-11-28-11 (after a team plays OT, next game total comes in under the close).
Paper/offline, read-only. Pre-specified before any outcome was computed (Dec 3 2026 ~2:10 AM PT):
 exposure = game where >=1 team's previous game in the same season went to OT; control = neither team.
 metric  = under rate (pushes dropped) exposed minus control; residual (actual - close total).
 NFL: nflverse 1999-2026, train 1999-2012, test 2013-2026 (chronological).  NBA/NHL: 2026-27 season only (game_lines.db,
 last ESPN pregame total fetched before start) -> show-only, too short.
 Also neighbours: NFL 'both teams off OT'; NBA/NHL 'off OT and back-to-back'.
 PASS = test under-rate lift >= +3pp with 95% CI > 0 AND train lift same sign; must survive Bonferroni over this exp's cells.
 Bootstrap: 4,000 resamples of games (each game appears once; cluster = game), seed 159.
"""
import json, sqlite3, numpy as np, pandas as pd, datetime as dt
R = '/workspace/master-betting'; rng = np.random.default_rng(159); B = 4000
def boot(e, c):
    e = np.asarray(e, float); c = np.asarray(c, float)
    if len(e) < 5 or len(c) < 5: return dict(n_e=len(e), n_c=len(c), lift=None)
    d = e.mean() - c.mean()
    bs = rng.choice(e, (B, len(e))).mean(1) - rng.choice(c, (B, len(c))).mean(1)
    return dict(n_e=int(len(e)), n_c=int(len(c)), under_e=round(e.mean(), 4), under_c=round(c.mean(), 4),
                lift=round(d, 4), ci=[round(float(np.percentile(bs, 2.5)), 4), round(float(np.percentile(bs, 97.5)), 4)],
                p_two=round(float(2 * min((bs <= 0).mean(), (bs >= 0).mean())), 4))
def flags(df, team_cols=('home', 'away')):
    rows = []
    for _, g in df.iterrows():
        rows += [(g.key, g.season, g.date, g.home, g.ot), (g.key, g.season, g.date, g.away, g.ot)]
    t = pd.DataFrame(rows, columns=['key', 'season', 'date', 'team', 'ot']).sort_values(['team', 'season', 'date'])
    t['prev_ot'] = t.groupby(['team', 'season']).ot.shift(1)
    t['prev_date'] = t.groupby(['team', 'season']).date.shift(1)
    t['b2b'] = (pd.to_datetime(t.date) - pd.to_datetime(t.prev_date)).dt.days == 1
    t['ot_b2b'] = (t.prev_ot == 1) & t.b2b
    a = t.groupby('key').agg(n_prev_ot=('prev_ot', lambda s: (s == 1).sum()), has_prev=('prev_ot', lambda s: s.notna().sum()),
                             n_ot_b2b=('ot_b2b', 'sum'))
    return df.merge(a, left_on='key', right_index=True)
out = {'generated_at_pt': dt.datetime.now().astimezone().isoformat(timespec='seconds'), 'cells': {}}
# ---- NFL
g = pd.read_csv(f'{R}/data/raw/nfl_games.csv')
g = g[g.total_line.notna() & g.total.notna()].copy()
g['key'] = g.game_id; g['date'] = g.gameday; g['home'] = g.home_team; g['away'] = g.away_team; g['ot'] = g.overtime.fillna(0).astype(int)
g = flags(g); g = g[(g.has_prev == 2) & (g.total != g.total_line)]
g['under'] = (g.total < g.total_line).astype(int); g['resid'] = g.total - g.total_line
for nm, lo, hi in (('train', 1999, 2012), ('test', 2013, 2026)):
    s = g[(g.season >= lo) & (g.season <= hi)]
    c = s[s.n_prev_ot == 0]
    out['cells'][f'NFL_any_{nm}'] = boot(s[s.n_prev_ot >= 1].under, c.under) | dict(resid_e=round(s[s.n_prev_ot >= 1].resid.mean(), 2), resid_c=round(c.resid.mean(), 2))
    out['cells'][f'NFL_both_{nm}'] = boot(s[s.n_prev_ot == 2].under, c.under)
# ---- NBA / NHL 2026-27 from game_lines.db (read-only)
con = sqlite3.connect(f'file:{R}/data/game_lines.db?mode=ro', uri=True)
for sp in ('NBA', 'NHL'):
    ev = pd.read_sql(f"select e.event_key key,e.season,e.game_date date,e.home,e.away,r.home_score+r.away_score tot,r.ot from game_events e join game_results r using(event_key) where e.sport='{sp}' and r.home_score is not null", con)
    ln = pd.read_sql(f"select event_key key,line,fetched_at,notes from game_lines where sport='{sp}' and market='total' and closing_status='observed_pregame' and line is not null", con)
    ln['start'] = ln.notes.map(lambda x: json.loads(x).get('start_utc'))
    ln = ln[pd.to_datetime(ln.fetched_at, utc=True, format='ISO8601') < pd.to_datetime(ln.start, utc=True, format='ISO8601')]
    ln = ln.sort_values('fetched_at').groupby('key').tail(1)[['key', 'line']]
    ev['ot'] = ev.ot.fillna(0).astype(int); ev = flags(ev).merge(ln, on='key')
    ev = ev[(ev.has_prev == 2) & (ev.tot != ev.line)]
    ev['under'] = (ev.tot < ev.line).astype(int)
    c = ev[ev.n_prev_ot == 0]
    out['cells'][f'{sp}_any_2026'] = boot(ev[ev.n_prev_ot >= 1].under, c.under) | dict(date_range=[ev.date.min(), ev.date.max()], n_days=int(ev.date.nunique()))
    out['cells'][f'{sp}_otb2b_2026'] = boot(ev[ev.n_ot_b2b >= 1].under, c.under)
out['m_cells'] = 6  # NFL_any, NFL_both (train+test count as one cell each), NBA_any, NBA_otb2b, NHL_any, NHL_otb2b
t = out['cells']['NFL_any_test']; tr = out['cells']['NFL_any_train']
out['verdict_NFL_any'] = 'PASS' if (t.get('lift') or 0) >= .03 and t['ci'][0] > 0 and tr['lift'] > 0 and t['p_two'] < .05 / 6 else 'FAIL'
json.dump(out, open(f'{R}/research/strategy_lab/exp159_post_ot_under_results.json', 'w'), indent=1, default=str)
print(json.dumps(out, indent=1, default=str))
