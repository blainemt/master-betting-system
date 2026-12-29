"""POST-HOC (after the primary A/B scoring was seen): split NBA 'nomatch' anchors into 'fuzzy' (same last name + first initial present in the completed box: likely a name-format mismatch) vs 'absent' (not in the box: inactive/scratched). No outcomes used."""
import sys, os, pandas as pd
D=os.path.dirname(os.path.abspath(__file__)); R='/workspace/master-betting'
sys.path.insert(0,f'{R}/research/model_continuous/nba_dud_mixture_2026-12-04'); sys.path.insert(0,R)
from boxlib import box; from models.harness import norm_name
A=pd.read_pickle(f'{D}/anchors_reb.pkl')
def names(b): return [a['athlete'].get('displayName','') for t in b.get('boxscore',{}).get('players',[]) for c in t.get('statistics',[]) for a in c.get('athletes',[])]
st=[]
for e,pl,s in zip(A.event_id,A.player,A.astat):
    if s!='nomatch': st.append(s); continue
    b=box(e); nm=norm_name(pl).split(); allm=names(b)
    fz=[n for n in allm if norm_name(n).split() and nm and norm_name(n).split()[-1]==nm[-1] and norm_name(n)[0]==norm_name(pl)[0]]
    st.append('fuzzy' if fz else ('absent' if len(allm)>=10 else 'nomatch'))
A['astat2']=st; print(A.astat2.value_counts().to_dict()); A.to_pickle(f'{D}/anchors_reb2.pkl')
print(A[A.astat2=='fuzzy'][['player']].head(20).T.to_string())
