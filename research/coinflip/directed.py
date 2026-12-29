"""Post-primary diagnostics: directional star-news lag and exact sharp disagreement.

These tests were added after inspecting primary results, so all discoveries
remain exploratory. FDR includes both directed cells and all 15 primary cells.
"""
from bisect import bisect_right
from collections import defaultdict
import gzip
import json

from common import ROOT,HERE,epoch,day,load,ro,save,fdr,stamp
from analyze import context,norm,summary


def implied(price):
    if price is None or abs(price)<100:return None
    return 100/(100+price) if price>0 else -price/(100-price)


def run():
    c,fs,ns,previous=context();settlements=load(HERE/'settlements.json.gz')['markets']
    # Exact two-sided Pinnacle captures only. No interpolation to missing rungs.
    s=ro(ROOT/'data/snapshots.db');pairs=defaultdict(dict)
    for x in s.execute("SELECT event_id,market,player,line,selection,price,fetched_at FROM line_snapshot WHERE source='Pinnacle'"):
        r=dict(x);t=epoch(r['fetched_at'])
        if r['selection'] not in ('over','under') or t is None:continue
        key=(str(r['event_id']),r['market'],norm(r['player']),r['line'],t)
        pairs[key][r['selection']]=implied(r['price'])
    s.close();reference=defaultdict(list)
    for key,pp in pairs.items():
        if pp.get('over') is None or pp.get('under') is None:continue
        reference[key[:-1]].append((key[-1],pp['over']/(pp['over']+pp['under'])))
    for key in reference:reference[key].sort()
    entries={};ref_count=0
    from analyze import settlement
    with gzip.open(HERE/'quotes.jsonl.gz','rt') as f:
        for line in f:
            r=json.loads(line);t=epoch(r['fetched_at']);d=day(r['start_utc'])
            if d is None or d<'2026-10-29' or d>'2026-11-04':continue
            key=(str(r['event_id']),r['market'],norm(r['player']),r['line'])
            refs=reference.get(key,[]);i=bisect_right(refs,(t,2.))-1
            if i<0 or not 0<=t-refs[i][0]<=300:continue
            ref_count+=1
            if refs[i][1]<.85:continue
            selected=dict(r,game=str(r['event_id']),date=d,reference_p=refs[i][1],model_p=None,
                          reference_age_seconds=t-refs[i][0],y=settlement(settlements.get(r['ticker'],{})))
            entries.setdefault(('sharp_exact_ge85',r['ticker']),selected)
    # Direction matters: only the opponent's ML/spread after the star is out.
    histories=defaultdict(list)
    master=ro(ROOT/'data/master.db')
    # Read out-of-band observations too: a move out and back is not "unmoved".
    for row in master.execute('''SELECT id,event_id,league,market,selection,line,ask,fetched_at
          FROM quotes WHERE book='Kalshi' AND market IN ('ML','SPREAD') AND ask IS NOT NULL'''):
        r=dict(row)
        if r['selection'] not in ('home','away'):continue
        key=(str(r['event_id']),r['market'],r['selection'],r['line'])
        histories[key].append(r)
    master.close()
    for key,history in histories.items():
        history.sort(key=lambda r:r['fetched_at']);eid=key[0];e=c['events'].get(eid,{})
        d=day(e.get('start_utc'))
        if d is None or d<'2026-10-29' or d>'2026-11-04':continue
        opposite=e.get('away' if key[2]=='home' else 'home')
        star_news=[n for n in ns.get(eid,[]) if n['id'] in c['_star_news'] and
                   n['kind']=='injury_status' and n['new_status']=='out' and norm(n['team'])==norm(opposite)]
        for n in star_news:
            news_time=epoch(n['first_seen_at'])
            before=[r for r in history if epoch(r['fetched_at'])<news_time]
            if not before or news_time-epoch(before[-1]['fetched_at'])>3600:continue
            baseline=before[-1]['ask']
            for r in history:
                delta=epoch(r['fetched_at'])-news_time
                if delta<0:continue
                if delta>3600 or r['ask']!=baseline:break
                if not .35<=r['ask']<=.65:continue
                h,a=e.get('home_score'),e.get('away_score');y=None
                if e.get('completed') and h is not None and a is not None:
                    v=(h-a)*(1 if r['selection']=='home' else -1)+(float(r['line'] or 0) if r['market']=='SPREAD' else 0)
                    if v!=0:y=int(v>0)
                ticker='master:'+':'.join(map(str,key))
                entries.setdefault(('star_out_opponent_unmoved',ticker),dict(r,ticker=ticker,game=eid,date=d,
                    yes_ask=r['ask'],model_p=None,y=y,news_id=n['id'],native_ticker=False))
                break
    tests=[]
    for tag in ['sharp_exact_ge85','star_out_opponent_unmoved']:
        rows=[r for (t,k),r in entries.items() if t==tag]
        tests.append(dict(trigger=tag,**summary(rows,7)))
    primary=[r for r in load(HERE/'results.json')['native_results'] if r['split']=='holdout']
    q=fdr([r['p85'] for r in primary+tests],True)
    for r,v in zip(tests,q[len(primary):]):r['expanded_by_q85']=v
    out=dict(generated_at=stamp(),exploratory_after_primary=True,certification_changed=False,
        exact_sharp_timestamp_pairs=len(pairs),native_quotes_with_exact_recent_sharp_pair=ref_count,
        expanded_fdr_family_size=len(primary)+len(tests),tests=tests,
        limitation='Sharp probability is a proportional no-vig book reference, not our calibrated model. Star-news master quotes omit native identity/depth; broad event news is not proof of causal impact.',
        entries=[dict(r,trigger=t) for (t,k),r in entries.items()])
    save(HERE/'directed_diagnostics.json',out)
    print(json.dumps(dict(reference_matched=ref_count,tests=[{k:r[k] for k in ['trigger','selected','settled_binary','wins']} for r in tests])))


if __name__=='__main__':run()
