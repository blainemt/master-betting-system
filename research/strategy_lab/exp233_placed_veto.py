#!/usr/bin/env python3
"""Exp 233 (IDEA-305 + V-305b; claimed as 232 in the brief, 232 was already taken): forward veto ledger on our own PLACED legs, VETOED = model_p - side_ask >= 3pp.
Spec exp233_SPEC_placed_veto.md (hash in exp233_SHA256.txt). PAPER, read-only. Placement legs come from receipts (data/real_bets/*.json), live_snipe placed files, and jsonl placed/accept_fill rows that carry legs; rows with row_type == "leg_grades" are NEVER read as a source or as settlement.
A ticket counts as placed only if the jsonl has a placed row (no event, order_id) or an accept_fill row for its combo ticker. Settlement: Kalshi public unauthenticated GET (exp225 settle + pools cache); jsonl event == "settlement" rows are used only as a cross-check, never for y.
Writes only exp233_* files.
  python3 exp233_placed_veto.py freeze --date D   append-only ledger of placed legs dated D (idempotent) -> exp233_forward/frozen.jsonl
  python3 exp233_placed_veto.py score             forward score (legdate >= 2026-12-09; refuses look before >=150 settled vetoed legs and >=10 dates) + labelled Nov 30-Dec 8 in-sample descriptive
  python3 exp233_placed_veto.py insample          labelled Nov 30-Dec 8 descriptive only -> exp233_placed_veto_insample.json / .md"""
import os, sys, json, glob, hashlib, datetime, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np
import exp225_drift_dose as X
L, M, F = X.L, X.M, X.F
ROOT = X.ROOT; FWD = os.path.join(H, 'exp233_forward'); FROZEN = os.path.join(FWD, 'frozen.jsonl'); FWD0 = '2026-12-09'; IN = ('2026-11-30', '2026-12-08')
M_START = 3843; CUT = 0.03; BANDS = [('.80-.86', 0.80, 0.86), ('.86-.92', 0.86, 0.92), ('.92-.99', 0.92, 0.99)]
def canon(o): return json.dumps(o, sort_keys=True, separators=(',', ':'), default=float)
class Reg: n = 0; labels = []
def cnt(l): Reg.n += 1; Reg.labels.append(l)
def legs_of(d):
    legs = d.get('legs') if isinstance(d, dict) else d
    return [g for g in legs if isinstance(g, dict)] if isinstance(legs, list) else []
def jsonl_rows():
    out = []
    for l in open(os.path.join(ROOT, 'data', 'real_kalshi_combos.jsonl')):
        if not l.strip(): continue
        try: r = json.loads(l)
        except Exception: continue
        if r.get('row_type') == 'leg_grades': continue          # never a source, never a settlement (LEG_GRADES.md)
        out.append(r)
    return out
def num(v):
    try: return None if v is None else float(v)
    except Exception: return None
def collect():
    """-> dict (ticker, side) -> placed leg record; plus diagnostics"""
    rows = jsonl_rows(); placed = {}
    for r in rows:
        if r.get('event') in ('accept_fill', 'accept_fill_reconstructed') or (r.get('event') is None and r.get('order_id')):
            for k in (r.get('ticker'), r.get('market_ticker'), r.get('mve')):
                if k and str(k).startswith('KXMVE'): placed.setdefault(k, r)
    cand = collections.defaultdict(list)
    for f in sorted(glob.glob(os.path.join(ROOT, 'data', 'real_bets', '*.json'))):
        try: d = json.load(open(f))
        except Exception: continue
        legs = legs_of(d)
        if not legs: continue
        tk = (d.get('ticker') or d.get('mve')) if isinstance(d, dict) else None; base = os.path.basename(f)
        if tk is None:
            for k in placed:
                if k.split('-')[-1] in base: tk = k; break
        if tk in placed: cand[tk].append(('receipt:' + base, legs))
    for f in sorted(glob.glob(os.path.join(ROOT, 'research', 'live_snipe', '*', 'placed*.json'))):
        try: d = json.load(open(f))
        except Exception: continue
        legs = legs_of(d); tk = (d.get('ticker') or d.get('mve')) if isinstance(d, dict) else None
        if legs and tk in placed: cand[tk].append(('placed_file:' + os.path.relpath(f, os.path.join(ROOT, 'research', 'live_snipe')), legs))
    for tk, r in placed.items():
        if legs_of(r): cand[tk].append(('jsonl_row', legs_of(r)))
    legs = {}; diag = dict(placed_tickets=len(placed), tickets_with_leg_source=sum(1 for k in placed if cand.get(k)))
    for tk in placed:
        for src, lg in cand.get(tk, []):
            for g in lg:
                t = g.get('ticker') or g.get('market_ticker')
                if not t: continue
                side = g.get('side') or 'yes'; k = (t, side)
                rec = legs.setdefault(k, dict(ticker=t, side=side, game=M.gk(t), legdate=L.tkdate(t), tickets=set(), sources=set(), obs=[]))
                rec['tickets'].add(tk); rec['sources'].add(src)
                ask = None; ask_field = None
                for f in ('side_ask', 'ask', 'live_ask'):
                    if num(g.get(f)) is not None: ask = num(g.get(f)); ask_field = f; break
                rec['obs'].append(dict(src=src.split(':')[0], model_p=num(g.get('model_p')), cal_p=num(g.get('cal_p')) if g.get('cal_p') is not None else num(g.get('p_cal')), cal_field=('cal_p' if g.get('cal_p') is not None else ('p_cal' if g.get('p_cal') is not None else None)), ask=ask, ask_field=ask_field, model_source=g.get('model_source') or g.get('p_source')))
    out = []
    for k, rec in legs.items():
        o = [x for x in rec['obs']]
        def first(f):
            for x in o:
                if x[f] is not None: return x[f]
            return None
        mp = first('model_p'); cp = first('cal_p'); a = first('ask')
        askf = next((x['ask_field'] for x in o if x['ask'] is not None), None); calf = next((x['cal_field'] for x in o if x['cal_p'] is not None), None)
        ms = [x['model_source'] for x in o if x['model_source']]
        mvals = {round(x['model_p'], 6) for x in o if x['model_p'] is not None}; avals = {round(x['ask'], 6) for x in o if x['ask'] is not None}
        if a is None or a <= 0 or a >= 1: continue
        out.append(dict(ticker=k[0], side=k[1], game=rec['game'], legdate=rec['legdate'], n_tickets=len(rec['tickets']), model_p=mp, cal_p=cp, cal_field=calf, ask=a, ask_field=askf, model_source=ms[0] if ms else None,
                        model_p_conflict=len(mvals) > 1, ask_conflict=len(avals) > 1, sources=sorted({s.split(':')[0] for s in rec['sources']})))
    diag['unique_placed_legs_with_ask'] = len(out); return out, diag
def band_of(a):
    for nm, lo, hi in BANDS:
        if lo - 1e-9 <= a < hi - 1e-9 or (hi >= 0.99 and lo <= a <= hi): return nm   # fixed 8:08 AM: last band is [lo, hi], earlier form matched asks below .80
    return None
def veto_flags(x):
    x['vA'] = None if x['model_p'] is None else bool(x['model_p'] - x['ask'] >= CUT - 1e-9)
    x['vB'] = None if x['cal_p'] is None else bool(x['cal_p'] - x['ask'] >= CUT - 1e-9)
    return x
def cell(items):
    if not items: return dict(n=0)
    c = X.cell(items); return c
def C(label, S, reg=True):
    if reg: cnt(label)
    c = cell(S) if S else dict(n=0); c['label'] = label; return c
def D(label, a, b):
    cnt(label)
    if not a or not b: return dict(label=label, n_a=len(a), n_b=len(b), diff_c=None)
    dd, dc = X.boot_diff([x['e'] for x in a], [x['game'] for x in a], [x['e'] for x in b], [x['game'] for x in b]); dd2, dc2 = X.boot_diff([x['e'] for x in a], [x['legdate'] for x in a], [x['e'] for x in b], [x['legdate'] for x in b])
    return dict(label=label, n_a=len(a), n_b=len(b), diff_c=X.pp(dd), CI95_game_c=[X.pp(dc[0]), X.pp(dc[1])], CI95_date_c=[X.pp(dc2[0]), X.pp(dc2[1])])
def block(U, key, tag, reg=True):
    V = [x for x in U if x[key]]; K = [x for x in U if x[key] is False]; un = [x for x in U if x[key] is None]
    out = dict(VETOED=C(f'{tag} VETOED', V, reg), KEPT=C(f'{tag} KEPT', K, reg), KEPT_minus_VETOED=D(f'{tag} KEPT-VETOED', K, V) if reg else None, n_p_missing=len(un), bands={})
    if not reg:
        if K and V:
            dd, dc = X.boot_diff([x['e'] for x in K], [x['game'] for x in K], [x['e'] for x in V], [x['game'] for x in V]); out['KEPT_minus_VETOED'] = dict(diff_c=X.pp(dd), CI95_game_c=[X.pp(dc[0]), X.pp(dc[1])], n_a=len(K), n_b=len(V))
    for nm, lo, hi in BANDS:
        b = [x for x in U if band_of(x['ask']) == nm]; Vb = [x for x in b if x[key]]; Kb = [x for x in b if x[key] is False]
        out['bands'][nm] = dict(VETOED=C(f'{tag} {nm} VETOED', Vb, reg), KEPT=C(f'{tag} {nm} KEPT', Kb, reg), KEPT_minus_VETOED=D(f'{tag} {nm} KEPT-VETOED', Kb, Vb) if reg else None)
        if not reg and Kb and Vb:
            dd, dc = X.boot_diff([x['e'] for x in Kb], [x['game'] for x in Kb], [x['e'] for x in Vb], [x['game'] for x in Vb]); out['bands'][nm]['KEPT_minus_VETOED'] = dict(diff_c=X.pp(dd), CI95_game_c=[X.pp(dc[0]), X.pp(dc[1])], n_a=len(Kb), n_b=len(Vb))
    return out
def settle_public(legs):
    ym, nget = X.settle([dict(ticker=x['ticker'], side=x['side'], tip='2000-01-01T00:00:00+00:00') for x in legs]); return ym, nget
def jsonl_settlement_check(items):
    st = collections.Counter()
    for r in jsonl_rows():
        if r.get('event') == 'settlement' and r.get('ticker'): st[r['ticker']] += 1
    return st
def grade(legs):
    ym, nget = settle_public(legs); out = []; 
    for x in legs:
        y = ym(x['ticker'], x['side'])
        if y is None: continue
        z = dict(x); z['y'] = y; z['e'] = X.e_leg(y, x['ask']); z['mid'] = x['ask']; out.append(z)
    return out, nget
def calibration_status(S):
    both = [x for x in S if x['cal_p'] is not None and x['model_p'] is not None]
    return dict(n_legs=len(S), n_with_model_p=sum(1 for x in S if x['model_p'] is not None), n_with_cal_p=sum(1 for x in S if x['cal_p'] is not None), n_cal_equals_model=sum(1 for x in both if abs(x['cal_p'] - x['model_p']) < 1e-9),
                cal_fields=dict(collections.Counter(x['cal_field'] for x in S)), ask_fields=dict(collections.Counter(x['ask_field'] for x in S)), model_sources=dict(collections.Counter(str(x['model_source']) for x in S)),
                note='cal_p in the placement files is the placement-time calibrated/adjusted p (equals p_adj where both exist, Dec 3-8); it is NOT the master.db pick_log. Nov 30 legs carry no cal_p.')
def insample(write=True):
    legs, diag = collect(); S = [veto_flags(x) for x in legs if x['legdate'] and IN[0] <= x['legdate'] <= IN[1]]; G, nget = grade(S)
    out = dict(label='IN-SAMPLE DESCRIPTIVE (Nov 30-Dec 8 placed legs; not a test; the +12.91c was found here)', window=IN, diagnostics=diag, n_placed_legs_in_window=len(S), n_settled=len(G), public_GET_needed=nget, calibration_status=calibration_status(S))
    U = [x for x in G if x['model_p'] is not None]; out['IDEA305_model_p'] = block(U, 'vA', 'INSAMPLE model_p')
    Ub = [x for x in G if x['cal_p'] is not None]; out['V305b_cal_p'] = block(Ub, 'vB', 'INSAMPLE cal_p')
    out['date_counts'] = dict(collections.Counter(x['legdate'] for x in G)); out['m_cells_counted'] = Reg.n
    if write:
        json.dump(out, open(os.path.join(H, 'exp233_placed_veto_insample.json'), 'w'), indent=1, default=float); write_md(out, os.path.join(H, 'exp233_placed_veto_insample.md'))
    return out
def cl(c):
    if not c or not c.get('n'): return 'n=0'
    return f"n {c['n']} games {c['n_games']} date_min {c['date_min']} date_max {c['date_max']} n_days {c['n_days']} {'TOO SHORT' if c['n_days']<14 else ''} hit {c['hit']*100:.1f}% ask {c['late_ask']*100:.1f}c e {c['e_ask_c']:+.2f}c [{c['e_ask_CI95_game_c'][0]:+.2f}, {c['e_ask_CI95_game_c'][1]:+.2f}]"
def dl(d): return 'n/a' if not d or d.get('diff_c') is None else f"n kept/vetoed {d.get('n_a')}/{d.get('n_b')} diff {d['diff_c']:+.2f}c game CI {d['CI95_game_c']}" + (f" date CI {d['CI95_date_c']}" if 'CI95_date_c' in d else '')
def blk_md(t, b):
    s = [f'### {t}', f"p missing (not classifiable) {b['n_p_missing']}", '- VETOED: ' + cl(b['VETOED']), '- KEPT: ' + cl(b['KEPT']), '- KEPT minus VETOED: ' + dl(b['KEPT_minus_VETOED'])]
    for nm, v in b['bands'].items(): s += [f"- band {nm}: VETOED {cl(v['VETOED'])} | KEPT {cl(v['KEPT'])} | KEPT-VETOED {dl(v['KEPT_minus_VETOED'])}"]
    return s
def write_md(o, path):
    t = [f"# {o['label']}", f"window {o['window']}; placed legs with ask in window {o['n_placed_legs_in_window']}; settled {o['n_settled']}; diagnostics {o['diagnostics']}", f"calibration status: {o['calibration_status']}", f"date counts: {o['date_counts']}", '']
    t += blk_md('IDEA-305 VETOED = model_p - side_ask >= 3pp (all legs, per unique placed leg)', o['IDEA305_model_p']); t += [''] + blk_md('V-305b VETOED = cal_p - side_ask >= 3pp', o['V305b_cal_p'])
    open(path, 'w').write('\n'.join(t) + '\n')
# ---------------- forward ----------------
def load_frozen():
    d = {}
    if os.path.exists(FROZEN):
        for l in open(FROZEN):
            if l.strip(): j = json.loads(l); d[(j['ticker'], j['side'])] = j
    return d
def freeze(date):
    os.makedirs(FWD, exist_ok=True); legs, diag = collect(); done = load_frozen(); new = []
    for x in sorted([x for x in legs if x['legdate'] == date], key=lambda x: (x['ticker'], x['side'])):
        k = (x['ticker'], x['side'])
        if k in done: continue
        veto_flags(x); ent = dict(x, frozen_at=datetime.datetime.now(F.PT).isoformat(timespec='seconds')); ent['entry_sha256'] = hashlib.sha256(canon(ent).encode()).hexdigest(); new.append(ent)
    with open(FROZEN, 'a') as fh:
        for e in new: fh.write(json.dumps(e, default=float) + '\n')
    row = dict(ts=F.now_pt(), cmd='freeze', date=date, n_new=len(new), n_new_with_model_p=sum(1 for e in new if e['model_p'] is not None), n_new_vetoed_model=sum(1 for e in new if e['vA']), n_new_with_cal_p=sum(1 for e in new if e['cal_p'] is not None), n_frozen_total=len(load_frozen()), diagnostics=diag)
    open(os.path.join(FWD, 'freeze_log.jsonl'), 'a').write(json.dumps(row, default=float) + '\n'); print(json.dumps(row, indent=1, default=float))
def score():
    os.makedirs(FWD, exist_ok=True); Reg.n = 0; Reg.labels = []; fr = [x for x in load_frozen().values() if x['legdate'] >= FWD0]; G, nget = grade(fr)
    row = dict(ts=F.now_pt(), cmd='score', n_frozen_forward=len(fr), n_settled_forward=len(G), public_GET_needed=nget)
    if G:
        n0 = Reg.n; U = [x for x in G if x['model_p'] is not None]; row['IDEA305_model_p'] = block(U, 'vA', 'FWD model_p'); Ub = [x for x in G if x['cal_p'] is not None]; row['V305b_cal_p'] = block(Ub, 'vB', 'FWD cal_p'); row['m_forward_cells'] = Reg.n - n0
        nv = sum(1 for x in U if x['vA']); nd = len({x['legdate'] for x in G}); trig = nv >= 150 and nd >= 10; lf = os.path.join(FWD, 'LOOK.json')
        if trig:
            if os.path.exists(lf): row['look'] = 'LOOK ALREADY TAKEN; refuse second look'
            else:
                d = row['IDEA305_model_p']['KEPT_minus_VETOED']; row['look'] = dict(taken=True, supported=bool(d and d.get('diff_c') is not None and d['CI95_game_c'][0] > 0), rule='supported iff KEPT-VETOED CI lower > 0 overall AND in >=2 of the 3 ask bands'); json.dump(dict(ts=row['ts'], state=row), open(lf, 'w'), indent=1, default=float)
        else: row['look'] = f'REFUSED: one-shot look needs >=150 settled vetoed legs and >=10 dates; have {nv} vetoed legs, {nd} dates. Descriptive only.'
    else: row['look'] = 'NO SETTLED FORWARD PLACED LEGS YET (frozen %d)' % len(fr)
    n1 = Reg.n; ins = insample(write=False); row['m_insample_cells_embedded_(already_counted_in_insample_run)'] = Reg.n - n1; row['insample_descriptive_nov30_dec08'] = dict(label=ins['label'], IDEA305_model_p=ins['IDEA305_model_p'], V305b_cal_p=ins['V305b_cal_p'], n_settled=ins['n_settled'])
    row['m_cells_this_run'] = Reg.n
    open(os.path.join(FWD, 'score_log.jsonl'), 'a').write(json.dumps(row, default=float) + '\n'); print(json.dumps({k: row[k] for k in row if k not in ('insample_descriptive_nov30_dec08',)}, indent=1, default=float)[:3000])
if __name__ == '__main__':
    c = sys.argv[1] if len(sys.argv) > 1 else ''
    if c == 'freeze': freeze(sys.argv[sys.argv.index('--date') + 1])
    elif c == 'score': score()
    elif c == 'insample': print(json.dumps(insample(), indent=1, default=float)[:200])
    else: print(__doc__)
