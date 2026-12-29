"""FBQ-374 Step 4: zero-refit Dec-2026 real Kalshi >6h/>12h pre-tip ceil-fee ROI check."""
import datetime
import glob
import json
import math
import os
import re
import unicodedata
import numpy as np
import pandas as pd

import fbq374_evaluate as E

BASE = E.BASE
RUN = E.RUN
WORK = E.WORK
BAD_MMDD = {'11-28', '11-29'}
pt = lambda s: datetime.datetime.fromisoformat(s.replace('Z', '+00:00'))
SERIES_STAT = {
    'KXNBAREB': 'reb', 'KXNBAREBPROT': 'reb', 'KXNBAPTS': 'pts', 'KXNBAPTSPROT': 'pts',
    'KXNBA3PT': 'tpm', 'KXNBA3PTPROT': 'tpm', 'KXNBAAST': 'ast', 'KXNBAASTPROT': 'ast',
}


def norm(s):
    s = unicodedata.normalize('NFKD', str(s or '')).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z ]', '', s).strip()


def shrink_sum(vals, cnt, prior, k=5.0):
    return (float(np.nansum(vals)) + k * prior) / (cnt + k)


def load_box_games():
    """Dec-2026 NBA box scores (gid, tip_utc, player rows with min/pf/pts/reb/ast/tpm/dnp)."""
    games, prows = [], []
    for f in glob.glob(BASE + '/data/raw/nba_box/*.json'):
        try:
            d = json.load(open(f))
        except Exception:
            continue
        gid = str(d['id'])
        date = str(d.get('date', ''))[:10]
        tip = pt(d['date'])
        games.append(dict(gid=gid, date=date, tip_utc=tip))
        for t in d.get('players', []):
            team = t['team']['abbreviation']
            for st in t.get('statistics', []):
                names = st.get('names', [])
                ni = {x: i for i, x in enumerate(names)}

                def gv(*keys):
                    for k in keys:
                        if k in ni and ni[k] < len(st.get('athletes', [{}])[0].get('stats', [])):
                            return ni[k]
                    return None

                def num(a, *keys):
                    i = gv(*keys)
                    if i is None or i >= len(a.get('stats', [])):
                        return np.nan
                    try:
                        return float(str(a['stats'][i]).split('-')[0])
                    except Exception:
                        return np.nan

                for a in st.get('athletes', []):
                    ath = a.get('athlete', {})
                    prows.append(dict(gid=gid, date=date, tip_utc=tip, team=team,
                                      pid=str(ath.get('id', '')), name=norm(ath.get('displayName', '')),
                                      dnp=int(bool(a.get('didNotPlay'))),
                                      min=num(a, 'MIN'), pf=num(a, 'PF'), pts=num(a, 'PTS'),
                                      reb=num(a, 'REB'), ast=num(a, 'AST'), tpm=num(a, '3PT')))
    return pd.DataFrame(games).drop_duplicates('gid'), pd.DataFrame(prows)


def build_dec_priors(games, prows):
    """Strictly prior-date causal hazard priors from box scores only; same 4 names as historical Track A."""
    g = games.sort_values('tip_utc').copy()
    g = g[g.date >= '2026-11-19'].copy()
    pf = prows[prows.gid.isin(set(g.gid))].copy()
    pf['pf36'] = np.where(pf['min'] > 0, pf.pf / pf['min'] * 36.0, np.nan)
    tg = pf.groupby(['gid', 'team'], as_index=False).agg(team_pf=('pf', 'sum'), team_pts=('pts', 'sum'))
    tg = tg.merge(g[['gid', 'date', 'tip_utc']], on='gid', how='left')
    opp_lookup = {}
    for gid, grp in pf.groupby('gid'):
        teams = list(grp.team.unique())
        if len(teams) == 2:
            opp_lookup[(gid, teams[0])] = teams[1]
            opp_lookup[(gid, teams[1])] = teams[0]
    tg['opp'] = [opp_lookup.get((r.gid, r.team), '') for r in tg.itertuples(index=False)]
    tg = tg.merge(tg[['gid', 'team', 'team_pf', 'team_pts']].rename(
        columns={'team': 'opp', 'team_pf': 'opp_pf', 'team_pts': 'opp_pts'}),
        on=['gid', 'opp'], how='left')
    tg['margin'] = tg.team_pts - tg.opp_pts
    tg['blow'] = (tg.margin.abs() >= 15).astype(float)
    tg = tg.sort_values(['team', 'tip_utc'])
    tg['blow_roll'] = tg.groupby('team').blow.transform(lambda s: s.shift(1).ewm(alpha=1/15, adjust=False).mean())
    tg['team_pf_roll'] = tg.groupby('team').team_pf.transform(lambda s: s.shift(1).ewm(alpha=1/15, adjust=False).mean())
    tg['n_prior'] = tg.groupby('team').cumcount().clip(upper=15)
    tg['blow_prior'] = [shrink_sum([v], n, 0.43, k=5.0) if np.isfinite(v) else 0.43
                        for v, n in zip(tg.blow_roll, tg.n_prior)]
    tg['opp_pf_prior'] = [shrink_sum([v], n, 20.0, k=5.0) if np.isfinite(v) else 20.0
                          for v, n in zip(tg.team_pf_roll, tg.n_prior)]
    tg_key = tg.set_index(['gid', 'team'])[['blow_prior', 'opp_pf_prior']]

    pf = pf.sort_values(['pid', 'tip_utc'])
    pf['pf36_roll'] = pf.groupby('pid').pf36.transform(lambda s: s.shift(1).ewm(alpha=1/15, adjust=False).mean())
    pf['min_mean10'] = pf.groupby('pid')['min'].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    pf['min_std10'] = pf.groupby('pid')['min'].transform(lambda s: s.shift(1).rolling(10, min_periods=3).std())
    pf['n_prior'] = pf.groupby('pid').cumcount().clip(upper=15)
    pf['pf36_prior'] = [shrink_sum([v], n, 3.5, k=5.0) if np.isfinite(v) else 3.5
                        for v, n in zip(pf.pf36_roll, pf.n_prior)]
    pf['min_cv10'] = np.where((pf.min_std10.notna()) & (pf.min_mean10 > 1),
                              pf.min_std10 / pf.min_mean10, np.nan)
    pf['min_cv10'] = pf.min_cv10.fillna(0.45).clip(0, 3)
    pf = pf.merge(tg_key.reset_index(), on=['gid', 'team'], how='left')
    pf['blow_prior'] = pf.blow_prior.fillna(0.43)
    pf['opp_pf_prior'] = pf.opp_pf_prior.fillna(20.0)
    return pf


def build_hist_reduced():
    """Same 4 reduced causal hazard features from historical player_features.pkl + team_games.pkl."""
    pf = pd.read_pickle(BASE + '/data/nba_factors/player_features.pkl')
    tg = pd.read_pickle(BASE + '/data/nba_factors/team_games.pkl')
    keep = ['gid', 'pid', 'date', 'season', 'pf', 'min', 'p_pf36', 'p_min_lt20', 'min_cv10',
            't_fta_allowed', 't_fta_drawn', 't_blowout_game', 't_garbage_game', 'margin']
    pf = pf[[c for c in keep if c in pf.columns]].copy()
    pf['gid'] = pf.gid.astype(str)
    pf['pid'] = pf.pid.astype(str)
    pf['date'] = pd.to_datetime(pf.date)
    # align with tactical parquet's strictly-prior 15g hazard features
    tac = pd.read_parquet(E.TACT + '/nba_tactical_features.parquet',
                          columns=['gid', 'pid', 'ta_nba_p_pf36_15g', 'ta_nba_foul5_x_opp_early',
                                   'ta_nba_coach_garbage_rate_prior', 'ta_nba_min_cv10',
                                   'ta_nba_opp_foul_draw_15g'])
    tac['gid'] = tac.gid.astype(str)
    tac['pid'] = tac.pid.astype(str)
    t = tac.rename(columns={
        'ta_nba_p_pf36_15g': 'pf36_prior',
        'ta_nba_coach_garbage_rate_prior': 'blow_prior',
        'ta_nba_min_cv10': 'min_cv10',
        'ta_nba_opp_foul_draw_15g': 'opp_pf_prior'})
    t['lt20_prior'] = np.nan
    return t


def main():
    games, prows = load_box_games()
    print('Dec box games', len(games), 'player rows', len(prows), flush=True)
    dec_priors = build_dec_priors(games, prows)
    print('dec_priors rows', len(dec_priors), 'with prior', dec_priors.pf36_prior.notna().sum(), flush=True)

    # ESPN full summaries: game code -> (gid, tip_utc)
    tip_by_pair, gid_by_pair = {}, {}
    for f in glob.glob(BASE + '/data/raw/nba_v2/summary/*.json'):
        try:
            d = json.load(open(f))
            c = d['header']['competitions'][0]
            home = next(x['team']['abbreviation'] for x in c['competitors'] if x.get('homeAway') == 'home')
            away = next(x['team']['abbreviation'] for x in c['competitors'] if x.get('homeAway') == 'away')
            dt = str(c.get('date'))[:10]
            tip_by_pair[(away, home, dt)] = pt(c['date'])
            gid_by_pair[(away, home, dt)] = str(c['id'])
        except Exception:
            pass

    recs = []
    for line in open(BASE + '/data/real_kalshi_combos.jsonl'):
        d = json.loads(line)
        pa = str(d.get('placed_at') or d.get('ts_pt') or '')
        if not pa.startswith('2026-12'):
            continue
        try:
            t = pt(pa)
        except Exception:
            continue
        for lg in d.get('legs') or []:
            if not isinstance(lg, dict) or str(lg.get('sport', '')).lower() != 'nba':
                continue
            st = SERIES_STAT.get(str(lg.get('series', '')))
            if st is None:
                continue
            m = re.search(r'26([A-Z]{3})(\d{2})([A-Z]{3})([A-Z]{3})', str(lg.get('event_ticker', '')))
            if not m:
                continue
            mo, dd, away, home = m.groups()
            gdate = datetime.datetime.strptime('2026-' + mo + dd, '%Y-%b%d').strftime('%Y-%m-%d')
            gnext = (datetime.datetime.strptime(gdate, '%Y-%m-%d') + datetime.timedelta(days=1)).strftime('%Y-%m-%d')
            key = (away, home, gdate) if (away, home, gdate) in tip_by_pair else (away, home, gnext)
            if key not in tip_by_pair:
                continue
            tip = tip_by_pair[key]
            lead = (tip - t).total_seconds() / 3600.0
            line = lg.get('line')
            if line is None:
                mm = re.search(r':\s*(\d+(?:\.\d+)?)\+', str(lg.get('title', '')))
                line = float(mm.group(1)) if mm else None
            if line is None:
                continue
            ask, bid = lg.get('ask'), lg.get('bid')
            spread = (float(ask) - float(bid)) if ask is not None and bid is not None else np.nan
            recs.append(dict(slate=str(d.get('slate_date', ''))[:10], gid=gid_by_pair[key], tip_utc=tip,
                             placed_at=pa, lead_h=lead, player=norm(lg.get('player', '')),
                             stat=st, line=float(line), side=str(lg.get('side', '')).lower(),
                             ask=float(ask) if ask is not None else np.nan,
                             bid=float(bid) if bid is not None else np.nan, spread=spread,
                             live=bool(lg.get('live')), series=lg.get('series')))
    k = pd.DataFrame(recs)
    print('Kalshi NBA legs with tip', len(k), flush=True)
    box_stat = {'pts': 'pts', 'reb': 'reb', 'ast': 'ast', 'tpm': 'tpm'}
    box_key = {}
    for r in prows.itertuples(index=False):
        box_key[(r.gid, r.name)] = r
    out = []
    for r in k.itertuples(index=False):
        br = box_key.get((r.gid, r.player))
        if br is None:
            continue
        if br.dnp == 1 or not np.isfinite(br.min) or br.min <= 0:
            continue
        actual = getattr(br, box_stat[r.stat])
        if not np.isfinite(actual):
            continue
        T = int(math.ceil(r.line - 1e-9))
        hit_over = 1 if actual >= T else 0
        hit = hit_over if r.side == 'yes' else 1 - hit_over
        out.append(r._asdict() | dict(actual=float(actual), hit=int(hit), hit_over=hit_over,
                                      dnp=br.dnp))
    dk = pd.DataFrame(out)
    dk = dk[~dk.slate.str.slice(5, 10).isin(BAD_MMDD)]
    dk = dk[(~dk.live) & dk.spread.notna() & (dk.spread <= 0.05 + 1e-9)].copy()
    print('Dec Kalshi >6h strict settleable legs', len(dk),
          'gids', dk.gid.nunique(), 'dates', dk.slate.nunique(), flush=True)
    dk = dk.merge(dec_priors[['gid', 'pid', 'name', 'pf36_prior', 'min_cv10',
                              'blow_prior', 'opp_pf_prior']],
                  left_on=['gid', 'player'], right_on=['gid', 'name'], how='left')
    dk['date'] = dk.slate
    dk.to_parquet(WORK + '/fbq374_dec_kalshi.parquet', index=False)
    print(dk[['slate', 'gid', 'lead_h', 'player', 'stat', 'line', 'side', 'ask', 'bid', 'spread',
              'hit', 'pf36_prior', 'min_cv10', 'blow_prior', 'opp_pf_prior']].head(10).to_string(), flush=True)
    print('missing priors', dk.pf36_prior.isna().sum(), flush=True)


if __name__ == '__main__':
    main()
