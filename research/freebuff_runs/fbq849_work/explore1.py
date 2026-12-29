import json, re, os
import pandas as pd, numpy as np
from collections import Counter

ROOT='/workspace/master-betting'
legs=pd.read_parquet(ROOT+'/research/runpod_gpu/batch19_build/data/kalshi_combo_legs.parquet')

def parse_mt(mt):
    parts=str(mt).split('-')
    series=parts[0]
    dc=None; game=''; entity=''; tail=''
    if len(parts)>=3:
        seg=parts[1]
        m=re.match(r'^(\d{2}[A-Z]{3}\d{2})(.*)$', seg)
        if m:
            dc=m.group(1); game=m.group(2)
        else:
            game=seg
        entity=parts[2]
        tail='-'.join(parts[3:]) if len(parts)>3 else ''
    return series, dc, game, entity, tail

parsed=legs.market_ticker.map(parse_mt)
legs[['p_series','p_dc','game','entity','line_tail']]=pd.DataFrame(parsed.tolist(), index=legs.index)
print('dc null', legs.p_dc.isna().sum(), 'game null', (legs.game=='').sum())
legs['game_date']=pd.to_datetime(legs.p_dc, format='%y%b%d', errors='coerce').dt.date.astype(str)
print('game_date range', legs.game_date.min(), legs.game_date.max(), 'null', (legs.game_date=='NaT').sum())
dup=legs.groupby(['ticker','market_ticker','side']).size()
print('dup leg within combo', int((dup>1).sum()), 'max', int(dup.max()) if len(dup) else 0)

PROP_SERIES={'KXNBAPTS','KXNBAREB','KXNBA3PT','KXNBAAST','KXNBAPRA','KXNBASTL','KXNBABLK','KXNBASTOCK','KXNBA2DPROT',
 'KXNBAPTSPROT','KXNBAREBPROT','KXNBA3PTPROT','KXNBAASTPROT','KXNBAPRAPROT',
 'KXNHLPTS','KXNHLGOAL','KXNHLAST',
 'KXNFLPASSYDS','KXNFLRECYDS','KXNFLRSHYDS','KXNFLREC','KXNFLTD','KXNFLPASSCOMP','KXNFLPASSINT','KXNFLPASSTDS','KXNFLRRYDS',
 'KXNFLPASSYDSPROT','KXNFLRECYDSPROT','KXNFLRSHYDSPROT','KXNFLRECPROT','KXNFLTDPROT','KXNFLPASSTDSPROT'}
print('non-prop series', sorted(set(legs.series)-PROP_SERIES))

rows=[]
for tk, g in legs.groupby('ticker'):
    recs=[]
    for (sport, series, gdate, game, ent, mt, side, ask, out) in zip(g.sport, g.series, g.game_date, g.game, g.entity, g.market_ticker, g.side, g.side_ask, g.outcome):
        recs.append((sport, series, gdate, game, ent, mt, side, series in PROP_SERIES))
    n=len(recs)
    cnt=Counter()
    for i in range(n):
        ai=recs[i]
        for j in range(i+1,n):
            bj=recs[j]
            if ai[0]!=bj[0]: c='cross_sport'
            elif (ai[2],ai[3])!=(bj[2],bj[3]): c='cross_game'
            elif ai[7] and bj[7] and ai[4]==bj[4] and ai[4]!='': c='same_player'
            elif ai[5]==bj[5] and ai[6]!=bj[6]: c='same_market_opp'
            elif ai[5]==bj[5]: c='same_market'
            else: c='same_game'
            cnt[c]+=1
    npairs=n*(n-1)//2
    settled=bool(g.outcome.isin(['hit','miss']).all())
    complete_ask=bool(g.side_ask.notna().all())
    rows.append(dict(ticker=tk, n_legs=n, n_games=int(g.game.nunique()), n_sports=int(g.sport.nunique()),
        n_players=int(g.loc[g.series.isin(PROP_SERIES),'entity'].nunique()),
        sports='|'.join(sorted(g.sport.unique())),
        game_date_min=g.game_date.min(), game_date_max=g.game_date.max(),
        n_game_dates=int(g.game_date.nunique()),
        p_same_player=cnt['same_player']/npairs, p_same_game=cnt['same_game']/npairs,
        p_same_market=cnt['same_market']/npairs, p_same_market_opp=cnt['same_market_opp']/npairs,
        p_cross_game=cnt['cross_game']/npairs, p_cross_sport=cnt['cross_sport']/npairs,
        n_same_player=cnt['same_player'], n_same_game=cnt['same_game'], n_cross_game=cnt['cross_game'], n_cross_sport=cnt['cross_sport'],
        complete_ask=complete_ask, settled=settled,
        all_hit=int((g.outcome=='hit').all()) if settled else np.nan,
        prod_ask=float(g.side_ask.prod()) if complete_ask else np.nan,
        n_null_ask=int(g.side_ask.isna().sum()),
        mean_ask=float(g.side_ask.mean()) if g.side_ask.notna().any() else np.nan,
    ))
combo=pd.DataFrame(rows)
print('combo panel', len(combo), 'complete_ask', int(combo.complete_ask.sum()), 'settled', int(combo.settled.sum()))
for c in ['p_same_player','p_same_game','p_same_market','p_same_market_opp','p_cross_game','p_cross_sport']:
    print(c, 'gt0', int((combo[c]>0).sum()), 'mean', round(combo[c].mean(),4), 'p50', round(combo[c].median(),4))
def prim(r):
    vals={'same_player':r.p_same_player,'same_game':r.p_same_game,'cross_game':r.p_cross_game,'cross_sport':r.p_cross_sport}
    return max(vals, key=vals.get)
combo['primary_class']=combo.apply(prim, axis=1)
print(combo.primary_class.value_counts().to_string())
print('n_legs by primary class:')
print(combo.groupby('primary_class').n_legs.describe()[['count','min','25%','50%','75%','max']].round(1).to_string())
print('same-game pair present combos:', int((combo.p_same_game+combo.p_same_player+combo.p_same_market+combo.p_same_market_opp>0).sum()))
print(combo.sort_values('n_legs').head(15)[['ticker','n_legs','n_games','sports','primary_class','p_same_player','p_same_game','p_cross_game','p_cross_sport','complete_ask']].to_string())
combo.to_parquet(ROOT+'/research/freebuff_runs/fbq849_work/combo_meta.parquet', index=False)
legs.to_parquet(ROOT+'/research/freebuff_runs/fbq849_work/legs_parsed.parquet', index=False)
