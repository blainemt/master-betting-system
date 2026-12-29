import json,glob,collections
import pandas as pd, numpy as np
G={g['id']:g for g in json.load(open('games_2026.json'))}
eng={}
for f in glob.glob('phys/pbp/*.json'):
    p=json.load(open(f)); a=p['awayTeam']['id']
    ea=eh=0; last=None
    goals=[x for x in p['plays'] if x['typeDescKey']=='goal' and x['periodDescriptor']['periodType']!='SO']
    for x in goals:
        if x['details'].get('goalieInNetId') is None:
            if x['details']['eventOwnerTeamId']==a: ea+=1
            else: eh+=1
    # last non-EN goal margin state: margin after removing ENG
    eng[p['id']]=(ea,eh,p['awayTeam']['abbrev'],p['homeTeam']['abbrev'])
k=pd.read_csv('kalshi_nhl_spread_2026_study.csv')
rows=[]
for r in k.itertuples():
    ea,eh,A,H=eng[r.gid]
    e_fav = ea if r.fav==A else eh
    e_dog = eh if r.fav==A else ea
    if r.fav not in (A,H):  # kalshi code mapping: fav is kalshi side code, equals NHL abbrev? check
        pass
    rows.append(dict(gid=r.gid,fav=r.fav,A=A,H=H,fav_margin=r.fav_margin,lp=r.last_period,eng_fav=e_fav,eng_dog=e_dog,p=r.p_fav_ml_mid,ask=r.fav_plus15_no_ask))
d=pd.DataFrame(rows)
bad=d[~d.fav.isin(d.A) & ~d.fav.isin(d.H)]
print('fav codes not matching NHL abbrev:', d.fav[~d.fav.isin(d.A)&~d.fav.isin(d.H)].value_counts().to_dict())
M={'NJ':'NJD','TB':'TBL','LA':'LAK','SJ':'SJS'}
d['fav_n']=d.fav.map(lambda s:M.get(s,s))
d['eng_fav']=[r.eng_fav if r.fav_n==r.A else (eng[r.gid][1]) for r in d.itertuples()]
d['eng_dog']=[eng[r.gid][1] if r.fav_n==r.A else eng[r.gid][0] for r in d.itertuples()]
# sanity: favorite winning by 2+ should have eng_fav>=0; check ENG mostly by winner
out={}
# favorite lost by exactly 2
L2=d[d.fav_margin==-2]
out['fav_lost_by_2']=dict(n=len(L2), with_ENG_by_dog=int((L2.eng_dog>0).sum()), share=round((L2.eng_dog>0).mean(),4))
D2=d[d.fav_margin==2]
out['dog_lost_by_2']=dict(n=len(D2), with_ENG_by_fav=int((D2.eng_fav>0).sum()), share=round((D2.eng_fav>0).mean(),4))
# margin excluding ENG
d['m_noeng']=d.fav_margin + d.eng_dog - d.eng_fav
FL=d[d.fav_margin<0]
out['fav_plus15_losses(fav lost 2+)']=len(FL[FL.fav_margin<=-2])
kill=d[d.fav_margin<=-2]
out['fav_+1.5_killed_games']=dict(n=len(kill), killed_only_by_ENG=int((kill.m_noeng>=-1).sum()), share=round((kill.m_noeng>=-1).mean(),4))
out['fav_+1.5_hit_actual']=round((d.fav_margin>=-1).mean(),4)
out['fav_+1.5_hit_if_no_ENG']=round((d.m_noeng>=-1).mean(),4)
DL=d[d.fav_margin>=2]
out['dog_+1.5_killed_games']=dict(n=len(DL), killed_only_by_ENG=int((DL.m_noeng<=1).sum()), share=round((DL.m_noeng<=1).mean(),4))
out['games_with_any_ENG']=round(((d.eng_fav+d.eng_dog)>0).mean(),4)
out['ENG_total_fav']=int(d.eng_fav.sum()); out['ENG_total_dog']=int(d.eng_dog.sum())
json.dump(out,open('eng_study_2026.json','w'),indent=1)
for k_,v in out.items(): print(k_,v)
d.to_csv('eng_study_2026.csv',index=False)
