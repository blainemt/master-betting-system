import pandas as pd, numpy as np
p=pd.read_parquet('research/freebuff_runs/fbq849_work/combo_fill_panel.parquet')
core=p[p.fill_price.notna()&p.complete_ask&p.settled].copy()
legs=pd.read_parquet('research/freebuff_runs/fbq849_work/legs_parsed.parquet')
print('core', len(core))
# pregame mid coverage
pre=pd.read_parquet('research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet', columns=['ticker','side','bid','ask','minutes_to_tip','pregame'])
pre=pre[pre.pregame & pre.ask.notna() & pre.bid.notna() & (pre.ask>0) & (pre.bid>0)]
pre['spread']=(pre.ask-pre.bid).abs()
pre_l=pre.sort_values('minutes_to_tip').groupby(['ticker','side'],as_index=False).first()
pre_l['mid']=(pre_l.bid+pre_l.ask)/2
cl=legs[legs.ticker.isin(core.ticker)].copy()
m=cl.merge(pre_l[['ticker','side','bid','ask','mid','spread']], left_on=['market_ticker','side'], right_on=['ticker','side'], how='left', suffixes=('','_pre'))
m['matched']=m.mid.notna()
agg=m.groupby('ticker').agg(n=('side_ask','size'), matched=('matched','sum'), ok_spread=('spread',lambda s: ((s<=0.05)).sum()))
core=core.merge(agg, left_on='ticker', right_index=True, how='left')
print('combos all legs matched pregame', int((core.matched==core.n).sum()), 'all matched & spread<=.05', int((core.ok_spread==core.n).sum()))
print('legs matched pre', int(m.matched.sum()), 'of', len(m), 'mean ask-mid', round((m.side_ask-m.mid).mean(),5))
# pair level dependence vectorized
sl=legs[legs.outcome.isin(['hit','miss'])&legs.side_ask.notna()].copy()
sl['hit']=(sl.outcome=='hit').astype(float)
sl['ab']=pd.cut(sl.side_ask,[0,.5,.7,.8,.85,.9,.95,1.0])
marg=sl.groupby(['sport','series','ab'],observed=True).hit.mean().rename('mhit').reset_index()
sl2=sl.merge(marg,on=['sport','series','ab'],how='left')
mmap=sl2.set_index(['market_ticker','side'])['mhit'].to_dict()
legs['mhit']=[mmap.get((mt,sd),np.nan) for mt,sd in zip(legs.market_ticker,legs.side)]
PROP={'KXNBAPTS','KXNBAREB','KXNBA3PT','KXNBAAST','KXNBAPRA','KXNBASTL','KXNBABLK','KXNBASTOCK','KXNBA2DPROT','KXNBAPTSPROT','KXNBAREBPROT','KXNBA3PTPROT','KXNBAASTPROT','KXNBAPRAPROT','KXNHLPTS','KXNHLGOAL','KXNHLAST','KXNFLPASSYDS','KXNFLRECYDS','KXNFLRSHYDS','KXNFLREC','KXNFLTD','KXNFLPASSCOMP','KXNFLPASSINT','KXNFLPASSTDS','KXNFLRRYDS','KXNFLPASSYDSPROT','KXNFLRECYDSPROT','KXNFLRSHYDSPROT','KXNFLRECPROT','KXNFLTDPROT','KXNFLPASSTDSPROT'}
lcore=legs[legs.ticker.isin(core.ticker)].copy()
lcore['prop']=lcore.series.isin(PROP)
from collections import defaultdict
aggp={c:np.zeros(4) for c in ['same_player','same_game','cross_game','cross_sport']}
for tk,g in lcore.groupby('ticker'):
    g=g.reset_index(drop=True)
    sp=g.sport.values; gd=g.game_date.values; gm=g.game.values; pr=g.prop.values; en=g.entity.values
    ask=g.side_ask.values.astype(float); hit=(g.outcome.values=='hit').astype(float); mh=g.mhit.values.astype(float)
    n=len(g)
    if n<2: continue
    iu,ju=np.triu_indices(n,1)
    cross_sport=sp[iu]!=sp[ju]
    samegame=(gd[iu]==gd[ju])&(gm[iu]==gm[ju])&(~cross_sport)
    sameplayer=samegame&pr[iu]&pr[ju]&(en[iu]==en[ju])
    samegame_only=samegame&(~sameplayer)
    crossgame=(~cross_sport)&(~samegame)
    both=hit[iu]*hit[ju]
    pp=mh[iu]*mh[ju]
    valid=np.isfinite(pp)
    for c,mask in [('same_player',sameplayer),('same_game',samegame_only),('cross_game',crossgame),('cross_sport',cross_sport)]:
        aggp[c][0]+=mask.sum()
        aggp[c][1]+=both[mask].sum()
        vv=mask&valid
        aggp[c][2]+=pp[vv].sum()
        aggp[c][3]+=vv.sum()
for c,v in aggp.items():
    print(c, 'pairs', int(v[0]), 'both_hit', int(v[1]), 'hit_rate', round(v[1]/v[0],5) if v[0]>0 else None, 'sum_prod_marg', round(v[2],3), 'lift', round(v[1]/v[2],3) if v[2]>0 else None, 'n_prod', int(v[3]))
# also combo-level realized ratio by primary class + presence
def cls(r):
    if r.n_same_player>0: return 'same_player_present'
    if r.p_same_game>0: return 'same_game_only'
    if r.n_cross_sport>0: return 'cross_sport_present'
    return 'cross_game_only'
core['pres_cls']=core.apply(cls,axis=1)
for col in ['primary_class','pres_cls']:
    print('\n',col)
    print(core.groupby(col).agg(n=('ticker','size'), sum_prod=('prod_ask','sum'), sum_fill=('fill_price','sum'), sum_allin=('allin_mandated','sum'), sum_leg_hits=('singles_hit_sum','sum'), sum_leg_allin=('singles_allin_sum','sum'), hits=('all_hit','sum')).assign(markup_agg=lambda d:d.sum_fill/d.sum_prod, realized=lambda d:d.hits/d.sum_prod).round(4).to_string())
