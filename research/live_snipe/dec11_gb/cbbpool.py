"""Dec 2 CBB/game-line candidate legs: forecasts (shadow capture, frozen travel_v1) x Kalshi NCAAMB ML / alt spread / alt total (YES side). p_cal = reliability-bucket-observed from the regular-season (non-early) cohort (research/cbb/reliability.csv 'all' minus early_min_games_lt5)."""
import os,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import json,sys,re,math,difflib
sys.path.insert(0,'/workspace/master-betting'); sys.path.insert(0,'/tmp')
import kq, pandas as pd
from datetime import datetime,timezone,timedelta
from zoneinfo import ZoneInfo
from scipy.stats import norm
from research.live_snipe.preplacement_check import kalshi_taker_fee
NOW=datetime.now(timezone.utc); PT=ZoneInfo('America/Los_Angeles'); FETCH=datetime.now(PT).isoformat(timespec='seconds')
SLATE_CBB=__import__('slate_of').slate_date()   # Bugs BUG-029 (Dec 10 2026): was SLATE_DATE env else hard-coded '2026-12-09'; now --date / SLATE_DATE / today PT like fwpool/pp3/pp4
rows=[json.loads(l) for l in open('/workspace/master-betting/research/cbb_track_2026-11-30/shadow/forecasts.jsonl')]
last=max(r['run_id'] for r in rows)
F=[r for r in rows if r['run_id']==last and r['pacific_date']==SLATE_CBB and datetime.fromisoformat(r['start_utc'])>NOW+timedelta(minutes=4)]
if not F: print(f'WARNING cbbpool: 0 forecast games for slate {SLATE_CBB} (run {last}); CBB pool will be empty', file=sys.stderr)   # BUG-029
from research.cbb.regular_cohort import regular_table, bucket_obs as bucket_obs_reg, bucket_obs_all
# p_cal uses the regular-season (non-early) cohort: n-weighted 'all' minus early_min_games_lt5
# (Blindspots 2026-12-08: the 'all' cohort overstates regular-season spread/ML by 5-10 pts).
rel=regular_table(pd.read_csv('/workspace/master-betting/research/cbb/reliability.csv'))
def bucket_obs(kind,p):
    return bucket_obs_reg(kind,p,rel)

if '--recalibrate' in sys.argv:
    from research.cbb.regular_cohort import recalibrate_leg
    i=sys.argv.index('--recalibrate')
    src=sys.argv[i+1] if i+1 < len(sys.argv) and not sys.argv[i+1].startswith('-') else 'cbbpool.json'
    C=[recalibrate_leg(c) for c in json.load(open(src))]
    json.dump(C, open(src,'w'))
    print('recalibrated', src, 'legs', len(C), 'p_cal None', sum(1 for c in C if c['p_cal'] is None))
    sys.exit(0)
def nt(s):
    s=s.lower().replace('st.','state').replace('(fl)','').replace('&',' ').replace("'",'')
    s=re.sub(r'[^a-z ]',' ',s); return ' '.join(s.split())
def match(sub,g):
    a=difflib.SequenceMatcher(None,nt(sub),nt(g['away'])).ratio(); h=difflib.SequenceMatcher(None,nt(sub),nt(g['home'])).ratio()
    return ('away',a) if a>h else ('home',h)
def fetch(ser):
    cur='';ms=[]
    while True:
        s,j=kq.req('GET',f'/trade-api/v2/markets?series_ticker={ser}&status=open&limit=1000'+(f'&cursor={cur}' if cur else '')); b=j.get('markets',[]); ms+=b; cur=j.get('cursor')
        if not cur or not b: break
    return [m for m in ms if ('-' + __import__('slate_of').kalshi_token()) in m['event_ticker']]
G=fetch('KXNCAAMBGAME'); S=fetch('KXNCAAMBSPREAD'); T=fetch('KXNCAAMBTOTAL')
# event -> forecast game
ev={}
for m in G: ev.setdefault(m['event_ticker'].split('-',1)[1],[]).append(m)
EG={}
for e,ms in ev.items():
    best=None
    for g in F:
        sc=0;sides=[]
        for m in ms:
            side,r=match(m['yes_sub_title'],g); sc+=r; sides.append(side)
        if len(ms)==2 and set(sides)=={'away','home'} and (best is None or sc>best[0]): best=(sc,g,{m['ticker']:sd for m,sd in zip(ms,sides)})
    if best and best[0]>1.5: EG[e]=best
print('events matched',len(EG),'of',len(ev),'forecast games',len(F))
C=[]
def add(m,kind,p,g,extra):
    ya=float(m['yes_ask_dollars']); yb=float(m['yes_bid_dollars'] or 0)
    na=float(m.get('no_ask_dollars') or 0); nb=float(m.get('no_bid_dollars') or 0)
    obs,n=bucket_obs(kind,p)
    if obs is None: return
    base=dict(ev=m['event_ticker'],game=str(g['game_id']),teams=f"{g['away']}@{g['home']}",tip=g['start_utc'],kind=kind,n_bucket=n,title=m['title'],yes_sub=m.get('yes_sub_title'),yes_ask=ya,yes_bid=yb,no_ask=na,no_bid=nb,ask_size=float(m.get('yes_ask_size_fp') or 0),no_ask_size=float(m.get('yes_bid_size_fp') or 0),ts_quote=FETCH)
    if 0.03<ya<0.97:
        C.append(dict(base,t=m['ticker'],bet_side='yes',model_p=p,p_cal=obs,p_cal_regular=obs,p_cal_all=bucket_obs_all(kind,p)[0],cal_cohort='regular',ask=ya,bid=yb,fee=kalshi_taker_fee(ya,1),**extra))
    if extra.get('mkt')!='ML' and 0.03<na<0.97:
        obs_no,n_no=bucket_obs(kind,1-p); C.append(dict(base,t=m['ticker'],bet_side='no',model_p=1-p,p_cal=obs_no,p_cal_regular=obs_no,p_cal_all=bucket_obs_all(kind,1-p)[0],cal_cohort='regular',n_bucket=n_no,ask=na,bid=nb,fee=kalshi_taker_fee(na,1),**extra))
for e,(sc,g,side_of) in EG.items():
    for m in ev[e]:
        side=side_of[m['ticker']]; ph=g['p_home_win']; p=ph if side=='home' else 1-ph
        add(m,'moneyline',p,g,dict(side=side,mkt='ML'))
for m in S:
    e=m['event_ticker'].split('-',1)[1]
    if e not in EG: continue
    sc,g,side_of=EG[e]
    code=m['ticker'].rsplit('-',1)[-1]; team=re.sub(r'\d+$','',code)
    # which side: match yes_sub_title team name
    nm=m['yes_sub_title'].split(' wins by')[0]; side,r=match(nm,g)
    if r<0.6: continue
    X=float(re.search(r'over ([\d.]+)',m['yes_sub_title']).group(1))
    mu=g['mean_margin'] if side=='home' else -g['mean_margin']
    p=1-norm.cdf((X-mu)/g['sd_margin'])
    add(m,'synthetic_alt_spread',p,g,dict(side=side,mkt='SPREAD',X=X))
for m in T:
    e=m['event_ticker'].split('-',1)[1]
    if e not in EG: continue
    sc,g,side_of=EG[e]
    X=float(re.search(r'Over ([\d.]+)',m['yes_sub_title']).group(1))
    p=1-norm.cdf((X-g['mean_total'])/g['sd_total'])
    add(m,'synthetic_alt_total',p,g,dict(side='over',mkt='TOTAL',X=X))
try:
    import leg_diag_log
    for _c in C:
        _c['lead_h']=leg_diag_log.lead_hours(_c.get('ts_quote'), _c.get('tip'))
except Exception:
    pass
def _attach_pregame_book_lines(rows):
    """Latest observed_pregame spread/total per game (DraftKings preferred). Read-only."""
    import sqlite3
    ids=sorted({str(c.get('game')) for c in rows if c.get('game')})
    if not ids: return
    db='/workspace/master-betting/data/game_lines.db'
    try:
        con=sqlite3.connect('file:'+db+'?mode=ro', uri=True)
        ev=pd.read_sql_query('SELECT event_key, source_event_id, home, away FROM game_events WHERE source_event_id IN ({})'.format(','.join('?'*len(ids))), con, params=ids)
        if ev.empty:
            con.close(); return
        keys=list(ev.event_key)
        gl=pd.read_sql_query("SELECT event_key, book_or_source, market, line, fetched_at, closing_status FROM game_lines WHERE market IN ('spread','total') AND closing_status='observed_pregame' AND event_key IN ({})".format(','.join('?'*len(keys))), con, params=list(keys))
        con.close()
    except Exception as e:
        print('book-line attach skipped:', e); return
    gl['fetched_at']=pd.to_datetime(gl['fetched_at'], utc=True)
    gl=gl.merge(ev, on='event_key')
    gl['book_rank']=(gl.book_or_source!='DraftKings').astype(int)
    gl=gl.sort_values(['book_rank','fetched_at'], ascending=[False, True]).drop_duplicates(['source_event_id','market'], keep='last')
    by={}
    for gid, sub in gl.groupby('source_event_id'):
        rec={r.market: r for r in sub.itertuples()}
        sp, tot=rec.get('spread'), rec.get('total')
        if sp is None or tot is None: continue
        by[str(int(gid) if str(gid).isdigit() else gid)]=dict(
            book_home_spread=float(sp.line), book_total=float(tot.line),
            book_home=sp.home, book_away=sp.away, book_line_source=sp.book_or_source,
            book_line_fetched_at=str(sp.fetched_at))
    n=0
    for c in rows:
        info=by.get(str(c.get('game')))
        if not info: continue
        c.update(info); n+=1
    print('attached book lines to', n, 'of', len(rows), 'cbb legs;', len(by), 'games')
_attach_pregame_book_lines(C)
json.dump(C,open('cbbpool.json','w'))
import collections
print(len(C),collections.Counter(c['kind'] for c in C))
for c in sorted([c for c in C if c['p_cal'] is not None],key=lambda c:-(c['p_cal']-c['ask']-c['fee']))[:25]:   # Dec 10: skip p_cal None (was TypeError after the json dump)
    print(c['teams'],c['tip'][11:16],c['mkt'],c.get('X'),c['bet_side'],'ask',c['ask'],'model',round(c['model_p'],3),'pcal',round(c['p_cal'],3),'gap',round(c['p_cal']-c['ask']-c['fee'],3))
print('gap>=0.01:',sum(1 for c in C if c['p_cal'] is not None and c['p_cal']>=c['ask']+c['fee']+0.01))
