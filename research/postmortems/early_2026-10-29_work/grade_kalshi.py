"""Early live grade of 2026-10-29 Kalshi combos from ESPN boxes (read-only on bet files)."""
import json, sys, glob, re
from pathlib import Path
ROOT=Path('/workspace/master-betting'); sys.path.insert(0,str(ROOT))
from models.grade_evidence import statistic, explicit_dnp, matched_rows
OUT=Path(__file__).parent
boxes={}
for f in glob.glob(str(OUT/'boxes/*.json')):
    lg,eid=Path(f).stem.split('_'); boxes[(lg,eid)]=json.loads(Path(f).read_text())
AL={'NO':'NOP','UTAH':'UTA','WSH':'WSH'}
def comp(b): return b['header']['competitions'][0]
def teams(b):
    c=comp(b); t={x['homeAway']:(x['team']['abbreviation'],int(x.get('score') or 0)) for x in c['competitors']}; return t['away'],t['home']
def game_box(lg,code):
    for (l,i),b in boxes.items():
        if l!=lg: continue
        (a,_),(h,_)=teams(b)
        if code==AL.get(a,a)+AL.get(h,h) or code==a+h: return b
SER={'KXNBAAST':('nba',[('AST',)]),'KXNBAREB':('nba',[('REB',)]),'KXNBAPTS':('nba',[('PTS',)]),'KXNBA3PT':('nba',[('3PT',)]),
     'KXNFLREC':('nfl',[('receiving','REC')]),'KXNHLGOAL':('nhl',[('G',)])}
def typ(ser,side):
    if 'GOAL' in ser: return 'NHL No-goal'
    if 'SPREAD' in ser: return 'alt spread'
    if 'TOTAL' in ser: return 'alt total'
    if 'GAME' in ser: return 'moneyline'
    return 'player floor'
def grade_leg(l):
    t=l['ticker']; ser=t.split('-')[0]; side=(l.get('side') or ('no' if str(l.get('desc','')).startswith('NOT:') else 'yes')).lower()
    lg={'NBA':'nba','NHL':'nhl','NFL':'nfl'}[ser[2:5]]; b=game_box(lg,l['game'])
    base=dict(ticker=t,desc=l.get('desc'),type=typ(ser,side),side=side,model=l.get('model'),game=l['game'])
    if b is None: return dict(base,result='unfound')
    st=comp(b)['status']['type']; done=bool(st.get('completed')); base['state']=st.get('detail')
    if st.get('state')=='pre': return dict(base,result='pending')
    (a,asc),(h,hsc)=teams(b); base['score']=f'{a} {asc} @ {h} {hsc}'
    if ser in SER:
        player=l.get('player') or l.get('who'); k=int(t.split('-')[-1]); lgx,spec=SER[ser]
        if explicit_dnp(b,lg,player): return dict(base,result='void(DNP)')
        v=statistic(b,lg,player,spec)
        if v is None:
            return dict(base,result='unresolved' if done else 'live',actual=None)
        reached=v>=k; base['actual']=v
        if side=='yes': res='hit' if reached else ('miss' if done else 'live')
        else: res='miss' if reached else ('hit' if done else 'live')
        return dict(base,result=res)
    who=l.get('who') or l.get('desc','').replace('NOT: ','')
    if 'TOTAL' in ser:
        x=float(re.search(r'Over ([\d.]+)',who).group(1)); tot=asc+hsc; over=tot>x; base['actual']=tot
        if side=='yes': res='hit' if over else ('miss' if done else 'live')
        else: res='miss' if over else ('hit' if done else 'live')
        return dict(base,result=res)
    if 'SPREAD' in ser:
        m=re.search(r'^(.*) wins by over ([\d.]+)',who); x=float(m.group(2)); team=m.group(1)
        names={x_['homeAway']:x_['team'] for x_ in comp(b)['competitors']}
        home=team in (names['home'].get('location',''),names['home'].get('displayName',''),names['home'].get('shortDisplayName',''))
        marg=(hsc-asc) if home else (asc-hsc); cover=marg>x; base['actual']=marg
        if not done: return dict(base,result='live')
        return dict(base,result='hit' if cover==(side=='yes') else 'miss')
    if 'GAME' in ser:
        names={x_['homeAway']:x_['team'] for x_ in comp(b)['competitors']}
        home=who in (names['home'].get('location',''),names['home'].get('displayName',''),names['home'].get('shortDisplayName',''))
        marg=(hsc-asc) if home else (asc-hsc); base['actual']=marg
        if not done: return dict(base,result='live')
        return dict(base,result='hit' if (marg>0)==(side=='yes') else 'miss')
out={}
for f in sorted(glob.glob(str(ROOT/'data/real_bets/kalshi_*_2026-10-29_legs.json'))):
    name=Path(f).name.split('_')[1]; d=json.loads(Path(f).read_text()); legs=d['legs'] if isinstance(d,dict) else d
    out[name]=[grade_leg(l) for l in legs]
(OUT/'kalshi_graded.json').write_text(json.dumps(out,indent=1))
for n,legs in out.items():
    from collections import Counter
    c=Counter(x['result'] for x in legs)
    print(f'== {n} legs={len(legs)} {dict(c)} -> {"DEAD" if c["miss"] else "alive"}')
    for x in legs:
        if x['result'] in('miss','unfound','unresolved','void(DNP)'): print('   ',x['result'],x['type'],x['desc'],'model',round(x['model'],3),'actual',x.get('actual'),x.get('score'),x.get('state'))
