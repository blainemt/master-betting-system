import json,csv,collections,re,os
R='/workspace/master-betting/'
B=R+'data/raw/'
def nk(s): return re.sub(r'[^A-Z]','',s.upper())
def mm(s):
    try:
        if ':' in str(s): a,b=str(s).split(':'); return int(a)+int(b)/60
        return float(s)
    except: return None
hist=collections.defaultdict(list)  # (sport,jersey,namekey)->list of dict
games={}  # (sport,event)->{team:pts}
evteams=collections.defaultdict(set)
for fn in os.listdir(B+'nba_box'):
    d=json.load(open(B+'nba_box/'+fn)); tp={}
    for t in d['players']:
        tm=t['team']['abbreviation']
        for blk in t['statistics']:
            for a in blk['athletes']:
                st=dict(zip(blk['keys'],a.get('stats',[])))
                if not st: continue
                def g(k):
                    try: return float(st.get(k))
                    except: return None
                th=st.get('threePointFieldGoalsMade-threePointFieldGoalsAttempted','')
                th=float(th.split('-')[0]) if '-' in th else None
                evteams[('nba',d['id'])].add(tm); hist[('nba',a['athlete'].get('jersey',''),nk(a['athlete']['shortName']))].append(dict(date=d['date'][:10],team=tm,event=d['id'],mins=g('minutes'),pts=g('points'),reb=g('rebounds'),ast=g('assists'),threes=th,starter=a.get('starter')))
        tp[tm]=t['statistics'][0]['totals'][1] if t['statistics'] and t['statistics'][0].get('totals') else None
    games[('nba',d['id'])]=tp
for fn in os.listdir(B+'nhl_box'):
    d=json.load(open(B+'nhl_box/'+fn))
    games[('nhl',str(d['id']))]={d['awayTeam']['abbrev']:d['awayTeam']['score'],d['homeTeam']['abbrev']:d['homeTeam']['score']}
    for side in ('awayTeam','homeTeam'):
        tm=d[side]['abbrev']
        for pos in ('forwards','defense'):
            for a in d['playerByGameStats'][side][pos]:
                evteams[('nhl',str(d['id']))].add(tm); hist[('nhl',str(a['sweaterNumber']),nk(a['name']['default']))].append(dict(date=d['gameDate'],team=tm,event=str(d['id']),mins=mm(a.get('toi')),pts=a.get('points'),ast=a.get('assists'),reb=None,threes=None,starter=None))
for v in hist.values(): v.sort(key=lambda r:r['date'])
STAT={'pts':'pts','reb':'reb','ast':'ast','threes':'threes'}
snaps=collections.defaultdict(list)
for l in open(R+'research/forward_tracker/log.jsonl'):
    d=json.loads(l)
    if d['sport'] in('nba','nhl') and d['logged_at']<d['tip']: snaps[d['leg']].append(d)
legs=list(csv.DictReader(open('legs.csv')))
tl=collections.defaultdict(list)
for x in csv.DictReader(open('ticket_legs.csv')): tl[x['leg']].append(x['ticket_id'])
rows=[]
def d1(s):
    import datetime; return (datetime.date.fromisoformat(s)+datetime.timedelta(days=1)).isoformat()
for x in legs:
    if x['kind']!='prop' or x['sport'] not in('nba','nhl') or x['source']=='dabble': continue
    tok=x['player']; mj=re.search(r'(\d+)$',tok)
    if not mj: continue
    jersey=mj.group(1)
    team=x['team']; body=tok[len(team):-len(jersey)] if tok.startswith(team) else tok[:-len(jersey)]
    cands=[(k,v) for k,v in hist.items() if k[0]==x['sport'] and k[1]==jersey and k[2] and (k[2][1:]==body or body.endswith(k[2][1:]) or k[2].endswith(body))]
    gd=x['date']; line=None
    try: thr=float(re.sub(r'\+','',str(x['line'])))
    except: thr=None
    fam=x['family']; stat='pts' if fam=='pts' else fam
    sn=snaps.get(x['leg'],[])
    actual=mins=None; team_box=None; prev=[]
    E=x['game'][7:]
    best=None
    for k,v in cands:
        for g in v:
            okd=(g['date']==gd) if x['sport']=='nhl' else (g['date'] in (gd,d1(gd)))
            if not okd: continue
            tms=evteams.get((x['sport'],g['event']),set())
            if not any(t[:2] in E for t in tms): continue
            pri=0 if g['date']==gd else 1
            if best is None or pri<best[0]: best=(pri,g)
    if best: team_box=best[1]; actual=team_box[stat]; mins=team_box['mins']
    for k,v in cands:
        prev=[g for g in v if g['date']<gd and g[stat] is not None]
    if not cands or team_box is None: pass
    last5=prev[-5:]; hist_n=len(last5)
    yes_rate=(sum(1 for g in last5 if g[stat]>=thr)/hist_n) if hist_n and thr is not None else None
    avg_min=(sum(g['mins'] for g in last5 if g['mins'])/max(1,sum(1 for g in last5 if g['mins']))) if hist_n else None
    first=sn[0] if sn else None; last=sn[-1] if sn else None
    side=x['side']
    sidep_recent=None if yes_rate is None else (yes_rate if side=='yes' else 1-yes_rate)
    mg=None
    if team_box:
        gm=games.get((x['sport'],team_box['event']))
        if gm and len(gm)==2:
            vals=[float(v) for v in gm.values() if v is not None]
            if len(vals)==2: mg=abs(vals[0]-vals[1])
    rows.append(dict(leg=x['leg'],date=gd,sport=x['sport'],family=fam,side=side,thr=thr,player=tok,hit=x['hit'],n_tickets=len(tl.get(x['leg'],[])),
      ask_first=first['ask'] if first else '',ask_last=last['ask'] if last else '',n_snaps=len(sn),model_p=last['model_p'] if last else x['model_p'],cal_p=last['cal_p'] if last else x['cal_p'],
      proj_min=(last or {}).get('proj_min',''),injury=(last or {}).get('injury',''),
      actual=actual if actual is not None else '',mins=mins if mins is not None else '',game_margin=mg if mg is not None else '',
      n_prev=hist_n,recent_side_rate=sidep_recent if sidep_recent is not None else '',avg_min_l5=avg_min if avg_min is not None else '',source=x['source']))
cols=list(rows[0])
with open('leg_diag.csv','w',newline='') as fh:
    w=csv.DictWriter(fh,fieldnames=cols); w.writeheader(); [w.writerow(r) for r in rows]
print(len(rows),'with actual',sum(1 for r in rows if r['actual']!=''),'with snaps',sum(1 for r in rows if r['n_snaps']),'with recent',sum(1 for r in rows if r['recent_side_rate']!=''))
