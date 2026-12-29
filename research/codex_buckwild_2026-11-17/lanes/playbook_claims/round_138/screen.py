#!/usr/bin/env python3
"""Pre-settlement quote selection from immutable capture; never calls APIs."""
import base64,collections,datetime as dt,gzip,hashlib,json,math,re
from pathlib import Path
P=Path(__file__).resolve().parent
FILE=P/'capture_2026-12-01.json.gz'
def norm(s):return re.sub('[^a-z0-9]','',s.lower())
def parse(s):return dt.datetime.fromisoformat(s.replace('Z','+00:00'))
def best(book,side):
    try:
        lev=[(float(p),float(sz)) for p,sz in book['orderbook_fp'][side+'_dollars']]
        lev=[(p,sz) for p,sz in lev if math.isfinite(p) and math.isfinite(sz) and 0<p<1 and sz>0]
        if not lev:return None
        px=max(p for p,_ in lev);size=sum(sz for p,sz in lev if p==px)
        return (px,size) if size>=1 else None
    except (KeyError,TypeError,ValueError):return None

def main():
    source=json.load(gzip.open(FILE,'rt')); counts=collections.Counter();events=[];schedule=[];books={}
    for r in source['receipts']:
        if 'raw_base64' not in r:continue
        raw=base64.b64decode(r['raw_base64'],validate=True)
        if hashlib.sha256(raw).hexdigest()!=r['sha256']:raise ValueError('receipt hash mismatch')
        b=json.loads(raw)
        if 'scoreboard?' in r['url']:schedule=b.get('events',[])
        elif '/events?' in r['url']:events.extend(b.get('events',[]))
        elif '/orderbooks?' in r['url']:
            if (r['end_mono_ns']-r['start_mono_ns'])/1e9>5:counts['slow_book_responses']+=1;continue
            for x in b.get('orderbooks',[]):
                ticker=x.get('ticker')
                if ticker in books:raise ValueError('duplicate ticker book')
                books[ticker]=(x,r)
    games=[]
    for e in schedule:
        try:
            if e['status']['type']['state']!='pre':continue
            cs=e['competitions'][0]['competitors']
            if len(cs)!=2:continue
            aliases=[{norm(c['team'].get(k,'')) for k in ('location','shortDisplayName','displayName')} - {''} for c in cs]
            games.append({'id':str(e['id']),'start':e['date'],'aliases':aliases})
        except (KeyError,TypeError,IndexError):counts['malformed_schedule']+=1
    eligible=[]
    for ev in events:
        series=ev.get('series_ticker');et=ev.get('event_ticker','')
        if series not in ('KXNCAAMBSPREAD','KXNCAAMBTOTAL') or not et.startswith(series+'-26DEC01'):continue
        title=ev.get('title','');match=re.fullmatch(r'(.+?) vs (.+?): (?:Spread|Point Total)',title)
        if not match:counts['unparseable_event']+=1;continue
        a,b=map(norm,match.groups())
        matches=[g for g in games if (a in g['aliases'][0] and b in g['aliases'][1]) or (b in g['aliases'][0] and a in g['aliases'][1])]
        if len(matches)!=1:counts['unmatched_or_ambiguous_event']+=1;continue
        game=matches[0];counts['matched_events']+=1
        for m in ev.get('markets',[]):
            t=m.get('ticker','');strike=m.get('floor_strike');sub=m.get('yes_sub_title','')
            try: validstrike=math.isfinite(float(strike)) and abs(float(strike)%1-.5)<1e-7
            except (ValueError,TypeError):validstrike=False
            pat=r'.+ wins by over (-?\d+(?:\.\d+)?) points' if series.endswith('SPREAD') else r'Over (-?\d+(?:\.\d+)?) points'
            mm=re.fullmatch(pat,sub)
            if m.get('event_ticker')!=et or m.get('status') not in ('active','open') or m.get('strike_type')!='greater' or m.get('cap_strike') is not None or not validstrike or not mm or float(mm.group(1))!=float(strike) or not m.get('rules_primary') or not m.get('rules_secondary'):
                counts['invalid_market_semantics']+=1;continue
            if t not in books:counts['missing_book']+=1;continue
            book,r=books[t]
            if (parse(game['start'])-parse(r['end_utc'])).total_seconds()<3600:counts['late_book']+=1;continue
            y,n=best(book,'yes'),best(book,'no')
            if not y or not n:counts['missing_size']+=1;continue
            if y[0]+n[0]>1+1e-9:counts['crossed_book']+=1;continue
            eligible.append({'game_id':game['id'],'start_utc':game['start'],'series':series,'ticker':t,'event':et,'subtitle':sub,'yes_bid':y[0],'yes_ask':round(1-n[0],6),'no_ask':round(1-y[0],6),'yes_ask_size':n[1],'no_ask_size':y[1],'book_start_utc':r['start_utc'],'book_end_utc':r['end_utc'],'book_sha256':r['sha256']})
    selected={}
    for row in sorted(eligible,key=lambda x:(abs(round((x['yes_bid'] + x['yes_ask'])/2, 6) - 0.5),x['ticker'])):selected.setdefault((row['game_id'],row['series']),row)
    rows=sorted(selected.values(), key=lambda x:(x['game_id'], x['series'], x['ticker']));counts['eligible_market_rows']=len(eligible);counts['selected_contracts']=len(rows);counts['selected_games']=len({r['game_id'] for r in rows})
    counts['selected_spreads']=sum(r['series'].endswith('SPREAD') for r in rows);counts['selected_totals']=len(rows)-counts['selected_spreads']
    counts['narrow_books']=sum(r['yes_ask']-r['yes_bid']<.08-1e-9 for r in rows);counts['wide_books']=len(rows)-counts['narrow_books']
    out={'date':'2026-12-01','source_sha256':hashlib.sha256(FILE.read_bytes()).hexdigest(),'source_complete':source['complete'],'source_errors':source['errors'],'counts':dict(counts),'rows':rows,'outcomes_accessed':False,'warning':'Display is not a fill; identity and rules need independent settlement review.'}
    dest=P/'frozen_cohort_2026-12-01.json'
    with dest.open('x') as f:json.dump(out,f,sort_keys=True,indent=2);f.write('\n')
    print(json.dumps({'counts':dict(counts),'source_errors':source['errors'],'cohort_sha256':hashlib.sha256(dest.read_bytes()).hexdigest()}))
if __name__=='__main__':main()
