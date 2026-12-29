#!/usr/bin/env python3
"""Select only prospective, same-response CBB total ladders; no network."""
import base64, collections, datetime as dt, gzip, hashlib, json, re
from decimal import Decimal as D, InvalidOperation
from pathlib import Path
P=Path(__file__).resolve().parent
SOURCE=P/'capture_v3_2026-12-01.json.gz'
def norm(x): return re.sub(r'[^a-z0-9]','',x.lower())
def ts(x): return dt.datetime.fromisoformat(x.replace('Z','+00:00'))
def best(b, side):
    try:
        levels=[(D(str(p)),D(str(n))) for p,n in b['orderbook_fp'][side+'_dollars']]
        levels=[(p,n) for p,n in levels if p.is_finite() and n.is_finite() and 0<p<1 and n>0]
        if not levels:return None
        p=max(p for p,n in levels);n=sum((n for q,n in levels if q==p),D(0))
        return (p,n) if n>=1 else None
    except (KeyError,TypeError,ValueError,InvalidOperation):return None
def main():
    src=json.load(gzip.open(SOURCE,'rt')); events=[]; schedule=[]; books={}; counts=collections.Counter()
    for idx,r in enumerate(src['receipts']):
        if 'raw_base64' not in r: continue
        raw=base64.b64decode(r['raw_base64'],validate=True)
        if hashlib.sha256(raw).hexdigest()!=r['sha256']: raise ValueError('receipt hash mismatch')
        j=json.loads(raw)
        if 'scoreboard?' in r['url']: schedule=j.get('events',[])
        elif '/events?' in r['url']: events.extend(j.get('events',[]))
        elif '/orderbooks?' in r['url']:
            if r['end_mono_ns']-r['start_mono_ns']>5_000_000_000: counts['slow_response']+=1;continue
            for b in j.get('orderbooks',[]):
                t=b.get('ticker')
                if t in books: raise ValueError('duplicate book')
                books[t]=(b,r,idx)
    games=[]
    for e in schedule:
        try:
            if e['status']['type']['state']!='pre':continue
            cs=e['competitions'][0]['competitors']
            if len(cs)!=2:continue
            aliases=[{norm(c['team'].get(k,'')) for k in ('location','shortDisplayName','displayName')}-{''} for c in cs]
            games.append((str(e['id']),e['date'],aliases))
        except (KeyError,TypeError,IndexError):counts['malformed_schedule']+=1
    candidates=[]
    for e in events:
        et=e.get('event_ticker','')
        if e.get('series_ticker')!='KXNCAAMBTOTAL' or not et.startswith('KXNCAAMBTOTAL-26DEC01'):continue
        m=re.fullmatch(r'(.+?) vs (.+?): Point Total',e.get('title',''))
        if not m:counts['bad_event_title']+=1;continue
        a,b=map(norm,m.groups());matches=[g for g in games if (a in g[2][0] and b in g[2][1]) or (b in g[2][0] and a in g[2][1])]
        if len(matches)!=1:counts['unmatched_or_ambiguous_event']+=1;continue
        gid,start,_=matches[0]; rows=[]
        for x in e.get('markets',[]):
            try:
                t=x['ticker']; strike=D(str(x['floor_strike'])); sub=x['yes_sub_title']; ma=re.fullmatch(r'Over (-?\d+(?:\.\d+)?) points',sub)
                valid=(x.get('event_ticker')==et and x.get('status') in ('active','open') and x.get('strike_type')=='greater' and x.get('cap_strike') is None and strike.is_finite() and strike%1==D('.5') and ma and D(ma.group(1))==strike and x.get('rules_primary') and x.get('rules_secondary'))
                if not valid:counts['invalid_semantics']+=1;continue
                if t not in books:counts['missing_book']+=1;continue
                book,r,idx=books[t]
                if (ts(start)-ts(r['end_utc'])).total_seconds()<3600:counts['late_book']+=1;continue
                yes,no=best(book,'yes'),best(book,'no')
                if not yes or not no:counts['missing_size']+=1;continue
                if yes[0]+no[0]>1:counts['crossed_book']+=1;continue
                rows.append(dict(ticker=t,strike=str(strike),subtitle=sub,game=gid,event=et,start=start,rules_primary=x['rules_primary'],rules_secondary=x['rules_secondary'],yes_bid=str(yes[0]),no_bid=str(no[0]),yes_size=str(yes[1]),no_size=str(no[1]),receipt=idx,book_end=r['end_utc'],book_sha256=r['sha256']))
            except (KeyError,ValueError,TypeError,InvalidOperation):counts['malformed_market']+=1
        rows.sort(key=lambda x:(D(x['strike']),x['ticker']))
        for i in range(0,len(rows)-1,2):
            lo,hi=rows[i:i+2]
            if D(lo['strike'])>=D(hi['strike']):counts['duplicate_strike_pair']+=1;continue
            if lo['receipt']!=hi['receipt']:counts['cross_response_pair']+=1;continue
            if (lo['rules_primary'].count(lo['strike'])!=1 or hi['rules_primary'].count(hi['strike'])!=1 or lo['rules_primary'].replace(lo['strike'],'<STRIKE>')!=hi['rules_primary'].replace(hi['strike'],'<STRIKE>') or lo['rules_secondary']!=hi['rules_secondary']):counts['rules_mismatch']+=1;continue
            a=D(1)-D(lo['no_bid']);b=D(1)-D(hi['yes_bid'])
            fee=lambda x:D('.07')*x*(1-x)
            lower=D(1)-a-b-fee(a)-fee(b)
            stress=None if a+D('.01')>D('.99') or b+D('.01')>D('.99') else D(1)-(a+D('.01'))-(b+D('.01'))-fee(a+D('.01'))-fee(b+D('.01'))
            rank=abs(D(lo['yes_bid'])+a-D(1))
            candidates.append(dict(game=gid,event=et,lower=lo,upper=hi,yes_ask=str(a),no_ask=str(b),bound=str(lower),stress=None if stress is None else str(stress),rank=str(rank)))
    group=collections.defaultdict(list)
    for x in candidates:group[x['game']].append(x)
    selected=[]
    for g,rs in group.items():selected.extend(sorted(rs,key=lambda x:(D(x['rank']),x['lower']['ticker']))[:2])
    selected.sort(key=lambda x:(x['game'],x['lower']['ticker']))
    counts.update({'candidate_pairs':len(candidates),'selected_pairs':len(selected),'selected_games':len(set(x['game'] for x in selected)),'positive_bound':sum(D(x['bound'])>0 for x in selected),'stress_available':sum(x['stress'] is not None for x in selected),'positive_stress':sum(x['stress'] is not None and D(x['stress'])>0 for x in selected)})
    bounds=[D(x['bound']) for x in selected]; stresses=[D(x['stress']) for x in selected if x['stress'] is not None]
    summary={'bound_min':str(min(bounds)) if bounds else None,'bound_mean':str(sum(bounds)/len(bounds)) if bounds else None,'bound_max':str(max(bounds)) if bounds else None,'stress_mean':str(sum(stresses)/len(stresses)) if stresses else None}
    out={'source_sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),'source_complete':src['complete'],'source_errors':src['errors'],'counts':dict(counts),'summary':summary,'rows':selected,'outcomes_accessed':False}
    dest=P/'frozen_cohort_v3_2026-12-01.json'
    with dest.open('x') as f:json.dump(out,f,sort_keys=True,indent=2);f.write('\n')
    print(json.dumps({'counts':dict(counts),'summary':summary,'source_errors':src['errors'],'sha256':hashlib.sha256(dest.read_bytes()).hexdigest()}))
if __name__=='__main__':main()
