#!/usr/bin/env python3
"""Exp 292 (IDEA-337 rich-rung veto: ask >= LOO ladder fit + 4c; V-337b placed-receipt counts). Spec exp292_SPEC_idea337.md (hash exp292_SHA256.txt). PAPER; read-only on exp281 ledgers/data, exp279 ledger, snapshots.db (ro), tracker, receipts.
Repo root (run settle_status prewarm first; run AFTER the routine's exp281_idea334.py freeze):
  python3 research/strategy_lab/exp292_idea337.py insample   IN-SAMPLE descriptive + placed receipts since Nov 22 -> exp292_results.json
  python3 research/strategy_lab/exp292_idea337.py freeze     NBA prop ladders, game date >= Dec 10 and < today -> exp292_forward/nba_frozen.jsonl (write-once per event/player/series; ro snapshots.db scan)
  python3 research/strategy_lab/exp292_idea337.py score      forward cells (CBB from exp281_forward/frozen.jsonl read-only, NBA from nba_frozen) -> score_log.jsonl, LOOK_<cell>.json once each"""
import os, sys, json, math, datetime, collections, warnings
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.path.insert(0, os.path.join(H, '..', 'bugs')); sys.dont_write_bytecode = True; warnings.filterwarnings('ignore')
import numpy as np
import exp278_veto as V
import exp281_idea334 as E281
import exp289_v334a as E289
M, X, E65, F, S7 = V.M, V.X, V.E65, V.F, V.S7; ROOT = E65.ROOT; PT = E65.PT; FW = os.path.join(H, 'exp292_forward'); DD = os.path.join(H, 'exp292_data'); FWD0 = '2026-12-10'; RICH = 0.04; BARRED = ('2026-11-28', '2026-11-29')
SPORTS = ('CBB_SPREAD', 'CBB_TOTAL', 'NBA_PROPS')
def sport(x): return 'CBB_' + x['mkt'] if x['mkt'] in ('SPREAD', 'TOTAL') else 'NBA_PROPS'
def resall():
    import settle_status as SS
    res, voids = SS.load_known(); r2, _ = E65.results()
    for k, v in r2.items(): res.setdefault(k, v)
    return res, voids
def vdesc(S, fam):
    c = M.mean_cell(S)
    if len(S) >= 3:
        pf = [x['ask'] - x['resid_' + fam] for x in S]; m, ci = X.boot_mean([x['y'] - p for x, p in zip(S, pf)], [x['game'] for x in S])
        c.update(mean_P_fit=round(float(np.mean(pf)), 4), hit_minus_P_fit_pp=X.pp(m), CI_hit_minus_P_fit=[X.pp(ci[0]), X.pp(ci[1])], mean_resid_c=X.pp(float(np.mean([x['resid_' + fam] for x in S]))))
    return c
def cells(L):
    out = {}
    for fam in ('normal', 't5'):
        for sp in SPORTS + ('POOLED',):
            for side in (('yes', 'no') if sp != 'POOLED' else ('all',)):
                S = [x for x in L if x['resid_' + fam] is not None and (sp == 'POOLED' or (sport(x) == sp and x['side'] == side))]
                K = [x for x in S if x['resid_' + fam] < RICH]; Vt = [x for x in S if x['resid_' + fam] >= RICH]
                out[f'{sp}_{side}_{fam}'] = dict(KEPT_minus_VETOED=dict(M.diff_cell(K, Vt), n_kept=len(K), n_vetoed=len(Vt)), VETOED=vdesc(Vt, fam), KEPT=vdesc(K, fam), mild_rich_0p5_to_2c=vdesc([x for x in S if 0.005 <= x['resid_' + fam] < 0.02], fam))
    out['m_cells'] = 7; return out
def nba_legs(L):
    legs, cov = E289.legs(L)
    for x in legs: x['mkt'] = x['mkt']
    return legs, cov
def phi(f1, f2):
    f1 = np.array(f1, bool); f2 = np.array(f2, bool); a = int((f1 & f2).sum()); b = int((f1 & ~f2).sum()); c = int((~f1 & f2).sum()); d = int((~f1 & ~f2).sum())
    return dict(n=len(f1), both=a, only_rich=b, only_305=c, neither=d, share_rich=round(float(f1.mean()), 4) if len(f1) else None, phi=round((a * d - b * c) / math.sqrt(max(1, (a + b) * (c + d) * (a + c) * (b + d))), 3), jaccard=round(a / max(1, a + b + c), 3))
def nba_tracker(lo, hi):
    last = {}
    for l in open(os.path.join(ROOT, 'research', 'forward_tracker', 'log.jsonl')):
        if '"nba"' not in l: continue
        try: r = json.loads(l)
        except Exception: continue
        if r.get('sport') != 'nba' or not str(r.get('market', '')).startswith('player_') or not r.get('tip') or not r.get('logged_at') or r.get('model_p') is None: continue
        a, b = r.get('ask'), r.get('bid')
        if a is None or b is None or a <= b or not (0.70 <= a <= 0.97): continue
        lead = (X.ep(r['tip'].replace('Z', '+00:00')) - X.ep(r['logged_at'].replace('Z', '+00:00'))) / 3600
        if lead <= 0 or lead > 3: continue
        d = datetime.datetime.fromisoformat(r['tip'].replace('Z', '+00:00')).astimezone(PT).strftime('%Y-%m-%d')
        if not (lo <= d <= hi): continue
        k = (r['ticker'], r['side'].lower())
        if k not in last or lead < last[k][0]: last[k] = (lead, float(r['model_p']) - float(a))
    return {k: v[1] for k, v in last.items()}
def overlap_tracker(L, g305):
    o = {}
    for fam in ('normal',):
        for sp in SPORTS:
            for side in ('yes', 'no'):
                J = [x for x in L if sport(x) == sp and x['side'] == side and x['resid_' + fam] is not None and (x['ticker'], x['side']) in g305]
                o[f'{sp}_{side}'] = phi([x['resid_' + fam] >= RICH for x in J], [g305[(x['ticker'], x['side'])] >= 0.03 - 1e-9 for x in J])
    return o
def loo_for(tk, side, ask, q, mkt):
    """LOO fit P for one ticker from quote dict q {ticker: [yb, ya, x]} (CBB) ; returns resid by family"""
    if tk not in q: return None
    x = q[tk][2]; others = {k: v for k, v in q.items() if k != tk}; r = {}
    for fam in ('normal', 't5'):
        if mkt == 'SPREAD':
            f = E281.fit_spread([(S7.team(k), v[2], (v[0] + v[1]) / 2) for k, v in others.items()], fam); tm = S7.team(tk)
            if f is None or tm not in f['teams']: r[fam] = None; continue
            py = float(E281.CDF[fam](((1.0 if tm == f['A'] else -1.0) * f['loc'] - x) / f['sc']))
        else:
            f = E281.fit_total([(v[2], (v[0] + v[1]) / 2) for v in others.values()], fam)
            if f is None: r[fam] = None; continue
            py = float(E281.CDF[fam]((f['T'] - x) / f['sc']))
        r[fam] = ask - (py if side == 'yes' else 1 - py)
    return r
def loo_nba(tk, side, ask, q, sr):
    if tk not in q: return None
    x = q[tk][2]; oth = [v for k, v in q.items() if k != tk]; r = {}
    for fam in ('normal', 't5'):
        f = E289.fit([v[2] for v in oth], [(v[0] + v[1]) / 2 for v in oth], fam, E289.SER[sr]); 
        if f is None: r[fam] = None; continue
        py = float(1 - E289.CDF[fam]((x - f[0]) / f[1])); r[fam] = ask - (py if side == 'yes' else 1 - py)
    return r
def placed(ev, nbaL, res, voids):
    import exp233_placed_veto as P233
    pl, diag = P233.collect(); cov = collections.Counter(); out = []; nidx = collections.defaultdict(dict)
    for (ke, plk, sr), (q, gd) in nbaL.items(): nidx[(ke, sr)][plk] = q
    for g in pl:
        tk = g['ticker']; side = (g['side'] or '').lower(); d = g['legdate'] or ''
        if d < '2026-11-22': continue
        pre = tk.split('-')[0]
        if pre in ('KXNCAAMBSPREAD', 'KXNCAAMBTOTAL'):
            cov['placed_cbb_ladder_mkt'] += 1; mkt = pre[len('KXNCAAMB'):]; e = ev.get(tk.split('-')[1])
            if d < '2026-12-01': cov['cbb_before_recorder_dec1'] += 1; continue
            if not e or mkt not in e: cov['cbb_no_recorder_event'] += 1; continue
            r = loo_for(tk, side, g['ask'], e[mkt]['q'], mkt); sp = 'CBB_' + mkt
        elif pre in E289.SER:
            cov['placed_nba_prop'] += 1; parts = tk.split('-'); ke = '-'.join(parts[:2]); q = nidx.get((ke, pre), {}).get(tk.rsplit('-', 1)[0])
            if q is None: cov['nba_no_ladder'] += 1; continue
            r = loo_nba(tk, side, g['ask'], q, pre); sp = 'NBA_PROPS'; mkt = pre
        else: continue
        if r is None or r.get('normal') is None: cov[sp + '_no_loo_fit'] += 1; continue
        out.append(dict(ticker=tk, side=side, ask=g['ask'], mkt=mkt, sp=sp, resid_normal=r['normal'], resid_t5=r['t5'], game=g['game'], legdate=d, n_tickets=g['n_tickets'], barred=d in BARRED))
    S, un = V.settle_legs(out, res, voids, 'exp292_placed'); o = dict(coverage=dict(cov, with_resid=len(out), settled=len(S), unsettled=un, placed_tickets=diag.get('placed_tickets')))
    for bar in (False, True):
        T = [x for x in out if x['barred'] == bar]; Ts = [x for x in S if x['barred'] == bar]; key = 'Nov28_29_barred_shown_separately' if bar else 'main_excl_Nov28_29'
        d = dict(n_legs=len(T), date_min=min([x['legdate'] for x in T], default=None), date_max=max([x['legdate'] for x in T], default=None), n_days=len({x['legdate'] for x in T}))
        for sp in SPORTS:
            for side in ('yes', 'no'):
                A = [x for x in T if x['sp'] == sp and x['side'] == side]; R_ = [x for x in A if x['resid_normal'] >= RICH]; Rs = [x for x in Ts if x['sp'] == sp and x['side'] == side and x['resid_normal'] >= RICH]
                if A: d[f'{sp}_{side}'] = dict(placed_legs=len(A), rich_normal=len(R_), rich_t5=sum(1 for x in A if x['resid_t5'] is not None and x['resid_t5'] >= RICH), rich_tickets_touched=int(sum(x['n_tickets'] for x in R_)), rich_settled=len(Rs), rich_hit=round(float(np.mean([x['y'] for x in Rs])), 4) if Rs else None, rich_cell=vdesc(Rs, 'normal') if len(Rs) >= 3 else None, rich_tickers=[x['ticker'] + ':' + x['side'] for x in R_][:30])
        o[key] = d
    return o
def insample():
    res, voids = resall(); out = dict(run_at=F.now_pt(), label='IN-SAMPLE (CBB Dec 1-9, NBA props Nov 22-Dec 9 excl. Nov 28-29); already seen by Exp 281/289 V-334c; descriptive, TOO SHORT where n_days < 14')
    ev = json.load(open(os.path.join(H, 'exp281_data', 'extract_since_dec1.json'))); ev = {k: v for k, v in ev.items() if '2026-12-01' <= v['date'] <= '2026-12-09'}
    Lc, covc = E281.all_legs(ev); nf = os.path.join(DD, 'nba_ladders_insample.json')
    if os.path.exists(nf): NL = {tuple(k.split('|')): (v[0], v[1]) for k, v in json.load(open(nf)).items()}
    else:
        NL = E289.ladders(); json.dump({'|'.join(k): v for k, v in NL.items()}, open(nf, 'w'))
    Ln, covn = nba_legs(NL); L = Lc + Ln; S, un = V.settle_legs(L, res, voids, 'exp292'); out['coverage'] = dict(cbb=dict(covc), nba=dict(covn), legs=len(L), settled=len(S), unsettled=un)
    out.update(cells(S))
    r279, _ = V.tracker_rows('2026-12-01', '2026-12-09'); g305 = {(r['ticker'], (r['side'] or '').lower()): r['model_p'] - r['ask'] for r in r279}; g305.update(nba_tracker('2026-11-22', '2026-12-09'))
    out['overlap_tracker_vs_305'] = overlap_tracker(S, g305); out['placed_V337b'] = placed(ev, NL, res, voids)
    json.dump(out, open(os.path.join(H, 'exp292_results.json'), 'w'), indent=1, default=float); print('ok', out['coverage'])
def freeze():
    os.makedirs(FW, exist_ok=True); today = datetime.datetime.now(PT).strftime('%Y-%m-%d'); y = (datetime.datetime.now(PT) - datetime.timedelta(days=1)).strftime('%Y-%m-%d')
    fp = os.path.join(FW, 'nba_frozen.jsonl'); have = set()
    if os.path.exists(fp): have = {tuple(json.loads(l)['key']) for l in open(fp) if l.strip()}
    n = 0
    if y >= FWD0:
        E289.LO, E289.HI = FWD0, y; NL = E289.ladders()
        with open(fp, 'a') as fh:
            for k, (q, gd) in NL.items():
                if tuple(k) in have or gd >= today: continue
                fh.write(json.dumps(dict(key=list(k), date=gd, q=q, frozen_at=F.now_pt())) + '\n'); n += 1
    log = dict(ts=F.now_pt(), cmd='freeze', new_nba_ladders=n, total=len(have) + n, window=[FWD0, y]); open(os.path.join(FW, 'freeze_log.jsonl'), 'a').write(json.dumps(log) + '\n'); print(json.dumps(log))
def score():
    os.makedirs(FW, exist_ok=True); today = datetime.datetime.now(PT).strftime('%Y-%m-%d'); out = dict(ts=F.now_pt()); L = []
    f1 = os.path.join(H, 'exp281_forward', 'frozen.jsonl')
    if os.path.exists(f1):
        ev = {}
        for l in open(f1):
            if not l.strip(): continue
            j = json.loads(l)
            if j['date'] >= today: continue
            ev[j['code']] = {k: j[k] for k in ('date', 'SPREAD', 'TOTAL') if j.get(k)}
        Lc, covc = E281.all_legs(ev); L += Lc; out['cov_cbb'] = dict(covc, events=len(ev))
    f2 = os.path.join(FW, 'nba_frozen.jsonl')
    if os.path.exists(f2):
        NL = {tuple(j['key']): (j['q'], j['date']) for j in (json.loads(l) for l in open(f2) if l.strip()) if j['date'] < today}; Ln, covn = nba_legs(NL); L += Ln; out['cov_nba'] = dict(covn, ladders=len(NL))
    if not L: out['note'] = 'no frozen forward legs yet'
    else:
        res, voids = resall(); S, un = V.settle_legs(L, res, voids, 'exp292_fwd'); out['unsettled'] = un; out.update(cells(S)); out['gates'] = {}
        f279 = os.path.join(H, 'exp279_forward', 'frozen.jsonl'); g305 = {}
        if os.path.exists(f279): g305 = {(r['ticker'], (r['side'] or '').lower()): r['g305'] for r in (json.loads(l) for l in open(f279) if l.strip())}
        g305.update(nba_tracker(FWD0, '9999')); out['overlap_tracker_vs_305'] = overlap_tracker(S, g305)
        for sp in SPORTS + ('POOLED',):
            for side in (('yes', 'no') if sp != 'POOLED' else ('all',)):
                k = f'{sp}_{side}'; c = out[f'{k}_normal']; Vt = [x for x in S if x['resid_normal'] is not None and x['resid_normal'] >= RICH and (sp == 'POOLED' or (sport(x) == sp and x['side'] == side))]
                nd = len({x['legdate'] for x in Vt}); g = dict(n_dates=nd, n_vetoed=len(Vt), gate_met=bool(nd >= 14 and len(Vt) >= 150)); lf = os.path.join(FW, f'LOOK_{k}.json'); d = c['KEPT_minus_VETOED']
                if g['gate_met'] and not os.path.exists(lf) and d.get('CI95_game'):
                    g['verdict'] = 'KEEP' if d['CI95_game'][0] > 0 else ('KILL' if d['diff_c'] <= 0 else 'INCONCLUSIVE'); json.dump(dict(gate=g, cell=c, t5_beside=out[f'{k}_t5'], overlap=out['overlap_tracker_vs_305'], ts=out['ts']), open(lf, 'w'), indent=1, default=float)
                out['gates'][k] = g
    open(os.path.join(FW, 'score_log.jsonl'), 'a').write(json.dumps(out, default=float) + '\n'); print(json.dumps(out.get('gates', out), default=float)[:2500])
if __name__ == '__main__': dict(insample=insample, freeze=freeze, score=score)[sys.argv[1]]()
