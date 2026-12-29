import collections, datetime, hashlib, json, math
from pathlib import Path
import numpy as np
D=Path('research/model_continuous/round_315'); result=json.loads((D/'results.json').read_text())
def read(p):
    with open(p) as f:return [json.loads(z) for z in f if z.strip()]
def N(x):return ' '.join(x.casefold().split())
def T(x):return datetime.datetime.fromisoformat(x.replace('Z','+00:00'))
def sigmoid(v):return 1/(1+math.exp(-v))
for p,digest in result['sha256'].items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==digest
source=read('research/model_continuous/round_313/rows.jsonl');quotes=read('research/model_continuous/round_313/quote_receipts.jsonl');forecasts=read('research/cbb_track_2026-11-30/shadow/forecasts.jsonl');inj=read('research/scout/ncaab_injury_sample.jsonl'); saved=read(D/'rows.jsonl'); schedules=json.loads(Path('research/cbb_track_2026-11-30/shadow/scoreboards/scoreboard_cbb_20261201.json').read_text())['events']
qmap=collections.defaultdict(list)
for q in quotes:qmap[q['ticker']].append(q)
fp=collections.defaultdict(set)
for f in forecasts:
    try:
        if f['home'] and f['away'] and T(f['observed_at'])<T(f['start_utc']):fp[str(f['game_id'])].add((N(f['home']),N(f['away'])))
    except (TypeError,ValueError,KeyError):pass
smap=collections.defaultdict(list)
for e in schedules:
    for c in e.get('competitions',[]):
        for o in c.get('competitors',[]):
            a=o.get('team',{}); role=o.get('homeAway')
            if role in ('home','away') and a.get('location') and a.get('displayName'):
                smap[str(e.get('id'))].append((role, {k:N(a[k]) for k in ('location','shortDisplayName','displayName') if a.get(k)}))
by_ticker={r['ticker']:r for r in saved}; assert len(by_ticker)==len(saved)
expected=set(); exclusions=collections.Counter()
for r in source:
    qlist=qmap[r['ticker']]
    if len(qlist)!=1:exclusions['missing_or_duplicate_receipts']+=1;continue
    q=qlist[0]; a=q['prior'];b=q['current']
    assert a['ticker']==b['ticker']==r['ticker'] and str(a['game_id'])==str(b['game_id'])==r['game'] and a['family']==b['family']==r['family'] and a['side']==b['side']=='yes' and a['market_status']==b['market_status']=='active'
    assert a['observed_at']==r['prior_at'] and b['observed_at']==r['observed_at'] and a['start_utc']==b['start_utc']==r['start_utc'] and T(a['observed_at'])<T(b['observed_at'])<T(r['start_utc'])<T(r['settlement_ts'])
    assert a['yes_bid']==r['prior_bid'] and a['yes_ask']==r['prior_ask'] and b['yes_bid']==r['current_bid'] and b['yes_ask']==r['ask'] and b['model_p']==r['p'] and 0<=a['yes_bid']<a['yes_ask']<=1 and 0<=b['yes_bid']<b['yes_ask']<=1 and 0<r['p']<1 and r['y'] in (0,1)
    if len(fp[r['game']])!=1:exclusions['missing_or_ambiguous_game_team_pair']+=1;continue
    teams=next(iter(fp[r['game']])); comp=smap[r['game']]
    if len(comp)!=2 or {v[0] for v in comp}!={'home','away'}:exclusions['missing_or_ambiguous_scoreboard_teams']+=1;continue
    if any((teams[0] if role=='home' else teams[1]) not in obj.values() for role,obj in comp):exclusions['forecast_scoreboard_team_disagreement']+=1;continue
    reports=set()
    for i in inj:
        try:
            if N(i['status'])!='out' or not N(i['player']) or T(i['fetched_at'])>T(a['observed_at']):continue
            team=N(i['team']); match=[(role,obj) for role,obj in comp if team==obj['location'] or team==obj['displayName']]
            if len(match)==1:reports.add((match[0][0],team,N(i['player'])))
        except (ValueError,TypeError,KeyError):continue
    if not reports:exclusions['no_matched_prequote_out_report']+=1;continue
    expected.add(r['ticker']); z=by_ticker[r['ticker']]
    assert set(map(tuple,z['reported']))==reports and tuple(z['teams'])==teams and z['n_reports']==len(reports)
    x=len(reports)/(1+len(reports));d=(b['yes_bid']+b['yes_ask']-a['yes_bid']-a['yes_ask'])/2
    base=math.log(r['p']/(1-r['p']))+.5*d+.05*x
    for key,v in {'x':x,'d':d,'interaction':d*x,'control':sigmoid(base),'plus':sigmoid(base+.5*d*x),'minus':sigmoid(base-.5*d*x)}.items():assert abs(z[key]-v)<1e-12
    for k in ('game','date','family','p','ask','y'):assert z[k]==r[k]
assert expected==set(by_ticker) and dict(exclusions)==result['exclusions'] and len(expected)+sum(exclusions.values())==len(source)
for family in ('all','spread','total'):
    rr=[r for r in saved if family=='all' or r['family']==family]; out=result['results'][family]
    games=sorted({r['game'] for r in rr}); assert out['n']==len(rr) and out['games']==len(games) and out['hits']==sum(r['y'] for r in rr) and out['dates']==len({r['date'] for r in rr}) and out['nonzero_d']==sum(r['d']!=0 for r in rr)
    assert out['n_reports_range']==[min(r['n_reports'] for r in rr),max(r['n_reports'] for r in rr)] and out['interaction_range']==[min(r['interaction'] for r in rr),max(r['interaction'] for r in rr)]
    losses={}
    for k in ('p','ask','control','plus','minus'):
        values=[]
        for r in rr:
            v=r[k];y=r['y'];c=max(.001,min(.999,v));values.append([(v-y)**2,-math.log(c if y else 1-c)])
        losses[k]=np.asarray(values); m=out['metrics'][k]; assert abs(m['mean_p']-sum(r[k] for r in rr)/len(rr))<1e-12 and np.allclose([m['brier'],m['logloss']],losses[k].mean(axis=0),atol=1e-12)
    idx={g:np.array([j for j,r in enumerate(rr) if r['game']==g]) for g in games}; rng=np.random.default_rng(315); draws=[np.concatenate([idx[games[k]] for k in rng.integers(0,len(games),len(games))]) for _ in range(5000)] if len(games)>=10 else []
    for label,metrics in out['paired'].items():
        a,b=label.split('-'); d=losses[a]-losses[b]; assert np.allclose([metrics['brier'],metrics['logloss']],d.mean(axis=0),atol=1e-12)
        if draws:
            intervals=np.quantile([d[inds].mean(axis=0) for inds in draws],[.025,.975],axis=0)
            assert np.allclose(metrics['brier_ci'],intervals[:,0],atol=1e-12) and np.allclose(metrics['logloss_ci'],intervals[:,1],atol=1e-12)
initial={r['ticker']:r for r in read(D/'rows_initial.jsonl')}
assert len(initial)==711 and len(set(initial)&expected)==681 and len(set(initial)-expected)==30 and sum(initial[t]['n_reports']!=by_ticker[t]['n_reports'] for t in expected)==86
for target,player in [('kansas','matt gilhool'),('san diego','nick anderson'),('texas','jt toppin')]:
    assert any([target,player] in r['reported'] for r in initial.values())
output={'initial_sides':len(initial),'initial_removed_after_correction':len(set(initial)-expected),'initial_count_changed':sum(initial[t]['n_reports']!=by_ticker[t]['n_reports'] for t in expected),'verified_source_sides':len(source),'verified_eligible_sides':len(saved),'exclusions':dict(exclusions),'verified_subsets':3,'verified_features_and_scores':True,'sha256_verified':len(result['sha256']),'limitations':'Historical identity custody, injury completeness, original issuance, fill and native settlement checks inherited and not independently authenticated.'}
(D/'verification.json').write_text(json.dumps(output,indent=2)+'\n');print(json.dumps(output,indent=2))
