#!/usr/bin/env python3
"""Exp 245: IDEA-314 NFL receptions/rec-yards YES floor holdout (Dec 2+) + forward NFL placed-leg ledger. Spec exp245_SPEC_nfl_rec_floors.md (hash exp245_SHA256.txt). PAPER, read-only.
  python3 exp245_nfl_rec_floors.py extract | prewarm | score | freeze --date D | fwd_score"""
import os, sys, json, sqlite3, hashlib, datetime, collections
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np
import exp225_drift_dose as X
import exp239_nba_threes_tails as A9
import exp241_placed_decomp as B1
import exp233_placed_veto as P
F, M, L = X.F, X.M, X.L
D = os.path.join(H, 'exp245_data'); EX = os.path.join(D, 'nfl_rec_dec2.json'); PT = A9.PT; FWD = os.path.join(H, 'exp245_forward'); FROZEN = os.path.join(FWD, 'frozen.jsonl'); FWD0 = '2026-12-10'
class Reg: n = 0
def extract():
    os.makedirs(D, exist_ok=True); c = sqlite3.connect(A9.DB, uri=True, timeout=60); now = datetime.datetime.now(datetime.timezone.utc).timestamp(); L3 = {}; L6 = {}; n = 0; ts = {}
    q = "select ticker,series,start_utc,yes_bid,yes_ask,fetched_at from kalshi_ladder_snapshot where league='nfl' and series in ('KXNFLREC','KXNFLRECYDS') and start_utc >= '2026-12-02'"
    for tk, se, st, yb, ya, fa in c.execute(q):
        n += 1
        if not st or not fa: continue
        if st not in ts: ts[st] = A9.T(st)
        if ts[st] >= now: continue
        lead = (ts[st] - A9.T(fa)) / 3600.0
        if lead <= 0 or lead > 6: continue
        r = dict(ticker=tk, series=se, start_utc=st, yes_bid=yb, yes_ask=ya, fetched_at=fa, lead_h=round(lead, 4))
        if tk not in L6 or lead < L6[tk]['lead_h']: L6[tk] = r
        if lead <= 3 and (tk not in L3 or lead < L3[tk]['lead_h']): L3[tk] = r
    json.dump(dict(rows_scanned=n, le3h=list(L3.values()), le6h=list(L6.values())), open(EX, 'w'))
    h = hashlib.sha256(open(EX, 'rb').read()).hexdigest(); open(os.path.join(D, 'HASHES.txt'), 'w').write(f"{h}  exp245_data/nfl_rec_dec2.json  {os.path.getsize(EX)} bytes\n"); print('rows', n, 'le3h', len(L3), 'le6h', len(L6), h)
def prewarm():
    d = json.load(open(EX)); tk = sorted({r['ticker'] for r in d['le6h']}); res, scal = A9.load_results(); need = [t for t in tk if t not in res and t not in scal]; print('tickers', len(tk), 'missing', len(need)); r2, cp = F.results(); n = 0
    def one(b):
        dd = B1.gj('/trade-api/v2/markets?limit=200&tickers=' + ','.join(b)); return {m['ticker']: m for m in (dd or {}).get('markets', []) or []}
    with ThreadPoolExecutor(4) as ex:
        for got in ex.map(one, [need[i:i + 40] for i in range(0, len(need), 40)]):
            for t, m in got.items():
                n += 1
                if m.get('status') in ('finalized', 'settled') and m.get('result') in ('yes', 'no'): open(cp, 'a').write(json.dumps(dict(ticker=t, result=m['result'], fetched_at=F.now_pt())) + '\n')
    print('fetched', n)
def legs(key, res, cnt):
    out = []
    for r in json.load(open(EX))[key]:
        p = r['ticker'].split('-')
        if len(p) != 4: cnt['bad_ticker'] += 1; continue
        try: rung = int(p[3])
        except ValueError: cnt['bad_rung'] += 1; continue
        yb, ya = r['yes_bid'], r['yes_ask']
        if yb is None or ya is None or not (0 < float(yb) < float(ya) < 1): continue
        y = res.get(r['ticker'])
        if y not in ('yes', 'no'): cnt[f'{key}_unsettled_or_scalar'] += 1; continue
        mid = (float(yb) + float(ya)) / 2; yy = 1.0 if y == 'yes' else 0.0
        out.append(dict(ticker=r['ticker'], series=r['series'], pg=(r['series'], p[1], p[2]), game=p[1], rung=rung, mid=mid, ask=float(ya), y=yy, e=X.e_leg(yy, float(ya)), legdate=datetime.datetime.fromtimestamp(A9.T(r['start_utc']), PT).strftime('%Y-%m-%d')))
    return out
def sel(S, mk, rule, band):
    lo, hi, incl = band; W = [x for x in S if (mk == 'both' or x['series'] == mk) and lo - 1e-9 <= x['mid'] and (x['mid'] <= hi + 1e-9 if incl else x['mid'] < hi - 1e-9)]
    if rule == 'all': return W
    best = {}
    for x in W:
        if x['pg'] not in best or x['rung'] > best[x['pg']]['rung']: best[x['pg']] = x
    return list(best.values())
def cl(S, label, f):
    Reg.n += 1
    if not S: return dict(label=label, n=0)
    g = [x['game'] for x in S]; dd = [x['legdate'] for x in S]; v = [f(x) for x in S]; m, cg = X.boot_mean(v, g); _, cd = X.boot_mean(v, dd)
    return dict(label=label, n=len(S), n_games=len(set(g)), date_min=min(dd), date_max=max(dd), n_days=len(set(dd)), flag='TOO SHORT (n_days<14)' if len(set(dd)) < 14 else 'ok', hit=round(float(np.mean([x['y'] for x in S])), 4), mid=round(float(np.mean([x['mid'] for x in S])), 4), ask=round(float(np.mean([x['ask'] for x in S])), 4), value=X.pp(m), CI95_game=[X.pp(cg[0]), X.pp(cg[1])], CI95_date=[X.pp(cd[0]), X.pp(cd[1])])
def score():
    Reg.n = 0; res, scal = A9.load_results(); cnt = collections.Counter(); S3 = legs('le3h', res, cnt); S6 = legs('le6h', res, cnt); hm = lambda x: x['y'] - x['mid']
    B95 = (0.80, 0.95, True); B99 = (0.80, 0.99, False); out = dict(spec='exp245_SPEC_nfl_rec_floors.md', run_at=datetime.datetime.now(PT).isoformat(timespec='seconds'), counts=dict(cnt, le3h_settled=len(S3), le6h_settled=len(S6)))
    Pm = sel(S3, 'both', 'highest', B95); out['PRIMARY_hit_minus_mid_pp'] = cl(Pm, 'PRIMARY REC+RECYDS <=3h highest in-band .80-.95 hit-mid', hm); out['PRIMARY_e_c'] = cl(Pm, 'PRIMARY e at ask', lambda x: x['e'])
    out['exp243_like_REC_only'] = cl(sel(S3, 'KXNFLREC', 'highest', B95), 'REC only <=3h highest in-band .80-.95 hit-mid (Exp 243-like, no ypr filter)', hm)
    sc = []
    for mk in ('KXNFLREC', 'KXNFLRECYDS', 'both'):
        for ld, S in (('<=3h', S3), ('<=6h', S6)):
            for rule in ('highest', 'all'):
                for bn, band in (('.80-.95', B95), ('.80-.99', B99)):
                    r = cl(sel(S, mk, rule, band), f'spec {mk} {ld} {rule} {bn}', hm); r.update(market=mk, lead=ld, rung=rule, band=bn); sc.append(r)
    ok = [r for r in sc if r.get('n')]; neg = sum(1 for r in ok if r['value'] < 0); clear = sum(1 for r in ok if r['CI95_game'][1] < 0)
    out['spec_curve'] = dict(specs=sc, n_specs=len(sc), n_nonempty=len(ok), share_negative=round(neg / len(sc), 3), share_CI_upper_lt0=round(clear / len(sc), 3), freeze_worthy=bool(neg / len(sc) >= 0.75 and clear / len(sc) >= 0.25))
    p = out['PRIMARY_hit_minus_mid_pp']
    if not p.get('n'): v = 'NO DATA'
    elif p['value'] >= 0: v = 'KILLED'
    elif p['CI95_game'][1] < 0 and out['spec_curve']['freeze_worthy']: v = 'CONFIRMED-DIRECTION'
    else: v = 'INCONCLUSIVE'
    out['verdict'] = v; out['m'] = dict(cells=Reg.n)
    json.dump(out, open(os.path.join(H, 'exp245_nfl_rec_floors_results.json'), 'w'), indent=1, default=float)
    t = [f"# Exp 245 ({out['run_at']}) NFL rec/rec-yds YES floors holdout Dec 2+; cells {Reg.n}", f"counts {out['counts']}", f"VERDICT {v}", f"- {json.dumps(p)}", f"- {json.dumps(out['PRIMARY_e_c'])}", f"- {json.dumps(out['exp243_like_REC_only'])}", f"- spec curve: negative {out['spec_curve']['share_negative']}, CI upper<0 {out['spec_curve']['share_CI_upper_lt0']}, nonempty {len(ok)}/{len(sc)}, freeze-worthy {out['spec_curve']['freeze_worthy']}"]
    t += [f"  - {r['label']}: n {r.get('n')} games {r.get('n_games')} days {r.get('n_days')} hit-mid {r.get('value')} game {r.get('CI95_game')}" for r in sc]
    open(os.path.join(H, 'exp245_nfl_rec_floors_results.md'), 'w').write('\n'.join(t) + '\n'); print('\n'.join(t))
def sport(tk): return 'NFL' if tk.startswith('KXNFL') else ('CFB' if tk.startswith('KXNCAAF') else 'other')
def latest():
    d = {}
    if os.path.exists(FROZEN):
        for l in open(FROZEN):
            if l.strip(): j = json.loads(l); d[(j['ticker'], j['side'])] = j
    return d
def freeze(date):
    os.makedirs(FWD, exist_ok=True)
    if date < FWD0: print('refused: forward ledger starts', FWD0); return
    legs_, diag = P.collect(); res, cp = F.results(); done = latest(); new = []; now = F.now_pt()
    for x in legs_:
        if x['legdate'] != date or (x['ticker'], x['side']) in done: continue
        ent = dict(ticker=x['ticker'], side=x['side'], game=M.gk(x['ticker']), legdate=date, sport=sport(x['ticker']), ask=x['ask'], n_tickets=x.get('n_tickets'), late=bool(x['ticker'] in res), frozen_at=now)
        ent['entry_sha256'] = hashlib.sha256(json.dumps(ent, sort_keys=True).encode()).hexdigest(); new.append(ent)
    with open(FROZEN, 'a') as fh:
        for e in new: fh.write(json.dumps(e) + '\n')
    row = dict(ts=now, cmd='freeze', date=date, n_new=len(new), by_sport=dict(collections.Counter(e['sport'] for e in new)), n_late=sum(e['late'] for e in new), n_ledger=len(latest()), ledger_sha256=hashlib.sha256(open(FROZEN, 'rb').read()).hexdigest() if os.path.exists(FROZEN) else None)
    open(os.path.join(FWD, 'freeze_log.jsonl'), 'a').write(json.dumps(row) + '\n'); print(json.dumps(row, indent=1))
def fwd_score():
    os.makedirs(FWD, exist_ok=True); A = [r for r in latest().values() if not r['late']]; res, cp = F.results(); n = F.settle_public(sorted({r['ticker'] for r in A}), res, cp, max_get=50000); S = []
    for r in A:
        if res.get(r['ticker']) in ('yes', 'no'): y = 1.0 if res[r['ticker']] == r['side'] else 0.0; S.append(dict(r, y=y, e=X.e_leg(y, r['ask'])))
    nfl = [x for x in S if x['sport'] == 'NFL']; rest = [x for x in S if x['sport'] != 'NFL']; sundays = sorted({x['legdate'] for x in nfl if datetime.date.fromisoformat(x['legdate']).weekday() == 6}); today = datetime.datetime.now(PT).strftime('%Y-%m-%d')
    row = dict(ts=F.now_pt(), cmd='fwd_score', n_ledger=len(latest()), n_not_late=len(A), n_settled=len(S), by_sport=dict(collections.Counter(x['sport'] for x in S)), nfl_sundays=sundays, public_GET_needed=n)
    trig = len(nfl) >= 150 and len(sundays) >= 3 and today >= '2026-12-28'; lf = os.path.join(FWD, 'LOOK.json')
    if os.path.exists(lf): row['look'] = 'REFUSED: one-shot look already taken'; row['LOOK_on_file'] = json.load(open(lf))
    elif not trig: row['look'] = f'REFUSED: needs >= 150 settled NFL legs, >= 3 Sundays and date >= 2026-12-28; have {len(nfl)} legs, {len(sundays)} Sundays. Counts only.'
    else:
        Reg.n = 0; look = dict(NFL=cl(nfl, 'forward NFL placed legs e at ask', lambda x: x['e']), REST=cl(rest, 'forward non-NFL placed legs e at ask', lambda x: x['e']))
        d, cg = X.boot_diff([x['e'] for x in nfl], [x['game'] for x in nfl], [x['e'] for x in rest], [x['game'] for x in rest]); look['NFL_minus_REST_c'] = dict(diff=X.pp(d), CI95_game=[X.pp(cg[0]), X.pp(cg[1])])
        look['verdict'] = 'NFL-DRAG CONFIRMED' if (look['NFL']['value'] < 0 and look['NFL']['CI95_game'][1] < 0) else 'NOT CONFIRMED'; look['counted_cells'] = 2; json.dump(look, open(lf, 'w'), indent=1); row['look'] = look
    open(os.path.join(FWD, 'score_log.jsonl'), 'a').write(json.dumps(row, default=float) + '\n'); print(json.dumps(row, indent=1, default=float))
if __name__ == '__main__':
    c = sys.argv[1] if len(sys.argv) > 1 else ''
    if c == 'freeze': freeze(sys.argv[sys.argv.index('--date') + 1])
    else: {'extract': extract, 'prewarm': prewarm, 'score': score, 'fwd_score': fwd_score}.get(c, lambda: print(__doc__))()
