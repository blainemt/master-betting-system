"""Exp 226 part 0: settlement status of ALL Dec 8 placed receipts (research/live_snipe/dec08_hp/placed_*.json, incl. FW/FX pp3/pp4 tickets)
from Kalshi PUBLIC unauthenticated GET /markets/{ticker} (combo + each leg). Read-only; no auth, no orders. Writes exp226_dec08_settle_all.json."""
import sys, os, json, glob, datetime, collections
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(H, '..', '..')); sys.path.insert(0, ROOT)
from research.forward_tracker import ft_common as C
out = dict(checked_at=datetime.datetime.now().astimezone().isoformat(timespec='seconds'), tickets=[])
cache = {}
def mkt(t):
    if t not in cache:
        try: cache[t] = C.J(f"{C.KALSHI}/markets/{t}").get('market') or {}
        except Exception as ex: cache[t] = {'_err': str(ex)}
    return cache[t]
for f in sorted(glob.glob(os.path.join(ROOT, 'research/live_snipe/dec08_hp/placed_*.json'))):
    d = json.load(open(f)); d = d[0] if isinstance(d, list) else d
    cm = mkt(d['ticker']); legs = []
    for l in d.get('legs') or []:
        m = mkt(l['ticker']); res = m.get('result'); st = m.get('status')
        hit = (res == str(l['side']).lower()) if res in ('yes', 'no') else None
        legs.append(dict(ticker=l['ticker'], side=l['side'], sport=l.get('sport'), market=l.get('market'), leg=l.get('leg'), game=l.get('game'), ask=l.get('ask'), p=l.get('p'), p_source=l.get('p_source'), status=st, result=res, hit=hit))
    out['tickets'].append(dict(file=os.path.basename(f), tag=d.get('tag'), ticker=d['ticker'], n_legs=len(legs), stake=d.get('stake_allin') or d.get('stake'), combo_status=cm.get('status'), combo_result=cm.get('result'),
        legs_final=sum(1 for x in legs if x['hit'] is not None), n_missed=sum(1 for x in legs if x['hit'] is False), unfinal=[(x['ticker'], x['status'], x['result']) for x in legs if x['hit'] is None], missed=[x for x in legs if x['hit'] is False], legs=legs))
json.dump(out, open(os.path.join(H, 'exp226_dec08_settle_all.json'), 'w'), indent=1)
for t in out['tickets']: print(t['file'], t['tag'], t['n_legs'], t['combo_status'], t['combo_result'], 'final', t['legs_final'], 'missed', t['n_missed'], 'unfinal', t['unfinal'][:3])
