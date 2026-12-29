"""V-176b running same-game NBA-prop k=5/k=10 all-hit ledger (graded_complete only). Spec exp183_SPEC_exploratory.md (hashed first). Paper only; receipts + correction rows only, no network.
Usage: python3 exp183_v176b_ledger.py   (idempotent; appends new fully-graded nights; ONE look at >=15 nights, written once to exp183_v176b_look.json)"""
import json, math, ast, collections, importlib.util, zlib, datetime, os, sys
import numpy as np
from scipy.stats import norm
import exp184_typed_rho as TR
R = '/workspace/master-betting'; SD = f'{R}/research/strategy_lab'; LEDGER = f'{SD}/exp183_v176b_ledger.jsonl'; LOOK = f'{SD}/exp183_v176b_look.json'; STATE = f'{SD}/exp183_v176b_state.json'
RHO = 0.1196; NEED_NIGHTS = 15; NSAMP = 2000; SELFTEST = '--no-selftest' not in sys.argv
spec = importlib.util.spec_from_file_location('v2', f'{SD}/exp157_floor_tier_score_v2.py'); v2 = importlib.util.module_from_spec(spec); spec.loader.exec_module(v2)
NBA = ('KXNBAPTS', 'KXNBAREB', 'KXNBAAST', 'KXNBA3PT')
rows = [json.loads(l) for l in open(f'{R}/data/real_kalshi_combos.jsonl')]
tk = lambda r: r.get('ticker') or r.get('market_ticker')
orig = {}; corr = {}
for r in rows:
    if r.get('event') == 'missed_legs_final_regrade':
        if r.get('graded_complete') in (True, 'True'): corr[tk(r)] = r
    elif r.get('legs') and r.get('ts_pt') and tk(r): orig[tk(r)] = r
def L(x): return ast.literal_eval(x) if isinstance(x, str) else (x or [])
night_of = {k: str(r['ts_pt'])[:10] for k, r in orig.items()}
by_night = collections.defaultdict(list)
for k, n in night_of.items(): by_night[n].append(k)
done_nights = sorted(n for n, ks in by_night.items() if all(k in corr for k in ks) and n >= '2026-12-01')
def parse(t):
    p = t.split('-'); ser, game = p[0], p[1]; subj = p[2] if len(p) > 2 else None
    line = float(p[3]) if len(p) > 3 and p[3].replace('.', '').isdigit() else None; return ser, game, subj, line
# legs per night
legs = collections.defaultdict(dict)   # night -> (ticker,side) -> dict
conflicts = 0
for n in done_nights:
    for k in by_night[n]:
        r = orig[k]; c = corr[k]; missed = {(m['ticker'], m['side']) for m in L(c['missed_legs_final'])}; void = {v['ticker'] if isinstance(v, dict) else v for v in L(c['voided_legs'])}
        for l in r['legs']:
            t = l['ticker']
            if not t.startswith(NBA): continue
            a = v2.ask_of(l)
            if a is None or l.get('cal_use') is None: continue
            key = (t, l['side']); out_ = 'void' if t in void else ('miss' if key in missed else 'hit')
            d = legs[n].setdefault(key, dict(asks=[], cals=[], out=out_))
            if d['out'] != out_: conflicts += 1
            d['asks'].append(a); d['cals'].append(float(l['cal_use']))
nodes, wts = np.polynomial.hermite_e.hermegauss(48); LW = np.log(wts / math.sqrt(2 * math.pi)); SR, S1 = math.sqrt(RHO), math.sqrt(1 - RHO)
def logP_rho(ps):
    z = norm.ppf(np.clip(ps, 1e-6, 1 - 1e-6))[:, None]; ell = norm.logcdf((z - SR * nodes[None, :]) / S1).sum(0)
    m = (LW + ell).max(); return float(m + np.log(np.exp(LW + ell - m).sum()))
def compat(a, others, info):
    for o in others:
        ia, io = info[a], info[o]
        if ia['gk'] == io['gk']: return False
        if ia['base'] == io['base'] and ia['side'] != io['side']:
            y, nn = (ia, io) if ia['side'] == 'yes' else (io, ia)
            if y['line'] is None or nn['line'] is None or nn['line'] <= y['line']: return False
    return True
def night_game_rows(n):
    byg = collections.defaultdict(list)
    for (t, side), d in legs[n].items():
        if d['out'] == 'void': continue
        ser, game, subj, line = parse(t); ask = float(np.mean(d['asks'])); cal = float(np.mean(d['cals']))
        byg[game].append(dict(t=t, side=side, hit=int(d['out'] == 'hit'), ask=ask, cap=min(cal, ask), gk=(ser, game, subj, side) if line is not None else (t, side), base=(ser, game, subj), side_=side, line=line))
    res = []
    for game, E in sorted(byg.items()):
        for k in (5, 10):
            if len(E) < k: continue
            info = [dict(gk=e['gk'], base=e['base'], side=e['side_'], line=e['line']) for e in E]; r = np.random.default_rng(zlib.crc32(f'{n}|{game}|{k}'.encode())); subs = []
            for _ in range(NSAMP):
                o = list(r.permutation(len(E))); ch = []
                for c in o:
                    if compat(int(c), ch, info): ch.append(int(c))
                    if len(ch) == k: break
                if len(ch) == k: subs.append(ch)
            if len(subs) < 50: continue
            hit = np.array([[E[i]['hit'] for i in s] for s in subs]); ask = np.array([[E[i]['ask'] for i in s] for s in subs]); cap = np.array([[E[i]['cap'] for i in s] for s in subs])
            def typed_mean(pkey, nsim=100000):
                # one copula draw for the game pool, then subset means (same method as Exp 184 A1)
                idx=list(range(len(E))); legs=[TR.parse_leg(E[i]['t'], E[i]['side']) for i in idx]
                R,_=TR.corr(legs, flat=False); ps=np.clip(np.array([E[i][pkey] for i in idx]),1e-9,1-1e-9)
                z=__import__('scipy.stats',fromlist=['norm']).norm.ppf(ps); k=len(idx)
                rng=np.random.default_rng(237 + TR.hash_game(game))
                try: L=np.linalg.cholesky(R+1e-12*np.eye(k))
                except np.linalg.LinAlgError: L=np.linalg.cholesky(TR.nearest_psd(R)+1e-10*np.eye(k))
                hit=(rng.standard_normal((nsim,k)) @ L.T) <= z[None,:]
                return float(np.mean([hit[:,s_].all(1).mean() if s_ else 0.0 for s_ in subs]))
            res.append(dict(night=n, game=game, k=k, n_legs_pool=len(E), n_subsets=len(subs), obs=float(hit.all(1).mean()), mean_leg_hit=float(hit.mean()), ind_ask=float(np.prod(ask, 1).mean()), ind_cal_cap=float(np.prod(cap, 1).mean()),
                            rho_ask=float(np.mean([math.exp(logP_rho(a)) for a in ask])), rho_cal_cap=float(np.mean([math.exp(logP_rho(c)) for c in cap])),
                            typed_ask=typed_mean('ask'), typed_cal_cap=typed_mean('cap')))
    return res
have = set(); led = []
if os.path.exists(LEDGER):
    for l in open(LEDGER): r = json.loads(l); led.append(r); have.add((r['night'], r['game'], r['k']))
state = json.load(open(STATE)) if os.path.exists(STATE) else dict(nights_done=[])
# Exp 184 / Addendum 2: backfill typed_* on existing rows without changing other fields or the look gate.
PRE=f'{SD}/exp183_v176b_ledger.pre_typed_rho.jsonl'
if led and any('typed_ask' not in r for r in led):
    if not os.path.exists(PRE):
        open(PRE,'w').write(''.join(open(LEDGER)))
    by={(r['night'],r['game'],r['k']): r for r in led}; changed=0; mismatch=[]
    for n in list(state.get('nights_done',[])):
        for rnew in night_game_rows(n):
            k=(rnew['night'],rnew['game'],rnew['k']); old=by.get(k)
            if not old: continue
            if abs(old['obs']-rnew['obs'])>1e-9 or abs(old['ind_ask']-rnew['ind_ask'])>1e-9 or abs(old.get('rho_ask',0)-rnew['rho_ask'])>1e-9:
                mismatch.append((k,old['obs'],rnew['obs'])); continue
            if 'typed_ask' not in old:
                old['typed_ask']=rnew['typed_ask']; old['typed_cal_cap']=rnew['typed_cal_cap']; changed+=1
    if mismatch:
        print('TYPED BACKFILL ABORTED, obs/ind/flat mismatch', mismatch[:5]); 
    else:
        with open(LEDGER,'w') as f:
            for r in led: f.write(json.dumps(r)+'\n')
        print(f'typed-rho backfill: added keys on {changed} existing rows; other fields unchanged; look rule untouched')
new = []
for n in done_nights:
    if n in state['nights_done']: continue
    for r in night_game_rows(n):
        if (r['night'], r['game'], r['k']) not in have: r['logged_at'] = datetime.datetime.now().astimezone().isoformat(timespec='seconds'); new.append(r)
    state['nights_done'].append(n)
if new:
    with open(LEDGER, 'a') as f:
        for r in new: f.write(json.dumps(r) + '\n')
    led += new
json.dump(state, open(STATE, 'w'), indent=1)
print(f'graded_complete nights fully graded: {len(state["nights_done"])} {state["nights_done"]} | new rows {len(new)} | ledger rows {len(led)} | leg outcome conflicts {conflicts}')
if SELFTEST and os.path.exists(f'{SD}/exp182_partC_samegame_results.json'):
    e = json.load(open(f'{SD}/exp182_partC_samegame_results.json')); st = {}
    for k in (5, 10):
        S = [r for r in led if r['k'] == k and r['night'] <= '2026-12-03']
        if S: st[f'k{k}'] = {f: [round(float(np.mean([r[f] for r in S])), 4), e[f'k{k}'][f]['mean']] for f in ('obs', 'ind_ask', 'ind_cal_cap', 'rho_ask', 'rho_cal_cap')} | dict(n_games=[len(S), e[f'k{k}']['n_games']])
    print('SELFTEST (ledger vs Exp 182 Part C, Dec 1-3): [ledger, exp182]', json.dumps(st))
n_nights = len(state['nights_done'])
if os.path.exists(LOOK): print('LOOK ALREADY TAKEN (see exp183_v176b_look.json); no second look.'); sys.exit(0)
if n_nights < NEED_NIGHTS: print(f'WAITING {n_nights}/{NEED_NIGHTS} graded_complete nights: no verdict, no look.'); sys.exit(0)
rng = np.random.default_rng(176); look = dict(taken_at=datetime.datetime.now().astimezone().isoformat(timespec='seconds'), n_nights=n_nights, nights=state['nights_done'], B=4000, seed=176)
for k in (5, 10):
    S = [r for r in led if r['k'] == k]; names = ('obs', 'ind_ask', 'ind_cal_cap', 'rho_ask', 'rho_cal_cap', 'mean_leg_hit')
    if len(S) < 5: look[f'k{k}'] = dict(n_games=len(S), note='too few'); continue
    A = np.array([[r[f] for f in names] for r in S]); pt = A.mean(0); bs = np.array([A[rng.integers(len(S), size=len(S))].mean(0) for _ in range(4000)])
    d = {n_: dict(mean=round(float(pt[i]), 4), CI95=[round(float(np.percentile(bs[:, i], 2.5)), 4), round(float(np.percentile(bs[:, i], 97.5)), 4)]) for i, n_ in enumerate(names)}
    for i, n_ in enumerate(names[1:5], 1): rat = bs[:, 0] / np.maximum(bs[:, i], 1e-9); d['ratio_obs_over_' + n_] = dict(point=round(float(pt[0] / pt[i]), 3), CI95=[round(float(np.percentile(rat, 2.5)), 3), round(float(np.percentile(rat, 97.5)), 3)])
    look[f'k{k}'] = dict(n_games=len(S), **d)
json.dump(look, open(LOOK, 'w'), indent=1); print('LOOK TAKEN (once):', json.dumps(look)[:1500])
