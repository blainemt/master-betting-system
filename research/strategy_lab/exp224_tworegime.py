#!/usr/bin/env python3
"""Exp 224: IDEA-294 two-regime arm. H = model legs only in wide (ask-bid >= 4c), early (earliest tracker snapshot >= 18h before tip) books with cal_p - ask >= +3pp, scored at that early ask.
R = seeded random same-stratum twins (exp223 rules). P = real picks. Fee-adjusted leg return e = y - a - 0.07 a (1-a). Spec: exp224_SPEC.md (hash in exp224_SHA256.txt). PAPER, read-only.
Reads research/forward_tracker/log.jsonl and results.jsonl read-only. Network: public unauthenticated GET only (via exp221_forward). Writes only exp224_* files and pools/results_public_cache.jsonl.
  python3 exp224_tworegime.py retro                      Dec 2-8 tracker log + results, descriptive (cannot pass)
  python3 exp224_tworegime.py freeze --date YYYY-MM-DD   append frozen H / wide-early / twin entries for legs dated D (incremental, one entry per ticker-side)
  python3 exp224_tworegime.py score                      state row, and the one look when the trigger is met
"""
import os, sys, json, hashlib, datetime, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np
import exp217_lib as L, exp218_lib as M, exp221_forward as F, exp223_twins as T
ROOT = L.ROOT; FROZEN = os.path.join(H, 'exp224_tworegime_frozen.jsonl'); NTW = 20; SEED = 20261209; BOOT = 2000; MIN_LEAD = 18.0; WIDE = 0.04; EDGE = 0.03
WIN = ('2026-12-02', '2026-12-08')
def ep(s): return datetime.datetime.fromisoformat(s).timestamp()
def iso(x): return datetime.datetime.fromtimestamp(x, F.PT).isoformat(timespec='seconds')
def e_leg(y, a): return y - a - 0.07 * a * (1 - a)
def canon(o): return json.dumps(o, sort_keys=True, separators=(',', ':'), default=float)
def seed_of(t, s, tag, k): return int(hashlib.sha256(f'{t}|{s}|{tag}|{k}|{SEED}|IDEA294'.encode()).hexdigest()[:8], 16)
def strat(ld, tk, side, ask): return f'{ld}|{str(tk).split("-")[0]}|{side}|{int(np.floor(ask / 0.05 + 1e-9))}'
# ---------------- tracker ----------------
def load_log():
    out = []
    for l in open(os.path.join(ROOT, 'research', 'forward_tracker', 'log.jsonl')):
        if not l.strip(): continue
        try: r = json.loads(l)
        except Exception: continue
        if r.get('ask') is None or r.get('bid') is None or not r.get('tip') or not r.get('logged_at') or r.get('side') not in ('yes', 'no'): continue
        tk = r['ticker']; la = ep(r['logged_at']); tp = ep(r['tip'])
        out.append(dict(ticker=tk, side=r['side'], ask=float(r['ask']), bid=float(r['bid']), cal_p=r.get('cal_p'), model_p=r.get('model_p'), tip=tp, logged=la, lead=(tp - la) / 3600.0,
                        game=M.gk(tk), legdate=L.tkdate(tk), sport=r.get('sport'), market=r.get('market')))
    return out
def early(rows):
    """earliest snapshot per (ticker, side); kept only if it is >= 18h before tip. Adds wide, edge, H flags."""
    first = {}
    for r in rows:
        k = (r['ticker'], r['side'])
        if k not in first or r['logged'] < first[k]['logged']: first[k] = r
    E = {}
    for k, r in first.items():
        if r['lead'] < MIN_LEAD or not (0 < r['ask'] < 1): continue
        r = dict(r); r['wide'] = (r['ask'] - r['bid']) >= WIDE - 1e-9; r['edge'] = None if r['cal_p'] is None else float(r['cal_p']) - r['ask']
        r['H'] = bool(r['wide'] and r['edge'] is not None and r['edge'] >= EDGE - 1e-9); r['stratum'] = strat(r['legdate'], r['ticker'], r['side'], r['ask']); E[k] = r
    return E
def y_of_res(res, tk, side): return None if tk not in res else (1.0 if res[tk] == side else 0.0)
# ---------------- stats ----------------
def boot_two(va, ga, vb, gb, seed=SEED):
    ug = sorted(set(ga) | set(gb)); ix = {g: i for i, g in enumerate(ug)}; G = len(ug); Sa = np.zeros(G); Na = np.zeros(G); Sb = np.zeros(G); Nb = np.zeros(G)
    for v, g in zip(va, ga): Sa[ix[g]] += v; Na[ix[g]] += 1
    for v, g in zip(vb, gb): Sb[ix[g]] += v; Nb[ix[g]] += 1
    rng = np.random.default_rng(seed); bs = []
    for _ in range(BOOT):
        ii = rng.integers(0, G, G); na = Na[ii].sum(); nb = Nb[ii].sum()
        if na > 0 and nb > 0: bs.append(Sa[ii].sum() / na - Sb[ii].sum() / nb)
    bs = np.array(bs); pt = float(np.mean(va) - np.mean(vb))
    return pt, [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))], float(max(np.mean(bs <= 0), 1 / (BOOT + 1)))
def desc(items, key='e'):
    """items: list of dict(e, game, legdate, y, ask). IDEA-56 fields + game- and date-clustered CI of the mean."""
    if not items: return dict(n=0)
    v = [x[key] for x in items]; g = [x['game'] for x in items]; d = [x['legdate'] for x in items]
    pt, ci, p = T.boot_gap(v, g); _, cid, _ = T.boot_gap(v, d)
    return dict(n=len(items), date_min=min(d), date_max=max(d), n_days=len(set(d)), n_games=len(set(g)), flag='TOO SHORT (n_days<14)' if len(set(d)) < 14 else 'ok', hit=round(float(np.mean([x['y'] for x in items])), 4),
                mean_ask=round(float(np.mean([x['ask'] for x in items])), 4), e_pp=L.pp(pt), CI95_game_pp=[L.pp(ci[0]), L.pp(ci[1])], CI95_date_pp=[L.pp(cid[0]), L.pp(cid[1])])
def draw(k_t, k_s, tag, cands):
    """seeded distinct draw of min(NTW, n) twins; deterministic given the candidate list"""
    cs = sorted(cands, key=lambda c: (c[0], c[1]))
    if len(cs) < 3: return []
    rng = np.random.default_rng(seed_of(k_t, k_s, tag, 0)); n = min(NTW, len(cs)); ii = rng.choice(len(cs), size=n, replace=False)
    return [list(cs[i]) for i in sorted(ii.tolist())]
def cand_for(h, pool, cutoff=None, exclude=None, wide_only=False):
    out = []
    for r in pool:
        if r['H'] or r['stratum'] != h['stratum'] or r['game'] == h['game'] or (r['ticker'], r['side']) == (h['ticker'], h['side']): continue
        if cutoff is not None and r['tip'] <= cutoff: continue
        if exclude and (r['ticker'], r['side']) in exclude: continue
        if wide_only and not r['wide']: continue
        out.append((r['ticker'], r['side'], r['ask'], r['game']))
    return out
def twin_gap(items, ymap, key, exclude=None):
    """items: H leg dicts with twin refs under key; per-H-leg d = e_H - mean e twins (all twins settled)"""
    ds = []
    for h in items:
        tw = [c for c in h[key] if not (exclude and (c[0], c[1]) in exclude)]
        ys = [ymap(c[0], c[1]) for c in tw]
        if len(tw) < 3 or any(y is None for y in ys): continue
        ds.append(dict(e=h['e'] - float(np.mean([e_leg(y, c[2]) for y, c in zip(ys, tw)])), game=h['game'], legdate=h['legdate'], y=h['y'], ask=h['ask']))
    return ds
def gap_summary(ds):
    if not ds: return dict(n=0)
    o = desc(ds); pt, ci, p = T.boot_gap([x['e'] for x in ds], [x['game'] for x in ds]); o['p_one_sided_gt0'] = round(p, 4); o['gap_pp'] = o.pop('e_pp'); o.pop('hit', None); o.pop('mean_ask', None); return o
def verdict(hr, hp_p, he):
    """pass bar for H - R (Holm over {H-R, H-P}); he = desc of H alone"""
    if not hr or hr.get('n', 0) == 0: return 'NOT SCOREABLE', {}
    hp = T.holm2({'HR': hr['p_one_sided_gt0'], 'HP': hp_p if hp_p is not None else 1.0}); conds = dict(
        gap_ge_2pp=hr['gap_pp'] >= 2, game_ci_gt0=hr['CI95_game_pp'][0] > 0, date_ci_gt0=hr['CI95_date_pp'][0] > 0, holm_p_lt_05=hp['HR'] < 0.05, n_ge_300=hr['n'] >= 300, days_ge_10=hr['n_days'] >= 10,
        H_e_gt0=bool(he.get('n', 0) and he['e_pp'] > 0 and he['CI95_game_pp'][0] > 0))
    v = 'PASS' if all(conds.values()) else ('KILL' if hr['CI95_game_pp'][1] < 0 else 'INCONCLUSIVE')
    return v, dict(conditions=conds, holm_adj_p=hp)
# ---------------- real picks ----------------
def real_pick_legs():
    """unique real picked legs with pick-time tracker ask (last snapshot <= ticket ts); returns dict key -> dict"""
    return T.real_tickets_live()
def pick_items(rows, res, lo, hi, dates=None):
    idx = collections.defaultdict(list)
    for r in rows: idx[(r['ticker'], r['side'])].append((r['logged'], r['ask']))
    for k in idx: idx[k].sort()
    seen = {}; unm = 0; tot = 0
    for t in T.real_tickets_live():
        if not t.get('ts'): continue
        try: ts = ep(t['ts'])
        except Exception: continue
        for l in t['legs']:
            ld = l['legdate']
            if ld is None or ld < lo or ld > hi or (dates is not None and ld not in dates): continue
            k = (l['ticker'], l['side']); tot += 1
            if k in seen: continue
            y = y_of_res(res, *k); xs = [a for (la, a) in idx.get(k, []) if la <= ts]
            if y is None or not xs: unm += 1; continue
            a = xs[-1]; seen[k] = dict(ticker=k[0], side=k[1], game=l['game'], legdate=ld, ask=a, y=y, e=e_leg(y, a))
    return list(seen.values()), dict(real_leg_instances_in_window=tot, unique_legs_scored=len(seen), unmatched_or_unsettled=unm)
# ---------------- retro ----------------
def retro():
    rows = load_log(); E = early(rows); res, _ = F.results(); lo, hi = WIN
    legs = [r for r in E.values() if r['legdate'] and lo <= r['legdate'] <= hi]
    per_day = {}
    for d in sorted({r['legdate'] for r in legs}):
        x = [r for r in legs if r['legdate'] == d]; we = [r for r in x if r['wide']]; h = [r for r in x if r['H']]
        per_day[d] = dict(early_unique_legs=len(x), early_unique_tickets=len({r['ticker'] for r in x}), wide_early_legs=len(we), wide_early_tickets=len({r['ticker'] for r in we}), H_legs=len(h), H_tickets=len({r['ticker'] for r in h}),
                          H_settled=sum(1 for r in h if r['ticker'] in res))
    snap = [r for r in rows if r['lead'] >= MIN_LEAD and (r['ask'] - r['bid']) >= WIDE - 1e-9 and r['legdate'] and lo <= r['legdate'] <= hi]
    out = dict(ts=F.now_pt(), note='retro, descriptive, cannot pass', window=WIN, per_day=per_day, totals=dict(early_unique_legs=len(legs), wide_early_legs=sum(r['wide'] for r in legs), H_legs=sum(r['H'] for r in legs)),
               scout233_rows_vs_unique=dict(wide_early_snapshot_rows=len(snap), unique_wide_early_legs_any_snapshot=len({(r['ticker'], r['side']) for r in snap}), unique_wide_early_legs_earliest=sum(r['wide'] for r in legs)))
    cp = [r['cal_p'] for r in rows if r['cal_p'] is not None and r['model_p'] is not None]; out['tracker_cal_p_equals_model_p_rows'] = dict(equal=int(sum(1 for r in rows if r['cal_p'] is not None and r['model_p'] is not None and abs(r['cal_p'] - r['model_p']) < 1e-9)), of=len(cp))
    S = []
    for r in legs:
        y = y_of_res(res, r['ticker'], r['side'])
        if y is None: continue
        d = dict(r); d['y'] = y; d['e'] = e_leg(y, r['ask']); S.append(d)
    out['n_settled_early_legs'] = len(S); out['n_unsettled_early_legs'] = len(legs) - len(S)
    G = {'ALL_early': S, 'WE_all': [x for x in S if x['wide']], 'WE_edge_lt0': [x for x in S if x['wide'] and x['edge'] < 0], 'WE_edge_0_to_3pp': [x for x in S if x['wide'] and 0 <= x['edge'] < EDGE - 1e-9],
         'H_WE_edge_ge3pp': [x for x in S if x['H']], 'NW_all': [x for x in S if not x['wide']], 'NW_edge_ge3pp': [x for x in S if not x['wide'] and x['edge'] is not None and x['edge'] >= EDGE - 1e-9]}
    out['e_at_ask'] = {k: desc(v) for k, v in G.items()}
    Hs = G['H_WE_edge_ge3pp']; out['H_by_sport_market'] = {f'{s}/{m}': desc([x for x in Hs if (x['sport'], x['market']) == (s, m)]) for s, m in sorted({(x['sport'], x['market']) for x in Hs}) if sum(1 for x in Hs if (x['sport'], x['market']) == (s, m)) >= 20}
    pool = list(E.values()); picked = {(l['ticker'], l['side']) for t in T.real_tickets_live() for l in t['legs']}
    ym = lambda tk, s: y_of_res(res, tk, s)
    for h in Hs:
        h['R'] = draw(h['ticker'], h['side'], 'R', cand_for(h, [r for r in pool if r['legdate'] == h['legdate']])); h['R_we'] = draw(h['ticker'], h['side'], 'Rwe', cand_for(h, [r for r in pool if r['legdate'] == h['legdate']], wide_only=True))
        h['R_np'] = draw(h['ticker'], h['side'], 'Rnp', cand_for(h, [r for r in pool if r['legdate'] == h['legdate']], exclude=picked))
    gr = {k: gap_summary(twin_gap(Hs, ym, k)) for k in ('R', 'R_we', 'R_np')}; out['H_minus_R'] = dict(primary_R=gr['R'], sensitivity_R_wide_early_only=gr['R_we'], sensitivity_R_excluding_real_picks=gr['R_np'], n_H_legs=len(Hs), n_H_with_twins=gr['R'].get('n', 0))
    Pi, pc = pick_items(rows, res, lo, hi); out['P_real_picks'] = dict(coverage=pc, e_at_pick_time_ask=desc(Pi))
    hp_p = None
    if Pi and Hs:
        pt, ci, p = boot_two([x['e'] for x in Hs], [x['game'] for x in Hs], [x['e'] for x in Pi], [x['game'] for x in Pi]); ptd, cid, _ = boot_two([x['e'] for x in Hs], [x['legdate'] for x in Hs], [x['e'] for x in Pi], [x['legdate'] for x in Pi])
        out['H_minus_P'] = dict(gap_pp=L.pp(pt), CI95_game_pp=[L.pp(ci[0]), L.pp(ci[1])], CI95_date_pp=[L.pp(cid[0]), L.pp(cid[1])], p_one_sided_gt0=round(p, 4), n_H=len(Hs), n_P=len(Pi)); hp_p = p
    v, info = verdict(gr['R'], hp_p, out['e_at_ask']['H_WE_edge_ge3pp']); out['would_be_verdict_if_trigger_were_met'] = v; out['verdict_detail'] = info
    out['why_not_a_pass'] = [k for k, ok in (info.get('conditions') or {}).items() if not ok]
    json.dump(out, open(os.path.join(H, 'exp224_tworegime_retro_results.json'), 'w'), indent=1, default=float); print(json.dumps(out, indent=1, default=float))
# ---------------- freeze ----------------
def freeze(date):
    now = datetime.datetime.now(F.PT); nowe = now.timestamp(); cutoff = nowe + 600
    rows = load_log(); E = early(rows); pool = [r for r in E.values() if r['legdate'] == date]
    done = {}
    if os.path.exists(FROZEN):
        for l in open(FROZEN):
            if l.strip(): j = json.loads(l); done[(j['ticker'], j['side'])] = (j['status'], j.get('revision', 0))
    psha = hashlib.sha256(canon(sorted((r['ticker'], r['side'], r['ask'], r['logged']) for r in pool)).encode()).hexdigest(); new = []
    for r in sorted(pool, key=lambda r: (r['ticker'], r['side'])):
        k = (r['ticker'], r['side'])
        if (k in done and done[k][0] != 'no_twins') or not r['wide']: continue   # a no_twins H leg is retried while its tip is still ahead (thin pool at first freeze); nothing else is ever re-written
        e = dict(kind='H' if r['H'] else 'WE_other', ticker=r['ticker'], side=r['side'], game=r['game'], legdate=r['legdate'], tip=iso(r['tip']), snap_at=iso(r['logged']), lead_h=round(r['lead'], 2), ask=r['ask'], bid=r['bid'], cal_p=r['cal_p'],
                 model_p=r['model_p'], edge=r['edge'], sport=r['sport'], market=r['market'], stratum=r['stratum'], frozen_at=now.isoformat(timespec='seconds'), pool_asof=iso(max(x['logged'] for x in pool)), n_pool_early_legs=len(pool), pool_sha256=psha)
        if r['tip'] <= nowe: e['status'] = 'too_late'; e['R'] = []; e['R_we'] = []
        elif r['H']:
            cR = cand_for(r, pool, cutoff=cutoff); cW = cand_for(r, pool, cutoff=cutoff, wide_only=True); e['n_cand'] = len(cR); e['n_cand_we'] = len(cW)
            e['R'] = draw(r['ticker'], r['side'], 'R', cR); e['R_we'] = draw(r['ticker'], r['side'], 'Rwe', cW); e['status'] = 'frozen' if e['R'] else 'no_twins'
        else: e['status'] = 'frozen'; e['R'] = []; e['R_we'] = []
        if k in done:
            if e.get('status') != 'frozen' or r['tip'] <= cutoff: continue
            e['revision'] = done[k][1] + 1; e['supersedes_status'] = 'no_twins'
        e['entry_sha256'] = hashlib.sha256(canon(e).encode()).hexdigest(); new.append(e)
    with open(FROZEN, 'a') as fh:
        for e in new: fh.write(json.dumps(e, default=float) + '\n')
    fsha = hashlib.sha256(open(FROZEN, 'rb').read()).hexdigest() if os.path.exists(FROZEN) else None
    row = dict(ts=F.now_pt(), cmd='freeze', date=date, n_early_unique_legs=len(pool), n_wide_early=sum(r['wide'] for r in pool), n_H_in_pool=sum(r['H'] for r in pool), n_new_entries=len(new), n_new_H=sum(1 for e in new if e['kind'] == 'H'),
               n_new_H_frozen=sum(1 for e in new if e['kind'] == 'H' and e['status'] == 'frozen'), n_too_late=sum(1 for e in new if e['status'] == 'too_late'), n_no_twins=sum(1 for e in new if e['status'] == 'no_twins'), pool_sha256=psha, frozen_file_sha256=fsha)
    open(os.path.join(H, 'exp224_tworegime_freeze_log.jsonl'), 'a').write(json.dumps(row) + '\n'); print(json.dumps(row, indent=1))
# ---------------- score ----------------
def score():
    ents = [json.loads(l) for l in open(FROZEN) if l.strip()] if os.path.exists(FROZEN) else []
    ents = list({(e['ticker'], e['side']): e for e in ents}.values())   # latest entry per leg (revision of a no_twins H leg supersedes it)
    res, cp = F.results(); now = datetime.datetime.now(F.PT).timestamp()
    own = sorted({e['ticker'] for e in ents if ep(e['tip']) < now}); need = own + sorted({c[0] for e in ents if e['kind'] == 'H' for c in e['R'] + e['R_we']} - set(own))   # own legs first so the GET cap never starves them
    F.settle_public([t for t in need if t not in res], res, cp); ym = lambda tk, s: y_of_res(res, tk, s)
    A = []
    for e in ents:
        if e['status'] == 'too_late': continue
        y = ym(e['ticker'], e['side'])
        if y is None: continue
        d = dict(e); d['y'] = y; d['e'] = e_leg(y, e['ask']); A.append(d)
    Hs = [x for x in A if x['kind'] == 'H']; WE = A; dates = {e['legdate'] for e in ents}
    row = dict(ts=F.now_pt(), cmd='score', n_frozen_entries=len(ents), n_H_frozen=sum(1 for e in ents if e['kind'] == 'H' and e['status'] != 'too_late'), n_H_settled=len(Hs), frozen_dates=sorted(dates))
    row['H_e_at_ask'] = desc(Hs); row['WE_all_e_at_ask'] = desc(WE)
    picked = {(l['ticker'], l['side']) for t in T.real_tickets_live() for l in t['legs']}
    gr = {k: gap_summary(twin_gap(Hs, ym, k)) for k in ('R', 'R_we')}; gr['R_excluding_real_picks'] = gap_summary(twin_gap(Hs, ym, 'R', exclude=picked)); row['H_minus_R'] = gr
    hp_p = None
    if Hs and dates:
        Pi, pc = pick_items(load_log(), res, min(dates), max(dates), dates=dates); row['P_real_picks'] = dict(coverage=pc, e_at_pick_time_ask=desc(Pi))
        if Pi:
            pt, ci, p = boot_two([x['e'] for x in Hs], [x['game'] for x in Hs], [x['e'] for x in Pi], [x['game'] for x in Pi]); ptd, cid, _ = boot_two([x['e'] for x in Hs], [x['legdate'] for x in Hs], [x['e'] for x in Pi], [x['legdate'] for x in Pi])
            row['H_minus_P'] = dict(gap_pp=L.pp(pt), CI95_game_pp=[L.pp(ci[0]), L.pp(ci[1])], CI95_date_pp=[L.pp(cid[0]), L.pp(cid[1])], p_one_sided_gt0=round(p, 4), n_H=len(Hs), n_P=len(Pi)); hp_p = p
    v, info = verdict(gr['R'], hp_p, row['H_e_at_ask']); trig = gr['R'].get('n', 0) >= 300 and gr['R'].get('n_days', 0) >= 10
    if trig:
        lf = os.path.join(H, 'exp224_tworegime_LOOK.json')
        if os.path.exists(lf): row['verdict'] = 'LOOK ALREADY TAKEN; refuse second look'
        else: json.dump(dict(ts=row['ts'], verdict=v, detail=info, state=row), open(lf, 'w'), indent=1, default=float); row['verdict'] = v; row['verdict_detail'] = info
    else: row['verdict'] = 'NO LOOK (trigger: >= 300 H legs with settled twins and >= 10 dates)'
    open(os.path.join(H, 'exp224_tworegime_log.jsonl'), 'a').write(json.dumps(row, default=float) + '\n'); print(json.dumps(row, indent=1, default=float))
if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'retro': retro()
    elif cmd == 'freeze': freeze(sys.argv[sys.argv.index('--date') + 1])
    elif cmd == 'score': score()
    else: print(__doc__)
