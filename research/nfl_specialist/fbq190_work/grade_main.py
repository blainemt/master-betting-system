import pandas as pd, numpy as np, re, unicodedata, math, json
p=pd.read_parquet('main_pairs.parquet')
def norm(x):
    x=unicodedata.normalize('NFKD',str(x)).encode('ascii','ignore').decode().lower()
    x=re.sub(r"[\.'\-]",'',x); x=re.sub(r'\b(jr|sr|ii|iii|iv|v)\b','',x); return re.sub(r'\s+',' ',x).strip()
sn=pd.read_csv('/workspace/master-betting/data/raw/nfl_v2/snap_counts_2026.csv'); sn['pn']=sn.player.map(norm)
p=p.merge(sn[['game_id','pn','offense_snaps']],on=['game_id','pn'],how='left')
miss=p.receptions.isna()
p['grade_src']=np.where(~miss,'stats_row',np.where(p.offense_snaps>0,'played_zero_stats','void_or_unknown'))
p.loc[miss & (p.offense_snaps>0), ['receptions','receiving_yards']]=0.0
print(p.grade_src.value_counts().to_dict())
print(p[p.grade_src=='void_or_unknown'][['player','week']].to_string())
p=p[p.grade_src!='void_or_unknown'].copy()
p['rec_over']=(p.receptions>p.line_rec).astype(int)
p['ryd_over']=(p.receiving_yards>p.line_ryd).astype(int)
p['OO']=p.rec_over*p.ryd_over
p['UU']=(1-p.rec_over)*(1-p.ryd_over)
# price sanity
print('push lines?', ((p.line_rec%1)==0).sum(), ((p.line_ryd%1)==0).sum())
p.to_parquet('main_pairs_graded.parquet')

def fee(c, coef=0.07):
    return math.ceil(coef*c*(1-c)*100 - 1e-9)/100 if 0<c<1 else 0.0

def summarize(df, label):
    out=[]
    for pat in ['OO','UU']:
        if pat=='OO':
            a_ask,b_ask=df.over_rec, df.over_ryd; a_nv,b_nv=df.nv_over_rec, df.nv_over_ryd
        else:
            a_ask,b_ask=df.under_rec, df.under_ryd; a_nv,b_nv=1-df.nv_over_rec, 1-df.nv_over_ryd
        hit=df[pat].values
        prod_ask=(a_ask*b_ask).values; prod_nv=(a_nv*b_nv).values
        # per $1-payout contract
        cost_taker=np.array([c+fee(c) for c in prod_ask]); cost_maker=np.array([c+fee(c,0.0175) for c in prod_ask])
        # per $1 stake (contracts = 1/cost), fee scaled per contract -> same ROI
        J_ask=hit.mean()/prod_ask.mean(); J_nv=hit.mean()/prod_nv.mean()
        J_freq=hit.mean()/((df.rec_over if pat=='OO' else 1-df.rec_over).mean()*(df.ryd_over if pat=='OO' else 1-df.ryd_over).mean())
        roi_nofee=(hit.mean()-prod_ask.mean())/prod_ask.mean()
        roi_taker=(hit.sum()-cost_taker.sum())/cost_taker.sum()
        roi_maker=(hit.sum()-cost_maker.sum())/cost_maker.sum()
        # breakeven combo price incl taker fee: max c s.t. c+fee(c) <= hit
        out.append(dict(set=label,pat=pat,n=len(df),games=df.event_id.nunique(),joint_hit=hit.mean(),mean_prod_ask=prod_ask.mean(),mean_prod_nv=prod_nv.mean(),
            J_vs_ask=J_ask,J_vs_nv=J_nv,J_freq=J_freq,mean_ask_rec=a_ask.mean(),mean_ask_ryd=b_ask.mean(),
            roi_naive_nofee=roi_nofee,roi_naive_taker=roi_taker,roi_naive_maker=roi_maker,
            breakeven_cost_incl_fee=hit.mean(), H_needed_vs_ask=prod_ask.mean()/hit.mean()))
    return out
rows=[]
rows+=summarize(p,'ALL wk8-15')
for w,df in p.groupby('week'):
    rows+=summarize(df,f'wk{w}')
rows+=summarize(p[p.week<=13],'wk8-13')
rows+=summarize(p[p.week>=14],'wk14-15 (forward of FBQ-190 seasons)')
R=pd.DataFrame(rows)
R.to_csv('main_pairs_summary.csv',index=False)
print(R.round(4).to_string())
