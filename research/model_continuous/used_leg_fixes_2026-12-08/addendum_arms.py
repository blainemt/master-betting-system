"""MR-37 addendum arms 3-5 + Exp207 reconciliation. Spec: PREREG_ADDENDUM_1.md. Read-only; tiny outputs."""
import sys, json, numpy as np, pandas as pd
exec(open('fix1.py').read().split("res={}")[0])
def arr2(L):
    a=arrays(L); a['team']=np.array([str(r.get('team')) for r in L]); a['thr']=np.array([r.get('threshold') if r.get('threshold') is not None else -1 for r in L],float)
    a['side']=np.array([r['side'] for r in L]); a['fee']=np.array([r.get('fee') or 0 for r in L],float); return a
OUT={}
TR=['2026-12-03','2026-12-04','2026-12-05']; TE=['2026-12-06','2026-12-07']
def gapci(s,key,pfun):
    if len(s['y'])<15: return None
    pt,l,h,_=boot(lambda x:(x['y']-pfun(x)).mean()*100,s); return [round(pt,1),round(l,1),round(h,1)]
def bandrows(a,m,bands,col):
    rows=[]
    for nm,lo,hi in bands:
        mm=m&(a[col]>=lo)&(a[col]<hi); n=int(mm.sum())
        if n==0: continue
        s=sub(a,mm); rows.append(dict(band=nm,n=n,games=int(len(np.unique(s['g']))),hit=round(float(s['y'].mean()),3),ask=round(float(s['ask'].mean()),3),cal=round(float(s['cal'].mean()),3),hit_minus_ask_pp=gapci(s,'a',lambda x:x['ask']),hit_minus_cal_pp=gapci(s,'c',lambda x:x['cal'])))
    return rows
CB=[('.75-.80',.75,.80),('.80-.85',.80,.85),('.85-.90',.85,.90),('.90+',.90,1.01)]
AB=[('<.60',0,.60),('.60-.75',.60,.75),('.75-.80',.75,.80),('.80-.85',.80,.85),('.85-.90',.85,.90),('.90+',.90,1.01)]
def shrink_all(a,w): return a['ask']+w*(a['cal']-a['ask'])
def fit_w(a):
    best=None
    for w in np.round(np.arange(0,1.01,.1),1):
        v=ll(shrink_all(a,w),a['y']).mean()
        if best is None or v<best[0]-1e-12 or (abs(v-best[0])<=1e-12 and w>best[1]): best=(v,w)
    return best[1]
def shrink_arm(a,m,label):
    s=sub(a,m); R=dict(label=label,n=int(m.sum()),days=dict(collections.Counter(s['day'])))
    tr=np.isin(s['day'],TR); te=np.isin(s['day'],TE)
    if tr.sum()<20 or te.sum()<20: R['status']='too few legs'; return R
    w=float(fit_w(sub(s,tr))); t=sub(s,te); p=shrink_all(t,w); R['w']=w; R['test_n']=int(te.sum()); R['test_games']=int(len(np.unique(t['g'])))
    f=lambda x:(ll(x['cal'],x['y'])-ll(shrink_all(x,w),x['y'])).mean()
    pt,l,h,o=boot(f,t); R['dLL']=[float(pt),float(l),float(h)]; R['p_onesided']=float(pval_onesided(o))
    R['test_hit_minus_cal_pp']=gapci(t,'c',lambda x:x['cal']); R['test_hit_minus_ask_pp']=gapci(t,'a',lambda x:x['ask'])
    pre=t['cal']>=.80; sv=pre&(p>=.80)
    R['ge80']=dict(pre_n=int(pre.sum()),pre_hit=round(float(t['y'][pre].mean()),3) if pre.sum() else None,survive_n=int(sv.sum()),survive_hit=round(float(t['y'][sv].mean()),3) if sv.sum() else None,dropped_n=int((pre&(p<.80)).sum()),dropped_hit=round(float(t['y'][pre&(p<.80)].mean()),3) if (pre&(p<.80)).sum() else None,post_p80_gap_pp=round(float((t['y'][p>=.80]-p[p>=.80]).mean()*100),2))
    # LODO
    days=sorted(set(s['day'])); pl=np.empty(len(s['y'])); pos=0
    for d_ in days:
        trm=s['day']!=d_
        if trm.sum()<20 or (~trm).sum()==0: pl[~trm]=0; continue
        ww=fit_w(sub(s,trm)); mm=~trm; x=sub(s,mm); pl[mm]=ll(x['cal'],x['y'])-ll(shrink_all(x,ww),x['y']); pos+=int(pl[mm].mean()>0)
    ss=dict(s); ss['pl']=pl; R['lodo_dLL']=[float(x) for x in boot(lambda x:x['pl'].mean(),ss)[:3]]; R['lodo_days_pos']=pos
    R['too_short']=bool(te.sum()<150 or R['test_games']<40)
    return R
def removal(a,pop,rm,label):
    """pop: mask of reference USED legs; rm: mask (subset of pop) the rule removes. Report shares and hit/cal of removed vs survivors."""
    R=dict(label=label,pop_n=int(pop.sum()),removed_n=int((pop&rm).sum()))
    M=pop&(a['y']==0); H=pop&(a['y']==1)
    R['share_misses_removed']=round(float((M&rm).sum()/max(M.sum(),1)),3); R['misses_removed']=f"{int((M&rm).sum())}/{int(M.sum())}"
    R['share_hits_removed']=round(float((H&rm).sum()/max(H.sum(),1)),3); R['hits_removed']=f"{int((H&rm).sum())}/{int(H.sum())}"
    r=pop&rm; sv=pop&~rm
    if r.sum()>=10:
        s=sub(a,r); R['removed_hit']=round(float(s['y'].mean()),3); R['removed_games']=int(len(np.unique(s['g']))); R['removed_hit_minus_cal_pp']=gapci(s,'c',lambda x:x['cal']); R['removed_hit_minus_ask_pp']=gapci(s,'a',lambda x:x['ask'])
    R['pre_hit']=round(float(a['y'][pop].mean()),3); R['survivor_hit']=round(float(a['y'][sv].mean()),3)
    te=np.isin(a['day'],TE); rt=r&te
    if rt.sum()>=10:
        s=sub(a,rt); R['heldout_Dec6_7']=dict(n=int(rt.sum()),games=int(len(np.unique(s['g']))),hit=round(float(s['y'].mean()),3),hit_minus_cal_pp=gapci(s,'c',lambda x:x['cal']),hit_minus_ask_pp=gapci(s,'a',lambda x:x['ask']))
        R['heldout_pre_hit_pop']=round(float(a['y'][pop&te].mean()),3); R['heldout_survivor_hit']=round(float(a['y'][sv&te].mean()),3)
    else: R['heldout_Dec6_7']=dict(n=int(rt.sum()),note='too few')
    R['TOO_SHORT']=bool(rt.sum()<150 or (len(np.unique(a['g'][rt]))<40 if rt.sum() else True))
    return R
for onerung in (True,False):
    tag='onerung' if onerung else 'allrungs'
    L=prep(ns,onerung=onerung); a0=arr2(L); a=sub(a0,a0['cal']>=.75)
    cbb_tot=(a['sport']=='ncaab')&(a['mkt']=='total'); over=cbb_tot&(a['side']=='yes'); under=cbb_tot&(a['side']=='no')
    O={}
    O['arm3_over_bands_cal']=bandrows(a,over,CB,'cal'); O['arm3_under_bands_cal']=bandrows(a,under,CB,'cal')
    O['arm3_over_bands_ask']=bandrows(a,over,AB,'ask'); O['arm3_under_bands_ask']=bandrows(a,under,AB,'ask')
    O['arm3_shrink_over']=shrink_arm(a,over,'CBB total overs, p=ask+w(cal-ask)')
    O['arm3_shrink_under_control']=shrink_arm(a,under,'CBB total unders (control)')
    # NHL 2+ NO
    nh=(a['sport']=='nhl')&(a['mkt']=='player_points')&(a['thr']==2)&(a['side']=='no')
    NB=[('.62-.70',.62,.70),('.70-.74',.70,.74),('.74-.77',.74,.77),('.77-.82',.77,.82),('.82-.89',.82,.89),('<.62 or >=.89',-1,.62),('>=.89',.89,2)]
    O['arm4_nhl2no_bands_ask']=bandrows(a,nh,NB,'ask'); O['arm4_nhl2no_n']=int(nh.sum())
    set_=nh&(a['ask']>=.62)&(a['ask']<=.89); b774=nh&(a['ask']>=.74)&(a['ask']<.77)
    O['arm4a_excl_.74-.77']=removal(a,nh,b774,'NHL 2+ NO legs: drop .74-.77'); O['arm4b_excl_.62-.89']=removal(a,nh,set_,'NHL 2+ NO legs: drop .62-.89')
    O['arm4a_vs_all_nhl_used']=removal(a,a['sport']=='nhl',b774,'all NHL USED: drop 2+NO .74-.77')
    O['arm4c_shrink']=shrink_arm(a,set_,'NHL 2+ NO .62-.89 shrink')
    # arm 5
    lo=a['ask']<.60
    O['arm5_ask<.60_bands']=bandrows(a,lo,[('<.50',0,.50),('.50-.60',.50,.60)],'ask'); O['arm5_n']=int(lo.sum()); O['arm5_by_sport']={sp:int((lo&(a['sport']==sp)).sum()) for sp in ['nba','ncaab','nhl']}
    O['arm5_drop_all<.60']=removal(a,np.ones(len(a['y']),bool),lo,'drop all ask<.60')
    for m_ in (.05,.10):
        rm=lo&((a['cal']-a['ask']-a['fee'])<m_); O[f'arm5_edge>={m_}']=removal(a,np.ones(len(a['y']),bool),rm,f'ask<.60 requires cal-ask-fee>={m_}')
    # moneyline specifically
    ml=(a['mkt']=='moneyline'); O['arm5_moneyline_bands_ask']=bandrows(a,ml,[('<.60',0,.60),('.60-.75',.60,.75),('.75-.85',.75,.85),('.85+',.85,1.01)],'ask')
    OUT[tag]=O
# receipts (placed legs), instance weighted and distinct
U=pd.read_csv('autopsy_used_legs.csv'); U['nhl2no']=(U.mkt=='KXNHLPTS')&(U.side=='no')&U.t.str.endswith('-2')
def rshare(m,pop,label):
    out=dict(label=label)
    for wname,w in (('distinct',np.ones(len(U))),('instances',U.inst.values.astype(float))):
        M=pop&(U.y==0).values; H=pop&(U.y==1).values; rm=m.values if hasattr(m,'values') else m
        out[wname]=dict(missed_total=float((w*M).sum()),missed_removed=float((w*(M&rm)).sum()),hit_total=float((w*H).sum()),hit_removed=float((w*(H&rm)).sum()),
                       share_missed=round(float((w*(M&rm)).sum()/max((w*M).sum(),1)),3),share_hit=round(float((w*(H&rm)).sum()/max((w*H).sum(),1)),3),removed_hit=round(float((w*(pop&rm)*U.y.values).sum()/max((w*(pop&rm)).sum(),1)),3),removed_n=float((w*(pop&rm)).sum()))
    return out
allp=np.ones(len(U),bool); R={}
R['cbb_total_over_dist']=dict(over=dict(n=int(((U.mkt=='KXNCAAMBTOTAL')&(U.side=='yes')).sum()),hit=float(U[(U.mkt=='KXNCAAMBTOTAL')&(U.side=='yes')].y.mean()),p=float(U[(U.mkt=='KXNCAAMBTOTAL')&(U.side=='yes')].p.mean()),ask=float(U[(U.mkt=='KXNCAAMBTOTAL')&(U.side=='yes')].ask.mean())),under=dict(n=int(((U.mkt=='KXNCAAMBTOTAL')&(U.side=='no')).sum())))
uu=U[(U.mkt=='KXNCAAMBTOTAL')&(U.side=='no')]
if len(uu): R['cbb_total_over_dist']['under'].update(hit=float(uu.y.mean()),p=float(uu.p.mean()),ask=float(uu.ask.mean()))
R['nhl2no_receipt_bands']=[dict(band=nm,n=int(((U.nhl2no)&(U.ask>=lo)&(U.ask<hi)).sum()),missed=int(((U.nhl2no)&(U.ask>=lo)&(U.ask<hi)&(U.y==0)).sum()),hit=round(float(U[(U.nhl2no)&(U.ask>=lo)&(U.ask<hi)].y.mean()),3) if ((U.nhl2no)&(U.ask>=lo)&(U.ask<hi)).sum() else None,p=round(float(U[(U.nhl2no)&(U.ask>=lo)&(U.ask<hi)].p.mean()),3) if ((U.nhl2no)&(U.ask>=lo)&(U.ask<hi)).sum() else None,ask=round(float(U[(U.nhl2no)&(U.ask>=lo)&(U.ask<hi)].ask.mean()),3) if ((U.nhl2no)&(U.ask>=lo)&(U.ask<hi)).sum() else None) for nm,lo,hi in [('.62-.70',.62,.70),('.70-.74',.70,.74),('.74-.77',.74,.77),('.77-.82',.77,.82),('.82-.89',.82,.89)]]
R['rm_nhl2no_.74-.77']=rshare((U.nhl2no&(U.ask>=.74)&(U.ask<.77)),allp,'drop NHL 2+NO .74-.77 (all placed legs)')
R['rm_nhl2no_.62-.89']=rshare((U.nhl2no&(U.ask>=.62)&(U.ask<=.89)),allp,'drop NHL 2+NO .62-.89')
R['rm_cbb_total_over']=rshare(((U.mkt=='KXNCAAMBTOTAL')&(U.side=='yes')),allp,'drop CBB total overs (descriptive only)')
R['rm_ask<.60']=rshare((U.ask<.60),allp,'drop ask<.60'); R['rm_ask<.60_n']=int((U.ask<.60).sum())
U['gap8_modelp']=(U.mp.astype(float)-U.ask)>=.08; U['gap8_servedp']=(U.p-U.ask)>=.08
R['gap8_modelp']=rshare(U.gap8_modelp,allp,'gap8 model_p-placement ask>=.08'); R['gap8_servedp']=rshare(U.gap8_servedp,allp,'gap8 served p - ask>=.08')
for dd in ['2026-12-02','2026-12-03','2026-12-04']:
    m=(U.date==dd).values; R[f'gap8_modelp_{dd}']=rshare(U.gap8_modelp,m,f'gap8 model_p, date {dd}')
R['gap8_modelp_dec1_4_ex_dec2']=rshare(U.gap8_modelp,(U.date>='2026-12-03').values,'gap8 model_p, Dec 3-4 only')
OUT['receipts']=R
json.dump(OUT,open('results_arms345.json','w'),indent=1,default=float)
print('saved',len(json.dumps(OUT,default=float)))
