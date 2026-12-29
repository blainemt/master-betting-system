import json, re, unicodedata
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import sparse
from scipy.sparse.linalg import lsqr
from score_priced import read, bootstrap, save

def clean(s):
    return re.sub('[^A-Z]','',unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().upper())
def main():
    d=read(); d=d[(d.league=='nba') & d.prop].copy(); d['person']=d.ticker.str.split('-').str[2].fillna(''); d['ident']=d.person.str.replace(r'\d+$','',regex=True)
    d=d[d.ident.str.len()>3].sort_values(['game','ident','ticker','side']).drop_duplicates(['game','ident'])
    lookup={}; names={}; ambiguous=set(); used_boxes=0
    # Open only boxes whose event_id occurs in the legal sample. Event id is the join, not a UTC-date approximation.
    for event in sorted(d.event_id.astype(str).unique()):
        path=Path('data/raw/nba_box')/(event+'.json')
        if not path.exists(): continue
        obj=json.loads(path.read_text()); used_boxes+=1
        for team in obj.get('players',[]):
            code=team.get('team',{}).get('abbreviation','')
            for st in team.get('statistics',[]):
                for a in st.get('athletes',[]):
                    name=a.get('athlete',{}).get('displayName',''); parts=name.split()
                    if len(parts)<2 or not a.get('stats'): continue
                    try: minutes=float(a['stats'][0])
                    except (ValueError,TypeError): continue
                    suffix=clean(parts[0][:1]+parts[-1]); codes={code}
                    aliases={'WSH':'WAS','NY':'NYK','GS':'GSW','SA':'SAS','NO':'NOP','UTAH':'UTA','PHO':'PHX'}
                    codes.add(aliases.get(code,code))
                    for c in codes:
                        key=(event,c+suffix)
                        if key in names and names[key]!=name: ambiguous.add(key)
                        names[key]=name
                        lookup[key]=minutes
    d['actual']=[lookup.get((str(e),i),np.nan) if (str(e),i) not in ambiguous else np.nan for e,i in zip(d.event_id,d.ident)]
    joined=d[d.actual.notna()].copy()
    # Complete cases avoid inventing missing pregame predictors.
    for col in ['proj_min','rest','opp_rest','is_home','blowout_high']:
        joined[col]=pd.to_numeric(joined[col],errors='coerce')
    print('boxes',used_boxes,'matched',len(joined),'by window',joined.groupby(joined.day.ge('2026-11-22')).size().to_dict(), 'nonmissing',joined[['proj_min','rest','opp_rest','is_home','blowout_high']].notna().sum().to_dict(),flush=True)
    base={'boxes_joined':used_boxes,'join_method':'exact event_id and ticker team + first initial + surname, unambiguous only; one player-game','joined_player_games':len(joined),'n_ask':len(joined[joined.day.ge('2026-11-22')]),'term_status':{'coach':'blocked-no-data: no authenticated coach file','spread':'blocked-no-data: no authenticated pregame spread join','close':'blocked-no-data: no authenticated same-ticker de-vigged close'},'n_players':int(joined.ident.nunique()),'n_games':int(joined.game.nunique()),'n_with_coach':0,'n_with_spread':0,'n_with_blowout':int(joined.blowout_high.notna().sum()),'n_with_rest':int(joined.rest.notna().sum())}
    # If required columns cannot be jointly observed, identify explicitly rather than inventing inputs.
    cols=['proj_min','rest','opp_rest','is_home','blowout_high']
    c=joined.dropna(subset=cols).copy()
    tr=c[c.day.le('2026-11-21')]; ev=c[c.day.ge('2026-11-22')]
    base.update({'complete_train':len(tr),'complete_eval':len(ev),'eval_games':int(ev.game.nunique())})
    if not len(tr) or not len(ev):
        base.update(status='blocked-no-data',reason='No fully observed joined player-games in one or both windows.'); save('minutes',base); return
    # Train-only regularized fixed-effect alternative: one ridge penalty, not a searched parameter.
    players=sorted(tr.ident.unique()); teams=sorted(tr.ident.str[:3].unique()); pmap={v:i for i,v in enumerate(players)}; tmap={v:i for i,v in enumerate(teams)}
    def design(z):
        rr=[]; cc=[]; vv=[]
        for row,(ident,rest,opp,home,blow) in enumerate(zip(z.ident,z.rest,z.opp_rest,z.is_home,z.blowout_high)):
            for col,val in enumerate([1,rest,opp,home,blow]): rr.append(row); cc.append(col); vv.append(val)
            if ident in pmap: rr.append(row); cc.append(5+pmap[ident]); vv.append(1)
            if ident[:3] in tmap: rr.append(row); cc.append(5+len(players)+tmap[ident[:3]]); vv.append(1)
        return sparse.csr_matrix((vv,(rr,cc)),shape=(len(z),5+len(players)+len(teams)))
    X=design(tr); Xev=design(ev); penalty=np.ones(X.shape[1]); penalty[:5]=0
    aug=sparse.vstack([X,sparse.diags(penalty)]); target=np.r_[tr.actual.to_numpy(),np.zeros(X.shape[1])]
    sol=lsqr(aug,target,atol=1e-10,btol=1e-10,iter_lim=10000); pred=Xev@sol[0]
    means=tr.groupby('ident').actual.mean(); b2=ev.ident.map(means).fillna(tr.actual.mean()).to_numpy(); b1=ev.proj_min.to_numpy(); actual=ev.actual.to_numpy()
    errs=[pred-actual,b1-actual,b2-actual]; diff=np.column_stack([abs(errs[0])-abs(errs[1]),abs(errs[0])-abs(errs[2])]); z=bootstrap(ev,diff,20261135)
    base.update({'method':'regularized fixed effects with player and team intercepts; ridge penalty 1 on categorical effects only; no search','lsqr_status':int(sol[1]),'n_train_players':int(tr.ident.nunique()),'n_eval_players':int(ev.ident.nunique()),'scores':{name:{'mae':float(np.mean(abs(e))),'rmse':float(np.sqrt(np.mean(e**2)))} for name,e in zip(['candidate','B1_proj_min','B2_train_player_mean'],errs)},'mae_diff_vs_B1':z[0],'mae_diff_vs_B2':z[1],'status':'survived' if all(v['ci95'][1]<0 for v in z) and ev.game.nunique()>=20 else 'failed','n_ask':len(ev)})
    save('minutes',base)
if __name__=='__main__': main()
