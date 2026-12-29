#!/usr/bin/env python3
"""Exp 72: forward test frozen in PREREG_SAMEGAME_NO_ALLHIT_LIFT_DEC1_7.md (read it first). PAPER / READ-ONLY.
Network: public unauthenticated Kalshi GETs only (combo market -> mve_selected_legs; leg market result; 1-min candlesticks), paced, 429 backoff,
cached in exp72_cache/ (not committed). Same leg/ask method as Market Scout sweep 2 (sweep2_fetch_legs.py), re-implemented here.
Modes: count  -> tickets / legs / same-game legsets / games / nights (NO results, NO asks printed)
       score  -> refuses before 2026-12-09 PT or while any cohort leg is unsettled; ONE look -> exp72_samegame_score.json; refuses a 2nd look.
"""
import os, sys, json, ast, math, time, urllib.request, urllib.error, collections, datetime as dt
import numpy as np
from scipy.stats import norm
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..')); C = os.path.join(H, 'exp72_cache')
BASE = 'https://api.elections.kalshi.com/trade-api/v2'; PT = dt.timezone(dt.timedelta(hours=-8))
LO, HI = dt.datetime(2026, 12, 1, tzinfo=PT), dt.datetime(2026, 12, 8, tzinfo=PT); LOOK_NOT_BEFORE = dt.datetime(2026, 12, 9, tzinfo=PT)
MARGIN = 1.10; RHO = 0.0325
def get(path, key):
    fp = os.path.join(C, key.replace('/', '_') + '.json')
    if os.path.exists(fp): return json.load(open(fp))
    for a in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(BASE + path, headers={'User-Agent': 'strategy-lab-readonly'}), timeout=20) as r:
                d = json.load(r); time.sleep(0.15); return d
        except urllib.error.HTTPError as e:
            if e.code == 404: return {'_404': True}
            time.sleep(2 * (a + 1))
        except Exception: time.sleep(1 + a)
    return None
def keep(path, key, final):  # cache only finalized objects (so counts never freeze a pre-settlement snapshot)
    d = get(path, key)
    if d is not None and final(d): json.dump(d, open(os.path.join(C, key.replace('/', '_') + '.json'), 'w'))
    return d
def parse(v):
    if isinstance(v, (list, dict)): return v
    try: return json.loads(v)
    except Exception: return ast.literal_eval(v or '[]')
def sport(t):
    for k, v in (('KXNCAAMB', 'cbb'), ('KXNCAAF', 'cfb'), ('KXNBA', 'nba'), ('KXNHL', 'nhl'), ('KXNFL', 'nfl')):
        if t.startswith(k): return v
    return 'other'
gk = lambda t: f"{sport(t)}|{t.split('-')[1] if t.count('-') else t}"
tickets = {}
for c in (json.loads(l) for l in open(os.path.join(R, 'data/real_kalshi_combos.jsonl')) if l.strip()):
    if 'event' in c: continue
    t = c.get('market_ticker') or c.get('ticker') or c.get('market') or ''; pa = c.get('placed_at') or c.get('placed_pt')
    if not t.startswith('KXMVE') or not pa: continue
    p = dt.datetime.fromisoformat(str(pa).replace('Z', '+00:00'))
    if LO <= p < HI and (t not in tickets or p < tickets[t]): tickets[t] = p
legs = {}
for t, p in tickets.items():
    m = keep('/markets/' + t, 'combo_' + t, lambda d: (d.get('market') or {}).get('status') in ('finalized', 'settled'))
    legs[t] = [(L['market_ticker'], L.get('side', 'yes')) for L in parse(((m or {}).get('market') or {}).get('mve_selected_legs'))]
def sets():
    out = []
    for t, L in legs.items():
        g = collections.defaultdict(list)
        for lt, s in L: g[gk(lt)].append((lt, s))
        out += [(t, k, v) for k, v in g.items() if len(v) >= 2]
    return out
LS = sets()
CNT = dict(window_created_pt=[str(LO.date()), str((HI - dt.timedelta(days=1)).date())], tickets=len(tickets), tickets_with_legs=sum(bool(v) for v in legs.values()),
           legs=sum(len(v) for v in legs.values()), samegame_legsets=len(LS), games_in_legsets=len({k for _, k, _ in LS}),
           nights=len({p.date() for p in tickets.values()}))
if sys.argv[1:] == ['count']: print(json.dumps(CNT, indent=1, default=str)); sys.exit()
if sys.argv[1:] != ['score']: sys.exit('usage: count | score')
OUT = os.path.join(H, 'exp72_samegame_score.json')
if os.path.exists(OUT): sys.exit('already looked: ' + OUT)
if dt.datetime.now(PT) < LOOK_NOT_BEFORE: sys.exit('too early: look not before 2026-12-09 PT. ' + json.dumps(CNT, default=str))
GX, GW = np.polynomial.hermite_e.hermegauss(60); GW = GW / GW.sum()
def cop(ps):
    z = norm.ppf(np.clip(ps, 1e-6, 1 - 1e-6))[:, None]; return float((np.prod(norm.cdf((z - math.sqrt(RHO) * GX[None, :]) / math.sqrt(1 - RHO)), 0) * GW).sum())
def leg_info(lt, s, ts):
    m = (keep('/markets/' + lt, 'leg_' + lt, lambda d: (d.get('market') or {}).get('status') in ('finalized', 'settled')) or {}).get('market', {})
    c = get(f"/series/{lt.split('-')[0]}/markets/{lt}/candlesticks?start_ts={ts - 1800}&end_ts={ts}&period_interval=1", f'cdl_{lt}_{ts}') or {}
    a = None
    for cd in reversed(c.get('candlesticks') or []):
        ya, yb = cd.get('yes_ask') or {}, cd.get('yes_bid') or {}; v = (ya if s == 'yes' else yb); v = v.get('close_dollars', v.get('close'))
        if v is None: continue
        v = float(v); v = v / 100 if v > 1 else v
        if 0 < v < 1: a = v if s == 'yes' else 1 - v; break
    return m.get('status'), m.get('result'), a
rec, unsettled, dropped = [], 0, collections.Counter()
for t, k, v in LS:
    ts = int(tickets[t].timestamp()); info = [leg_info(lt, s, ts) for lt, s in v]
    if any(st not in ('finalized', 'settled') for st, _, _ in info): unsettled += 1; continue
    if any(r not in ('yes', 'no') for _, r, _ in info): dropped['scalar/void leg'] += 1; continue
    if any(a is None for _, _, a in info): dropped['leg without candle ask'] += 1; continue
    asks = [a for _, _, a in info]; hit = all(r == s for (lt, s), (_, r, _) in zip(v, info))
    rec.append(dict(ticket=t, game=k, night=str(tickets[t].date()), game_date=k.split('|')[1][:7], n=len(v), hit=int(hit), e=float(np.prod(asks)), ec=cop(np.array(asks))))
if unsettled: sys.exit(f'{unsettled} legsets still unsettled; no look.')
def ci(col, cl, seed):
    groups = collections.defaultdict(list)
    for r in rec: groups[r[cl]].append(r)
    G = list(groups.values()); rng = np.random.default_rng(seed); v = []
    for _ in range(2000):
        s = [r for i in rng.integers(0, len(G), len(G)) for r in G[i]]; v.append(sum(r['hit'] for r in s) / sum(r[col] for r in s))
    return [round(float(q), 3) for q in np.percentile(v, [2.5, 97.5])]
O = sum(r['hit'] for r in rec); E = sum(r['e'] for r in rec); EC = sum(r['ec'] for r in rec)
res = dict(CNT, legsets_scored=len(rec), dropped=dict(dropped), games=len({r['game'] for r in rec}), game_days=len({r['game_date'] for r in rec}),
           all_hit=O, expected_product=round(E, 2), diff=round(O - E, 2), ratio=round(O / E, 3), ci_game=ci('e', 'game', 72), ci_night=ci('e', 'night', 73),
           expected_copula=round(EC, 2), ratio_copula=round(O / EC, 3), ci_game_copula=ci('ec', 'game', 74), ci_night_copula=ci('ec', 'night', 75), margin=MARGIN)
res['IDEA56'] = 'TOO SHORT (n_days < 14): provisional' if res['nights'] < 14 else 'ok'
up = max(res['ci_game'][1], res['ci_night'][1]); lo = min(res['ci_game'][0], res['ci_night'][0])
res['verdict'] = 'NO LIFT (equivalence: upper < 1.10 under both clusterings)' if up < MARGIN else ('LIFT (lower > 1.10)' if lo > MARGIN else 'INCONCLUSIVE')
json.dump(dict(res, legsets=rec), open(OUT, 'w'), indent=1, default=str); print(json.dumps(res, indent=1, default=str))
