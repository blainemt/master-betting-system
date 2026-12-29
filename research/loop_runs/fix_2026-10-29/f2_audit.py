"""F2 offline preregistered diagnostics. No writes outside this research directory."""
import json, math, sqlite3, sys
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from collections import defaultdict, Counter
from statistics import mean, median
import numpy as np
from scipy.stats import norm, poisson, skellam
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from models.harness import norm_name
from engine.book_floor import implied, dt
OUT = Path(__file__).parent
PT = ZoneInfo('America/Los_Angeles')
CUTOFF = '2026-10-29'
SEED = 102902

def day(t): return dt(t).astimezone(PT).date().isoformat()
def ro(name):
    c = sqlite3.connect(f'file:{ROOT}/data/{name}.db?mode=ro', uri=True)
    c.row_factory = sqlite3.Row
    return c

def ci(v, games):
    if len(set(games)) < 2: return None
    _, ix = np.unique(games, return_inverse=True)
    sums = np.bincount(ix, weights=v); counts = np.bincount(ix)
    rng = np.random.default_rng(SEED)
    draws = rng.integers(len(sums), size=(4000, len(sums)))
    return np.quantile(sums[draws].sum(1)/counts[draws].sum(1), [.025,.975]).tolist()

def kalshi_ask(row):
    # Prop supply stores dollar probabilities; legacy game lines store American odds.
    a=row.get('ask')
    if a is not None:return float(a) if 0<float(a)<1 else None
    price=float(row['price'])
    return (price if 0<price<1 else None) if 0<=price<=1 else implied(price)

def loss(p,y):
    p=np.clip(p,.000000001,.999999999)
    return {'brier':(p-y)**2, 'logloss':-y*np.log(p)-(1-y)*np.log1p(-p)}

def score(rows):
    if not rows: return dict(n=0,games=0)
    p=np.array([r['p'] for r in rows]); q=np.array([r.get('q',r['p']) for r in rows]); y=np.array([r['y'] for r in rows]); g=[r['event_id'] for r in rows]
    a,b=loss(p,y),loss(q,y)
    return dict(n=len(rows),games=len(set(g)),model=float(p.mean()),candidate=float(q.mean()),hit=float(y.mean()),hit_ci95=ci(y,g),hit_minus_model=float((y-p).mean()),hit_minus_model_ci95=ci(y-p,g),incumbent={k:float(v.mean()) for k,v in a.items()},candidate_loss={k:float(v.mean()) for k,v in b.items()},gain={k:dict(mean=float((a[k]-b[k]).mean()),ci95=ci(a[k]-b[k],g)) for k in a})

def shrink(rows):
    fits=[]
    for d in sorted({r['date'] for r in rows}):
        for typ in sorted({r['type'] for r in rows if r['date']==d}):
            tr=[r for r in rows if r['date']<d and r['type']==typ]
            g=len({r['event_id'] for r in tr})
            offset=float(np.clip(mean(r['y']-r['p'] for r in tr)*g/(g+20),-.1,.1)) if g>=5 else 0.
            fits.append(dict(date=d,type=typ,n=len(tr),games=g,last_train_date=max((r['date'] for r in tr),default=None),offset=offset))
            for r in rows:
                if r['date']==d and r['type']==typ: r.update(q=float(np.clip(r['p']+offset,.001,.999)) if offset else r['p'],train_games=g,offset=offset)
    return fits

def report(rows):
    return dict(pooled=score(rows),affected=score([r for r in rows if abs(r.get('q',r['p'])-r['p'])>1e-12]),by_type={t:score([r for r in rows if r['type']==t]) for t in sorted({r['type'] for r in rows})},by_date={d:score([r for r in rows if r['date']==d]) for d in sorted({r['date'] for r in rows})})

def load_boxes():
    boxes={}; history=defaultdict(list)
    for directory in ['w29_boxes','w38_boxes','nba_box','nfl_box','nhl_box']:
        for path in sorted((ROOT/'data/raw'/directory).glob('*.json')):
            try:
                b=json.loads(path.read_text()); h=b['header']; comp=h['competitions'][0]
                if not comp['status']['type'].get('completed'):continue
                d=day(h.get('gameDate') or comp['date'])
                if d>=CUTOFF:continue
                boxes[str(h['id'])]=b
            except (KeyError,IndexError,TypeError,ValueError):continue
    for eid,b in boxes.items():
        comp=b['header']['competitions'][0]; d=day(b['header'].get('gameDate') or comp['date'])
        for team in b.get('boxscore',{}).get('players',[]):
            abbr=team.get('team',{}).get('abbreviation')
            for group in team.get('statistics',[]):
                for a in group.get('athletes',[]):
                    v=dict(zip(group.get('labels',[]),a.get('stats',[])))
                    if 'G' not in v or 'TOI' not in v:continue
                    try:
                        mm,ss=map(float,v['TOI'].split(':')); toi=mm+ss/60
                        if toi<=0 or a['athlete'].get('scratched'):continue
                        history[norm_name(a['athlete']['displayName'])].append(dict(date=d,event_id=eid,goals=float(v['G']),toi=toi,position=a['athlete'].get('position',{}).get('abbreviation'),team=abbr))
                    except (KeyError,ValueError):continue
    # Native NHL boxes expand prior-role coverage, using explicit player IDs.
    names=json.loads((ROOT/'data/raw/nhl_names.json').read_text())
    for path in sorted((ROOT/'data/raw/nhl_box').glob('*.json')):
        try:
            b=json.loads(path.read_text())
            if b.get('gameState') not in ('FINAL','OFF'):continue
            d=day(b['startTimeUTC'])
            if d>=CUTOFF:continue
            for side in ('homeTeam','awayTeam'):
                for group in ('forwards','defense'):
                    for a in b['playerByGameStats'][side].get(group,[]):
                        name=names.get(str(a['playerId']))
                        if not name:continue
                        key=norm_name(name);mm,ss=map(float,a['toi'].split(':'));toi=mm+ss/60
                        if toi<=0 or any(x['date']==d for x in history[key]):continue
                        history[key].append(dict(date=d,event_id='NHL:'+str(b['id']),goals=a['goals'],toi=toi,position='D' if group=='defense' else a.get('position','F'),team=b[side]['abbrev']))
        except (KeyError,TypeError,ValueError):continue
    for h in history.values():h.sort(key=lambda r:(r['date'],r['event_id']))
    return boxes,history

class Lines:
    def __init__(self, conn, events):
        self.by=defaultdict(list)
        for r in conn.execute("SELECT * FROM quotes WHERE book!='Kalshi' AND market IN ('SPREAD','TOTAL','ML','PROP:player_goals')"):
            r=dict(r); e=events.get(r['event_id'])
            if not e or dt(r['fetched_at'])>=dt(e['start_utc']) or r['price'] is None:continue
            self.by[(r['event_id'],r['market'],norm_name(r['player'] or ''))].append(r)
    def paired(self,eid,market,cutoff,player='',books=None):
        pairs=defaultdict(dict)
        for r in self.by.get((eid,market,norm_name(player)),[]):
            if dt(r['fetched_at'])>dt(cutoff) or (books and r['book'] not in books):continue
            if market=='PROP:player_goals' and r['line']!=.5:continue
            pairs[(r['book'],r['fetched_at'],r['line'] if market!='SPREAD' else abs(r['line']))][r['selection']]=r
        out={}
        sides=('over','under') if market not in ('SPREAD','ML') else ('home','away')
        for (book,time,line),p in pairs.items():
            if not all(s in p for s in sides):continue
            a,b=p[sides[0]],p[sides[1]]
            if market=='SPREAD' and a['line']!=-b['line']:continue
            try: impa,impb=implied(a['price']),implied(b['price'])
            except (ValueError,ZeroDivisionError):continue
            item=dict(book=book,time=time,line=a['line'],p=impa/(impa+impb))
            if book not in out or (dt(time),-abs(item['p']-.5),-abs(item['line'] or 0))>(dt(out[book]['time']),-abs(out[book]['p']-.5),-abs(out[book]['line'] or 0)):out[book]=item
        return list(out.values())
    def main(self,eid,market,cutoff):
        pp=self.paired(eid,market,cutoff)
        if not pp:return None
        counts=Counter(p['line'] for p in pp)
        line=min(counts,key=lambda x:(-counts[x],abs(median(p['p'] for p in pp if p['line']==x)-.5),x or 0))
        pp=[p for p in pp if p['line']==line]
        return dict(line=line,p=median(p['p'] for p in pp),n=len(pp),latest_at=max(p['time'] for p in pp))

def goals(events,lines,history,goal_asks):
    rows=[]; exclusions=Counter()
    for name,h in history.items():
        for actual in h:
            eid=actual['event_id']; e=events.get(eid)
            if not e or e['league']!='nhl':continue
            cutoff=e['start_utc']
            paired=[p for p in lines.paired(eid,'PROP:player_goals',cutoff,name,('Pinnacle','DraftKings')) if p['line']==.5]
            ps=[p['p'] for p in paired]; twoway=1-mean(ps) if ps else None
            fd=[q for q in lines.by.get((eid,'PROP:player_goals',name),[]) if q['book']=='FanDuel' and q['selection']=='over' and q['line']==.5]
            if fd:
                q=max(fd,key=lambda r:dt(r['fetched_at']));ps.append(implied(q['price'])/1.07)
            if len(ps)<2:exclusions['fewer_than_2_books']+=1;continue
            d=day(e['start_utc']); prior=[x for x in h if x['date']<d][-5:]
            position=prior[-1]['position'] if prior else None
            toi=mean(x['toi'] for x in prior) if len(prior)>=3 else None
            ml=lines.main(eid,'ML',cutoff)
            teamprob=(ml['p'] if actual['team']==e['home_abbr'] else 1-ml['p']) if ml else None
            rows.append(dict(event_id=eid,date=d,player=name,team=actual['team'],type='nhl:no_goal',league='nhl',p=1-mean(ps),y=int(actual['goals']==0),two_way=twoway,paired_books=len(paired),book_n=len(ps),prior_position=position,prior_toi=toi,prior_n=len(prior),teamprob=teamprob,ask=goal_asks.get((eid,name)),forecast='latest pregame synchronized pair per book + FD assumed hold',source='C2 formula reconstruction'))
    return rows,dict(exclusions)

def alt_lines(conn,events,lines):
    latest={}; excluded=Counter(); rows=[]
    for raw in conn.execute("SELECT * FROM quotes WHERE book='Kalshi' AND market IN ('SPREAD','TOTAL')"):
        r=dict(raw);e=events.get(r['event_id'])
        if not e or dt(r['fetched_at'])>=dt(e['start_utc']):continue
        key=(r['event_id'],r['market'],r['selection'],r['line'])
        if key not in latest or dt(r['fetched_at'])>dt(latest[key]['fetched_at']):latest[key]=r
    for key,r in latest.items():
        e=events[r['event_id']]; lg=e['league']; market=r['market']; side=r['selection']; k=r['line']
        if lg not in ('nba','nfl','nhl') or k is None:continue
        main=lines.main(e['event_id'],market,r['fetched_at'])
        if not main:excluded['no_main_'+lg+market]+=1;continue
        h,a=e['home_score'],e['away_score']
        if h is None or a is None:excluded['no_final_score']+=1;continue
        if market=='TOTAL':
            if side!='under':continue # NO on Over contract
            if k<=main['line']:continue # high alternate total only
            actual=h+a
            if actual==k:excluded['push']+=1;continue
            if lg in ('nba','nfl'):
                sd=17 if lg=='nba' else 13.5;p=float(norm.cdf((k-main['line'])/sd))
            else:
                if abs(main['line']%1-.5)>1e-8:excluded['integer_nhl_main_total']+=1;continue
                lo,hi=0.,20.
                for _ in range(45):
                    mid=(lo+hi)/2
                    if poisson.sf(math.floor(main['line']),mid)<main['p']:lo=mid
                    else:hi=mid
                p=float(poisson.cdf(math.ceil(k)-1,(lo+hi)/2))
            y=int(actual<k)
        else:
            # Positive handicap is NO on the opposite team's big negative spread.
            if side not in ('home','away') or k<=abs(main['line']):continue
            margin=(h-a) if side=='home' else (a-h)
            if margin+k==0:excluded['push']+=1;continue
            if lg in ('nba','nfl'):
                mu=-main['line'] if side=='home' else main['line'];sd=13 if lg=='nba' else 13.5
                p=float(norm.cdf((mu+k)/sd))
            else:
                ml=lines.main(e['event_id'],'ML',r['fetched_at']);total=lines.main(e['event_id'],'TOTAL',r['fetched_at'])
                if not ml or not total or abs(total['line']%1-.5)>1e-8:excluded['no_nhl_split_inputs']+=1;continue
                lo,hi=0.,20.
                for _ in range(45):
                    mid=(lo+hi)/2
                    if poisson.sf(math.floor(total['line']),mid)<total['p']:lo=mid
                    else:hi=mid
                lam=(lo+hi)/2;lo,hi=.3,.7
                for _ in range(45):
                    s=(lo+hi)/2;mh,ma=lam*s,lam*(1-s)
                    pw=skellam.sf(0,mh,ma)+.5*skellam.pmf(0,mh,ma)
                    if pw<ml['p']:lo=s
                    else:hi=s
                mh,ma=lam*(lo+hi)/2,lam*(1-(lo+hi)/2)
                if side=='away':mh,ma=ma,mh
                p=float(skellam.sf(math.floor(-k),mh,ma))
            y=int(margin+k>0)
        try:ask=kalshi_ask(r)
        except (TypeError,ValueError):ask=None
        rows.append(dict(event_id=e['event_id'],date=day(e['start_utc']),type=lg+':alt_'+market.lower(),league=lg,player=market+':'+side,team=e[side+'_abbr'] if side in ('home','away') else None,p=p,y=y,ask=ask,line=k,side=side,fetched_at=r['fetched_at'],main=main,source='C1 fixed distribution reconstruction; not served forecast'))
    return rows,dict(excluded)

def floors(events,lines):
    rows=[]
    for r in json.loads((ROOT/'research/loop_runs/build_2026-10-29/B1_predictions.json').read_text()):
        if r['date']>=CUTOFF or r.get('current_live') is None:continue
        e=events.get(r['event_id'])
        if not e:continue
        main=lines.main(r['event_id'],'SPREAD',r['fetched_at'])
        rows.append(dict(event_id=r['event_id'],date=r['date'],player=r['player'],type='nba:floor_'+r['market'],league='nba',team=None,p=(r['current_live']+r['book'])/2,y=r['y'],ask=r['yes_ask'],ticker=r['ticker'],market=r['market'],floor=r['floor'],spread=main['line'] if main else None,source='current B1 50/50 retrospective diagnostic'))
    # Reconstruct prior-only expected minutes with the existing NBA feature function.
    from models import nba
    rt=nba.Runtime()
    for d in sorted({r['date'] for r in rows}):
        prior=[x for h in rt.by.values() for x in h if x['date']<d]
        mins=sum(x['minutes'] for x in prior)
        rates={st:sum(x[st] for x in prior)/mins for st in rt.coef['r']} if mins else rt.league
        feats={name:nba.feats([x for x in rt.by.get(norm_name(name),[]) if x['date']<d],rates) for name in {r['player'] for r in rows if r['date']==d}}
        for r in rows:
            if r['date']==d:r['emin']=feats[r['player']]['emin'] if feats[r['player']] else None
    return rows

def select(rows,rule='baseline',field='p',limit=20,cap=3):
    picked=[]; seen=set();games=Counter();teams=Counter()
    for r in sorted(rows,key=lambda r:(-r.get(field,r['p']),r.get('ticker',''),r['event_id'],r['player'])):
        identity=(r['league'],r['event_id'],r['player'].split(':')[0]) if ':alt_' in r['type'] else (r['league'],r['player'])
        if identity in seen or games[r['event_id']]>=cap:continue
        if rule=='min85' and r['p']<.85:continue
        if rule=='defense' and r.get('prior_position')!='D':continue
        if rule=='low_toi' and not(r.get('prior_toi') is not None and r['prior_toi']<16):continue
        if rule=='team2' and (not r.get('team') or teams[(r['event_id'],r['team'])]>=2):continue
        if rule=='exclude_bad_type' and r.get('prior_residual',0)<-.03:continue
        picked.append(r);seen.add(identity);games[r['event_id']]+=1;teams[(r['event_id'],r.get('team'))]+=1
        if len(picked)>=limit:break
    return picked

def selection_ci(a,b):
    games=sorted({r['event_id'] for r in a+b})
    if not a or not b or len(games)<2:return None
    def counts(rr):return np.array([[sum(r['y'] for r in rr if r['event_id']==g),sum(r['event_id']==g for r in rr)] for g in games],float)
    aa,bb=counts(a),counts(b);ix=np.random.default_rng(SEED).integers(len(games),size=(4000,len(games)))
    aa=aa[ix].sum(1);bb=bb[ix].sum(1);valid=(aa[:,1]>0)&(bb[:,1]>0)
    return np.quantile(bb[valid,0]/bb[valid,1]-aa[valid,0]/aa[valid,1],[.025,.975]).tolist()

def selections(rows):
    results={}
    for d in sorted({r['date'] for r in rows}):
        for t in {r['type'] for r in rows if r['date']==d}:
            tr=[r for r in rows if r['date']<d and r['type']==t]
            for r in rows:
                if r['date']==d and r['type']==t:r['prior_residual']=mean(x['y']-x['p'] for x in tr) if tr else 0.
    dates=sorted({r['date'] for r in rows})
    for rule,field,cap in [('baseline','p',3),('shrink','q',3),('cap1','p',1),('cap2','p',2),('team2','p',3),('min85','p',3),('exclude_bad_type','p',3),('defense','p',3),('low_toi','p',3)]:
        aa=[];bb=[];perdate=[]
        for d in dates:
            rr=[r for r in rows if r['date']==d];a=select(rr);b=select(rr,rule,field,cap=cap)
            aa+=a;bb+=b
            perdate.append(dict(date=d,incumbent_n=len(a),candidate_n=len(b),incumbent_hit=mean(r['y'] for r in a) if a else None,candidate_hit=mean(r['y'] for r in b) if b else None))
        results[rule]=dict(incumbent=score(aa),candidate=score(bb),hit_gain=(mean(r['y'] for r in bb)-mean(r['y'] for r in aa)) if aa and bb else None,hit_gain_ci95=selection_ci(aa,bb),by_date=perdate,strict_live_replay=False)
    return results

def combos(rows,min_model=.85):
    simulations=[]
    for d in sorted({r['date'] for r in rows}):
        rr=[r for r in rows if r['date']==d and r.get('ask') is not None and .8<=r['ask']<=.97 and r['p']>=min_model]
        for cap in (1,2,3):
            pool=select(rr,limit=20,cap=cap)
            for n in (2,3,4,5,10,20):
                if len(pool)<n:continue
                legs=pool[:n];product=math.prod(r['p'] for r in legs);q=math.prod(r.get('q',r['p']) for r in legs);ask=math.prod(r['ask'] for r in legs);fill=max(.0005,ask*2.460746537486523);y=math.prod(r['y'] for r in legs)
                simulations.append(dict(date=d,cap=cap,n=n,games=len({r['event_id'] for r in legs}),joint_product=product,joint_shrunk_product=q,joint_calibrated=None,all_hit=y,ask_product=ask,assumed_fill=fill,feasible=fill<=1,multiplier=1/fill,realized_gross_return=y/fill,event_ids=sorted({r['event_id'] for r in legs})))
    summaries=[]
    for cap in (1,2,3):
        for n in (2,3,4,5,10,20):
            rr=[r for r in simulations if r['cap']==cap and r['n']==n]
            if not rr:continue
            p=np.array([r['joint_product'] for r in rr]);q=np.array([r['joint_shrunk_product'] for r in rr]);y=np.array([r['all_hit'] for r in rr]);g=[r['date'] for r in rr]
            a,b=loss(p,y),loss(q,y)
            summaries.append(dict(cap=cap,n=n,slates=len(rr),feasible_slates=sum(r['feasible'] for r in rr),realized_hit=float(y.mean()),realized_hit_ci95_connected_slate=ci(y,g),mean_product=float(p.mean()),mean_shrunk_product=float(q.mean()),gain={k:dict(mean=float((a[k]-b[k]).mean()),ci95_connected_slate=ci(a[k]-b[k],g)) for k in a}))
    chosen=[]
    for d in sorted({r['date'] for r in simulations}):
        prior=[r for r in simulations if r['date']<d and r['cap']==3 and r['feasible']]
        eligible=[]
        for n in (2,3,4,5,10,20):
            tr=[r for r in prior if r['n']==n]
            if len(tr)>=2:eligible.append((mean(r['realized_gross_return'] for r in tr),mean(r['all_hit'] for r in tr),-n,n))
        if eligible:
            n=max(eligible)[-1];chosen += [dict(r,selected_by_prior_dates=True) for r in simulations if r['date']==d and r['n']==n and r['cap']==3 and r['feasible']]
    return dict(simulations=simulations,by_size=summaries,prior_chosen_size=chosen,validated_joint_calibration=False,strict_live_replay=False)

def real_combos():
    ledger={r['ticker']:r for r in (json.loads(line) for line in (ROOT/'data/iteration/soft_leg_ledger.jsonl').read_text().splitlines() if line.strip()) if r.get('date','9999')<CUTOFF and r.get('result') in ('win','loss')}
    records=[]
    for path in sorted((ROOT/'data/real_bets').glob('*_legs.json')):
        if '2026-10-29' in path.name:continue
        d=json.loads(path.read_text());legs=d.get('legs',[]) if isinstance(d,dict) else d
        if not legs:continue
        graded=[];models=[];live=False
        for leg in legs:
            ticker=leg.get('ticker') or leg.get('kalshi_ticker')
            r=ledger.get(ticker)
            if r:graded.append(r['result']=='win')
            p=next((leg[k] for k in ('model','hit_prob','est','p') if leg.get(k) is not None),None)
            if isinstance(p,(int,float)) and 0<=p<=1:models.append(p)
            live=live or bool(leg.get('in_game') or leg.get('placed_in_game'))
        records.append(dict(file=str(path.relative_to(ROOT)),legs=len(legs),graded=len(graded),locked_misses=sum(not y for y in graded),all_hit=0 if any(not y for y in graded) else (1 if len(graded)==len(legs) else None),saved_model_product=math.prod(models) if len(models)==len(legs) else None,in_game=live or (isinstance(d,dict) and bool(d.get('in_game')))))
    return dict(records=records,ledger_graded_contracts=len(ledger),note='Read-only historical record inspection. Ledger missing grades remain unknown; saved model/product not current B1 and never fit or pooled into OOS scores.')

def main():
    c=ro('master'); events={r['event_id']:dict(r) for r in c.execute("SELECT * FROM events WHERE league IN ('nba','nhl','nfl') AND completed=1") if day(r['start_utc'])<CUTOFF}
    boxes,history=load_boxes();lines=Lines(c,events)
    latest_goals={}
    for q in c.execute("SELECT * FROM quotes WHERE book='Kalshi' AND market='PROP:player_goals' AND line=.5 AND selection='under'"):
        e=events.get(q['event_id'])
        if not e or dt(q['fetched_at'])>=dt(e['start_utc']):continue
        key=(q['event_id'],norm_name(q['player'] or ''))
        if key not in latest_goals or dt(q['fetched_at'])>dt(latest_goals[key]['fetched_at']):latest_goals[key]=dict(q)
    goal_asks={k:kalshi_ask(r) for k,r in latest_goals.items() if r['price']}
    g,ga=goals(events,lines,history,goal_asks); a,ae=alt_lines(c,events,lines);f=floors(events,lines)
    panels={'no_goal':g,'alt_game_lines':a,'current_B1_floors_retrospective':f}
    result=dict(promotion=False,protocol='F2_PREREG.md',cutoff_exclusive=CUTOFF,bootstrap_draws=4000,seed=SEED,source_audit=dict(events=len(events),final_cached_boxes=len(boxes),goal_exclusions=ga,alt_exclusions=ae),panels={},cohorts={})
    all_rows=[]
    for name,rows in panels.items():
        fits=shrink(rows)
        result['panels'][name]=dict(metrics=report(rows),fits=fits,selection=selections(rows),combos=combos(rows))
        if name in ('no_goal','alt_game_lines'):result['panels'][name]['combos_incumbent_min75']=combos(rows,min_model=.75)
        all_rows += [dict(r,panel=name) for r in rows]
    for name,predicate in {'model85':lambda r:r['p']>=.85,'defense':lambda r:r.get('prior_position')=='D','low_toi':lambda r:r.get('prior_toi') is not None and r['prior_toi']<16,'underdog':lambda r:r.get('teamprob') is not None and r['teamprob']<.5,'two_way_only':lambda r:r.get('paired_books',0)>=2}.items():
        rr=[r for r in g if predicate(r)]
        if name=='two_way_only':rr=[dict(r,q=r['two_way']) for r in rr]
        result['cohorts']['no_goal:'+name]=score(rr)
    for tag,pred in {'soft85':lambda r:r['p']>=.85 and r.get('ask') is not None and .8<=r['ask']<=.97,'numeric_live90':lambda r:r['p']>=.9 and r.get('ask') is not None and .8<=r['ask']<=.97 and r['p']>=r['ask']}.items():
        rr=[r for r in f if pred(r)]
        result['cohorts']['floor:'+tag]=report(rr)
        for risk,check in {'spread8':lambda r:r.get('spread') is not None and abs(r['spread'])>=8,'emin28':lambda r:r.get('emin') is not None and r['emin']<28,'emin30':lambda r:r.get('emin') is not None and r['emin']<30}.items():
            result['cohorts']['floor:'+tag+':'+risk]=score([r for r in rr if check(r)])
    for name,pred in {'spread8':lambda r:r.get('spread') is not None and abs(r['spread'])>=8,'spread10.5':lambda r:r.get('spread') is not None and abs(r['spread'])>=10.5,'emin28':lambda r:r.get('emin') is not None and r['emin']<28,'emin30':lambda r:r.get('emin') is not None and r['emin']<30}.items():
        result['cohorts']['floor:'+name]=score([r for r in f if pred(r)])
        result['cohorts']['floor:not_'+name]=score([r for r in f if not pred(r)])
    result['real_combo_audit']=real_combos()
    (OUT/'F2_results.json').write_text(json.dumps(result,indent=2))
    (OUT/'F2_predictions.json').write_text(json.dumps(all_rows,indent=1))
    c.close()
    for name,p in result['panels'].items():print(name,json.dumps(p['metrics']['affected']),flush=True)
    print('cohorts',json.dumps(result['cohorts']),flush=True)

if __name__=='__main__':main()
