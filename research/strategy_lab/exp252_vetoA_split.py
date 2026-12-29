#!/usr/bin/env python3
"""Exp 252: Blindspots pass 97 Veto A split. Spec exp252_SPEC_vetoA_split.md (hash exp252_SHA256.txt). PAPER, read-only.
  python3 exp252_vetoA_split.py score | freeze --date D | fwd_score"""
import os, sys, json, hashlib, datetime, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np
import exp225_drift_dose as X
import exp228_band_control as B
F, M, L = X.F, X.M, X.L
FWD = os.path.join(H, 'exp252_forward'); FROZEN = os.path.join(FWD, 'frozen.jsonl'); FWD0 = '2026-12-09'; IN = ('2026-12-03', '2026-12-08')
BK = [('<-3', -9, -0.03), ('[-3,+3)', -0.03, 0.03), ('[+3,+5)', 0.03, 0.05), ('>=+5', 0.05, 9)]
class Reg: n = 0
def bucket(g):
    for nm, lo, hi in BK:
        if lo - 1e-9 <= g < hi - 1e-9: return nm
def opg(S):
    b = {}
    for x in S:
        h = hashlib.sha1(f"{x['ticker']}|{x['side']}".encode()).hexdigest()
        if x['game'] not in b or h < b[x['game']][0]: b[x['game']] = (h, x)
    return [v[1] for v in b.values()]
def cl(S, label):
    Reg.n += 1
    if not S: return dict(label=label, n=0)
    g = [x['game'] for x in S]; dd = [x['legdate'] for x in S]; v = [x['e'] for x in S]; m, cg = X.boot_mean(v, g); _, cd = X.boot_mean(v, dd)
    return dict(label=label, n=len(S), n_games=len(set(g)), date_min=min(dd), date_max=max(dd), n_days=len(set(dd)), flag='TOO SHORT (n_days<14)' if len(set(dd)) < 14 else 'ok', hit=round(float(np.mean([x['y'] for x in S])), 4), ask=round(float(np.mean([x['ask'] for x in S])), 4), e_c=X.pp(m), CI95_game=[X.pp(cg[0]), X.pp(cg[1])], CI95_date=[X.pp(cd[0]), X.pp(cd[1])])
def rows(date_ok, need_future=False):
    nt = B.near_tip_rows(); now = datetime.datetime.now(F.PT).timestamp(); out = []
    for (tk, sd), (lead, r) in nt.items():
        d = L.tkdate(tk); a, b = r.get('ask'), r.get('bid')
        if not d or not date_ok(d) or a is None or r.get('model_p') is None: continue
        a = float(a)
        if not (0.78 - 1e-9 <= a <= 0.97 + 1e-9): continue
        if need_future and X.ep(r['tip']) <= now: continue
        out.append(dict(ticker=tk, side=sd, game=M.gk(tk), legdate=d, sport=r.get('sport'), market=r.get('market'), tip=r['tip'], late_logged=r['logged_at'], lead_h=round(lead, 3), ask=a, bid=b, model_p=float(r['model_p']), cal_p=None if r.get('cal_p') is None else float(r['cal_p'])))
    return out
def settle(U):
    res, cp = F.results(); n = F.settle_public(sorted({x['ticker'] for x in U}), res, cp, max_get=50000); S = []
    for x in U:
        if res.get(x['ticker']) in ('yes', 'no'): y = 1.0 if res[x['ticker']] == x['side'] else 0.0; S.append(dict(x, y=y, e=X.e_leg(y, x['ask'])))
    return S, n
def score():
    Reg.n = 0; U = rows(lambda d: IN[0] <= d <= IN[1]); S, n = settle(U); out = dict(spec='exp252_SPEC_vetoA_split.md', run_at=F.now_pt(), n_rows=len(U), n_settled=len(S), public_GET=n, by_sport=dict(collections.Counter(x['sport'] for x in S)))
    for src, sports in (('model_p', ('ALL', 'nba', 'nhl', 'ncaab')), ('cal_p', ('ALL', 'ncaab'))):
        o = {}
        for sp in sports:
            W = [dict(x, b=bucket(x[src] - x['ask'])) for x in S if x[src] is not None and (sp == 'ALL' or x['sport'] == sp)]
            for nm, _, _ in BK:
                Z = [x for x in W if x['b'] == nm]; o[f'{sp}|{nm}|all'] = cl(Z, f'{src} {sp} {nm} all legs'); o[f'{sp}|{nm}|opg'] = cl(opg(Z), f'{src} {sp} {nm} opg')
            A = [x for x in W if x['b'] == '[+3,+5)']; K = [x for x in W if x['b'] == '[-3,+3)']; Reg.n += 1
            if A and K:
                d, cg = X.boot_diff([x['e'] for x in A], [x['game'] for x in A], [x['e'] for x in K], [x['game'] for x in K]); o[f'{sp}|contrast_[+3,+5)_minus_[-3,+3)'] = dict(diff_c=X.pp(d), CI95_game=[X.pp(cg[0]), X.pp(cg[1])], n_a=len(A), n_b=len(K))
        out[src] = o
    out['cal_p_within_3pp_counts_uncounted'] = {sp: dict(n=sum(1 for x in S if x['sport'] == sp and x['cal_p'] is not None), within=sum(1 for x in S if x['sport'] == sp and x['cal_p'] is not None and abs(x['cal_p'] - x['ask']) < 0.03)) for sp in ('nba', 'nhl', 'ncaab')}
    out['m'] = dict(cells=Reg.n); json.dump(out, open(os.path.join(H, 'exp252_vetoA_split_results.json'), 'w'), indent=1, default=float)
    t = [f"# Exp 252 ({out['run_at']}) Veto A split; cells {Reg.n}; rows {len(U)} settled {len(S)} by sport {out['by_sport']}", f"cal_p within 3pp: {out['cal_p_within_3pp_counts_uncounted']}"]
    for src in ('model_p', 'cal_p'):
        for k, r in out[src].items():
            t.append(f"- {src} {k}: " + (f"n {r.get('n')} games {r.get('n_games')} {r.get('date_min')}..{r.get('date_max')} days {r.get('n_days')} hit {r.get('hit')} ask {r.get('ask')} e {r.get('e_c')} g{r.get('CI95_game')} d{r.get('CI95_date')}" if 'diff_c' not in r else json.dumps(r)))
    open(os.path.join(H, 'exp252_vetoA_split_results.md'), 'w').write('\n'.join(t) + '\n'); print('\n'.join(t))
def latest():
    d = {}
    if os.path.exists(FROZEN):
        for l in open(FROZEN):
            if l.strip(): j = json.loads(l); d[(j['ticker'], j['side'])] = j
    return d
def freeze(date):
    if date < FWD0: print('refused'); return
    os.makedirs(FWD, exist_ok=True); U = [x for x in rows(lambda d: d == date, need_future=True) if bucket(x['model_p'] - x['ask']) in ('[-3,+3)', '[+3,+5)')]; done = latest(); new = []; now = F.now_pt()
    for x in U:
        prev = done.get((x['ticker'], x['side']))
        if prev is not None and prev['late_logged'] == x['late_logged']: continue
        e = dict(x, bucket=bucket(x['model_p'] - x['ask']), frozen_at=now, revision=0 if prev is None else prev['revision'] + 1); e['entry_sha256'] = hashlib.sha256(json.dumps(e, sort_keys=True, default=float).encode()).hexdigest(); new.append(e)
    with open(FROZEN, 'a') as fh:
        for e in new: fh.write(json.dumps(e, default=float) + '\n')
    Lt = latest(); row = dict(ts=now, cmd='freeze', date=date, n_new=len(new), n_new_by_bucket=dict(collections.Counter(e['bucket'] for e in new)), n_ledger=len(Lt), ledger_by_bucket=dict(collections.Counter(e['bucket'] for e in Lt.values())), ledger_sha256=hashlib.sha256(open(FROZEN, 'rb').read()).hexdigest() if os.path.exists(FROZEN) else None)
    open(os.path.join(FWD, 'freeze_log.jsonl'), 'a').write(json.dumps(row) + '\n'); print(json.dumps(row, indent=1))
def fwd_score():
    os.makedirs(FWD, exist_ok=True); now = datetime.datetime.now(F.PT).timestamp(); A = [r for r in latest().values() if r['legdate'] >= FWD0 and X.ep(r['tip']) < now]; S, n = settle(A)
    Y = opg([x for x in S if x['bucket'] == '[+3,+5)']); K = opg([x for x in S if x['bucket'] == '[-3,+3)'])
    row = dict(ts=F.now_pt(), cmd='fwd_score', n_ledger=len(latest()), n_past_tip=len(A), n_settled=len(S), public_GET=n, b35_opg=dict(n=len(Y), games=len({x['game'] for x in Y}), dates=len({x['legdate'] for x in Y})), b33_opg=dict(n=len(K)))
    trig = len(Y) >= 150 and len({x['game'] for x in Y}) >= 40 and len({x['legdate'] for x in Y}) >= 10; lf = os.path.join(FWD, 'LOOK.json')
    if os.path.exists(lf): row['look'] = 'REFUSED: one-shot look already taken'; row['LOOK_on_file'] = json.load(open(lf))
    elif not trig: row['look'] = f"REFUSED: look needs [+3,+5) opg >= 150 legs, >= 40 games, >= 10 dates; have {row['b35_opg']}. Counts only."
    else:
        Reg.n = 0; look = dict(b35=cl(Y, 'fwd [+3,+5) opg'), b33=cl(K, 'fwd [-3,+3) opg')); d, cg = X.boot_diff([x['e'] for x in Y], [x['game'] for x in Y], [x['e'] for x in K], [x['game'] for x in K]); look['contrast'] = dict(diff_c=X.pp(d), CI95_game=[X.pp(cg[0]), X.pp(cg[1])])
        b = look['b35']; look['verdict'] = 'GATE3-CHANGE-SUPPORTED' if (b['e_c'] < 0 and b['CI95_game'][1] < 0 and b['CI95_date'][1] < 0) else 'NO GATE3 CHANGE'; look['counted_cells'] = 3; json.dump(look, open(lf, 'w'), indent=1); row['look'] = look
    open(os.path.join(FWD, 'score_log.jsonl'), 'a').write(json.dumps(row, default=float) + '\n'); print(json.dumps(row, indent=1, default=float))
if __name__ == '__main__':
    c = sys.argv[1] if len(sys.argv) > 1 else ''
    if c == 'freeze': freeze(sys.argv[sys.argv.index('--date') + 1])
    else: {'score': score, 'fwd_score': fwd_score}.get(c, lambda: print(__doc__))()
