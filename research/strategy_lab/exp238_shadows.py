#!/usr/bin/env python3
"""Exp 238: forward-only shadows. S245 = Scout #245 half-shrink vs cal_p log loss; S246 = Scout #246 near-tip mid vs cal_p log loss by league. Spec exp238_SPEC_shadows.md (hash in exp238_SHA256.txt).
PAPER, read-only on the tracker; writes only exp238_forward/.
  python3 exp238_shadows.py freeze --date D    append-only ledger of near-tip legs dated D, frozen before tip (revisions on later snapshots)
  python3 exp238_shadows.py score              forward score; one-shot look per shadow only when its trigger is met"""
import os, sys, json, hashlib, datetime, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np
import exp225_drift_dose as X
import exp228_band_control as B
L, M, F = X.L, X.M, X.F
FWD = os.path.join(H, 'exp238_forward'); FROZEN = os.path.join(FWD, 'frozen.jsonl'); FWD0 = '2026-12-09'; CLIP = (0.005, 0.995)
def canon(o): return json.dumps(o, sort_keys=True, separators=(',', ':'), default=float)
def ll(p, y): p = min(max(p, CLIP[0]), CLIP[1]); return -(y * np.log(p) + (1 - y) * np.log(1 - p))
def latest():
    d = {}
    if os.path.exists(FROZEN):
        for l in open(FROZEN):
            if l.strip(): j = json.loads(l); d[(j['ticker'], j['side'])] = j
    return d
def freeze(date):
    os.makedirs(FWD, exist_ok=True); now = datetime.datetime.now(F.PT); nowe = now.timestamp(); nt = B.near_tip_rows(); done = latest(); new = []
    for k in sorted(nt):
        lead, r = nt[k]
        if L.tkdate(k[0]) != date or X.ep(r['tip']) <= nowe: continue
        a, b = float(r['ask']), float(r['bid']); cp, mp = r.get('cal_p'), r.get('model_p')
        if cp is None or not (0 < b < a): continue
        mid = (a + b) / 2; sp = a - b; cp = float(cp); mp = None if mp is None else float(mp)
        s245 = bool(cp >= 0.80 and mp is not None); s246a = bool(cp >= 0.80 and sp <= 0.06 + 1e-9); s246b = bool(mid >= 0.80 and sp <= 0.06 + 1e-9)
        if not (s245 or s246a or s246b): continue
        prev = done.get(k)
        if prev is not None and prev['late_logged'] == r['logged_at']: continue
        big = bool(mp is not None and abs(cp - mp) > 0.03 + 1e-9); ph = (mp + 0.5 * (cp - mp)) if big else cp
        ent = dict(ticker=k[0], side=k[1], game=M.gk(k[0]), legdate=date, tip=r['tip'], sport=r.get('sport'), market=r.get('market'), cal_method=r.get('cal_method'), late_logged=r['logged_at'], lead_h=round(lead, 3), ask=a, bid=b, mid=round(mid, 4), spread=round(sp, 4), cal_p=cp, model_p=mp, p_half=round(ph, 6), big_move=big,
                   direction=(None if not big else ('RAISED' if cp > mp else 'LOWERED')), s245=s245, s246A=s246a, s246B=s246b, frozen_at=now.isoformat(timespec='seconds'), revision=0 if prev is None else prev['revision'] + 1)
        ent['entry_sha256'] = hashlib.sha256(canon(ent).encode()).hexdigest(); new.append(ent)
    with open(FROZEN, 'a') as fh:
        for e in new: fh.write(json.dumps(e, default=float) + '\n')
    row = dict(ts=F.now_pt(), cmd='freeze', date=date, n_new=len(new), n_new_s245=sum(e['s245'] for e in new), n_new_big_move=sum(e['big_move'] and e['s245'] for e in new), n_new_s246A=sum(e['s246A'] for e in new), n_new_s246B=sum(e['s246B'] for e in new),
               n_ledger_total=len(latest()), ledger_sha256=hashlib.sha256(open(FROZEN, 'rb').read()).hexdigest() if os.path.exists(FROZEN) else None)
    open(os.path.join(FWD, 'freeze_log.jsonl'), 'a').write(json.dumps(row) + '\n'); print(json.dumps(row, indent=1))
def cov(S):
    ds = sorted({x['legdate'] for x in S}); return dict(n=len(S), games=len({x['game'] for x in S}), date_min=ds[0] if ds else None, date_max=ds[-1] if ds else None, n_days=len(ds), flag='TOO SHORT (n_days<14)' if len(ds) < 14 else 'ok')
def dstat(S, f):
    """paired d = LL(cal_p) - f(x) ; positive = challenger better"""
    if not S: return dict(n=0)
    d = [ll(x['cal_p'], x['y']) - f(x) for x in S]; m, ci = X.boot_mean(d, [x['game'] for x in S]); return dict(cov(S), mean_d=round(m, 5), CI95_game=[round(ci[0], 5), round(ci[1], 5)], LL_cal=round(float(np.mean([ll(x['cal_p'], x['y']) for x in S])), 5))
def score():
    os.makedirs(FWD, exist_ok=True); now = datetime.datetime.now(F.PT).timestamp(); A = [r for r in latest().values() if r['legdate'] >= FWD0 and X.ep(r['tip']) < now]
    ym, nget = X.settle([dict(ticker=r['ticker'], side=r['side'], tip=r['tip']) for r in A]); S = []
    for r in A:
        y = ym(r['ticker'], r['side'])
        if y is not None: S.append(dict(r, y=y))
    row = dict(ts=F.now_pt(), cmd='score', n_ledger=len(latest()), n_past_tip=len(A), n_settled=len(S), public_GET_needed=nget)
    big = [x for x in S if x['s245'] and x['big_move']]; row['S245_big_move_settled'] = cov(big); row['S245_direction_counts'] = dict(collections.Counter(x['direction'] for x in big))
    pa = [x for x in S if x['s246A']]; row['S246A_settled'] = cov(pa); row['S246A_by_sport'] = {s: len([x for x in pa if x['sport'] == s]) for s in sorted({x['sport'] for x in pa})}
    pb = [x for x in S if x['s246B']]; row['S246B_settled'] = cov(pb)
    for nm, grp, need, f in (('245', big, 1000, lambda x: ll(x['p_half'], x['y'])), ('246', pa, 1000, lambda x: ll(x['mid'], x['y']))):
        trig = len(grp) >= need and len({x['legdate'] for x in grp}) >= 10; lf = os.path.join(FWD, f'LOOK_{nm}.json')
        if not trig: row[f'look_{nm}'] = f'REFUSED: one-shot look needs >= {need} settled legs and >= 10 dates; have {len(grp)} legs, {len({x["legdate"] for x in grp})} dates. Descriptive counts only.'; continue
        if os.path.exists(lf): row[f'look_{nm}'] = 'LOOK ALREADY TAKEN; refuse second look'; continue
        if nm == '245':
            pool = dstat(big, f); ra = dstat([x for x in big if x['direction'] == 'RAISED'], f); lo = dstat([x for x in big if x['direction'] == 'LOWERED'], f)
            keep = bool(pool['n'] and pool['mean_d'] > 0 and pool['CI95_game'][0] > 0 and ra.get('n') and lo.get('n') and ra['mean_d'] > 0 and lo['mean_d'] > 0); res = dict(pooled=pool, RAISED=ra, LOWERED=lo, KEEP=keep, cells_counted_in_m=3)
        else:
            pool = dstat(pa, f); sp = {s: dstat([x for x in pa if x['sport'] == s], f) for s in sorted({x['sport'] for x in pa}) if len([x for x in pa if x['sport'] == s]) >= 50}; secB = dstat(pb, f)
            big_sp = [s for s, v in sp.items() if v['n'] >= 200]; ok = bool(pool['mean_d'] > 0 and pool['CI95_game'][0] > 0 and all(sp[s]['mean_d'] > 0 for s in big_sp)); res = dict(pooled=pool, by_sport=sp, universeB_pooled=secB, MID_BEATS_CAL=ok, cells_counted_in_m=1 + len(sp) + 1)
        json.dump(dict(ts=row['ts'], result=res), open(lf, 'w'), indent=1, default=float); row[f'look_{nm}'] = dict(taken=True, **res)
    open(os.path.join(FWD, 'score_log.jsonl'), 'a').write(json.dumps(row, default=float) + '\n'); print(json.dumps(row, indent=1, default=float)[:3500])
if __name__ == '__main__':
    c = sys.argv[1] if len(sys.argv) > 1 else ''
    if c == 'freeze': freeze(sys.argv[sys.argv.index('--date') + 1])
    elif c == 'score': score()
    else: print(__doc__)
