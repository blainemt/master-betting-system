#!/usr/bin/env python3
"""Build slim historical real-vig panel + append late NCAAB totals for FBQ-AC1230-2."""
import json
import math
import re
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path('/workspace/master-betting')
WORK = ROOT / 'research/freebuff_runs/fbq_ac1230_2_work'
FS = ROOT / 'research/freebuff_runs/fs_parlay_legs.parquet'

PROP_MARKETS = {
    'ast', 'pts', 'reb', 'tpm',
    'player_reception_yds', 'player_receptions', 'player_rush_yds',
    'player_points', 'player_shots_on_goal',
}


def norm_name(s):
    if s is None or (isinstance(s, float) and math.isnan(s)):
        return ''
    s = str(s).lower().strip()
    s = s.replace('.', ' ').replace("'", '').replace('-', ' ')
    s = re.sub(r'[^a-z0-9 ]+', ' ', s)
    toks = [t for t in s.split() if t]
    toks = [t for t in toks if t not in {'jr', 'sr', 'ii', 'iii', 'iv', 'v'}]
    return ' '.join(toks)


def norm_li(s):
    toks = norm_name(s).split()
    if not toks:
        return ''
    if len(toks) == 1:
        return toks[0]
    return toks[0][0] + '|' + toks[-1]


def holiday_flags(dates):
    d = pd.to_datetime(pd.Series(dates), errors='coerce')
    out = []
    for dt in d:
        if pd.isna(dt):
            out.append(False)
            continue
        m, day = dt.month, dt.day
        flag = ((m == 12 and day >= 24) or (m == 1 and day == 1))
        if m == 11:
            fourth_thu = [x for x in pd.date_range(f'{dt.year}-11-01', f'{dt.year}-11-30')
                          if x.weekday() == 3]
            if len(fourth_thu) >= 4:
                th = fourth_thu[3].date()
                delta = (dt.date() - th).days
                if 0 <= delta <= 3:
                    flag = True
        out.append(bool(flag))
    return pd.Series(out, index=d.index, dtype=bool)


def main():
    flags = pd.read_parquet(WORK / 'league_game_flags.parquet')
    sm = pd.read_parquet(WORK / 'star_map.parquet')

    need_cols = ['sport', 'season', 'date', 'gid', 'entity', 'player_key', 'market',
                 'side', 'line', 'ask', 'fair', 'hit', 'actual', 'price_source']
    fs = pd.read_parquet(FS, columns=need_cols)
    rv = fs[fs['price_source'] != 'translated_main_fair'].copy()
    del fs
    rv['gid'] = rv['gid'].astype(str)
    rv['date'] = rv['date'].astype(str)
    rv['is_prop'] = rv['market'].isin(PROP_MARKETS)
    rv['market_family'] = np.where(rv['market'] == 'moneyline', 'moneyline',
                          np.where(rv['market'] == 'spread', 'spread',
                          np.where(rv['market'] == 'total', 'total', 'prop')))
    rv['holiday'] = holiday_flags(rv['date'])

    # flags merge (NBA/NCAAB/NFL; NHL only current schedule so mostly no match)
    fl = flags[['sport', 'game_id', 'national_tv', 'national_any']].copy()
    fl['game_id'] = fl['game_id'].astype(str)
    fl = fl.rename(columns={'game_id': 'gid', 'national_tv': 'national_tv_flag',
                            'national_any': 'national_any_flag'})
    fl = fl.drop_duplicates(['sport', 'gid'], keep='last')
    rv = rv.merge(fl, on=['sport', 'gid'], how='left')
    rv['flags_matched'] = rv['national_tv_flag'].notna()
    rv['national_tv'] = rv['national_tv_flag'].fillna(False).astype(bool)
    rv['national_any'] = rv['national_any_flag'].fillna(False).astype(bool)
    rv = rv.drop(columns=['national_tv_flag', 'national_any_flag'])

    # star map: one season dict per sport/target label
    star_lookup = {}
    for r in sm.itertuples(index=False):
        star_lookup.setdefault((r.sport, r.target_label), set()).add(r.star_key)

    star_vals = []
    for sp, season, is_prop, ent, pk in zip(rv['sport'].values, rv['season'].values,
                                            rv['is_prop'].values, rv['entity'].values,
                                            rv['player_key'].values):
        if not is_prop:
            star_vals.append(False)
            continue
        key = norm_li(ent) if sp == 'NHL' else norm_name(pk if isinstance(pk, str) and pk else ent)
        star_vals.append(key in star_lookup.get((sp, season), set()))
    rv['star'] = star_vals

    keep = ['sport', 'season', 'date', 'gid', 'entity', 'player_key', 'market',
            'market_family', 'is_prop', 'side', 'line', 'ask', 'fair', 'hit',
            'actual', 'price_source', 'national_tv', 'national_any', 'flags_matched',
            'holiday', 'star']
    out = rv[keep].copy()
    out.to_parquet(WORK / 'hist_panel.parquet', index=False)
    print('hist_panel', out.shape, 'size MB', round((WORK / 'hist_panel.parquet').stat().st_size / 1e6, 2))

    # append NCAAB totals from fs real-vig for 2024-25/2025-26
    ht = pd.read_parquet(WORK / 'hist_totals.parquet')
    t = rv[(rv.sport == 'NCAAB') & (rv.market == 'total')].copy()
    t['side_u'] = t['side'].astype(str).str.upper()
    app = []
    for gid, g in t.groupby('gid', sort=False):
        yes = g[g.side_u == 'YES']
        no = g[g.side_u == 'NO']
        if yes.empty or no.empty:
            continue
        y = yes.iloc[0]
        n = no.iloc[0]
        app.append(dict(
            sport='NCAAB', season_label=str(y['season']), date=str(y['date']), gid=str(gid),
            total_line=float(y['line']), actual_total=np.nan,
            under_hit=bool(n['hit']), over_hit=bool(y['hit']),
            push=bool((not n['hit']) and (not y['hit'])),
            under_ask=float(n['ask']), over_ask=float(y['ask']),
            national_tv=bool(y['national_tv']), holiday=bool(y['holiday']),
            source='fs_parlay_book_game_contract',
        ))
    appdf = pd.DataFrame(app)
    ht2 = pd.concat([ht, appdf], ignore_index=True)
    ht2 = ht2.drop_duplicates(['sport', 'season_label', 'gid', 'source'], keep='first')
    ht2.to_parquet(WORK / 'hist_totals.parquet', index=False)
    print('hist_totals appended', len(appdf), 'total', len(ht2))

    audit = dict(
        hist_panel_rows=int(len(out)),
        hist_panel_by_sport=out.groupby('sport').size().to_dict(),
        hist_panel_by_season={f'{k[0]}|{k[1]}': int(v) for k, v in out.groupby(['sport', 'season']).size().items()},
        flags_match_rate_by_sport=out.groupby('sport')['flags_matched'].mean().to_dict(),
        national_tv_rate_by_sport=out.groupby('sport')['national_tv'].mean().to_dict(),
        star_prop_rate_by_sport=out[out.is_prop].groupby('sport')['star'].mean().to_dict(),
        hist_totals_by_sport=ht2.groupby('sport').size().to_dict(),
        hist_totals_ncaab_late=int(len(appdf)),
        hist_totals_by_source=ht2.groupby('source').size().to_dict(),
    )
    json.dump(audit, open(WORK / 'hist_audit.json', 'w'), indent=2, default=str)
    print(json.dumps(audit, indent=2, default=str)[:4000])


if __name__ == '__main__':
    main()
