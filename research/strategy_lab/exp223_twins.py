#!/usr/bin/env python3
"""Exp 223: IDEA-293 frozen forward shadow-twin arms (V-293 arm A, V-293b arm B). Spec exp223_SPEC.md (hash in exp223_SHA256.txt). PAPER, read-only.
Network: public unauthenticated GETs only (via exp221_forward). Writes only exp223_* files and research/strategy_lab/pools/results_public_cache.jsonl.
  python3 exp223_twins.py freeze --date YYYY-MM-DD    append frozen twin entries for real tickets with legs dated D not yet frozen
  python3 exp223_twins.py score                        state row (and the one joint look when the trigger is met)
  python3 exp223_twins.py retro                        descriptive code check on Dec 3/4/8 (cannot pass)
"""
import os, sys, json, hashlib, datetime, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np, pandas as pd
import exp217_lib as L, exp218_lib as M, exp220_idea289_matched as X, exp221_forward as F
ROOT = L.ROOT; FROZEN = os.path.join(H, 'exp223_twins_frozen.jsonl'); NTW = 20; SEED = 20261209; BOOT = 2000
def seed_of(oid, arm, k): return int(hashlib.sha256(f'{oid}|{arm}|{k}|{SEED}'.encode()).hexdigest()[:8], 16)
def series(t): return str(t).split('-')[0]
def strat(ld, ser, side, ask): return f'{ld}|{ser}|{side}|{int(np.floor(ask / 0.05 + 1e-9))}'
def canon(o): return json.dumps(o, sort_keys=True, separators=(',', ':'), default=float)
def e_leg(y, a): return y - a - 0.07 * a * (1 - a)
# ---------------- tickets ----------------
def real_tickets_live():
    best = {}
    for l in open(os.path.join(ROOT, 'data', 'real_kalshi_combos.jsonl')):
        if not l.strip(): continue
        r = json.loads(l)
        if r.get('row_type') == 'leg_grades' or not r.get('legs') or not r.get('order_id') or r.get('paper') is True: continue
        if not isinstance(r['legs'][0], dict): continue
        oid = r['order_id']
        if oid not in best or len(r['legs']) >= len(best[oid]['legs']): best[oid] = r
    out = []
    for oid, r in best.items():
        legs = [dict(ticker=(g.get('ticker') or g.get('market_ticker')), side=g.get('side'), legdate=L.tkdate(g.get('ticker') or g.get('market_ticker')), game=M.gk(g.get('ticker') or g.get('market_ticker'))) for g in r['legs'] if (g.get('ticker') or g.get('market_ticker')) and g.get('side') in ('yes', 'no')]
        if len(legs) < 2: continue
        out.append(dict(order_id=oid, ticket_id=r.get('ticket_id') or r.get('tag'), ts=r.get('ts_pt'), legs=legs))
    return out
# ---------------- draws ----------------
def cand_index(pool_rows, picked, cutoff):
    """pool_rows: iterable of dict(ticker, side, ask, game, legdate, tip(datetime|None)); returns stratum -> list of refs"""
    C = collections.defaultdict(list)
    for r in pool_rows:
        if (r['ticker'], r['side']) in picked: continue
        if cutoff is not None and (r['tip'] is None or r['tip'] <= cutoff): continue
        C[strat(r['legdate'], series(r['ticker']), r['side'], r['ask'])].append((r['ticker'], r['side'], r['ask'], r['game']))
    return C
def draw_ticket(t, pool_by_key, C, swap_dates):
    gr = {l['game'] for l in t['legs']}; real = []; sw = []
    for l in t['legs']:
        row = pool_by_key.get((l['ticker'], l['side'])); d = dict(ticker=l['ticker'], side=l['side'], legdate=l['legdate'], game=l['game'], pool_ask=None, stratum=None, n_cand=0, swappable=False)
        if row is not None and l['legdate'] in swap_dates:
            d['pool_ask'] = row['ask']; d['stratum'] = strat(l['legdate'], series(l['ticker']), l['side'], row['ask'])
            cs = [c for c in C.get(d['stratum'], []) if c[3] not in gr and (c[0], c[1]) != (l['ticker'], l['side'])]; d['n_cand'] = len(cs)
            if len(cs) >= 3: d['swappable'] = True; sw.append(len(real))
        real.append(d)
    cand = {j: [c for c in C.get(real[j]['stratum'], []) if c[3] not in gr and (c[0], c[1]) != (real[j]['ticker'], real[j]['side'])] for j in sw}
    A, B = [], []
    G = len({real[j]['game'] for j in sw})
    for k in range(NTW):
        rng = np.random.default_rng(seed_of(t['order_id'], 'A', k)); used = set(); tw = []
        for j in sw:
            pool = [c for c in cand[j] if (c[0], c[1]) not in used]
            if not pool: tw.append(None); continue
            c = pool[int(rng.integers(len(pool)))]; used.add((c[0], c[1])); tw.append(list(c))
        A.append(tw)
        rng = np.random.default_rng(seed_of(t['order_id'], 'B', k)); gcount = collections.Counter(c[3] for j in sw for c in cand[j]); gl = sorted(gcount)
        best, bestcov = None, -1
        if gl and G > 0:
            w = np.array([gcount[g] for g in gl], float); w /= w.sum()
            for _ in range(30):
                ch = set(rng.choice(gl, size=min(G, len(gl)), replace=False, p=w).tolist()); cov = sum(1 for j in sw if any(c[3] in ch for c in cand[j]))
                if cov > bestcov: best, bestcov = ch, cov
        used = set(); tw = []
        for j in sw:
            pool = [c for c in cand[j] if c[3] in (best or set()) and (c[0], c[1]) not in used]
            if not pool: tw.append(None); continue
            c = pool[int(rng.integers(len(pool)))]; used.add((c[0], c[1])); tw.append(list(c))
        B.append(tw)
    return real, sw, A, B
# ---------------- freeze ----------------
def freeze(date):
    now = datetime.datetime.now(F.PT); cutoff = now + datetime.timedelta(minutes=10)
    last = F.log_rows(date); d0 = F.to_df(last, {})
    rows = []
    if len(d0):
        for r in d0.itertuples():
            if r.legdate != date or r.fam in ('moneyline', 'spread', 'total') and False: continue
            tp = pd.to_datetime(r.tip, utc=True, errors='coerce'); rows.append(dict(ticker=r.ticker, side=r.side, ask=float(r.ask), game=r.game, legdate=r.legdate, tip=None if pd.isna(tp) else tp.to_pydatetime(), logged_at=r.logged_at))
    pool_by_key = {(r['ticker'], r['side']): r for r in rows}
    tickets = real_tickets_live(); picked = {(l['ticker'], l['side']) for t in tickets for l in t['legs']}
    done = set()
    if os.path.exists(FROZEN):
        for l in open(FROZEN):
            if l.strip(): done.add(json.loads(l)['order_id'])
    C = cand_index(rows, picked, cutoff); new = []
    psha = hashlib.sha256(canon(sorted((r['ticker'], r['side'], r['ask'], r['logged_at']) for r in rows)).encode()).hexdigest()
    for t in tickets:
        if t['order_id'] in done or not any(l['legdate'] == date for l in t['legs']): continue
        real, sw, A, B = draw_ticket(t, pool_by_key, C, {date})
        e = dict(order_id=t['order_id'], ticket_id=t['ticket_id'], slate=date, frozen_at=now.isoformat(timespec='seconds'), pool_asof=max([r['logged_at'] for r in rows], default=None), n_pool_rows=len(rows), pool_rows_sha256=psha,
                 n_legs=len(real), swappable_idx=sw, status='frozen' if sw else 'late_no_candidates', real_legs=real, A=A, B=B)
        e['entry_sha256'] = hashlib.sha256(canon(e).encode()).hexdigest(); new.append(e)
    with open(FROZEN, 'a') as fh:
        for e in new: fh.write(json.dumps(e, default=float) + '\n')
    fsha = hashlib.sha256(open(FROZEN, 'rb').read()).hexdigest() if os.path.exists(FROZEN) else None
    row = dict(ts=F.now_pt(), cmd='freeze', date=date, n_real_tickets_known=len(tickets), n_new_frozen=len(new), n_late_no_candidates=sum(1 for e in new if e['status'] != 'frozen'), n_pool_rows=len(rows), pool_asof=max([r['logged_at'] for r in rows], default=None), frozen_file_sha256=fsha,
               new=[dict(order_id=e['order_id'][:8], ticket=e['ticket_id'], legs=e['n_legs'], swappable=len(e['swappable_idx'])) for e in new])
    open(os.path.join(H, 'exp223_twins_freeze_log.jsonl'), 'a').write(json.dumps(row) + '\n'); print(json.dumps(row, indent=1))
# ---------------- score ----------------
def boot_gap(vals, grp, seed=SEED):
    vals = np.asarray(vals, float); ug, gi = np.unique(np.asarray(grp), return_inverse=True); G = len(ug)
    S = np.zeros(G); N = np.zeros(G)
    for g, v in zip(gi, vals): S[g] += v; N[g] += 1
    rng = np.random.default_rng(seed); bs = []
    for _ in range(BOOT):
        ii = rng.integers(0, G, G); n = N[ii].sum()
        if n > 0: bs.append(S[ii].sum() / n)
    bs = np.array(bs); pt = vals.mean()
    return float(pt), [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))], float(max(np.mean(bs <= 0), 1 / (BOOT + 1)))
def score_entries(entries, y_of, real_fixed_y=None):
    out = {}
    for arm in ('A', 'B'):
        dl, gl, dtl, tk = [], [], [], []; U = {}
        for e in entries:
            if not e.get('swappable_idx'): continue
            sw = e['swappable_idx']; rl = e['real_legs']
            ry = {}
            for j in range(len(rl)):
                ry[j] = y_of(rl[j]['ticker'], rl[j]['side'])
            for pos, j in enumerate(sw):
                if ry[j] is None: continue
                tws = [tw[pos] for tw in e[arm] if tw[pos] is not None]
                ys = [y_of(c[0], c[1]) for c in tws]
                if not tws or any(y is None for y in ys): continue
                er = e_leg(ry[j], rl[j]['pool_ask']); et = float(np.mean([e_leg(y, c[2]) for y, c in zip(ys, tws)]))
                uk = (rl[j]['ticker'], rl[j]['side']); U.setdefault(uk, [[], rl[j]['game'], rl[j]['legdate']])[0].append(et - er)
            # ticket hit
            if all(ry[j] is not None for j in range(len(rl))):
                real_hit = float(all(ry[j] == 1.0 for j in range(len(rl)))); th = []
                ok = True
                for tw in e[arm]:
                    hit = True
                    for j in range(len(rl)):
                        if j in sw:
                            c = tw[sw.index(j)]
                            y = ry[j] if c is None else y_of(c[0], c[1])
                        else: y = ry[j]
                        if y is None: ok = False; break
                        hit = hit and (y == 1.0)
                    if not ok: break
                    th.append(float(hit))
                if ok and th: tk.append((e['order_id'], real_hit, float(np.mean(th))))
        for uk, (v, g, d) in U.items(): dl.append(float(np.mean(v))); gl.append(g); dtl.append(d)   # unique real leg (ticker, side) counted once; picked legs repeat across tickets
        o = dict(n_real_legs=len(dl), n_leg_instances=int(sum(len(v[0]) for v in U.values())))
        if dl:
            pt, ci, p = boot_gap(dl, gl); ptd, cid, _ = boot_gap(dl, dtl)
            o.update(date_min=min(dtl), date_max=max(dtl), n_days=len(set(dtl)), n_games=len(set(gl)), flag='TOO SHORT (n_days<14)' if len(set(dtl)) < 14 else 'ok', gap_pp=L.pp(pt), CI95_game_pp=[L.pp(ci[0]), L.pp(ci[1])], CI95_date_pp=[L.pp(cid[0]), L.pp(cid[1])], p_one_sided_gt0=round(p, 4))
        if tk:
            dv = [b - a for _, a, b in tk]; pt, ci, p = boot_gap(dv, [x[0] for x in tk])
            o['ticket_hit'] = dict(n_tickets=len(tk), real_hit_rate=round(float(np.mean([a for _, a, _ in tk])), 4), twin_hit_rate=round(float(np.mean([b for _, _, b in tk])), 4), diff_pp=L.pp(pt), CI95_pp=[L.pp(ci[0]), L.pp(ci[1])])
        out[arm] = o
    return out
def holm2(p):
    s = sorted(p.items(), key=lambda kv: kv[1]); adj = {}; prev = 0.0
    for i, (k, v) in enumerate(s): a = min(1.0, max(prev, (2 - i) * v)); adj[k] = round(a, 4); prev = a
    return adj
def verdicts(res):
    ps = {a: res[a]['p_one_sided_gt0'] for a in res if 'p_one_sided_gt0' in res[a]}; hp = holm2({a: ps.get(a, 1.0) for a in ('A', 'B')}); v = {}
    for a, o in res.items():
        if 'gap_pp' not in o: v[a] = 'NOT SCOREABLE'; continue
        if o['gap_pp'] >= 2 and o['CI95_game_pp'][0] > 0 and o['CI95_date_pp'][0] > 0 and hp[a] < 0.05: v[a] = 'PASS'
        elif o['CI95_game_pp'][1] < 0: v[a] = 'KILL'
        else: v[a] = 'INCONCLUSIVE'
    return v, hp
def score():
    ents = [json.loads(l) for l in open(FROZEN) if l.strip()] if os.path.exists(FROZEN) else []
    res, cp = F.results(); need = sorted({l['ticker'] for e in ents for l in e['real_legs']} | {c[0] for e in ents for arm in ('A', 'B') for tw in e[arm] for c in tw if c})
    now = F.now_pt(); F.settle_public([t for t in need if t not in res], res, cp)
    y_of = lambda t, s: None if t not in res else (1.0 if res[t] == s else 0.0)
    r = score_entries(ents, y_of); v, hp = verdicts(r)
    row = dict(ts=now, cmd='score', n_frozen_entries=len(ents), n_tickets_with_swappable=sum(1 for e in ents if e.get('swappable_idx')), arms=r)
    trig = all(r[a].get('n_real_legs', 0) >= 300 and r[a].get('n_days', 0) >= 10 for a in ('A', 'B'))
    if trig:
        lf = os.path.join(H, 'exp223_twins_LOOK.json')
        if os.path.exists(lf): row['verdict'] = 'LOOK ALREADY TAKEN; refuse second look'
        else: json.dump(dict(ts=now, verdicts=v, holm_adj_p=hp, arms=r), open(lf, 'w'), indent=1); row['verdict'] = v; row['holm_adj_p'] = hp
    else: row['verdict'] = 'NO LOOK (trigger: both arms >= 300 real legs and >= 10 dates)'
    open(os.path.join(H, 'exp223_twins_log.jsonl'), 'a').write(json.dumps(row, default=float) + '\n'); print(json.dumps(row, indent=1, default=float))
# ---------------- retro ----------------
def retro():
    lg = M.load_lg(); frames = []
    for a, b, sc in (('2026-12-03', '2026-12-07', False), ('2026-12-08', '2026-12-08', True)):
        frames.append(X.prep(lg, M.load_tr(a, b, scout_dec8=sc)))
    pool = pd.concat(frames, ignore_index=True); pool = pool[pool.legdate.isin(['2026-12-03', '2026-12-04', '2026-12-08'])]
    yk = {(r.ticker, r.side): r.y for r in pool.itertuples()}; picked = set(zip(pool.ticker[pool.picked], pool.side[pool.picked]))
    rows = [dict(ticker=r.ticker, side=r.side, ask=float(r.ask), game=r.game, legdate=r.legdate, tip=None) for r in pool[~pool.picked].itertuples()]
    allpool = {(r.ticker, r.side): dict(ticker=r.ticker, side=r.side, ask=float(r.ask), game=r.game, legdate=r.legdate, tip=None) for r in pool.itertuples()}
    lgl = L.lg_latest(); ents = []
    # picked = every leg on any real ticket (leg_grades), not only those in the pool
    allpicked = set(picked) | {(l['market_ticker'], l['side']) for r in lgl.values() for l in r['legs']}
    C = cand_index(rows, allpicked, None); ylg = {}
    for t, r in lgl.items():
        for l in r['legs']:
            if l['outcome'] == 'hit': ylg[(l['market_ticker'], l['side'])] = 1.0
            elif l['outcome'] == 'miss': ylg[(l['market_ticker'], l['side'])] = 0.0
            elif l['outcome'] == 'void': ylg[(l['market_ticker'], l['side'])] = 1.0
    for t, r in lgl.items():
        if any(l['outcome'] == 'unfinalized' for l in r['legs']): continue
        legs = [dict(ticker=l['market_ticker'], side=l['side'], legdate=L.tkdate(l['market_ticker']), game=M.gk(l['market_ticker'])) for l in r['legs']]
        dts = collections.Counter(l['legdate'] for l in legs); d0 = dts.most_common(1)[0][0]
        if d0 not in ('2026-12-03', '2026-12-04', '2026-12-08'): continue
        tk = dict(order_id=t, ticket_id=r.get('tag'), legs=legs)
        real, sw, A, Bm = draw_ticket(tk, allpool, C, {d0})
        e = dict(order_id=t, n_legs=len(real), swappable_idx=sw, real_legs=real, A=A, B=Bm); ents.append(e)
    y_of = lambda tk, s: yk.get((tk, s), ylg.get((tk, s)))
    res = score_entries(ents, y_of); v, hp = verdicts(res)
    nm = {a: dict(mean_matched_share=round(float(np.mean([sum(1 for c in tw if c) / max(len(tw), 1) for e in ents if e['swappable_idx'] for tw in e[a]])), 3)) for a in ('A', 'B')}
    out = dict(ts=F.now_pt(), note='retro code check, descriptive, cannot pass', n_tickets=len(ents), n_tickets_swappable=sum(1 for e in ents if e['swappable_idx']), arms=res, matched_share=nm, would_be_verdict_if_trigger=v, holm_adj_p=hp)
    json.dump(out, open(os.path.join(H, 'exp223_twins_retro_results.json'), 'w'), indent=1, default=float); print(json.dumps(out, indent=1, default=float))
if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'freeze': freeze(sys.argv[sys.argv.index('--date') + 1])
    elif cmd == 'score': score()
    elif cmd == 'retro': retro()
    else: print(__doc__)
