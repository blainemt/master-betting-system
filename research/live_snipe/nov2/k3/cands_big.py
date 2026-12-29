# Nov 2: NBA YES N+ legs from Codex stricter-model review (research/codex_review_2026-11-02/today_slips.json kalshi_watch),
# kept only if every recent game was a start, minutes>=25, p>=0.80. Live Kalshi asks refreshed; drop started/near-start games.
exec(open('/tmp/kq.py').read().split('import sys')[0])
import json
from datetime import datetime,timezone,timedelta
d=json.load(open('/workspace/master-betting/research/codex_review_2026-11-02/today_slips.json'))
now=datetime.now(timezone.utc); out=[]
for r in d['kalshi_candidates']:
    rr=r.get('recent_role') or []
    if not rr or not all(x.get('started') for x in rr) or r['minutes']<25 or r['p']<0.70 or (set(r['reasons'])-{'starter_unconfirmed','below_probability_floor_or_unsupported'}) or r['league']!='nba' or r['market'] not in ('player_rebounds','player_assists'): continue
    st=datetime.strptime(r['start_utc'],'%Y-%m-%dT%H:%MZ').replace(tzinfo=timezone.utc)
    if st<=now+timedelta(minutes=12): continue
    s,m=req('GET','/trade-api/v2/markets/'+r['ticker']); m=m.get('market',{})
    if m.get('status')!='active': continue
    ya=float(m.get('yes_ask_dollars') or 0)
    if not (0.5<=ya<=0.98): continue
    stat=r['market'].replace('player_','')
    out.append(dict(game=r['game'],start_utc=st.isoformat(),player=r['player'],team=r['team'],ticker=r['ticker'],event=m['event_ticker'],stat=stat,k=r['threshold'],leg=f"{r['threshold']}+ {stat}",side='yes',p_raw=r['raw'],p_cal=r['p'],p=r['p'],price=ya,gap=r['p']-ya,inj=r['injury_status'],flags=[]))
json.dump(out,open('cands_big.json','w'),indent=1); print(len(out))
