#!/usr/bin/env python3
"""Exp 267 (IDEA-326, totals) / Exp 268 (V-326a, spreads): Kalshi CBB ladder normal fit vs SBR multi-book agreement. Spec exp267_SPEC_book_agree.md (hash exp267_SHA256.txt). PAPER, read-only; public GETs for settlement only.
  python3 exp267_book_agree.py build     (no outcomes) -> exp267_data/ladders.json
  python3 exp267_book_agree.py settle    settle_status() public GETs for far-rung tickets
  python3 exp267_book_agree.py score     -> exp267_book_agree_results.{json,md} (both exps)"""
import os, sys, json, math, datetime, collections, glob
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.path.insert(0, os.path.join(H, '..', 'bugs')); sys.dont_write_bytecode = True
import numpy as np, pandas as pd
from scipy.optimize import least_squares
from scipy.special import ndtr
import exp251_cbb_normal_fit as E51
import exp265_cbb_ml_resid as E65
import exp247_cbb_dog_shadow as S7
X, F = E65.X, E65.F; PT = E65.PT; D = os.path.join(H, 'exp267_data'); LF = os.path.join(D, 'ladders.json'); SEED = 20261209
def fit_total(pts):
    pts = [(x, p) for x, p in pts if 0.02 <= p <= 0.98]
    if len(pts) < 3 or len({x for x, _ in pts}) < 2: return None
    xs = np.array([x for x, _ in pts]); ps = np.array([p for _, p in pts]); m0 = float(np.median(xs)); best = None
    for t0 in (m0 - 10, m0, m0 + 10):
        try: o = least_squares(lambda th: ndtr((th[0] - xs) / th[1]) - ps, [t0, 16.0], bounds=([60, 3], [260, 40]))
        except Exception: continue
        if o.success and (best is None or o.cost < best.cost): best = o
    if best is None: return None
    return dict(T=float(best.x[0]), sd=float(best.x[1]), rmse=float(np.sqrt(np.mean(best.fun ** 2))), n_points=len(pts))
def build():
    tip, gid = E65.tipmap(); runs = collections.defaultdict(lambda: collections.defaultdict(lambda: dict(t={}, s={})))
    for l in open(E65.REC):
        if 'KXNCAAMBTOTAL' not in l and 'KXNCAAMBSPREAD' not in l: continue
        try: r = json.loads(l)
        except Exception: continue
        se = r.get('series')
        if se not in ('KXNCAAMBTOTAL', 'KXNCAAMBSPREAD') or r.get('floor_strike') is None: continue
        code = r['event_ticker'].split('-')[1]
        if code not in tip: continue
        lead = (tip[code] - X.ep(r['observed_at'])) / 3600.0
        if not (0 < lead <= 3): continue
        yb, ya = r.get('yb'), r.get('ya')
        if yb is None or ya is None: continue
        s = runs[code][r['run_id']]; s['lead'] = lead
        (s['t'] if se == 'KXNCAAMBTOTAL' else s['s'])[r['ticker']] = (float(yb), float(ya), float(r['floor_strike']))
    out = {}
    for code, rr in runs.items():
        e = dict(code=code, game_id=gid.get(code), date=datetime.datetime.fromtimestamp(tip[code], PT).strftime('%Y-%m-%d'))
        for k in ('t', 's'):
            ok = [(v['lead'], rid) for rid, v in rr.items() if sum(1 for b, a, x in v[k].values() if 0 < b < a < 1) >= 3]
            if not ok: continue
            lead, rid = min(ok); q = {tk: v for tk, v in rr[rid][k].items() if 0 < v[0] < v[1] < 1}
            if k == 't':
                f = fit_total([(x, (b + a) / 2) for b, a, x in q.values()])
                if f: e['total'] = dict(run_id=rid, lead=lead, **f, quotes={tk: list(v) for tk, v in q.items()})
            else:
                f = E51.fit([(S7.team(tk), x, (b + a) / 2) for tk, (b, a, x) in q.items()])
                if f and f['fav']: e['spread'] = dict(run_id=rid, lead=lead, **f, quotes={tk: list(v) for tk, v in q.items()})
        out[code] = e
    json.dump(dict(built_at=F.now_pt(), events=out), open(LF, 'w')); print('events', len(out), 'with total fit', sum(1 for e in out.values() if 'total' in e), 'with spread fit', sum(1 for e in out.values() if 'spread' in e))
def sbr_tags():
    g = pd.read_parquet(os.path.join(E65.ROOT, 'data', 'cbb', 'games.parquet'), columns=['game_id', 'final', 'start_utc', 'home_score', 'away_score']); g = g[g.final == True]
    g['ts'] = pd.to_datetime(g.start_utc, utc=True).map(lambda t: t.timestamp()); by = collections.defaultdict(list)
    for r in g.itertuples(): by[(int(r.home_score), int(r.away_score))].append((r.ts, str(int(r.game_id)), False)); by[(int(r.away_score), int(r.home_score))].append((r.ts, str(int(r.game_id)), True))
    tags = {}; cov = collections.Counter()
    for mk, field in (('totals', 'cur_total'), ('spread', 'cur_home_spread')):
        seen = set()
        for fp in sorted(glob.glob(os.path.join(D, f'sbr_{mk}_*.json'))):
            for x in json.load(open(fp))['games']:
                if x['sbr_id'] in seen: continue
                seen.add(x['sbr_id']); cov[f'{mk}_sbr_games'] += 1
                v = [b[field] for b in x['books'].values() if b.get(field) is not None]; nb = len(v)
                if x['home_score'] is None or x['away_score'] is None or not x['start']: cov[f'{mk}_no_score'] += 1; continue
                ts = datetime.datetime.fromisoformat(x['start']).timestamp(); c = [z for z in by.get((int(x['home_score']), int(x['away_score'])), []) if abs(z[0] - ts) <= 3 * 3600]
                if len(c) != 1: cov[f'{mk}_unjoined_or_ambiguous'] += 1; continue
                gid, swapped = c[0][1], c[0][2]
                if swapped: v = [-z for z in v] if mk == 'spread' else v; cov[f'{mk}_joined_swapped'] += 1
                cov[f'{mk}_joined'] += 1; rng = (max(v) - min(v)) if v else None
                tag = 'lt4books' if nb < 4 else ('AGREE' if rng <= 0.5 else ('SPLIT' if rng >= 1.0 else 'mid'))
                cov[f'{mk}_books_ge4'] += nb >= 4; cov[f'{mk}_tag_{tag}'] += 1
                tags[(mk, gid)] = dict(tag=tag, n_books=nb, range=rng, books=sorted(x['books']))
    return tags, cov
def results():
    import settle_status as SS
    res, voids = SS.load_known(); r2, _ = E65.results()
    for k, v in r2.items(): res.setdefault(k, v)
    return res, voids, SS
def far_tickets(e, k):
    f = e[k]; out = []
    for tk, (b, a, x) in f['quotes'].items():
        if k == 'total': dist = x - f['T']; grp = 'above' if dist > 0 else 'below'
        else:
            mt = f['S'] if S7.team(tk) == f['fav'] else -f['S']; dist = x - mt; grp = 'fav_ticket' if S7.team(tk) == f['fav'] else 'dog_ticket'
        if abs(dist) >= 8: out.append((tk, b, a, x, dist, grp))
    return out
def settle():
    E = json.load(open(LF))['events']; res, voids, SS = results(); tags, _ = sbr_tags()
    need = []
    for code, e in E.items():
        for k, mk in (('total', 'totals'), ('spread', 'spread')):
            if k in e and tags.get((mk, str(e.get('game_id'))), {}).get('tag') in ('AGREE', 'SPLIT') and e['date'] < '2026-12-09':
                need += [t[0] for t in far_tickets(e, k) if t[0] not in res and t[0] not in voids]
    need = sorted(set(need)); print('need', len(need)); r = SS.settle_status(need, res=res, voids=voids, label='exp267'); print(r['counts'], r['warnings'])
def info(S):
    dd = sorted({x['legdate'] for x in S}); return dict(n=len(S), n_games=len({x['game'] for x in S}), date_min=dd[0] if dd else None, date_max=dd[-1] if dd else None, n_days=len(dd), flag='ok' if len(dd) >= 14 else 'TOO SHORT')
class Reg: n = 0
def dif(A, B_, label):
    Reg.n += 1
    if len(A) < 3 or len(B_) < 3: return dict(label=label, n_a=len(A), n_b=len(B_))
    d, ci = X.boot_diff([x['e'] for x in A], [x['game'] for x in A], [x['e'] for x in B_], [x['game'] for x in B_])
    return dict(label=label, **info(A + B_), n_a=len(A), n_b=len(B_), games_a=len({x['game'] for x in A}), games_b=len({x['game'] for x in B_}), e_a_c=X.pp(np.mean([x['e'] for x in A])), e_b_c=X.pp(np.mean([x['e'] for x in B_])), diff_c=X.pp(d), CI95_game=[X.pp(ci[0]), X.pp(ci[1])])
def sd_diff(evA, evB, label):
    Reg.n += 3; a = np.array([e['sd'] for e in evA]); b = np.array([e['sd'] for e in evB])
    if len(a) < 3 or len(b) < 3: return dict(label=label, n_agree=len(a), n_split=len(b))
    rng = np.random.default_rng(SEED); bs = [rng.choice(a, len(a)).mean() - rng.choice(b, len(b)).mean() for _ in range(2000)]
    dd = sorted({e['date'] for e in evA + evB})
    return dict(label=label, n_agree=len(a), n_split=len(b), date_min=dd[0], date_max=dd[-1], n_days=len(dd), flag='ok' if len(dd) >= 14 else 'TOO SHORT', sd_agree_mean=round(float(a.mean()), 3), sd_split_mean=round(float(b.mean()), 3), sd_agree_median=round(float(np.median(a)), 3), sd_split_median=round(float(np.median(b)), 3),
                diff=round(float(a.mean() - b.mean()), 3), CI95_event=[round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)])
def one(k, mk, E, tags, res, voids, cov):
    Reg.n = 0; ev = {'AGREE': [], 'SPLIT': []}; legs = {'AGREE': [], 'SPLIT': []}; c = collections.Counter()
    for code, e in E.items():
        if k not in e: continue
        c['kalshi_fit'] += 1; t = tags.get((mk, str(e.get('game_id'))))
        if t is None: c['no_sbr_join'] += 1; continue
        c['tag_' + t['tag']] += 1
        if t['tag'] not in ev: continue
        ev[t['tag']].append(dict(sd=e[k]['sd'], date=e['date']))
        for tk, b, a, x, dist, grp in far_tickets(e, k):
            r = res.get(tk)
            if r not in ('yes', 'no'): c['far_ticket_unsettled_or_void'] += 1; continue
            for side, ask in (('yes', a), ('no', 1 - b)):
                bid = b if side == 'yes' else 1 - a; mid = (ask + bid) / 2
                if not (0 < bid < ask < 1 and 0.03 < mid < 0.97): continue
                y = 1.0 if r == side else 0.0; legs[t['tag']].append(dict(e=X.e_leg(y, ask), y=y, ask=ask, side=side, grp=grp, game=code, legdate=e['date'], dist=dist))
    out = dict(coverage=dict(c), sd=sd_diff(ev['AGREE'], ev['SPLIT'], f'{k} fitted sd AGREE - SPLIT'))
    A, B_ = legs['AGREE'], legs['SPLIT']; out['far_pooled'] = dif(A, B_, f'{k} far-rung e AGREE - SPLIT')
    for s in ('yes', 'no'): out[f'far_side_{s}'] = dif([x for x in A if x['side'] == s], [x for x in B_ if x['side'] == s], f'{k} far {s} AGREE - SPLIT')
    for gname in sorted({x['grp'] for x in A + B_}): out[f'far_{gname}'] = dif([x for x in A if x['grp'] == gname], [x for x in B_ if x['grp'] == gname], f'{k} far {gname} AGREE - SPLIT')
    out['far_arm_means'] = dict(agree=info(A) | dict(e_c=X.pp(np.mean([x['e'] for x in A])) if A else None, ask=round(float(np.mean([x['ask'] for x in A])), 4) if A else None), split=info(B_) | dict(e_c=X.pp(np.mean([x['e'] for x in B_])) if B_ else None, ask=round(float(np.mean([x['ask'] for x in B_])), 4) if B_ else None))
    sd = out['sd']; fp = out['far_pooled']
    if sd.get('diff') is not None and sd['diff'] <= -0.5: v = 'KILL (Kalshi already prices it: AGREE sd >= 0.5 lower)'
    elif fp.get('diff_c') is None: v = 'NOT SCOREABLE'
    elif fp['diff_c'] <= 0: v = 'KILL (far-rung contrast <= 0)'
    elif fp['CI95_game'][0] > 0: v = 'PASS'
    else: v = 'INCONCLUSIVE'
    out['verdict'] = v + (' / TOO SHORT' if fp.get('n_days', 0) and fp['n_days'] < 14 else ''); out['m_cells'] = Reg.n; return out
def score():
    E = json.load(open(LF))['events']; tags, cov = sbr_tags(); res, voids, SS = results()
    out = dict(spec='exp267_SPEC_book_agree.md', run_at=F.now_pt(), sbr_coverage=dict(cov), sbr_books_seen=sorted({b for t in tags.values() for b in t['books']}),
               n_books_dist_totals=dict(collections.Counter(t['n_books'] for (mk, _), t in tags.items() if mk == 'totals')), n_books_dist_spread=dict(collections.Counter(t['n_books'] for (mk, _), t in tags.items() if mk == 'spread')))
    out['exp267_totals'] = one('total', 'totals', E, tags, res, voids, cov); out['exp268_spreads'] = one('spread', 'spread', E, tags, res, voids, cov)
    json.dump(out, open(os.path.join(H, 'exp267_book_agree_results.json'), 'w'), indent=1, default=float)
    t = [f"# Exp 267/268 ({out['run_at']})"]
    def walk(d, pre=''):
        for kk, v in d.items():
            if isinstance(v, dict) and not any(isinstance(w, dict) for w in v.values()): t.append(f"- {pre}{kk}: {json.dumps(v, default=float)}")
            elif isinstance(v, dict): walk(v, pre + kk + '|')
            else: t.append(f"- {pre}{kk}: {json.dumps(v, default=float)}")
    walk(out); open(os.path.join(H, 'exp267_book_agree_results.md'), 'w').write('\n'.join(t) + '\n'); print('\n'.join(t))
if __name__ == '__main__': dict(build=build, settle=settle, score=score)[sys.argv[1]]()
