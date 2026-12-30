"""Where are sports markets least efficient? Closing-line accuracy by segment.
Uses only completed games before the 2026-12-28 holdout start. Read-only on local files.
Metric: closing spread/total error vs result (MAE, bias), plus simple 'bet the naive side' ATS rates.
A segment is flagged only if its closing-line error is materially larger AND a simple rule beats -110 breakeven (52.4%)
with a Wilson lower bound above 52.4%. Otherwise: no evidence."""
import duckdb, json, math
c = duckdb.connect()
POWER = ('Big Ten Conference','Atlantic Coast Conference','Big 12 Conference','Southeastern Conference','Big East Conference')
out = {}

def wilson_low(k, n, z=1.96):
    if n == 0: return None
    p = k / n
    d = 1 + z*z/n
    return (p + z*z/(2*n) - z*math.sqrt(p*(1-p)/n + z*z/(4*n*n))) / d

# ---- NCAAB: closing spread/total vs result, by conference tier and season ----
q = f"""
with conf as (
  select cast(game_id as bigint) gid, groups_name
  from 'data/lake/sport=ncaab/table=schedule/season=*/*.parquet'
),
g as (
  select g.game_id, g.season, g.game_day, g.home_conference, g.away_conference,
         g.home_score, g.away_score, g.neutral,
         l.home_spread, l.total
  from 'data/cbb/games.parquet' g
  join 'data/cbb/closing_lines.parquet' l using (game_id)
  where g.final and g.game_day < '2026-12-28'
),
cm as (
  select cast(home_conference_id as varchar) id, any_value(groups_name) nm from 'data/lake/sport=ncaab/table=schedule/season=*/*.parquet' where groups_is_conference and home_conference_id = groups_id group by 1
),
gc as (
  select g.*, h.nm home_conf_name, a.nm away_conf_name
  from g left join cm h on cast(g.home_conference as integer)::varchar = h.id
         left join cm a on cast(g.away_conference as integer)::varchar = a.id
)
select season, game_day, home_conf_name, away_conf_name, home_score, away_score, home_spread, total, neutral from gc
"""
try:
    rows = c.sql(q).fetchall()
except Exception as e:
    print('ERR', e); rows = []
print('ncaab rows', len(rows))

def tier(h, a):
    hp, ap = h in POWER, a in POWER
    if hp and ap: return 'power_vs_power'
    if hp or ap: return 'power_vs_mid_or_low'
    return 'no_power_team'

seg = {}
for season, day, hc, ac, hs, as_, hsp, tot, neu in rows:
    if hs is None or as_ is None: continue
    t = tier(hc, ac)
    month = str(day)[5:7]
    for key in [('tier', t), ('season', season), ('month', month), ('all', 'all')]:
        s = seg.setdefault(key, {'n_spread': 0, 'abs_err': 0.0, 'fav_cover': 0, 'fav_n': 0, 'n_total': 0, 'tot_abs': 0.0, 'over': 0, 'tot_push': 0})
        margin = hs - as_
        if hsp is not None:
            exp_margin = -hsp  # home spread negative => home favored
            s['n_spread'] += 1
            s['abs_err'] += abs(margin - exp_margin)
            if exp_margin != 0 and margin != exp_margin:
                fav_margin = margin if exp_margin > 0 else -margin
                fav_line = abs(exp_margin)
                s['fav_n'] += 1
                s['fav_cover'] += fav_margin > fav_line
        if tot is not None:
            pts = hs + as_
            s['n_total'] += 1
            s['tot_abs'] += abs(pts - tot)
            if pts != tot:
                s['over'] += pts > tot
            else:
                s['tot_push'] += 1
res = {}
for key, s in sorted(seg.items(), key=lambda kv: str(kv[0])):
    d = {'n_spread': s['n_spread'], 'spread_mae': round(s['abs_err']/s['n_spread'], 3) if s['n_spread'] else None}
    if s['fav_n']:
        d['fav_cover_rate'] = round(s['fav_cover']/s['fav_n'], 4)
        d['fav_n'] = s['fav_n']
        d['dog_cover_rate'] = round(1 - s['fav_cover']/s['fav_n'], 4)
        d['dog_wilson_low'] = round(wilson_low(s['fav_n'] - s['fav_cover'], s['fav_n']), 4)
        d['fav_wilson_low'] = round(wilson_low(s['fav_cover'], s['fav_n']), 4)
    nt = s['n_total'] - s['tot_push']
    if s['n_total']:
        d['total_mae'] = round(s['tot_abs']/s['n_total'], 3)
    if nt:
        d['over_rate'] = round(s['over']/nt, 4)
        d['over_wilson_low'] = round(wilson_low(s['over'], nt), 4)
        d['under_wilson_low'] = round(wilson_low(nt - s['over'], nt), 4)
    res['|'.join(map(str, key))] = d
out['ncaab_closing'] = res

# ---- NFL closing lines 1999-2026 (nflverse), by season era and spread size ----
nfl = c.sql("""select season, spread_line, result, total_line, total, home_moneyline, away_moneyline
  from 'data/lake/sport=nfl/table=games/season=*/*.parquet'
  where result is not null and gameday < '2026-12-28'""").fetchall()
ns = {}
for season, sl, result, tl, tot, hml, aml in nfl:
    era = '1999-2009' if season <= 2009 else '2010-2019' if season <= 2019 else '2020-2026'
    size = None if sl is None else ('0-3' if abs(sl) <= 3 else '3.5-7' if abs(sl) <= 7 else '7.5+')
    for key in [('era', era), ('spread_size', size), ('all', 'all')]:
        s = ns.setdefault(key, {'n': 0, 'abs': 0.0, 'fav_cover': 0, 'fav_n': 0, 'tn': 0, 'tabs': 0.0, 'over': 0, 'tdec': 0})
        if sl is not None:
            s['n'] += 1; s['abs'] += abs(result - sl)
            if sl != 0 and result != sl:
                fav_res = result if sl > 0 else -result
                s['fav_n'] += 1; s['fav_cover'] += fav_res > abs(sl)
        if tl is not None and tot is not None:
            s['tn'] += 1; s['tabs'] += abs(tot - tl)
            if tot != tl:
                s['tdec'] += 1; s['over'] += tot > tl
out['nfl_closing'] = {'|'.join(map(str, k)): {
    'n': s['n'], 'spread_mae': round(s['abs']/s['n'], 3) if s['n'] else None,
    'fav_cover_rate': round(s['fav_cover']/s['fav_n'], 4) if s['fav_n'] else None,
    'dog_wilson_low': round(wilson_low(s['fav_n'] - s['fav_cover'], s['fav_n']), 4) if s['fav_n'] else None,
    'total_mae': round(s['tabs']/s['tn'], 3) if s['tn'] else None,
    'over_rate': round(s['over']/s['tdec'], 4) if s['tdec'] else None,
} for k, s in sorted(ns.items(), key=lambda kv: str(kv[0]))}

json.dump(out, open('research/data_arch/inefficiency_scan.json', 'w'), indent=1)
for k, v in out.items():
    print('\n##', k)
    for kk, vv in v.items(): print(kk, vv)
