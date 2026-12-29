"""Read-only: attach RAW (uncalibrated) model p to ask>=0.90 NBA prop sides, for funnel counts only."""
import json, re, collections, unicodedata
legs=json.load(open('research/bankroll_scaling/dec16_9090/ask90_legs.json'))
d=json.load(open('data/predictions/nba_2026-12-16.json'))
MK={'KXNBAPTS':'player_points','KXNBAREB':'player_rebounds','KXNBAAST':'player_assists','KXNBA3PT':'player_threes'}
def norm(s): return re.sub('[^A-Z]','',unicodedata.normalize('NFKD',s).upper())
idx={}
for k,p in d['players'].items():
    parts=p['display'].split(); 
    if len(parts)<2: continue
    idx[(p['team'], norm(parts[0])[0]+norm(''.join(parts[1:])))]=p
c=collections.Counter(); rows=[]
for L in legs:
    if L['series'] not in MK: continue
    c['nba_prop_ask90']+=1
    _,ev,pl,k=L['ticker'].split('-'); k=int(k)
    m=re.match(r'([A-Z]{2,3}?)([A-Z]+?)(\d+)$',pl)
    hit=None
    for tl in (3,2):
        team=pl[:tl]; rest=re.sub(r'\d+$','',pl[tl:])
        for (t,key),p in idx.items():
            if t==team and (key==rest or key.startswith(rest) or rest.startswith(key)): hit=p;break
        if hit: break
    if not hit: c['no_player_match']+=1; continue
    mk=hit['markets'].get(MK[L['series']])
    if not mk: c['no_market_model']+=1; continue
    if str(hit.get('injury_effective_status','')).lower() not in ('not listed','active',''): c['injury_flag']+=1
    pyes=sum(mk['pmf'][k:]); praw=pyes if L['side']=='yes' else 1-pyes
    rows.append(dict(L,player=hit['display'],raw_p=round(praw,4),inj=hit.get('injury_effective_status')))
    if praw>=0.90: c['raw_ge90']+=1
    if praw>=0.90 and praw-L['ask']<0.08: c['raw_ge90_and_gap_lt8']+=1
    if praw>=0.90 and praw-L['ask']<0.08 and praw>L['ask']+0.01: c['raw_ge90_gap_lt8_beats_ask_fee~']+=1
print(dict(c)); 
g={r['game'] for r in rows if r['raw_p']>=0.90 and r['raw_p']-r['ask']<0.08 and r['raw_p']>r['ask']+0.01}
print('games with such legs',len(g))
json.dump(rows,open('research/bankroll_scaling/dec16_9090/nba_raw_matched.json','w'),indent=0)
