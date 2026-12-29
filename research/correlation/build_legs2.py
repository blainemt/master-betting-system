"""Step B: normalized legs table. Read-only on repo; outputs in /workspace/correlation_work."""
import json,csv,re,collections,datetime
R='/workspace/master-betting/'
MON={m:i+1 for i,m in enumerate('JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split())}
def parse_ticker(t):
    p=t.split('-'); code=p[0]; ev=p[1] if len(p)>1 else ''; tok=p[2] if len(p)>2 else ''; rung=p[3] if len(p)>3 else ''
    m=re.match(r'(\d\d)([A-Z]{3})(\d\d)(.*)',ev)
    date=f'20{m.group(1)}-{MON[m.group(2)]:02d}-{m.group(3)}' if m else ''
    E=m.group(4) if m else ''
    return code,ev,date,E,tok,rung
def sport_fam(code,tok):
    c=code[2:]
    for pre,s in [('NBA','nba'),('NHL','nhl'),('NFL','nfl'),('NCAAMB','ncaab'),('NCAAFB','cfb'),('NCAAF','cfb'),('MLB','mlb')]:
        if c.startswith(pre):
            rest=c[len(pre):]; sport=s; break
    else: return 'other',c
    if rest in('GAME',): return sport,'ml'
    if rest=='SPREAD': return sport,'spread'
    if rest=='TOTAL': return sport,'total'
    return sport,{'PTS':'pts','REB':'reb','AST':'ast','3PT':'threes'}.get(rest,rest.lower())
def team_side(E,tok,famkind):
    # return (team_code, 'A'/'H'/'')
    letters=re.match(r'[A-Z]+',tok).group(0) if re.match(r'[A-Z]+',tok) else ''
    if famkind=='prop':
        cands=[]
        for i in range(2,len(E)-1):
            a,h=E[:i],E[i:]
            if tok.startswith(a): cands.append((a,'A'))
            if tok.startswith(h): cands.append((h,'H'))
        if len(cands)>=1:
            cands.sort(key=lambda x:-len(x[0])); 
            if len(cands)==1 or len(cands[0][0])>len(cands[1][0]) or cands[0][1]==cands[1][1]: return cands[0]
        return ('','')
    if famkind in('ml','spread'):
        if famkind=='spread': letters=re.match(r'[A-Z]+',tok).group(0)
        for i in range(2,len(E)-1):
            a,h=E[:i],E[i:]
            if letters==a: return (a,'A')
            if letters==h: return (h,'H')
        return (letters,'')
    return ('','')
def kind(fam):
    return fam if fam in('ml','spread','total') else 'prop'
res={}
for l in open(R+'research/forward_tracker/results.jsonl'):
    d=json.loads(l)
    if d.get('result') in ('yes','no'): res[d['ticker']]=d['result']  # skip scalar/void rows
import os
if os.path.exists('kalshi_results_extra.jsonl'):
    for l in open('kalshi_results_extra.jsonl'):
        d=json.loads(l)
        if d['result'] in('yes','no') and d['ticker'] not in res and d.get('status') in('finalized','settled','determined'): res[d['ticker']]=d['result']
legs={}  # key -> row
# --- Forward tracker: last pre-tip snapshot per leg
last={}
for l in open(R+'research/forward_tracker/log.jsonl'):
    d=json.loads(l)
    if d['logged_at']>=d['tip']: continue
    k=d['leg']
    if k not in last or d['logged_at']>last[k]['logged_at']: last[k]=d
nres=0
for k,d in last.items():
    t=d['ticker']; code,ev,date,E,tok,rung=parse_ticker(t); sport,fam=sport_fam(code,tok); kd=kind(fam)
    tc,ts=team_side(E,tok,kd)
    r=res.get(t)
    if r is None: continue
    nres+=1
    legs['FT|'+k]=dict(source='forward_tracker',ticket_id='',date=date,sport=sport,game=ev,team=tc,team_side=ts,player=tok if kd=='prop' else '',
      family=fam,kind=kd,line=d.get('threshold'),side=d['side'],price=d.get('ask'),model_p=d.get('model_p'),cal_p=d.get('cal_p'),hit=int(r==d['side']),leg=k,logged_at=d['logged_at'])
# --- Real Kalshi tickets (round 2: per-leg grades from leg_grades rows + accept_fill/pp3 metadata)
rows=[json.loads(l) for l in open(R+'data/real_kalshi_combos.jsonl')]
placed={}; meta={}
for r in rows:
    t=r.get('ticker') or r.get('market_ticker')
    if not t: continue
    ts=r.get('ts_pt') or r.get('placed_at')
    if ts and (r.get('event') in('accept_fill','accept_fill_reconstructed') or r.get('source')=='dec08_hp/pp3.py' or r.get('placed_at')):
        placed.setdefault(t,ts)
    if r.get('event') in('accept_fill','accept_fill_reconstructed') or r.get('source')=='dec08_hp/pp3.py':
        meta[t]=r
st={}
for r in rows:
    if r.get('event')=='settlement': st[r.get('ticker')]=r
tl=[]; tickets={}
def lgdate(t): return parse_ticker(t)[2]
def build_leg_row(source,tid,t,side,price,mp,cp,hit):
    code,ev,date,E,tok,rung=parse_ticker(t); sport,fam=sport_fam(code,tok); kd=kind(fam); tc,ts=team_side(E,tok,kd)
    return dict(source=source,ticket_id=tid,date=date,sport=sport,game=ev,team=tc,team_side=ts,player=tok if kd=='prop' else '',family=fam,kind=kd,
        line=(rung if rung else ''),side=side,price=price,model_p=mp,cal_p=cp,hit=hit,leg=f"{t}:{side}",logged_at=placed.get(tid,''))
seen_tk=set()
for r in rows:
    if r.get('row_type')!='leg_grades' or not r.get('graded_complete'): continue
    mt=r['ticker']
    if mt in seen_tk: continue
    seen_tk.add(mt)
    dates=[lgdate(g['market_ticker']) for g in r['legs']]
    mind=min(dates) if dates else ''
    tag=r.get('tag') or (meta.get(mt) or {}).get('tag') or 'LG'
    tid=f"{tag}|{mt[-9:]}"
    dec=mind>='2026-12-01'
    m=meta.get(mt) or {}
    s=st.get(mt)
    won=(r.get('ticket_result')=='yes')
    if dec:
        tickets[tid]=dict(ticket_id=tid,tag=tag,source=m.get('source'),placed=placed.get(mt,''),n_legs=len(r['legs']),stake=m.get('stake') or m.get('stake_allin'),won=won,settled=True,
            ask_joint=m.get('ask_joint'),cal_joint=m.get('cal_joint'),model_joint=m.get('model_joint'),exp_miss=m.get('exp_miss'),posted_mult=m.get('posted_mult'),
            live_ingame=bool(m.get('live_ingame')),n_hit=r.get('n_hit'),n_miss=r.get('n_miss'))
    for g in r['legs']:
        if g.get('outcome') not in('hit','miss'): continue
        t=g['market_ticker']; side=g['side']; hit=1 if g['outcome']=='hit' else 0
        price=g.get('side_ask'); mp=g.get('model_p'); cp=g.get('cal_use') or g.get('p_cal')
        row=build_leg_row('real_ticket' if dec else 'legacy',tid,t,side,price,mp,cp,hit)
        if dec:
            tl.append(dict(ticket_id=tid,leg=row['leg'],hit=hit,price=price,model_p=mp,cal_p=cp,game=row['game'],sport=row['sport'],family=row['family'],kind=row['kind'],side=side,team_side=row['team_side'],player=row['player'],line=row['line'],date=row['date']))
            if 'FT|'+row['leg'] in legs: continue
            legs.setdefault('RT|'+row['leg'],row)
        else:
            if row['sport'] in('nba','nhl','ncaab'): legs.setdefault('LG|'+row['leg'],row)
# pending accept_fill tickets not graded yet (ticket analysis only)
for t,m in meta.items():
    if t in seen_tk or not isinstance(m.get('legs'),list): continue
    tag=m.get('tag'); tid=f"{tag}|{t[-9:]}"
    tickets[tid]=dict(ticket_id=tid,tag=tag,source=m.get('source'),placed=placed.get(t,''),n_legs=len(m['legs']),stake=m.get('stake') or m.get('stake_allin'),won='',settled=False,
        ask_joint=m.get('ask_joint'),cal_joint=m.get('cal_joint'),model_joint=m.get('model_joint'),exp_miss=m.get('exp_miss'),posted_mult=m.get('posted_mult'),live_ingame=bool(m.get('live_ingame')),n_hit='',n_miss='')
    for g in m['legs']:
        tk=g['ticker']; side=g['side']; rr=res.get(tk)
        hit='' if rr is None else int(rr==side)
        row=build_leg_row('real_ticket',tid,tk,side,g.get('side_ask') or g.get('ask'),g.get('model_p'),g.get('cal_use') or g.get('cal_p'),hit)
        tl.append(dict(ticket_id=tid,leg=row['leg'],hit=hit,price=row['price'],model_p=row['model_p'],cal_p=row['cal_p'],game=row['game'],sport=row['sport'],family=row['family'],kind=row['kind'],side=side,team_side=row['team_side'],player=row['player'],line=row['line'],date=row['date']))
# --- Dabble
D=list(csv.DictReader(open(R+'data/iteration/dabble_2026-11-30/dabble_ledger.csv')))
seen={}
for x in D:
    if x['result'] not in('win','loss'): continue
    key=(x['event_id'],x['player'],x['market'],x['line'],x['side'],x['period'])
    if key in seen: continue
    seen[key]=1
    g=x['game']; 
    away,home=(g.split('@')+[''])[:2] if '@' in g else ('','')
    ts=x['team'] or ''
    legs['DB|'+'|'.join(key)]=dict(source='dabble',ticket_id=x['slip_id'],date=x['date'],sport=x['league'],game='DB'+x['event_id'],team=x['team'],team_side=ts,player=x['player'],
      family=x['market'],kind='prop',line=x['line'],side=x['side'],price='',model_p=x['model_p'],cal_p='',hit=1 if x['result']=='win' else 0,leg='|'.join(key),logged_at=x['date'])
cols=['source','ticket_id','date','sport','game','team','team_side','player','family','kind','line','side','price','model_p','cal_p','hit','leg','logged_at']
with open('legs.csv','w',newline='') as fh:
    w=csv.DictWriter(fh,fieldnames=cols); w.writeheader()
    for v in legs.values(): w.writerow({c:v.get(c,'') for c in cols})
with open('ticket_legs.csv','w',newline='') as fh:
    w=csv.DictWriter(fh,fieldnames=list(tl[0])); w.writeheader(); w.writerows(tl)
with open('tickets.csv','w',newline='') as fh:
    w=csv.DictWriter(fh,fieldnames=list(next(iter(tickets.values())))); w.writeheader(); w.writerows(tickets.values())
c=collections.Counter((v['source'],v['sport'],v['family'],v['side']) for v in legs.values())
print(len(legs),collections.Counter(v['source'] for v in legs.values()))
for k,v in sorted(c.items()): print(k,v)
print('tickets',len(tickets),'settled',sum(1 for t in tickets.values() if t['settled']),'ticket leg rows',len(tl),'legs ungraded',sum(1 for x in tl if x['hit']==''))
print('team_side empty by kind', collections.Counter((v['source'],v['kind'],v['team_side']=='') for v in legs.values()))
