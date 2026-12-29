"""Nov 10 2026 Dabble 16 builder: fresh Dabble board vs sportsbook no-vig consensus (read-only)."""
import json, sqlite3, re, collections, sys
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
PT = ZoneInfo('America/Los_Angeles'); ROOT='/workspace/master-betting'
now = datetime.now(timezone.utc)
b = json.load(open(f'{ROOT}/data/dabble_board/latest.json'))
def n(s): return re.sub(r'[^a-z]', '', s.lower().replace('jr.', '').replace(' iii','').replace(' ii',''))
c = sqlite3.connect(f'file:{ROOT}/data/snapshots.db?mode=ro', uri=True)
since = (now - timedelta(hours=3)).isoformat()
q = collections.defaultdict(dict)  # (lg,player,market,line,source) -> {sel:(price,ts)}
for src, lg, mk, pl, sel, line, pr, ts in c.execute("select source,league,market,player,selection,line,price,fetched_at from line_snapshot where market like 'PROP:%' and source in ('Pinnacle','FanDuel','Bovada','Underdog') and fetched_at>=? order by fetched_at", (since,)):
    q[(lg, n(pl), mk, line, src)][sel] = (pr, ts)
def imp(a): return 100/(a+100) if a > 0 else -a/(100-a)
inj = {}
for lg, team, pl, st, rt in c.execute("select league,team,player,status,report_time from injury_snapshot where fetched_at>=? order by fetched_at", ((now-timedelta(hours=12)).isoformat(),)):
    inj[(lg, n(pl))] = (st, rt)
W = {'Pinnacle': 2.0, 'FanDuel': 1.0, 'Bovada': 1.0, 'Underdog': 0.5}
cands = []
for r in b['rows']:
    st = datetime.fromisoformat(r['start_utc'].replace('Z', '+00:00'))
    if r['league'] == 'nfl' or st.astimezone(PT).date() != now.astimezone(PT).date() or st < now + timedelta(minutes=20): continue
    mk = 'PROP:player_' + r['stat']
    books = {}
    for src in W:
        d = q.get((r['league'], n(r['player']), mk, r['line'], src))
        if d and 'over' in d and 'under' in d and abs((datetime.fromisoformat(d['over'][1])-datetime.fromisoformat(d['under'][1])).total_seconds()) < 600:
            po, pu = imp(d['over'][0]), imp(d['under'][0]); books[src] = po/(po+pu)
    sharp = [s for s in books if s != 'Underdog']
    if len(books) < 2 or not sharp: continue
    fo = sum(W[s]*books[s] for s in books)/sum(W[s] for s in books)
    ij = inj.get((r['league'], n(r['player'])))
    for side, fp, ok, dec in (('more', fo, r['over'], r['over_price']), ('less', 1-fo, r['under'], r['under_price'])):
        if not ok or not dec: continue
        cands.append(dict(league=r['league'], game=r['game'], start_utc=r['start_utc'], start_pt=st.astimezone(PT).strftime('%-I:%M %p PT'),
            player=r['player'], stat=r['stat'], line=r['line'], side=side, dabble_decimal=dec, fair_p=round(fp, 4),
            ev_vs_dabble_decimal=round(fp*dec-1, 4), books={k: round(v if side=='more' else 1-v, 4) for k, v in books.items()},
            injury=ij, market_id=r['market_id'], selection_id=r[f"{'over' if side=='more' else 'under'}_selection_id"]))
json.dump(dict(built_at=now.isoformat(), board_fetched_at=b['fetched_at'], cands=cands), open(f'{ROOT}/research/dabble16_daily/cands_2026-11-11.json', 'w'), indent=1)
print(len(cands), collections.Counter(x['league'] for x in cands))
