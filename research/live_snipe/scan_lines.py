"""Live NBA game-line scanner (repo copy of the 2026-10-21 /tmp/glscan.py loop), read-only.

Uses only Kalshi's public, unauthenticated market-data GET endpoint, so it cannot place orders.
python3 research/live_snipe/scan_lines.py [--est v1|v2] [--ids ESPN_ID:AWAY@HOME:KALSHICODE ...]
--est v1 (default) is the original estimator; v2 applies research/model_v2/params.json (sd widening, leader shrink, mid blend).
Writes /tmp/glscan.json (est = the selected estimator, est_v1 and est_v2 both kept).
"""
import json, urllib.request, math, time, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from research.model_v2 import live_v2
EST = sys.argv[sys.argv.index('--est')+1] if '--est' in sys.argv else live_v2.default_est('game_line')
def req(method, path, data=None):
    assert method == 'GET' and data is None, 'read-only scanner'
    try:
        r = urllib.request.urlopen('https://api.elections.kalshi.com'+path, timeout=20); return r.status, json.load(r)
    except Exception as ex: return 0, {}
from statistics import NormalDist
N=NormalDist()
def todays_ids(date=None):
    """ESPN NBA scoreboard -> {espn_id: (AWAY@HOME, kalshi_code, home, away_espn)} for today (PT)."""
    FIX = {'GS': 'GSW', 'SA': 'SAS', 'NY': 'NYK', 'NO': 'NOP', 'UTAH': 'UTA', 'WSH': 'WAS'}
    d = date or time.strftime('%Y%m%d')
    sb = json.load(urllib.request.urlopen(f'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={d}', timeout=20))
    out = {}
    for ev in sb['events']:
        cs = ev['competitions'][0]['competitors']; h = next(c for c in cs if c['homeAway'] == 'home')['team']['abbreviation']; a = next(c for c in cs if c['homeAway'] == 'away')['team']['abbreviation']
        H, A = FIX.get(h, h), FIX.get(a, a)
        code = time.strftime('%y%b%d', time.strptime(d, '%Y%m%d')).upper()+A+H
        out[ev['id']] = (f'{A}@{H}', code, H, A)
    return out
IDS = todays_ids()
ESPNAB = {'GSW': 'GS', 'SAS': 'SA', 'NYK': 'NY', 'NOP': 'NO', 'UTA': 'UTAH', 'WAS': 'WSH'}
out=[]
for e,(n,g,home,away) in IDS.items():
    j=json.load(urllib.request.urlopen(f'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={e}',timeout=20))
    st=j['header']['competitions'][0]['status']; per=st.get('period') or 0; clk=st.get('displayClock') or '12:00'
    if st['type']['state']!='in': continue
    sc={c['team']['abbreviation']:int(c.get('score') or 0) for c in j['header']['competitions'][0]['competitors']}
    hs=sc[ESPNAB.get(home,home)]; as_=sc[ESPNAB.get(away,away)]
    pc=(j.get('pickcenter') or [{}])[0]; pre_sp=pc.get('spread'); pre_tot=pc.get('overUnder') or 228
    hfav = bool(pc.get('homeTeamOdds',{}).get('favorite')) if pc else True
    home_exp = (abs(pre_sp) if hfav else -abs(pre_sp)) if pre_sp is not None else 0
    mm,ss=clk.split(':') if ':' in clk else ('0',clk); cl=int(mm)+float(ss)/60
    rem=max(0,(4-per)*12+cl); el=max(48-rem,0.5)
    lead=hs-as_
    mu=lead + home_exp*(rem/48) - (0.12*(abs(lead)-10)*math.copysign(1,lead)*(rem/48) if abs(lead)>10 else 0)
    sd=13.5*math.sqrt(rem/48)+1.5
    tot=hs+as_; pace=(0.3*tot/el+0.7*pre_tot/48) if el>6 else pre_tot/48
    if abs(lead)>=20: pace*=0.98
    tmu=tot+pace*rem; tsd=19*math.sqrt(rem/48)+2
    for s in ['KXNBAGAME','KXNBASPREAD','KXNBATOTAL']:
        st2,jj=req('GET',f'/trade-api/v2/markets?event_ticker={s}-{g}&limit=200')
        for m in jj.get('markets',[]):
            if m['status']!='active': continue
            ask=float(m['yes_ask_dollars'] or 0); bid=float(m['yes_bid_dollars'] or 0)
            if ask<=0 or ask>=0.995: continue
            side=m['ticker'].split('-')[-1]
            if s=='KXNBAGAME':
                tm=side; p=1-N.cdf((0-mu)/sd) if tm==home else N.cdf((0-mu)/sd); desc=f'{tm} win'
            elif s=='KXNBASPREAD':
                tm=''.join(c for c in side if c.isalpha()); k=m['floor_strike']
                p=1-N.cdf((k-mu)/sd) if tm==home else N.cdf((-k-mu)/sd); desc=f'{tm} by {k}+'
            else:
                k=m['floor_strike']; p=1-N.cdf((k-tmu)/tsd); desc=f'total over {k}'
            p1 = p
            p2 = live_v2.game_line_v2(dict(stat=s, strike=m.get('floor_strike'), cur=lead if s!='KXNBATOTAL' else tot, rem_game=rem, margin=abs(lead), pre_total=pre_tot, pre_spread_home=home_exp, ticker=m['ticker']), home=home, mid=(ask+bid)/2 if bid>0 else None)
            p = p2 if EST == 'v2' else p1
            out.append(dict(est_v1=round(p1,4), est_v2=round(p2,4), est_version=EST, game=n,player=None,who=desc,stat=s,strike=m.get('floor_strike'),cur=lead if s!='KXNBATOTAL' else tot,period=per,clock=clk,margin=abs(lead),rem_game=round(rem,1),model_mu=round(mu if s!='KXNBATOTAL' else tmu,1),model_sd=round(sd if s!='KXNBATOTAL' else tsd,1),pre_spread_home=home_exp,pre_total=pre_tot,est=round(p,4),ask=ask,bid=bid,ticker=m['ticker'],event=m['event_ticker'],kind='game_line'))
json.dump(dict(ts=time.time(),cands=out),open('/tmp/glscan.json','w'))
for o in sorted(out,key=lambda o:o['ask']-o['est']):
    if o['est']>=0.8: print(o['game'],o['who'],'cur',o['cur'],'rem',o['rem_game'],'mu',o['model_mu'],'sd',o['model_sd'],'est',o['est'],'ask',o['ask'])
