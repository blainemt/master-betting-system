"""Exp 37 matching: Kalshi game events -> ESPN scheduled start. No outcomes used."""
import json, os, re, glob, datetime as dt, collections
H=os.path.dirname(os.path.abspath(__file__)); C=os.path.join(H,'exp37_cache')
MON=dict(JAN=1,FEB=2,MAR=3,APR=4,MAY=5,JUN=6,JUL=7,AUG=8,SEP=9,OCT=10,NOV=11,DEC=12)
# Kalshi code -> ESPN abbreviation (only where they differ); built from the unmatched list, not from outcomes.
ALIAS={'NBA':{'GSW':'GS','NYK':'NY','NOP':'NO','SAS':'SA','UTA':'UTAH','WAS':'WSH','PHX':'PHX'},
       'NHL':{'LA':'LA','TB':'TB','NJ':'NJ','SJ':'SJ','WSH':'WSH','MON':'MTL','VGK':'VGK','CLB':'CBJ'},
       'NFL':{'JAC':'JAX','WAS':'WSH','LA':'LAR','LV':'LV'}}
def load():
    esp=collections.defaultdict(list)
    for f in glob.glob(os.path.join(C,'espn_*.json')):
        lg=os.path.basename(f).split('_')[1]
        for e in json.load(open(f)): esp[lg].append(e)
    out=[];un=[]
    for S,lg in (('KXNBAGAME','NBA'),('KXNHLGAME','NHL'),('KXNFLGAME','NFL')):
        ev=collections.defaultdict(list)
        for m in json.load(open(os.path.join(C,f'mk_{S}.json'))): ev[m['event_ticker']].append(m)
        A=ALIAS[lg]
        for e,ms in ev.items():
            mm=re.match(r'.*-(\d\d)([A-Z]{3})(\d\d)([A-Z]+)$',e)
            if not mm: un.append((e,'parse')); continue
            d=dt.date(2000+int(mm.group(1)),MON[mm.group(2)],int(mm.group(3))); pair=mm.group(4)
            codes=sorted({m['ticker'].split('-')[-1] for m in ms})
            if len(codes)!=2: un.append((e,'codes',codes)); continue
            # ESPN games within +-1 day (ESPN UTC date vs local date)
            cand=[g for g in esp[lg] if abs((dt.datetime.fromisoformat(g['date'].replace('Z','+00:00')).astimezone(dt.timezone(dt.timedelta(hours=-5))).date()-d).days)==0]
            ec={A.get(c,c) for c in codes}
            hit=[g for g in cand if {g['home'],g['away']}==ec]
            if len(hit)!=1: un.append((e,'nomatch',codes,len(hit))); continue
            g=hit[0]; inv={A.get(c,c):c for c in codes}
            out.append(dict(lg=lg,series=S,event=e,espn=g['id'],start=g['date'],season_type=g['season_type'],neutral=g['neutral'],
                            home_code=inv[g['home']],away_code=inv[g['away']],markets={m['ticker'].split('-')[-1]:m for m in ms}))
    return out,un
if __name__=='__main__':
    o,u=load(); print(len(o),len(u)); print(collections.Counter(x[1] for x in u))
    print(collections.Counter(c for x in u if x[1]=='nomatch' for c in x[2]).most_common(40))
    print(u[:10])
