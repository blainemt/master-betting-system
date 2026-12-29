#!/usr/bin/env python3
"""Exp 224 addendum arm C for IDEA-293 (V-293c): deterministic highest-ask twin vs the random twins of exp223 (arm A). Addendum to exp223_SPEC.md; exp223_twins.py is NOT edited (its machinery is imported).
Arm C: for each swappable real leg, the single highest-ask candidate in the same stratum (ties: larger ticker, then side), game-disjoint from the real ticket, a candidate used at most once per twin. No randomness.
Freeze must run immediately after exp223_twins.py freeze in the same cycle step (same tracker pool; the pool hash of the exp223 entry must match, else the entry is logged pool_mismatch and not scored).
  python3 exp224_v293c.py freeze --date D | score | retro     (PAPER, read-only; public GET via exp221_forward; writes only exp224_v293c_* files)
"""
import os, sys, json, hashlib, datetime, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np, pandas as pd
import exp217_lib as L, exp218_lib as M, exp220_idea289_matched as XX, exp221_forward as F, exp223_twins as T
FROZEN = os.path.join(H, 'exp224_v293c_frozen.jsonl'); E223 = os.path.join(H, 'exp223_twins_frozen.jsonl')
def cands(real, sw, C, gr):
    return {j: [c for c in C.get(real[j]['stratum'], []) if c[3] not in gr and (c[0], c[1]) != (real[j]['ticker'], real[j]['side'])] for j in sw}
def draw_c(real, sw, cand):
    used = set(); tw = []
    for j in sw:
        pool = [c for c in cand[j] if (c[0], c[1]) not in used]
        if not pool: tw.append(None); continue
        c = max(pool, key=lambda c: (c[2], c[0], c[1])); used.add((c[0], c[1])); tw.append(list(c))
    return tw
def pool_state(date):
    now = datetime.datetime.now(F.PT); cutoff = now + datetime.timedelta(minutes=10); last = F.log_rows(date); d0 = F.to_df(last, {}); rows = []
    if len(d0):
        for r in d0.itertuples():
            if r.legdate != date: continue
            tp = pd.to_datetime(r.tip, utc=True, errors='coerce'); rows.append(dict(ticker=r.ticker, side=r.side, ask=float(r.ask), game=r.game, legdate=r.legdate, tip=None if pd.isna(tp) else tp.to_pydatetime(), logged_at=r.logged_at))
    psha = hashlib.sha256(T.canon(sorted((r['ticker'], r['side'], r['ask'], r['logged_at']) for r in rows)).encode()).hexdigest()
    return now, cutoff, rows, psha
def freeze(date):
    now, cutoff, rows, psha = pool_state(date); pool_by_key = {(r['ticker'], r['side']): r for r in rows}
    tickets = {t['order_id']: t for t in T.real_tickets_live()}; picked = {(l['ticker'], l['side']) for t in tickets.values() for l in t['legs']}; C = T.cand_index(rows, picked, cutoff)
    done = {json.loads(l)['order_id'] for l in open(FROZEN) if l.strip()} if os.path.exists(FROZEN) else set(); new = []
    for l in open(E223) if os.path.exists(E223) else []:
        if not l.strip(): continue
        e = json.loads(l)
        if e['slate'] != date or e['order_id'] in done or e['order_id'] not in tickets: continue
        if e['pool_rows_sha256'] != psha: new.append(dict(order_id=e['order_id'], slate=date, status='pool_mismatch', frozen_at=now.isoformat(timespec='seconds'), C=[], swappable_idx=e['swappable_idx'], e223_pool_sha=e['pool_rows_sha256'], pool_sha=psha)); continue
        real, sw, A, B = T.draw_ticket(tickets[e['order_id']], pool_by_key, C, {date}); gr = {l_['game'] for l_ in tickets[e['order_id']]['legs']}
        c = draw_c(real, sw, cands(real, sw, C, gr)); ok = (sw == e['swappable_idx'] and A == e['A'])
        x = dict(order_id=e['order_id'], slate=date, status='frozen' if (sw and ok) else ('late_no_candidates' if not sw else 'diverged_from_exp223'), frozen_at=now.isoformat(timespec='seconds'), swappable_idx=sw, C=c, pool_sha=psha)
        x['entry_sha256'] = hashlib.sha256(T.canon(x).encode()).hexdigest(); new.append(x)
    with open(FROZEN, 'a') as fh:
        for x in new: fh.write(json.dumps(x, default=float) + '\n')
    row = dict(ts=F.now_pt(), cmd='freeze', date=date, n_new=len(new), by_status=dict(collections.Counter(x['status'] for x in new)), pool_sha=psha)
    open(os.path.join(H, 'exp224_v293c_freeze_log.jsonl'), 'a').write(json.dumps(row) + '\n'); print(json.dumps(row, indent=1))
def cmp_entries(ents, y_of):
    """ents: dict(order_id, real_legs, swappable_idx, A, C). Per unique real leg: dCA = e(C twin) - mean e(A twins); dCr = e(C twin) - e(real at pool ask)."""
    UA, UR = {}, {}
    for e in ents:
        sw = e['swappable_idx']; rl = e['real_legs']
        for pos, j in enumerate(sw):
            c = e['C'][pos]
            if c is None: continue
            yr = y_of(rl[j]['ticker'], rl[j]['side']); yc = y_of(c[0], c[1]); tws = [tw[pos] for tw in e['A'] if tw[pos] is not None]; ys = [y_of(t[0], t[1]) for t in tws]
            if yc is None or not tws or any(y is None for y in ys): continue
            ec = T.e_leg(yc, c[2]); uk = (rl[j]['ticker'], rl[j]['side']); meta = (rl[j]['game'], rl[j]['legdate'])
            UA.setdefault(uk, [[], *meta])[0].append(ec - float(np.mean([T.e_leg(y, t[2]) for y, t in zip(ys, tws)])))
            if yr is not None: UR.setdefault(uk, [[], *meta])[0].append(ec - T.e_leg(yr, rl[j]['pool_ask']))
    out = {}
    for name, U in (('C_minus_A', UA), ('C_minus_real', UR)):
        if not U: out[name] = dict(n=0); continue
        v = [float(np.mean(a)) for a, g, d in U.values()]; g = [g for a, g, d in U.values()]; d = [d for a, g, d in U.values()]
        pt, ci, p = T.boot_gap(v, g); ptd, cid, _ = T.boot_gap(v, d)
        out[name] = dict(n=len(v), date_min=min(d), date_max=max(d), n_days=len(set(d)), n_games=len(set(g)), flag='TOO SHORT (n_days<14)' if len(set(d)) < 14 else 'ok', gap_pp=L.pp(pt), CI95_game_pp=[L.pp(ci[0]), L.pp(ci[1])], CI95_date_pp=[L.pp(cid[0]), L.pp(cid[1])], p_one_sided_gt0=round(p, 4))
    return out
def verdict(o):
    hp = T.holm2({'CA': o['C_minus_A'].get('p_one_sided_gt0', 1.0), 'Cr': o['C_minus_real'].get('p_one_sided_gt0', 1.0)}); a = o['C_minus_A']
    if a.get('n', 0) == 0: return 'NOT SCOREABLE', hp
    if a['gap_pp'] >= 2 and a['CI95_game_pp'][0] > 0 and a['CI95_date_pp'][0] > 0 and hp['CA'] < 0.05 and a['n'] >= 300 and a['n_days'] >= 10: return 'PASS', hp
    return ('KILL' if a['CI95_game_pp'][1] < 0 else 'INCONCLUSIVE'), hp
def score():
    c223 = {}
    for l in open(E223) if os.path.exists(E223) else []:
        if l.strip(): e = json.loads(l); c223[e['order_id']] = e
    cs = [json.loads(l) for l in open(FROZEN) if l.strip()] if os.path.exists(FROZEN) else []; ents = []
    for x in cs:
        if x['status'] != 'frozen' or x['order_id'] not in c223: continue
        e = c223[x['order_id']]; ents.append(dict(order_id=x['order_id'], real_legs=e['real_legs'], swappable_idx=e['swappable_idx'], A=e['A'], C=x['C']))
    res, cp = F.results(); need = sorted({l['ticker'] for e in ents for l in e['real_legs']} | {c[0] for e in ents for tw in e['A'] for c in tw if c} | {c[0] for e in ents for c in e['C'] if c}); F.settle_public([t for t in need if t not in res], res, cp)
    y_of = lambda t, s: None if t not in res else (1.0 if res[t] == s else 0.0); o = cmp_entries(ents, y_of); v, hp = verdict(o)
    row = dict(ts=F.now_pt(), cmd='score', n_c_entries=len(cs), n_frozen=len(ents), by_status=dict(collections.Counter(x['status'] for x in cs)), arms=o)
    trig = o['C_minus_A'].get('n', 0) >= 300 and o['C_minus_A'].get('n_days', 0) >= 10
    if trig:
        lf = os.path.join(H, 'exp224_v293c_LOOK.json')
        if os.path.exists(lf): row['verdict'] = 'LOOK ALREADY TAKEN; refuse second look'
        else: json.dump(dict(ts=row['ts'], verdict=v, holm_adj_p=hp, arms=o), open(lf, 'w'), indent=1); row['verdict'] = v; row['holm_adj_p'] = hp
    else: row['verdict'] = 'NO LOOK (trigger: >= 300 unique real legs and >= 10 dates)'
    open(os.path.join(H, 'exp224_v293c_log.jsonl'), 'a').write(json.dumps(row, default=float) + '\n'); print(json.dumps(row, indent=1, default=float))
def retro():
    lg = M.load_lg(); frames = []
    for a, b, sc in (('2026-12-03', '2026-12-07', False), ('2026-12-08', '2026-12-08', True)): frames.append(XX.prep(lg, M.load_tr(a, b, scout_dec8=sc)))
    pool = pd.concat(frames, ignore_index=True); pool = pool[pool.legdate.isin(['2026-12-03', '2026-12-04', '2026-12-08'])]
    yk = {(r.ticker, r.side): r.y for r in pool.itertuples()}; picked = set(zip(pool.ticker[pool.picked], pool.side[pool.picked]))
    rows = [dict(ticker=r.ticker, side=r.side, ask=float(r.ask), game=r.game, legdate=r.legdate, tip=None) for r in pool[~pool.picked].itertuples()]
    allpool = {(r.ticker, r.side): dict(ticker=r.ticker, side=r.side, ask=float(r.ask), game=r.game, legdate=r.legdate, tip=None) for r in pool.itertuples()}
    lgl = L.lg_latest(); allpicked = set(picked) | {(l['market_ticker'], l['side']) for r in lgl.values() for l in r['legs']}; C = T.cand_index(rows, allpicked, None); ylg = {}
    for t, r in lgl.items():
        for l in r['legs']: ylg[(l['market_ticker'], l['side'])] = {'hit': 1.0, 'miss': 0.0, 'void': 1.0}.get(l['outcome'], ylg.get((l['market_ticker'], l['side'])))
    ents = []
    for t, r in lgl.items():
        if any(l['outcome'] == 'unfinalized' for l in r['legs']): continue
        legs = [dict(ticker=l['market_ticker'], side=l['side'], legdate=L.tkdate(l['market_ticker']), game=M.gk(l['market_ticker'])) for l in r['legs']]; d0 = collections.Counter(l['legdate'] for l in legs).most_common(1)[0][0]
        if d0 not in ('2026-12-03', '2026-12-04', '2026-12-08'): continue
        tk = dict(order_id=t, ticket_id=r.get('tag'), legs=legs); real, sw, A, B = T.draw_ticket(tk, allpool, C, {d0}); gr = {l['game'] for l in legs}
        ents.append(dict(order_id=t, real_legs=real, swappable_idx=sw, A=A, C=draw_c(real, sw, cands(real, sw, C, gr))))
    y_of = lambda tk, s: yk.get((tk, s), ylg.get((tk, s))); o = cmp_entries([e for e in ents if e['swappable_idx']], y_of); v, hp = verdict(o)
    out = dict(ts=F.now_pt(), note='retro, descriptive, cannot pass (TOO SHORT)', n_tickets=len(ents), arms=o, would_be_verdict_if_trigger=v, holm_adj_p=hp)
    json.dump(out, open(os.path.join(H, 'exp224_v293c_retro_results.json'), 'w'), indent=1, default=float); print(json.dumps(out, indent=1, default=float))
if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'freeze': freeze(sys.argv[sys.argv.index('--date') + 1])
    elif cmd == 'score': score()
    elif cmd == 'retro': retro()
    else: print(__doc__)
