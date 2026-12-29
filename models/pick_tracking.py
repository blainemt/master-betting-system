"""Offline settlement diagnostics. Forecast fields are never rewritten."""
import json
import math
import os
import random
import sqlite3
from pathlib import Path
from datetime import datetime, timezone


def probability(price):
    if price is None or price == 0: return None
    return 100/(price+100) if price>0 else -price/(100-price)


def close_for(row, quotes):
    """Last paired capture per book; never pair different capture timestamps."""
    valid=[q for q in quotes if q['event_id']==row['event_id'] and q['market']==row['market'] and (q.get('player') or '')==(row.get('player') or '') and q['fetched_at']<row['start_utc'] and q.get('price') is not None]
    books={}
    for q in sorted(valid,key=lambda q:q['fetched_at'],reverse=True):
        if q.get('book',q.get('source')) in ('Dabble','PrizePicks','Underdog','DK Pick6','Kalshi'): continue
        books.setdefault(q.get('book',q.get('source')),q['fetched_at'])
    probs=[];lines=[];times=[];ambiguous=False
    for book,stamp in books.items():
        capture=[q for q in valid if q.get('book',q.get('source'))==book and q['fetched_at']==stamp]
        selected=[q for q in capture if q['selection']==row['selection']]
        distinct={q.get('line') for q in selected}
        if len(distinct)>1: ambiguous=True
        for q in selected:
            opposite=next((v for v in capture if v['selection']!=row['selection'] and v.get('line')==(-q['line'] if row['market']=='SPREAD' and q['line'] is not None else q.get('line'))),None)
            if opposite is None: continue
            if q.get('line')==row.get('line'):
                p=probability(q['price']);other=probability(opposite['price'])
                if p is not None and other is not None:probs.append(p/(p+other));times.append(stamp)
            if q.get('line') is not None: lines.append(q['line'])
    nv=sum(probs)/len(probs) if probs else None
    line=sum(lines)/len(lines) if lines and not ambiguous else None
    direction=-1 if row['selection']=='under' or row['market']=='SPREAD' else 1
    # Spread benefit = entry handicap minus closing handicap.
    line_clv=(line-row['line'])*direction if line is not None and row.get('line') is not None else None
    entry=float(row['market_nv']) if row.get('market_nv') is not None else None
    return dict(close_status='captured' if nv is not None or line is not None else 'no close captured',close_nv=nv,close_line=line,line_clv=line_clv,prob_clv=nv-entry if nv is not None and entry is not None else None,close_at=max(times) if times else None)


def latest_captures(quotes, start):
    """Retain every line in each book's last priced pregame capture."""
    latest={};captures={}
    for q in quotes:
        book=q.get('book',q.get('source'));stamp=q['fetched_at']
        if stamp>=start or q.get('price') is None or book in ('Dabble','PrizePicks','Underdog','DK Pick6','Kalshi'):
            continue
        if book not in latest or stamp>latest[book]:
            latest[book]=stamp;captures[book]=[q]
        elif stamp==latest[book]:captures[book].append(q)
    return [q for capture in captures.values() for q in capture]


def summary(rows):
    settled=[r for r in rows if r.get('result') in ('win','loss','push','void')]
    binary=[r for r in settled if r['result'] in ('win','loss')]
    priced=[r for r in settled if r.get('profit') is not None]
    clusters={}
    for r in priced:clusters.setdefault(r['event_id'],[]).append(r['profit'])
    rng=random.Random(7);keys=list(clusters);boot=[]
    # Cluster sums/counts preserve the bootstrap while avoiding materializing
    # every leg 500 times for every scorecard group.
    totals={k:(sum(v),len(v)) for k,v in clusters.items()}
    for _ in range(500 if keys else 0):
        sample=[totals[k] for k in rng.choices(keys,k=len(keys))]
        boot.append(sum(v for v,n in sample)/sum(n for v,n in sample))
    boot.sort()
    def mean(xs):return sum(xs)/len(xs) if xs else None
    clvs=[r['prob_clv'] for r in rows if r.get('prob_clv') is not None]
    out=dict(n=len(rows),settled_n=len(settled),games=len({r['event_id'] for r in rows}),hit_rate=mean([int(r['result']=='win') for r in binary]),roi=mean([r['profit'] for r in priced]),roi_ci=[boot[int(len(boot)*.025)],boot[min(len(boot)-1,int(len(boot)*.975))]] if boot else None,mean_clv=mean(clvs),clv_positive_rate=mean([int(v>0) for v in clvs]),mean_line_clv=mean([r['line_clv'] for r in rows if r.get('line_clv') is not None]),no_close_captured=sum(r.get('close_status')=='no close captured' for r in rows),unresolved=sum(r.get('grading_status')=='unresolved outcome / box score' for r in rows))
    for label,key in [('model','model_prob'),('blend','blended_prob'),('market','market_nv')]:
        pairs=[(max(1e-9,min(1-1e-9,float(r[key]))),int(r['result']=='win')) for r in binary if r.get(key) is not None]
        out[label]=dict(n=len(pairs),brier=mean([(p-y)**2 for p,y in pairs]),log_loss=mean([-y*math.log(p)-(1-y)*math.log(1-p) for p,y in pairs]),calibration=[dict(bucket=i,n=len(b),predicted=mean([p for p,y in b]),actual=mean([y for p,y in b])) for i in range(10) if (b:=[(p,y) for p,y in pairs if i/10<=p<(i+1)/10])])
    out['demote_candidate']=len(binary)>=100 and (out['roi'] is not None and out['roi']<0) and (out['mean_clv'] is not None and out['mean_clv']<0)
    return out


PAPER_ANGLES = ('paper:nhl_sog_early', 'paper:nfl_resid', 'paper:nhl_sog_b2b_under', 'paper:news_lag', 'paper:news_opp', 'paper:kalshi_alt', 'paper:kalshi_alt_parlay', 'paper:pinnacle_vs_dabble', 'paper:nfl_alt_dist')


def paper_review(rows):
    """Preregistered gates over existing settlement fields; never promote."""
    unique={}
    for r in sorted(rows,key=lambda r:(r.get('shown_at',''),r.get('id',0))):
        if r.get('shown_at','')[:10]<'2026-10-21':continue
        unique.setdefault((r['event_id'],r.get('player'),r.get('market'),r.get('selection'),r.get('leg_key') if ('paper:kalshi_alt' in str(r.get('flags')) or 'paper:nfl_alt_dist' in str(r.get('flags'))) else (r.get('leg_key'),r.get('venue')) if 'paper:gap_scan' in str(r.get('flags')) else r.get('venue') if 'paper:news_lag' in str(r.get('flags')) else None),r)
    rows=list(unique.values())
    integrity_rows=list(rows)
    reviewed=sorted((r for r in rows if r.get('result') in ('win','loss','push')),key=lambda r:(r.get('graded_at') or '',r.get('id',0)))
    if len(reviewed)>=200:
        cutoff=reviewed[199].get('graded_at')
        rows=[r for r in rows if not cutoff or (r.get('graded_at') or '9999')<=cutoff]
    settled=[r for r in rows if r.get('result') in ('win','loss','push')]
    clv=[];ties=0
    for r in rows:
        v=r.get('line_clv')
        if v is None or abs(v)<1e-9:v=r.get('prob_clv')
        if v is None:continue
        if abs(v)<1e-9:ties+=1;continue
        clv.append(dict(r,clv_win=int(v>0)))
    def interval(rs,key):
        groups={}
        for r in rs:
            if r.get(key) is not None:groups.setdefault(r['event_id'],[]).append(r[key])
        if len(groups)<10:return None
        rng=random.Random(871);values=list(groups.values());boot=[]
        for _ in range(3000):
            sample=[v for g in rng.choices(values,k=len(values)) for v in g]
            boot.append(sum(sample)/len(sample))
        boot.sort();return [boot[74],boot[2924]]
    ci=interval(clv,'clv_win');nclv=len(clv)
    if nclv:
        z=1.95996398454;rate=sum(r['clv_win'] for r in clv)/nclv;d=1+z*z/nclv
        mid=(rate+z*z/(2*nclv))/d;half=z*math.sqrt(rate*(1-rate)/nclv+z*z/(4*nclv*nclv))/d
        if ci:ci=[min(ci[0],mid-half),max(ci[1],mid+half)]
    roi=interval(settled,'profit')
    if len({r.get('profit') for r in settled if r.get('profit') is not None})<2:roi=None
    n=len(settled)
    faults=sorted({f for r in integrity_rows for f in json.loads(r.get('flags') or '[]') if f in ('paper:stop:time_leakage','paper:stop:artifact_corruption','paper:stop:source_identity')})
    go=n>=200 and ci is not None and ci[0]>.5 and roi is not None and roi[0]>0 and not faults
    early_stop=nclv>=100 and any(any(t in str(r.get('flags')) for t in ('paper:news_lag','paper:kalshi_alt')) for r in rows) and ci is not None and ci[1]<.5
    failure=early_stop or n>=200 and ((ci is not None and ci[1]<.5) or (roi is not None and roi[1]<0))
    return dict(n=n,remaining=max(0,200-n),clv_n=nclv,clv_win_rate=sum(r['clv_win'] for r in clv)/nclv if nclv else None,clv_ci95=ci,roi_ci95=roi,clv_ties=ties,missing_clv=len(rows)-nclv-ties,go=go,pause_new_entries=n>=200 or bool(faults) or early_stop,status='stop: integrity failure' if faults else 'GO criteria met; paused for review' if go else 'stop: clear failure' if failure else 'paused: inconclusive; new preregistration required' if n>=200 else 'paper: collecting evidence',stop_reasons=faults,automatic_promotion=False)


def write_settlements(a,settlements,chunk=2000,attempts=8):
    import time
    for i in range(0,len(settlements),chunk):
        part=settlements[i:i+chunk]
        for k in range(attempts):
            try:
                with a.db() as c:
                    c.execute('PRAGMA busy_timeout=60000')
                    c.executemany('INSERT OR REPLACE INTO pick_settlement VALUES(?,?)',part)
                break
            except sqlite3.OperationalError as ex:
                if 'locked' not in str(ex) or k==attempts-1: raise
                time.sleep(2*(k+1))


def compact_tracking_quotes(rows, sources):
    """Stream only last captures; retain full history for news or changing start times."""
    from models.harness import norm_name
    starts={};full=set();news_keys=set()
    for r in rows:
        key=(r['event_id'],r['market'],r.get('player') or '')
        starts.setdefault(key,set()).add(r.get('start_utc') or r.get('event_start'))
        flags=json.loads(r.get('flags') or '[]')
        if 'paper:news_opp' in flags:
            news_keys.add((r['event_id'],r['market'].removeprefix('PROP:'),norm_name(r.get('player') or '')))
        if any(tag in flags for tag in ('paper:news_lag','paper:news_opp')):
            full.add(key)
    full.update(k for k,v in starts.items() if len(v)!=1 or None in v)
    latest={};captures={};history=[]
    for source in sources:
        for raw in source:
            q=dict(raw);key=(q['event_id'],q['market'],q.get('player') or '')
            if news_keys and (q['event_id'],q['market'].removeprefix('PROP:'),norm_name(q.get('player') or '')) in news_keys:
                history.append(q);continue
            if key not in starts:continue
            if key in full:
                history.append(q);continue
            book=q.get('book',q.get('source'));stamp=q['fetched_at']
            if stamp>=next(iter(starts[key])) or q.get('price') is None or book in ('Dabble','PrizePicks','Underdog','DK Pick6','Kalshi'):continue
            group=(key,book)
            if group not in latest or stamp>latest[group]:
                latest[group]=stamp;captures[group]=[q]
            elif stamp==latest[group]:captures[group].append(q)
    return history+[q for group in captures.values() for q in group]


def update(a,output_dir=None):
    root=Path(os.environ.get('MB_DATA_DIR',Path(__file__).resolve().parents[1]/'data'))
    dest=Path(output_dir or os.environ.get('MB_ITERATION_DIR',root/'iteration'));dest.mkdir(parents=True,exist_ok=True)
    with a.db() as c:
        c.execute('CREATE TABLE IF NOT EXISTS pick_settlement(pick_id INTEGER PRIMARY KEY,payload TEXT NOT NULL)')
        # Captured book payloads exceed 1.8 GB and are unused by settlement.
        # Loading every payload made the Nov 4 operator run hit the OOM killer.
        columns=[r[1] for r in c.execute('PRAGMA table_info(pick_log)') if r[1] != 'book_prices_json']
        select=','.join('p."'+col+'"' for col in columns)
        rows=[dict(r) for r in c.execute(f'SELECT {select},e.start_utc AS event_start FROM pick_log p LEFT JOIN events e USING(event_id)')]
        rows=[r for r in rows if 'placed_in_game' not in json.loads(r.get('flags') or '[]')]  # live legs are not pregame forecasts
        snapshot=Path(os.environ.get('MB_SNAPSHOT_DB',root/'snapshots.db'))
        # Consume SQLite cursors without materializing millions of historical quote dicts.
        if snapshot.exists():
            with sqlite3.connect('file:'+str(snapshot)+'?mode=ro',uri=True,timeout=60) as sc:
                sc.row_factory=sqlite3.Row
                quotes=compact_tracking_quotes(rows,[c.execute('SELECT * FROM quotes WHERE pregame=1'),sc.execute('SELECT * FROM line_snapshot')])
        else:
            quotes=compact_tracking_quotes(rows,[c.execute('SELECT * FROM quotes WHERE pregame=1')])
    now=datetime.now(timezone.utc).isoformat()
    gap_cache={};settlements=[];close_cache={};capture_cache={}
    # Bucket quotes by (event, market, player) once: close_for filters on exactly that key, and the
    # former full scan per pick (46k picks x millions of quotes) made the daily run take hours.
    by_key={}
    for q in quotes: by_key.setdefault((q['event_id'],q['market'],q.get('player') or ''),[]).append(q)
    for r in rows:
        r['start_utc']=r.get('start_utc') or r['event_start']
        bucket=by_key.get((r['event_id'],r['market'],r.get('player') or ''),[])
        close_key=(r['event_id'],r['market'],r.get('player'),r['start_utc'],r.get('line'),r['selection'])
        if r['start_utc'] and r['start_utc']<now:
            if close_key not in close_cache:
                capture_key=(r['event_id'],r['market'],r.get('player'),r['start_utc'])
                if capture_key not in capture_cache:
                    capture_cache[capture_key]=latest_captures(bucket,r['start_utc'])
                close_cache[close_key]=close_for(dict(r,market_nv=None),capture_cache[capture_key])
            details=dict(close_cache[close_key])
            entry=r.get('market_nv')
            details['prob_clv']=details['close_nv']-entry if details.get('close_nv') is not None and entry is not None else None
        else:
            details=dict(close_status='pending commence')
        if 'paper:news_lag' in json.loads(r.get('flags') or '[]') and r['start_utc'] and r['start_utc']<now:
            own=[q for q in bucket if q.get('book',q.get('source'))==r['venue']]
            target=close_for(r,own)
            refs=[q for q in bucket if q.get('book',q.get('source')) not in (r['venue'],'Dabble','Underdog','PrizePicks','DK Pick6','Kalshi','DraftKings')]
            pin=[q for q in refs if q.get('book',q.get('source'))=='Pinnacle']
            benchmark=close_for(r,pin) if pin else close_for(r,refs) if len({q.get('book',q.get('source')) for q in refs if q['event_id']==r['event_id'] and q['market']==r['market'] and (q.get('player') or '')==(r.get('player') or '')})>=2 else dict(close_status='no close captured')
            details.update(target)
            details['target_close']=target
            details['reference_close']=benchmark
            details['reference_source']='Pinnacle' if pin else 'consensus'
        if any(tag in json.loads(r.get('flags') or '[]') for tag in ('paper:kalshi_alt','paper:kalshi_alt_parlay','paper:nfl_alt_dist')) and r['start_utc'] and r['start_utc']<now:
            from recorder.kalshi_alt_review import close_for as alt_close
            details.update(alt_close(r, snapshot))
        gap_row='paper:gap_scan' in json.loads(r.get('flags') or '[]')
        if gap_row and r['start_utc'] and r['start_utc']<now:
            import gap_scan
            details.update(gap_scan.close_details(r,gap_cache))
        # DFS single-leg returns are undefined; ticket returns use the payout table.
        price=r.get('venue_price');res=r.get('result')
        details['profit']=0. if res in ('push','void') else -1. if res=='loss' and price and r['venue'] not in ('Dabble','PrizePicks','Underdog','DK Pick6') else ((1/r['venue_implied']-1) if r['venue']=='Kalshi' and r.get('venue_implied') else (price/100 if price>0 else 100/-price)) if res=='win' and price and r['venue'] not in ('Dabble','PrizePicks','Underdog','DK Pick6') else None
        if gap_row:
            import gap_scan
            details['profit']=gap_scan.profit(r)  # single-leg proxy at the frozen venue break-even
        if 'paper:news_opp' in json.loads(r.get('flags') or '[]') and r['start_utc'] and r['start_utc']<now:
            from engine.news_opp import settlement; details.update(settlement(r,quotes,snapshot))
        details['grading_status']='settled' if res else 'unresolved outcome / box score' if r['start_utc'] and r['start_utc']<now else 'pending commence'
        r.update(details)
        settlements.append((r['id'],json.dumps(details)))
    # One batched write: a commit per pick (~50k) held master.db's write lock thousands of times
    # and lost lock races with the scheduler ("database is locked", Oct 22 & Oct 28 2026).
    write_settlements(a,settlements)
    groups={}
    for label,key in [('angle','flags'),('market','market'),('sport','league'),('ranking','ranking_source'),('model_version','model_version')]:
        buckets={}
        for r in rows:
            values=json.loads(r.get(key) or '[]') if key=='flags' else [r.get(key) or 'legacy / unknown']
            for value in values:buckets.setdefault(str(value),[]).append(r)
        groups[label]={k:summary(v) for k,v in sorted(buckets.items())}
    for tag in PAPER_ANGLES:
        subset=[r for r in rows if tag in json.loads(r.get('flags') or '[]')]
        card=groups['angle'].setdefault(tag,summary(subset))
        card['paper_review']=paper_review(subset)
        if tag=='paper:news_opp':
            from engine.news_opp import review as news_opp_review; card['paper_review']=news_opp_review(subset)
        if tag=='paper:pinnacle_vs_dabble':
            from pinnacle_dabble_paper import review as pd_review
            extra=pd_review(subset);card['paper_review']['hit_review']=extra
            card['paper_review']['go']=bool(card['paper_review']['go'] and extra['hit_gate'])
    import gap_scan
    groups['angle'].setdefault('paper:gap_scan',{})['gap_review']=gap_scan.review(rows)
    with a.db() as c:tickets=[dict(t) for t in c.execute('SELECT * FROM ticket_log')]
    from recorder.kalshi_alt_review import scorecards
    for tag,review in scorecards(rows,tickets).items():
        card=groups['angle'].setdefault(tag,{})
        card['paper_review']=review
        card['n']=review['frozen_n']
        card['settled_n']=review['n']
        card['roi']=review['roi']
        card['roi_ci']=review['roi_ci95']
        card['hit_rate']=review['hit_rate']
    report=dict(at=now,overall=summary(rows),groups=groups,tickets=dict(n=len(tickets),graded=sum(t['result'] is not None for t in tickets),profit=sum(t['payout']-t['stake'] for t in tickets if t['payout'] is not None)),limitations=['DFS individual-leg ROI undefined; use ticket returns.','Legacy missing provenance is unknown; no hindsight forecast backfill.','CLV is last captured pregame quote, not an official close.'])
    for suffix,body in [('json',json.dumps(report,indent=2)),('md','# Frozen pick scorecard\n\n'+json.dumps(report['overall'],indent=2)+'\n\nTickets: '+json.dumps(report['tickets'])+'\n\n'+ '\n'.join(report['limitations'])+'\n\n'+ '\n'.join(f'### {kind} / {key}\n\n```json\n'+json.dumps(v,indent=2)+'\n```' for kind,g in groups.items() for key,v in g.items()))]:
        target=dest/('pick_scorecard.'+suffix);temp=target.with_suffix('.tmp');temp.write_text(body);temp.replace(target)
    return report
