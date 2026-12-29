import json,sys
from mr42_lib import *
P,T,PO=pooled()
out={}
E_=elig(PO)
print('pooled eligible',len(E_),'P',(E_.src=='P').sum(),'T',(E_.src=='T').sum())
# pair count
Pp=Pairs(E_,['model_p','ask']); print('pairs',len(Pp.I))
def run(name,d,sc=('model_p','ask'),diffs=(('model_p','ask'),)):
    r=auc_boot(d,list(sc),diffs); out[name]=r; print(name,json.dumps(r)[:400],flush=True)
# primary
run('POOLED',E_)
Ec=E_[E_.p_cal.notna()].reset_index(drop=True)
run('POOLED_pcal_subset',Ec,('model_p','p_cal','ask'),(('model_p','ask'),('p_cal','ask'),('model_p','p_cal')))
# by sport / market group
for s,g in E_.groupby('sport'): run('sport:'+s,g.reset_index(drop=True))
for s,g in E_.groupby('mg'): run('mgroup:'+s,g.reset_index(drop=True))
for s,g in E_.groupby(['sport','mg']):
    if len(g)>=150: run('sport_mg:%s|%s'%s,g.reset_index(drop=True))
# subsets
run('SourceP_only',E_[E_.src=='P'].reset_index(drop=True))
run('SourceT_only',E_[E_.src=='T'].reset_index(drop=True))
run('Dec3_8_dates',E_[E_.gdate.isin(['26DEC03','26DEC04','26DEC05','26DEC06','26DEC07','26DEC08'])].reset_index(drop=True))
run('ask_ge_.80',E_[E_.ask>=0.80].reset_index(drop=True))
run('ask_ge_.825',E_[E_.ask>=0.825].reset_index(drop=True))
ms=E_.model_source.str.lower()
run('excl_market_like_sources',E_[~ms.str.contains('blend|mid|market|fallback')].reset_index(drop=True))
P1=pooled(first=True)[2]; run('first_ticket_values',elig(P1))
# top/bottom
tb={}
tb['POOLED']=topbottom(E_); tb['SourceP']=topbottom(E_[E_.src=='P']); tb['SourceT']=topbottom(E_[E_.src=='T'])
tb['ask_ge_.80']=topbottom(E_[E_.ask>=.80])
for s,g in E_.groupby('sport'): tb['sport:'+s]=topbottom(g)
out['topbottom']=tb
for k,v in tb.items(): print(k,v)
# model_source breakdown
P_e=elig(P); 
out['model_source_testable_P']=P_e.model_source.value_counts().to_dict()
Pa=P[(P.y.notna())&(P.ask.notna())]
out['picked_legs_with_ask_graded']=len(Pa); out['picked_legs_with_model_p']=int(Pa.model_p.notna().sum())
out['model_p_missing_sources']=Pa[Pa.model_p.isna()].model_source.value_counts().to_dict()
out['missing_by_sport']=Pa.assign(has=Pa.model_p.notna()).groupby(['sport','has']).size().rename('n').reset_index().values.tolist()
out['n_unique_eligible']=len(E_); out['eligible_by_src']=E_.src.value_counts().to_dict()
out['eligible_sport']=E_.sport.value_counts().to_dict(); out['eligible_mg']=E_.mg.value_counts().to_dict()
out['hit_rate']=float(E_.y.mean()); out['mean_ask']=float(E_.ask.mean()); out['mean_model_p']=float(E_.model_p.mean())
json.dump(out,open('results_A.json','w'),indent=1,default=str)
