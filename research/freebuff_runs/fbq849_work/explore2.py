import pandas as pd, numpy as np
p=pd.read_parquet('research/freebuff_runs/fbq849_work/combo_fill_panel.parquet')
core=p[p.fill_price.notna()&p.complete_ask&p.settled].copy()
legs=pd.read_parquet('research/freebuff_runs/fbq849_work/legs_parsed.parquet')

# class definitions
def cls_presence(r):
    if r.n_same_player>0: return 'same_player_present'
    if r.p_same_game>0: return 'same_game_only'
    if r.n_cross_sport>0: return 'cross_sport_present'
    return 'cross_game_only'
# note precedence: same_player > same_game_only > cross_sport_present > cross_game_only -> cross_sport only none
core['pres_cls']=core.apply(cls_presence, axis=1)
# Alternative: 2x2 presence
core['has_sp']=core.n_same_player>0
core['has_sg']=(core.n_same_game+core.n_same_player)>0
core['has_cs']=core.n_cross_sport>0

def table(g, by):
    rows=[]
    for name, x in g.groupby(by, observed=True):
        n=len(x)
        rows.append(dict(cls=name, n=n, dates=x.date_et_use.nunique(),
            nlegs=x.n_legs.mean(),
            price=x.fill_price.mean(), allin=x.allin_mandated.mean(), prod=x.prod_ask.mean(),
            markup_med=x.markup.median(), markup_mean=x.markup.mean(),
            markup_agg=x.fill_price.sum()/x.prod_ask.sum(),
            hit=x.all_hit.mean(),
            realized_vs_prod=x.all_hit.sum()/x.prod_ask.sum(),
            combo_roi_agg=(x.all_hit.sum()-x.allin_mandated.sum())/x.allin_mandated.sum(),
            combo_roi_mean=((x.all_hit-x.allin_mandated)/x.allin_mandated).mean(),
            combo_roi_act=(x.all_hit.sum()-x.allin_actual.sum())/x.allin_actual.sum(),
            singles_roi=(x.singles_hit_sum.sum()-x.singles_allin_sum.sum())/x.singles_allin_sum.sum(),
            singles_roi_mean=x.singles_roi.mean(),
            combo_cost_per_exp_pay=x.allin_mandated.sum()/x.all_hit.sum() if x.all_hit.sum()>0 else np.inf,
            singles_cost_per_exp_pay=x.singles_allin_sum.sum()/x.singles_hit_sum.sum(),
            leg_ask=x.mean_leg_ask.mean(), leg_hit=x.singles_hit_sum.sum()/x.n_legs.sum(),
        ))
    return pd.DataFrame(rows).round(4)

print('=== primary_class ==='); print(table(core,'primary_class').to_string())
print('\n=== presence hierarchical ==='); print(table(core,'pres_cls').to_string())
for c in ['has_sp','has_sg','has_cs']:
    print('\n===',c); print(table(core,c).to_string())

# by n_legs bin and class
core['kbin']=pd.cut(core.n_legs,[1,9,19,29,49,200],labels=['2-9','10-19','20-29','30-49','50+'])
print('\n=== primary_class x kbin ===')
t=table(core,['kbin','primary_class'])
print(t[['kbin','primary_class' if 'primary_class' in t else t.columns[1],'n','dates','nlegs','markup_med','hit','combo_roi_agg','singles_roi']].to_string())
