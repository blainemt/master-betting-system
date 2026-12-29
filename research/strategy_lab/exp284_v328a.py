#!/usr/bin/env python3
"""Exp 284 (V-328a): NBA crew tercile vs KXNBAPTS ladders, NO side. Spec exp284_SPEC_v328a_props.md (hash exp284_SHA256.txt). PAPER; snapshots.db mode=ro.
  python3 research/strategy_lab/exp284_v328a.py retro      IN-SAMPLE Nov 22-Dec 8
  python3 research/strategy_lab/exp284_v328a.py forward    incremental ro scan (tip >= 2026-12-10) -> exp284_forward/ladders.json; score with exp271_forward/refs (pre-tip captures); one look at 14 dates & 100 HIGH+LOW games"""
import os, sys, json, sqlite3, datetime, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.path.insert(0, os.path.join(H, '..', 'bugs')); sys.dont_write_bytecode = True
import numpy as np
import exp271_idea328 as R
X, E65 = R.X, R.E65; FW = os.path.join(H, 'exp284_forward')
def scan(lo, hi, last_id, St):
    c = sqlite3.connect(R.DB, uri=True, timeout=60); mx = last_id
    for i, ke, st, fa, yb, ya, tk, pn in c.execute("select id,kalshi_event,start_utc,fetched_at,yes_bid,yes_ask,ticker,player_norm from kalshi_ladder_snapshot where id>? and series='KXNBAPTS'", (last_id,)):
        mx = max(mx, i)
        if not st or not ke or yb is None or ya is None or not (0 < yb < ya < 1): continue
        gd, code = R.evdate(ke)
        if not (lo <= gd <= hi): continue
        lead = (datetime.datetime.fromisoformat(st).timestamp() - datetime.datetime.fromisoformat(fa).timestamp()) / 3600
        if not (0 < lead <= 3): continue
        cur = St.setdefault(tk, None)
        if cur is None or fa > cur[2]: St[tk] = [float(yb), float(ya), fa, ke, gd, code, pn, st]
    return mx
def crews(refdir, forward, tips):
    P = json.load(open(os.path.join(H, 'exp271_forward', 'frozen_crew.json'))); rt = P['ratings']; caps = {}
    for fn in sorted(os.listdir(refdir)):
        j = json.load(open(os.path.join(refdir, fn))); ct = datetime.datetime.fromisoformat(j['manifest']['capture_utc']).timestamp()
        for g in j['games']: caps.setdefault((g['date'], g['away'] + g['home']), []).append((ct, g['officials']))
    out = {}
    for k, tst in tips.items():
        cc = caps.get(k)
        if not cc: continue
        if forward: cc = [x for x in cc if x[0] < tst]
        if not cc: continue
        rr = [rt[o] for o in max(cc)[1] if o in rt]
        if len(rr) < 2: continue
        cs = float(np.mean(rr)); out[k] = 'HIGH' if cs > P['cut_hi'] else ('LOW' if cs < P['cut_lo'] else 'MID')
    return out
class Reg: n = 0
def dif(A, B_, label):
    Reg.n += 1
    if len(A) < 3 or len(B_) < 3: return dict(label=label, n_a=len(A), n_b=len(B_), note='too few')
    d, ci = X.boot_diff([x['e'] for x in A], [x['game'] for x in A], [x['e'] for x in B_], [x['game'] for x in B_])
    return dict(label=label, **R.info(A + B_), n_a=len(A), n_b=len(B_), games_a=len({x['game'] for x in A}), games_b=len({x['game'] for x in B_}), e_a_c=X.pp(np.mean([x['e'] for x in A])), e_b_c=X.pp(np.mean([x['e'] for x in B_])), diff_c=X.pp(d), CI95_game=[X.pp(ci[0]), X.pp(ci[1])])
def score(St, refdir, forward, outdir):
    import settle_status as SS
    today = str(R.now().astimezone(R.ET).date()); cov = collections.Counter()
    rows = {tk: v for tk, v in St.items() if v and (not forward or v[4] < today)}
    tips = {(v[4], v[5]): datetime.datetime.fromisoformat(v[7]).timestamp() for v in rows.values()}; terc = crews(refdir, forward, tips)
    res, voids = SS.load_known(); r2, _ = E65.results()
    for k, v in r2.items(): res.setdefault(k, v)
    use = {tk: v for tk, v in rows.items() if (v[4], v[5]) in terc}; cov['tickers'] = len(rows); cov['tickers_with_crew'] = len(use)
    need = sorted(t for t in use if t not in res and t not in voids)
    if need: r = SS.settle_status(need, res=res, voids=voids, label='exp284'); cov['settle_gets'] = r.get('status_gets')
    L = []
    for tk, (yb, ya, fa, ke, gd, code, pn, st) in use.items():
        r = res.get(tk)
        if r not in ('yes', 'no'): cov['unsettled_or_void'] += 1; continue
        mid = (yb + ya) / 2
        if not (0.03 < mid < 0.97): continue
        t = terc[(gd, code)]
        for side, ask in (('no', 1 - yb), ('yes', ya)):
            y = 1.0 if r == side else 0.0; L.append(dict(side=side, terc=t, e=X.e_leg(y, ask), y=y, ask=ask, game=ke, legdate=gd, pg=(ke, pn), mid=mid))
    NO = [x for x in L if x['side'] == 'no']; YES = [x for x in L if x['side'] == 'yes']; Reg.n = 0
    out = dict(ts=R.now().isoformat(timespec='seconds'), mode='forward' if forward else 'retro IN-SAMPLE', coverage=dict(cov), games_by_tercile=dict(collections.Counter(v for v in terc.values())))
    out['P1_PRIMARY_NO_LOW_minus_HIGH'] = dif([x for x in NO if x['terc'] == 'LOW'], [x for x in NO if x['terc'] == 'HIGH'], 'NO e LOW - HIGH')
    by = {}
    for x in NO:
        if x['pg'] not in by or abs(x['mid'] - .5) < abs(by[x['pg']]['mid'] - .5): by[x['pg']] = x
    N1 = list(by.values()); out['S1_one_NO_per_player_game'] = dif([x for x in N1 if x['terc'] == 'LOW'], [x for x in N1 if x['terc'] == 'HIGH'], 'one per player-game')
    out['S2_YES_HIGH_minus_LOW'] = dif([x for x in YES if x['terc'] == 'HIGH'], [x for x in YES if x['terc'] == 'LOW'], 'YES e HIGH - LOW')
    out['S3_NO_LOW_minus_rest'] = dif([x for x in NO if x['terc'] == 'LOW'], [x for x in NO if x['terc'] != 'LOW'], 'NO e LOW - (MID+HIGH)')
    out['desc_NO_by_tercile'] = {k: dict(n=len(S), games=len({x['game'] for x in S}), e_c=X.pp(np.mean([x['e'] for x in S])) if S else None, hit=round(float(np.mean([x['y'] for x in S])), 4) if S else None, ask=round(float(np.mean([x['ask'] for x in S])), 4) if S else None) for k in ('LOW', 'MID', 'HIGH') for S in [[x for x in NO if x['terc'] == k]]}
    gl = {x['game'] for x in NO if x['terc'] != 'MID'}; nd = len({x['legdate'] for x in NO}); out['gate'] = dict(n_dates=nd, high_low_games=len(gl), gate_met=bool(forward and nd >= 14 and len(gl) >= 100)); out['cells'] = Reg.n
    lf = os.path.join(outdir, 'LOOK.json')
    if out['gate']['gate_met'] and not os.path.exists(lf):
        p = out['P1_PRIMARY_NO_LOW_minus_HIGH']; out['verdict'] = 'PASS' if p['CI95_game'][0] > 0 else ('KILL' if p['diff_c'] <= 0 else 'INCONCLUSIVE'); json.dump(out, open(lf, 'w'), indent=1, default=float)
    os.makedirs(outdir, exist_ok=True); open(os.path.join(outdir, 'score_log.jsonl'), 'a').write(json.dumps(out, default=float) + '\n'); print(json.dumps(out, default=float, indent=0)[:6000])
def retro():
    St = {}; scan('2026-11-22', '2026-12-08', 3300000, St); score(St, os.path.join(H, 'exp271_retro', 'refs'), False, os.path.join(H, 'exp284_retro'))
def forward():
    os.makedirs(FW, exist_ok=True); sf = os.path.join(FW, 'ladders.json'); S = json.load(open(sf)) if os.path.exists(sf) else dict(last_id=6200000, t={})
    S['last_id'] = scan('2026-12-10', '9999', S['last_id'], S['t']); json.dump(S, open(sf, 'w')); score(S['t'], os.path.join(H, 'exp271_forward', 'refs'), True, FW)
if __name__ == '__main__': dict(retro=retro, forward=forward)[sys.argv[1]]()
