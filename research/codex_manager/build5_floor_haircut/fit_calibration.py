from pathlib import Path
import json, pandas as pd, numpy as np
D=Path(__file__).resolve().parent
MAP={'KXNBA3PT':'player_threes','KXNBAPTS':'player_points','KXNBAREB':'player_rebounds','KXNBAAST':'player_assists','KXNBAPRA':'player_points_rebounds_assists','KXNHLPTS':'player_points'}
def binof(a): return min(19,max(0,int(float(a)*20+1e-9)))
def policy(l,s,a): return a*.973 if l=='nba' and s=='yes' else a-(.105 if l=='nhl' and s=='no' and a>=.90 else .015)
def fit(df):
    groups=[]
    for keys in [['side','bin'],['league','side','bin'],['league','family','side','bin']]:
        g=df.groupby(keys,observed=True).y.agg(['count','sum']); groups.append({'|'.join(map(str,k if isinstance(k,tuple) else (k,))):[int(v['count']),int(v['sum'])] for k,v in g.iterrows()})
    return groups
def lookup(table,lg,fam,side,a):
    b=str(binof(a)); p=policy(lg,side,a)
    for group,key in zip(table,[f'{side}|{b}',f'{lg}|{side}|{b}',f'{lg}|{fam}|{side}|{b}']):
        n,s=group.get(key,[0,0]); p=(s+200*p)/(n+200)
    return p
if __name__=='__main__':
    d=pd.read_parquet('research/mass_search/data/k_legs.parquet',columns=['day','league','family','side','ask','model_p','y'])
    d=d[d.league.isin(['nba','nhl']) & d.y.isin([0,1]) & d.ask.between(.5,.95) & d.family.isin(MAP.values())].copy();d['bin']=d.ask.map(binof); d['day']=d.day.astype(str)
    train=d[d.day<'2026-11-23']; test=d[d.day>='2026-11-23']; tab=fit(train);test=test.copy();test['pred']=[lookup(tab,r.league,r.family,r.side,r.ask) for r in test.itertuples()];test['policy']=[policy(r.league,r.side,r.ask) for r in test.itertuples()]
    report={'train':len(train),'test':len(test),'train_days':[train.day.min(),train.day.max()],'test_days':[test.day.min(),test.day.max()],'test_days_n':int(test.day.nunique()),'brier_fit':float(((test.pred-test.y)**2).mean()),'brier_policy':float(((test.policy-test.y)**2).mean()),'bins':[]}
    for (lg,side,b),g in test.groupby(['league','side','bin']):
        report['bins'].append(dict(league=lg,side=side,ask_bin=int(b),n=len(g),pred=float(g.pred.mean()),hit=float(g.y.mean()),policy=float(g.policy.mean())))
    report['family_bins']=[]
    for (lg,fam,side,b),g in test.groupby(['league','family','side','bin']):
        report['family_bins'].append(dict(league=lg,family=fam,side=side,ask_bin=int(b),n=len(g),pred=float(g.pred.mean()),hit=float(g.y.mean()),policy=float(g.policy.mean())))
    (D/'oos.json').write_text(json.dumps(report,indent=2));(D/'calibration_table.json').write_text(json.dumps(fit(d),separators=(',',':')))
    rows=[json.loads(s) for s in open('data/real_kalshi_combos.jsonl')];rows=[r for r in rows if r.get('slate_date')=='2026-12-03' and r.get('paper') is False and r.get('event')!='correction'];(D/'ticket_fixture.json').write_text(json.dumps([{'tag':r['tag'],'floor':r['model_floor'],'legs':[{k:l.get(k) for k in ['sport','market','side','ask','cal_p','cal_use','p_adj']} for l in r['legs']]} for r in rows],separators=(',',':')))
    print(json.dumps({k:v for k,v in report.items() if k!='bins'},indent=2));print('fixture',len(rows),sum(len(r['legs']) for r in rows))
