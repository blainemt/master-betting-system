import collections, datetime as dt, hashlib, json, math
from pathlib import Path
import numpy as np
D=Path('research/model_continuous/round_315')
R=Path('research/model_continuous/round_313/rows.jsonl')
Q=Path('research/model_continuous/round_313/quote_receipts.jsonl')
F=Path('research/cbb_track_2026-11-30/shadow/forecasts.jsonl')
I=Path('research/scout/ncaab_injury_sample.jsonl')
S=Path('research/cbb_track_2026-11-30/shadow/scoreboards/scoreboard_cbb_20261201.json')
def read(p):
    with p.open() as f:
        return [json.loads(line) for line in f if line.strip()]
def when(x): return dt.datetime.fromisoformat(x.replace('Z','+00:00'))
def norm(x): return ' '.join(x.casefold().split())
def good(x): return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)
def sig(x): return 1/(1+math.exp(-x))
src=read(R); quotes=read(Q); forecasts=read(F); injuries=read(I)
assert len({r['ticker'] for r in src})==len(src)
qby=collections.defaultdict(list)
for q in quotes:qby[q['ticker']].append(q)
pairs=collections.defaultdict(set)
for f in forecasts:
    try:
        if when(f['observed_at'])<when(f['start_utc']) and f.get('home') and f.get('away'):
            pairs[str(f['game_id'])].add((norm(f['home']),norm(f['away'])))
    except (KeyError,TypeError,ValueError):pass
# Exact game-specific identity matching: consume only scoreboard team metadata.
scoreboard=json.loads(S.read_text()); game_teams=collections.defaultdict(list)
for event in scoreboard.get('events',[]):
    game=str(event.get('id'))
    for comp in event.get('competitions',[]):
        for side in comp.get('competitors',[]):
            team=side.get('team',{}); role=side.get('homeAway')
            if role not in ('home','away'):continue
            info={k:norm(team[k]) for k in ('location','shortDisplayName','displayName') if isinstance(team.get(k),str) and team[k]}
            if 'displayName' in info and 'location' in info:game_teams[game].append((role,info))
reports=[]; unmatched=collections.Counter()
for i in injuries:
    try:
        team=norm(i['team']); player=norm(i['player']); status=norm(i['status']); fetched=when(i['fetched_at'])
    except (KeyError,TypeError,ValueError):
        unmatched['missing_fields']+=1; continue
    if status=='out' and player:reports.append((team,player,fetched))
rows=[]; exclusions=collections.Counter()
for r in src:
    q=qby[r['ticker']]
    if len(q)!=1:exclusions['missing_or_duplicate_receipts']+=1;continue
    a,b=q[0]['prior'],q[0]['current']
    try:
        valid=(a['ticker']==b['ticker']==r['ticker'] and str(a['game_id'])==str(b['game_id'])==r['game'] and a['family']==b['family']==r['family'] and a['side']==b['side']=='yes' and a['market_status']==b['market_status']=='active' and a['observed_at']==r['prior_at'] and b['observed_at']==r['observed_at'] and a['start_utc']==b['start_utc']==r['start_utc'] and when(a['observed_at'])<when(b['observed_at'])<when(r['start_utc'])<when(r['settlement_ts']) and a['yes_bid']==r['prior_bid'] and a['yes_ask']==r['prior_ask'] and b['yes_bid']==r['current_bid'] and b['yes_ask']==r['ask'] and b['model_p']==r['p'] and all(good(v) for v in (a['yes_bid'],a['yes_ask'],b['yes_bid'],b['yes_ask'],r['p'],r['ask'])) and 0<=a['yes_bid']<a['yes_ask']<=1 and 0<=b['yes_bid']<b['yes_ask']<=1 and 0<r['p']<1 and 0<=r['ask']<=1 and r['y'] in (0,1))
    except (KeyError,TypeError,ValueError):valid=False
    if not valid:exclusions['identity_timing_or_value']+=1;continue
    ps=pairs.get(r['game'],set())
    if len(ps)!=1:exclusions['missing_or_ambiguous_game_team_pair']+=1;continue
    teams=next(iter(ps)); official=game_teams.get(r['game'],[])
    if len(official)!=2 or {z[0] for z in official}!={'home','away'}:
        exclusions['missing_or_ambiguous_scoreboard_teams']+=1;continue
    mapping={}
    for role,info in official:
        expected=teams[0] if role=='home' else teams[1]
        if expected in info.values():mapping[role]=info
    if len(mapping)!=2:
        exclusions['forecast_scoreboard_team_disagreement']+=1;continue
    reported=[]
    for name,player,fetched in reports:
        matched=[role for role,info in mapping.items() if name in (info['location'],info['displayName'])]
        if len(matched)==1 and fetched<=when(a['observed_at']):reported.append((matched[0],name,player))
    reported=sorted(set(reported))
    if not reported:exclusions['no_matched_prequote_out_report']+=1;continue
    n=len(reported); x=n/(1+n); d=(b['yes_bid']+b['yes_ask']-a['yes_bid']-a['yes_ask'])/2
    z=math.log(r['p']/(1-r['p']))+.5*d+.05*x
    rows.append({**{k:r[k] for k in ('ticker','game','date','family','p','ask','y','prior_at','observed_at','start_utc','settlement_ts')},'teams':teams,'reported':reported,'n_reports':n,'x':x,'d':d,'interaction':d*x,'control':sig(z),'plus':sig(z+.5*d*x),'minus':sig(z-.5*d*x)})
assert len(rows)+sum(exclusions.values())==len(src)
def score(rows):
    if not rows:return None
    y=np.array([r['y'] for r in rows]); games=sorted({r['game'] for r in rows}); loss={}; metrics={}
    for k in ('p','ask','control','plus','minus'):
        p=np.array([r[k] for r in rows]); clipped=np.clip(p,.001,.999); loss[k]=np.column_stack(((p-y)**2,-y*np.log(clipped)-(1-y)*np.log1p(-clipped)));metrics[k]={'mean_p':float(p.mean()),'brier':float(loss[k][:,0].mean()),'logloss':float(loss[k][:,1].mean())}
    groups=[np.flatnonzero(np.array([r['game'] for r in rows])==g) for g in games];rng=np.random.default_rng(315)
    draws=[np.concatenate([groups[j] for j in rng.integers(0,len(games),len(games))]) for _ in range(5000)] if len(games)>=10 else []
    paired={}
    for a,b in [('p','ask'),('plus','control'),('minus','control'),('plus','ask'),('minus','ask')]:
        v=loss[a]-loss[b]; ci=np.quantile([v[idx].mean(axis=0) for idx in draws],[.025,.975],axis=0) if draws else None
        paired[a+'-'+b]={'brier':float(v[:,0].mean()),'logloss':float(v[:,1].mean()),'brier_ci':ci[:,0].tolist() if ci is not None else None,'logloss_ci':ci[:,1].tolist() if ci is not None else None}
    return {'n':len(rows),'games':len(games),'dates':len({r['date'] for r in rows}),'hits':int(y.sum()),'n_reports_range':[min(r['n_reports'] for r in rows),max(r['n_reports'] for r in rows)],'nonzero_d':sum(r['d']!=0 for r in rows),'interaction_range':[min(r['interaction'] for r in rows),max(r['interaction'] for r in rows)],'metrics':metrics,'paired':paired}
res={'prereg_commit':'d469b80eb','amendment_commit':'34b113ed6','sha256':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in (R,Q,F,I,S,D/'PREREG.md',D/'AMENDMENT.md')},'source_sides':len(src),'exclusions':dict(exclusions),'unmatched_injury_records':dict(unmatched),'results':{k:score([r for r in rows if k=='all' or r['family']==k]) for k in ('all','spread','total')}}
(D/'rows.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows));(D/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n');print(json.dumps(res,indent=2))
