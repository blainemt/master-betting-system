import json, re, os
from collections import Counter, defaultdict
import pandas as pd, numpy as np
rows=[json.loads(l) for l in open('data/real_kalshi_combos.jsonl') if l.strip()]
def legs_of(d):
    L=d.get('legs')
    if isinstance(L,list): return L
    lf=d.get('legs_file')
    if lf and os.path.exists(lf):
        try:
            x=json.load(open(lf))
            if isinstance(x,dict): x=x.get('legs') or []
            return x if isinstance(x,list) else []
        except Exception: return []
    return []
def num(v):
    try:
        f=float(v); return f if 0<f<1 else None
    except Exception: return None
P={}; G=defaultdict(list)
for i,d in enumerate(rows):
    for l in legs_of(d):
        if not isinstance(l,dict): continue
        t=str(l.get('market_ticker') or l.get('ticker') or '')
        if not (str(l.get('sport') or l.get('league') or '').lower()=='nfl' or t.upper().startswith('KXNFL')): continue
        side=str(l.get('side') or '').lower()
        if not side and l.get('yes_ask') is not None: side='yes'
        k=(t,side)
        if d.get('row_type')=='leg_grades':
            G[k].append(l)
        else:
            mp=None
            for f in ['model_p','model','raw_model_p','paper_model_p','raw_p','p']:
                mp=num(l.get(f))
                if mp is not None: break
            a=None
            for f in ['side_ask','yes_ask','live_ask','ask','price','market_ask']:
                a=num(l.get(f))
                if a is not None: break
            rec=P.setdefault(k,dict(model_p=None,ask=None,player=None,placed=None,paper=None))
            if rec['model_p'] is None: rec['model_p']=mp
            if rec['ask'] is None: rec['ask']=a
            rec['player']=rec['player'] or l.get('player') or l.get('who')
            rec['placed']=rec['placed'] or d.get('placed_at') or d.get('ts_pt')
            rec['paper']=d.get('paper')
out=[]
for k,gs in G.items():
    t,side=k; g=gs[0]
    mp=None; a=None
    for x in gs:
        if mp is None: mp=num(x.get('model_p'))
        if mp is None and isinstance(x.get('placement_p_alt'),dict):
            for v in x['placement_p_alt'].values():
                mp=num(v)
                if mp is not None: break
        if a is None: a=num(x.get('side_ask'))
    p=P.get(k,{})
    if mp is None: mp=p.get('model_p')
    if a is None: a=p.get('ask')
    m=re.match(r'(KXNFL[A-Z]+)-(\d\d[A-Z]{3}\d\d)([A-Z]+)-(.+)',t)
    ser=t.split('-')[0]
    date=m.group(2) if m else None; game=m.group(3) if m else None; rest=m.group(4) if m else None
    thr=None; code=None
    if rest:
        parts=rest.split('-'); code=parts[0]
        if len(parts)>1:
            try: thr=float(parts[-1])
            except: pass
    out.append(dict(ticker=t,side=side,series=ser,date=date,game=game,code=code,thr=thr,outcome=g['outcome'],
        result=g['result'],expiration_value=g['expiration_value'],side_ask=a,model_p=mp,n_grade_rows=len(gs),
        player_placed=p.get('player'),placed=p.get('placed'),paper=p.get('paper')))
D=pd.DataFrame(out)
D.to_pickle('/tmp/cos065_combo.pkl')
print(len(D)); print(D.outcome.value_counts())
print('ask present',D.side_ask.notna().sum(),'model present',D.model_p.notna().sum())
print(D.series.value_counts())
print(D[['ticker','code','thr','expiration_value','side','outcome']].sample(25,random_state=1).to_string())
