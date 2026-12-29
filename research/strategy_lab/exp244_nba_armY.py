#!/usr/bin/env python3
"""Exp 244: IDEA-313 NBA ARM-Y vs ARM-REST forward ledger. Spec exp244_SPEC_nba_armY.md (hash exp244_SHA256.txt). PAPER, read-only.
  python3 exp244_nba_armY.py freeze --date D   (D >= 2026-12-10; run repeatedly in the 6h before tips)
  python3 exp244_nba_armY.py score"""
import os, sys, json, sqlite3, hashlib, datetime, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np
import exp225_drift_dose as X
import exp239_nba_threes_tails as A9
F, M, L = X.F, X.M, X.L
ROOT = os.path.abspath(os.path.join(H, '..', '..')); LOG = os.path.join(ROOT, 'research', 'forward_tracker', 'log.jsonl'); FWD = os.path.join(H, 'exp244_forward'); FROZEN = os.path.join(FWD, 'frozen.jsonl'); FWD0 = '2026-12-10'; PT = A9.PT
MK = {'player_points', 'player_rebounds', 'player_assists', 'player_threes'}
def canon(o): return json.dumps(o, sort_keys=True, separators=(',', ':'), default=float)
def latest():
    d = {}
    if os.path.exists(FROZEN):
        for l in open(FROZEN):
            if l.strip(): j = json.loads(l); d[(j['ticker'], j['side'])] = j
    return d
def rung(t):
    try: return int(t.split('-')[-1])
    except ValueError: return None
def pkey(t):
    p = t.split('-'); return (p[0], p[1], p[2]) if len(p) == 4 else None
def ladder_lowest(event_ids, nowe):
    c = sqlite3.connect(A9.DB, uri=True, timeout=60); since = datetime.datetime.fromtimestamp(nowe - 3 * 3600, datetime.timezone.utc).isoformat(); last = {}
    for ev in event_ids:
        for tk, yb, ya, fa in c.execute("select ticker,yes_bid,yes_ask,fetched_at from kalshi_ladder_snapshot where event_id=? and fetched_at>=?", (str(ev), since)):
            if tk not in last or fa > last[tk][2]: last[tk] = (yb, ya, fa)
    low = {}; seen = set()
    for tk, (yb, ya, fa) in last.items():
        k = pkey(tk); rg = rung(tk)
        if not k or rg is None: continue
        seen.add(k)
        if yb is None or ya is None or not (0 < yb < ya < 1): continue
        mid = (yb + ya) / 2
        if 0.80 - 1e-9 <= mid < 0.99 - 1e-9 and rg < low.get(k, 10 ** 9): low[k] = rg
    return low, seen
def freeze(date):
    if date < FWD0: print(f'refused: ledger starts {FWD0} (no Dec 9 NBA predictions; see spec)'); return
    os.makedirs(FWD, exist_ok=True); now = datetime.datetime.now(PT); nowe = now.timestamp(); last = {}
    for l in open(LOG):
        if '"nba"' not in l: continue
        try: r = json.loads(l)
        except Exception: continue
        if r.get('sport') != 'nba' or r.get('market') not in MK or not r.get('player') or r.get('side') not in ('yes', 'no') or not r.get('tip') or not r.get('logged_at'): continue
        tip = X.ep(r['tip'])
        if tip <= nowe or datetime.datetime.fromtimestamp(tip, PT).strftime('%Y-%m-%d') != date: continue
        lead = (tip - X.ep(r['logged_at'])) / 3600.0
        if lead <= 0 or lead > 6: continue
        k = (r['ticker'], r['side'])
        if k not in last or lead < last[k][0]: last[k] = (lead, r)
    low, seen = ladder_lowest(sorted({str(r.get('game_id')) for _, r in last.values()}), nowe) if last else ({}, set())
    done = latest(); new = []
    for k in sorted(last):
        lead, r = last[k]; a, b = r.get('ask'), r.get('bid')
        if a is None or b is None or not (0 < b < a < 1): continue
        pick = r.get('floor') == '80'; prev = done.get(k)
        if prev is None and not pick: continue
        if prev is not None and prev['late_logged'] == r['logged_at']: continue
        pk = pkey(k[0]); rg = rung(k[0]); lw = low.get(pk); arm = 'ARM-Y' if (k[1] == 'yes' and lw is not None and rg == lw) else 'ARM-REST'
        ent = dict(ticker=k[0], side=k[1], game=M.gk(k[0]), game_id=r.get('game_id'), player=pk[2] if pk else r.get('player'), market=r.get('market'), legdate=date, tip=r['tip'], late_logged=r['logged_at'], lead_h=round(lead, 3), ask=float(a), bid=float(b), mid=round((a + b) / 2, 4), model_p=r.get('model_p'), cal_p=r.get('cal_p'), proj_min=r.get('proj_min'), pick=pick, rung=rg, lowest_inband_rung=lw, no_ladder=bool(pk not in seen), arm=arm, frozen_at=now.isoformat(timespec='seconds'), revision=0 if prev is None else prev['revision'] + 1)
        ent['entry_sha256'] = hashlib.sha256(canon(ent).encode()).hexdigest(); new.append(ent)
    with open(FROZEN, 'a') as fh:
        for e in new: fh.write(json.dumps(e, default=float) + '\n')
    Lt = latest(); row = dict(ts=F.now_pt(), cmd='freeze', date=date, n_new=len(new), n_new_armY=sum(1 for e in new if e['pick'] and e['arm'] == 'ARM-Y'), n_new_armREST=sum(1 for e in new if e['pick'] and e['arm'] == 'ARM-REST'), n_ledger=len(Lt), n_ledger_picks=sum(1 for e in Lt.values() if e['pick']), ledger_sha256=hashlib.sha256(open(FROZEN, 'rb').read()).hexdigest() if os.path.exists(FROZEN) else None)
    open(os.path.join(FWD, 'freeze_log.jsonl'), 'a').write(json.dumps(row) + '\n'); print(json.dumps(row, indent=1))
def opg(S):
    best = {}
    for x in S:
        k = (x['game'], x['player']); h = hashlib.sha1(f"{x['ticker']}|{x['side']}".encode()).hexdigest()
        if k not in best or h < best[k][0]: best[k] = (h, x)
    return [v[1] for v in best.values()]
def build(legs, stop):
    cur = []; P = 1.0; used = set()
    for x in sorted(legs, key=lambda x: hashlib.sha1(f"{x['ticker']}|{x['side']}".encode()).hexdigest()):
        if x['player'] in used: continue
        cur.append(x); used.add(x['player']); P *= x['ask']
        if P <= stop + 1e-12: return cur, P
    return None, None
def cl(S, label):
    if not S: return dict(label=label, n=0)
    g = [x['game'] for x in S]; dd = [x['legdate'] for x in S]; v = [x['e'] for x in S]; m, cg = X.boot_mean(v, g); _, cd = X.boot_mean(v, dd)
    return dict(label=label, n=len(S), n_games=len(set(g)), date_min=min(dd), date_max=max(dd), n_days=len(set(dd)), flag='TOO SHORT (n_days<14)' if len(set(dd)) < 14 else 'ok', hit=round(float(np.mean([x['y'] for x in S])), 4), ask=round(float(np.mean([x['ask'] for x in S])), 4), e_c=X.pp(m), CI95_game=[X.pp(cg[0]), X.pp(cg[1])], CI95_date=[X.pp(cd[0]), X.pp(cd[1])])
def score():
    os.makedirs(FWD, exist_ok=True); now = datetime.datetime.now(PT).timestamp(); A = [r for r in latest().values() if r['pick'] and r['legdate'] >= FWD0 and X.ep(r['tip']) < now]
    res, cp = F.results(); n = F.settle_public(sorted({r['ticker'] for r in A}), res, cp, max_get=50000); S = []; uns = 0
    for r in A:
        if res.get(r['ticker']) in ('yes', 'no'): y = 1.0 if res[r['ticker']] == r['side'] else 0.0; S.append(dict(r, y=y, e=X.e_leg(y, r['ask'])))
        else: uns += 1
    Y = opg([x for x in S if x['arm'] == 'ARM-Y']); R = opg([x for x in S if x['arm'] == 'ARM-REST'])
    row = dict(ts=F.now_pt(), cmd='score', n_ledger=len(latest()), n_picks_past_tip=len(A), n_settled=len(S), unsettled_or_scalar=uns, public_GET_needed=n, armY_opg=dict(n=len(Y), games=len({x['game'] for x in Y}), dates=len({x['legdate'] for x in Y})), armREST_opg=dict(n=len(R), games=len({x['game'] for x in R}), dates=len({x['legdate'] for x in R})))
    T = []
    for d in sorted({x['legdate'] for x in S}):
        ty, py = build([x for x in Y if x['legdate'] == d], 0.10)
        if ty is None or py < 0.02 - 1e-12: T.append(dict(date=d, armY=None)); continue
        tr, pr = build([x for x in R if x['legdate'] == d], py)
        def tk(t, p):
            if t is None: return None
            return dict(legs=len(t), multiple=round(1 / p, 2), cost_incl_fee=round(p + 0.07 * p * (1 - p), 4), win=bool(all(x['y'] == 1.0 for x in t)), p_from_mids=round(float(np.prod([x['mid'] for x in t])), 4))
        T.append(dict(date=d, armY=tk(ty, py), armREST=tk(tr, pr)))
    row['paper_tickets'] = T
    trig = len(Y) >= 300 and len({x['game'] for x in Y}) >= 40 and len({x['legdate'] for x in Y}) >= 10; lf = os.path.join(FWD, 'LOOK.json')
    if os.path.exists(lf): row['look'] = 'REFUSED: one-shot look already taken'; row['LOOK_on_file'] = json.load(open(lf))
    elif not trig: row['look'] = f"REFUSED: look needs ARM-Y >= 300 legs, >= 40 games, >= 10 dates; have {row['armY_opg']}. Counts only."
    else:
        look = dict(ARM_Y=cl(Y, 'ARM-Y e at ask (opg)'), ARM_REST=cl(R, 'ARM-REST e at ask (opg)'))
        d, cg = X.boot_diff([x['e'] for x in Y], [x['game'] for x in Y], [x['e'] for x in R], [x['game'] for x in R]); _, cd = X.boot_diff([x['e'] for x in Y], [x['legdate'] for x in Y], [x['e'] for x in R], [x['legdate'] for x in R])
        look['Y_minus_REST_c'] = dict(diff=X.pp(d), CI95_game=[X.pp(cg[0]), X.pp(cg[1])], CI95_date=[X.pp(cd[0]), X.pp(cd[1])])
        look['verdict'] = 'PASS' if (d > 0 and cg[0] > 0 and look['ARM_Y']['e_c'] >= 0) else ('KILL' if d <= 0 else 'INCONCLUSIVE'); look['counted_cells'] = 3; json.dump(look, open(lf, 'w'), indent=1); row['look'] = look
    open(os.path.join(FWD, 'score_log.jsonl'), 'a').write(json.dumps(row, default=float) + '\n'); print(json.dumps(row, indent=1, default=float))
if __name__ == '__main__':
    c = sys.argv[1] if len(sys.argv) > 1 else ''
    if c == 'freeze': freeze(sys.argv[sys.argv.index('--date') + 1])
    elif c == 'score': score()
    else: print(__doc__)
