"""Preregistered R4 cross-market forward screen. Free ESPN and frozen local odds only."""
import collections
from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
from pathlib import Path
import sqlite3
import numpy as np
from research.early_season_spreads.run import get, utc, ET

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'research/edge_lab'
CACHE=OUT/'cache/r4'

def decimal(a):return 1+(a/100 if a>0 else 100/-a)
def sigmoid(x):return 1/(1+math.exp(-max(-700,min(700,x))))
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def median_quote(rows,side):
    arr=sorted(rows,key=lambda r:(decimal(r[side]['price']),r['source']))
    return arr[(len(arr)-1)//2][side]

def markets(rows,decision):
    groups=collections.defaultdict(list)
    for r in rows:
        if r['source'] in {'Kalshi','Dabble','Underdog','PrizePicks','DK Pick6'}:continue
        if not (decision-timedelta(minutes=20)<=utc(r['fetched_at'])<=decision):continue
        if r['price'] is None or not math.isfinite(r['price']) or abs(r['price'])<100:continue
        groups[r['source'],r['market'],r['fetched_at']].append(r)
    pairs=collections.defaultdict(list)
    for (book,market,stamp),qs in groups.items():
        for h in qs:
            if h['selection']!='home':continue
            for a in qs:
                if a['selection']!='away':continue
                if market=='SPREAD' and (h['line'] is None or a['line']!=-h['line']):continue
                pairs[book,market].append(dict(source=book,stamp=stamp,home=h,away=a,line=h['line'] if market=='SPREAD' else None))
    kept=collections.defaultdict(list)
    for (book,market),ps in pairs.items():
        last=max(utc(p['stamp']) for p in ps);ps=[p for p in ps if utc(p['stamp'])==last]
        distinct={(p['line'],p['home']['price'],p['away']['price']):p for p in ps}
        # No field establishes main vs alternate: ambiguous books abstain.
        if len(distinct)!=1:continue
        kept[market].append(next(iter(distinct.values())))
    result={}
    for market,ps in kept.items():
        if market=='SPREAD':
            counts=collections.Counter(p['line'] for p in ps)
            line=min(counts,key=lambda x:(-counts[x],abs(x),x));ps=[p for p in ps if p['line']==line]
        else:line=None
        h=median_quote(ps,'home');a=median_quote(ps,'away');ih=1/decimal(h['price']);ia=1/decimal(a['price'])
        result[market]=dict(home=h,away=a,line=line,p_home=ih/(ih+ia))
    return result

def training():
    nba=json.loads((ROOT/'research/early_season_spreads/panel.json').read_text())
    residuals={'nba':[r['margin']+r['handicap'] for r in nba if r['season']<=2026 and r['date']<'2026-07-01'],'nfl':[],'nhl':[]}
    with sqlite3.connect('file:'+str(ROOT/'data/game_lines.db')+'?mode=ro',uri=True) as c:
        c.row_factory=sqlite3.Row
        rows=c.execute("select e.sport,e.season,e.game_date,e.event_key,r.home_score,r.away_score,l.line,c.features_json from game_events e join game_results r using(event_key) join game_lines l using(event_key) join game_context c using(event_key) where l.market='spread' and l.is_close=1 and e.game_date<'2026-07-01'").fetchall()
    grouped=collections.defaultdict(list)
    for r in rows:
        ctx=json.loads(r['features_json']);sport=r['sport'].lower()
        if sport=='nba' or sport not in residuals:continue
        if sport=='nfl' and (r['season']>2025 or ctx.get('game_type')!='REG'):continue
        if sport=='nhl' and (r['season']>2025 or ctx.get('season_type')!=2):continue
        if r['home_score'] is None or r['away_score'] is None or r['line'] is None:continue
        grouped[sport,r['event_key']].append(r)
    for (sport,_),rs in grouped.items():
        residuals[sport].append(rs[0]['home_score']-rs[0]['away_score']+float(np.median([r['line'] for r in rs])))
    return {lg:dict(n=len(v),scale=float(np.std(v,ddof=1)*math.sqrt(3)/math.pi) if len(v)>=500 else None) for lg,v in residuals.items()}

def freeze():
    CACHE.mkdir(parents=True,exist_ok=True);path=CACHE/'snapshot.sqlite'
    if not path.exists():
        src=sqlite3.connect('file:'+str(ROOT/'data/snapshots.db')+'?mode=ro',uri=True)
        src.execute('BEGIN')
        with sqlite3.connect(path) as dest:
            for t in ['line_snapshot','event_snapshot']:
                sql=src.execute('select sql from sqlite_master where name=?',(t,)).fetchone()[0];dest.execute(sql)
                rows=src.execute(f"select * from {t} where fetched_at>='2026-10-21'").fetchall()
                if rows:dest.executemany(f'insert into {t} values('+','.join('?' for _ in rows[0])+')',rows)
        src.close()
        (CACHE/'snapshot_manifest.json').write_text(json.dumps(dict(captured_at=datetime.now(timezone.utc).isoformat(),sha256=digest(path)),indent=2))
    manifest=json.loads((CACHE/'snapshot_manifest.json').read_text())
    assert digest(path)==manifest['sha256']
    return path,manifest

def inference(bets,ident):
    if not bets:return dict(n=0,games=0,roi=None,ci95=None,p=1.,record={})
    # One wager per game/test; resampling bets is therefore game clustering.
    returns=np.array([0 if r['result']=='push' else r['decimal']-1 if r['result']=='win' else -1 for r in bets]);mean=float(returns.mean())
    rng=np.random.default_rng(20261028+ident);draws=returns[rng.integers(len(returns),size=(9999,len(returns)))].mean(axis=1)
    p=float((1+np.sum(draws-mean>=mean))/10000) if len(bets)>=30 and len(set(returns))>1 else 1.
    return dict(n=len(bets),games=len(bets),roi=mean,ci95=np.quantile(draws,[.025,.975]).tolist(),p=p,record=dict(collections.Counter(b['result'] for b in bets)))

def run():
    path,manifest=freeze();fit=training()
    with sqlite3.connect(path) as c:
        c.row_factory=sqlite3.Row
        erows=[dict(r) for r in c.execute('select * from event_snapshot order by fetched_at,id')]
        quotes=[dict(r) for r in c.execute("select * from line_snapshot where market in ('ML','SPREAD')")]
    events={}
    for e in erows:
        day=utc(e['start_utc']).astimezone(ET).date().isoformat()
        if '2026-10-22'<=day<='2026-10-28' and e['league'] in fit and utc(e['fetched_at'])<utc(e['start_utc']):events.setdefault(e['event_id'],e)
    by_event=collections.defaultdict(list)
    for q in quotes:by_event[q['event_id']].append(q)
    # Acquire scores, not prices. Every response retains real capture time and hash.
    finals={};source_manifest=[]
    leagues={'nba':'basketball/nba','nhl':'hockey/nhl','nfl':'football/nfl'}
    for lg,route in leagues.items():
        for day in range(22,29):
            name=f'{lg}_202610{day}.json';p=ROOT/'research/loop_runs/cache_20261028'/name if lg=='nba' else CACHE/name
            url=f'https://site.api.espn.com/apis/site/v2/sports/{route}/scoreboard?dates=202610{day}&limit=1000'
            for attempt in range(3):
                try:data=get(url,p);break
                except Exception:
                    if attempt==2:raise
            source_manifest.append(dict(path=str(p.relative_to(ROOT)),sha256=digest(p),url=url))
            for e in data.get('events',[]):
                if e.get('season',{}).get('type')!=2:continue
                comp=e['competitions'][0]
                if comp.get('type',{}).get('abbreviation')!='STD':continue
                teams={t['homeAway']:t for t in comp['competitors']}
                finals[e['id']]=dict(final=comp.get('status',e.get('status',{})).get('type',{}).get('completed',False),home=float(teams['home'].get('score',0)),away=float(teams['away'].get('score',0)))
    signals=[];coverage=collections.Counter();tests=[]
    for ident,(lg,target) in enumerate([(l,m) for l in ['nba','nfl','nhl'] for m in ['ML','SPREAD']],1):
        bets=[];pending=0;missing=collections.Counter();decisions=0;close_evs=[]
        for eid,e in sorted(events.items()):
            if e['league']!=lg:continue
            if fit[lg]['scale'] is None:missing['no_earlier_season_fit']+=1;continue
            rows=by_event[eid];start=utc(e['start_utc']);decision=None;board=None
            for stamp in sorted({utc(r['fetched_at']) for r in rows if start-timedelta(hours=24)<=utc(r['fetched_at'])<=start-timedelta(minutes=30)}):
                candidate=markets(rows,stamp)
                if all(m in candidate for m in ['ML','SPREAD']):decision=stamp;board=candidate;break
            if board is None:missing['no_synchronized_unambiguous_paired_main_markets']+=1;continue
            decisions+=1;s=fit[lg]['scale'];h=board['SPREAD']['line'];pm=board['ML']['p_home']
            pred=sigmoid(-h/s) if target=='ML' else sigmoid((s*math.log(pm/(1-pm))+h)/s)
            offered=board[target]; choices=[]
            for side,pred_side in [('home',pred),('away',1-pred)]:
                d=decimal(offered[side]['price']);nv=offered['p_home'] if side=='home' else 1-offered['p_home'];ev=pred_side*d-1
                if ev>=.03 and abs(pred_side-nv)>=.03:choices.append((ev,side,d,pred_side))
            if not choices:missing['no_frozen_signal']+=1;continue
            _,side,d,prob=max(choices,key=lambda x:(x[0],x[1]=='home'))
            row=dict(id=f'R4-{ident:02d}',event_id=eid,league=lg,market=target,side=side,decimal=d,prob=prob,decision=decision.isoformat(),line=offered['line'],price_quote=offered[side])
            final=finals.get(eid)
            if final is None:missing['unverified_regular_game_or_missing_score']+=1;continue
            if not final['final'] or start>=utc(manifest['captured_at']):pending+=1;row['result']='pending';signals.append(row);continue
            row['final_home_score']=final['home'];row['final_away_score']=final['away']
            margin=final['home']-final['away'];residual=margin if target=='ML' else margin+h
            row['result']='push' if residual==0 else 'win' if (residual>0)==(side=='home') else 'loss'
            # A true later capture is mandatory; never recycle the entry as close.
            close_stamps=sorted({utc(r['fetched_at']) for r in rows if start-timedelta(minutes=30)<=utc(r['fetched_at'])<=start-timedelta(minutes=1) and utc(r['fetched_at'])>decision},reverse=True)
            row['close_ev']=None
            for stamp in close_stamps:
                close=markets([r for r in rows if r['source']==offered[side]['source']],stamp).get(target)
                if close and close['line']==offered['line']:
                    p=close['p_home'] if side=='home' else 1-close['p_home'];row['close_ev']=p*d-1;close_evs.append(row['close_ev']);break
            bets.append(row);signals.append(row)
        result=dict(id=f'R4-{ident:02d}',league=lg,market=target,training=fit[lg],decisions=decisions,pending=pending,exclusions=dict(missing),closes=len(close_evs),mean_close_ev=float(np.mean(close_evs)) if close_evs else None,**inference(bets,ident));tests.append(result)
    prev=1.
    for rank,t in reversed(list(enumerate(sorted(tests,key=lambda t:(t['p'],t['id'])),1))):
        prev=min(prev,6*t['p']/rank);t['q']=prev
        t['survivor']=bool(prev<=.1 and t['n']>=200 and t['ci95'][0]>0 and t['closes']>=30 and t['mean_close_ev']>0)
        t['verdict']='survivor' if t['survivor'] else 'unavailable' if not t['n'] else 'underpowered' if t['n']<30 else 'rejected'
    result=dict(prereg_commit='b1abcc5',snapshot=manifest,training_source_sha256={str(p.relative_to(ROOT)):digest(p) for p in [ROOT/'research/early_season_spreads/panel.json',ROOT/'data/game_lines.db']},fit=fit,event_count=len(events),quotes=len(quotes),sources=source_manifest,tests=tests,signals=signals)
    (OUT/'results_r4.json').write_text(json.dumps(result,indent=2,allow_nan=False))
    lines=['# Edge Lab R4 results','', 'Preregistered in commit `b1abcc5` before fitting/signals. Six new cross-market location tests; one BH family q=.10. Frozen snapshot cutoff '+manifest['captured_at']+'. One week Oct 22–28 Eastern, Oct 28 incomplete. No prior negative test rerun. Signals are reconstructed now from timestamped pregame quotes, not model picks frozen before tip; the settlement audit exposed some outcomes. This is chronological out-of-season evaluation, not a blind prospective model trial. No Odds API calls or orders.','', '| ID | League/market | Train N | Decisions | Settled N | W-L-P | Median ROI [95% CI] | p | q | Captured closes | Verdict |','|---|---|---:|---:|---:|---|---|---:|---:|---:|---|']
    for t in tests:lines.append(f"| {t['id']} | {t['league']}/{t['market']} | {t['training']['n']} | {t['decisions']} | {t['n']} | {t['record']} | {t['roi']} {t['ci95']} | {t['p']} | {t['q']} | {t['closes']} | {t['verdict']} |")
    lines+=['',f"Survivors: {sum(t['survivor'] for t in tests)}/6. Missing/underpowered tests retain p=1 for family accounting; this is not an estimated null effect. Game-cluster percentile CIs use 9,999 replicates when N>0. Each test has one bet per game. All side prices are actual lower observed median decimal prices at retained lines; no synthetic -110 prices. The two settled signals each have only the ESPN odds source available (median of one), not a multi-book consensus; recorder source labels do not retain the underlying ESPN provider identity.",'','NBA scale uses earlier-season historical ESPN spread proxies; NFL uses earlier regular-season closing handicaps. Both histories are exposed and used only for scale fitting, never re-tested. NHL cannot fit without earlier-season main-line training data. The smooth logistic cross-market model is a candidate, not a calibrated truth.','', 'Coverage and exclusions:','']
    for t in tests:lines.append(f"- {t['id']}: {t['exclusions']}; pending signals {t['pending']}; scale {t['training']['scale']}.")
    lines+=['','The recorder does not contain a complete week of priced pregame coverage. Later Oct 26/28 captures contain ESPN main lines only; alternate-line books without a uniquely identified main pair are excluded rather than selected after outcomes. Captured-close diagnostic is unavailable without a genuinely later pregame observation; no final-game odds are relabeled as closes. No survival or model promotion is justified.','', 'Reproduce: `python3 -m edge_lab.r4`. Exact frozen SQLite and source-response hashes live in `results_r4.json` and `cache/r4/snapshot_manifest.json`; frozen snapshot and raw scoreboards remain local cache. Individual retained quotes and outcomes are in results_r4.json.']
    (OUT/'RESULTS_R4.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(tests,indent=2))

if __name__=='__main__':run()
