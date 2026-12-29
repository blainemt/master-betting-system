#!/usr/bin/env python3
"""Exp 271 (IDEA-328): NBA referee crews vs Kalshi NBA total ladders. Spec exp271_SPEC_idea328_refs.md (hash exp271_SHA256.txt). PAPER; snapshots.db mode=ro; public GETs only.
Run from the repo root:
  python3 research/strategy_lab/exp271_idea328.py crew                      (once) freeze crew ratings + tercile cutoffs -> exp271_forward/frozen_crew.json
  python3 research/strategy_lab/exp271_idea328.py capture [--retro|--dry]   NBA assignments JSON: today+tomorrow ET (forward) or Nov 22..Dec 8 (retro)
  python3 research/strategy_lab/exp271_idea328.py freeze  [--retro|--dry]   incremental read-only scan of snapshots.db KXNBATOTAL -> PRE/POST ladders per event
  python3 research/strategy_lab/exp271_idea328.py score   [--retro|--dry]   settle (settle_status public GETs) + cells; forward look gate 14 dates & 100 HIGH+LOW games"""
import os, sys, json, time, hashlib, datetime, subprocess, sqlite3, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.path.insert(0, os.path.join(H, '..', 'bugs')); sys.dont_write_bytecode = True
import numpy as np, pandas as pd
import exp265_cbb_ml_resid as E65
import exp267_book_agree as B67
X, F = E65.X, E65.F; PT = E65.PT; ROOT = E65.ROOT; UTC = datetime.timezone.utc; ET = datetime.timezone(datetime.timedelta(hours=-5))
DB = 'file:' + os.path.join(ROOT, 'data', 'snapshots.db') + '?mode=ro'; API = 'https://official.nba.com/wp-json/api/v1/get-game-officials?&date={d}'
FWD0 = '2026-12-10'; RETRO = ('2026-11-22', '2026-12-08'); SEED = 20261209; MON = {m: i for i, m in enumerate(['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'], 1)}
def mode(a): return 'retro' if '--retro' in a else ('dry' if '--dry' in a else 'forward')
def D(m):
    d = os.path.join(H, {'forward': 'exp271_forward', 'retro': 'exp271_retro', 'dry': 'exp271_dry'}[m]); os.makedirs(os.path.join(d, 'refs'), exist_ok=True); return d
def now(): return datetime.datetime.now(PT)
def evdate(ke):
    c = ke.split('-')[1]; return f'20{c[:2]}-{MON[c[2:5]]:02d}-{c[5:7]}', c[7:]
# ---------- crew ----------
def crew():
    fp = os.path.join(H, 'exp271_forward', 'frozen_crew.json'); os.makedirs(os.path.dirname(fp), exist_ok=True)
    if os.path.exists(fp): print('already frozen'); return
    o = pd.read_pickle(os.path.join(ROOT, 'data', 'nba_factors', 'officials.pkl')); t = pd.read_pickle(os.path.join(ROOT, 'data', 'nba_factors', 'team_games.pkl')); t = t[t.season == 2025]
    g = t[t.home == 1][['gid', 'season', 'team', 'opp', 'fta', 'o_fta']].copy(); g['gfta'] = g.fta + g.o_fta
    tf = t.groupby('team').apply(lambda x: (x.fta + x.o_fta).mean(), include_groups=False)
    g['nfta'] = g.gfta - (g.team.map(tf) + g.opp.map(tf)) / 2; o['gid'] = o.gid.astype(str); g['gid'] = g.gid.astype(str)
    m = g.merge(o, on='gid').explode('officials'); s = m.groupby('officials').agg(n=('gid', 'size'), r=('nfta', 'mean')); s = s[s.n >= 25]; rt = s.r.to_dict()
    cs = m.assign(rr=m.officials.map(rt)).groupby('gid').rr.agg(['mean', 'count']); cs = cs[cs['count'] >= 2]['mean']
    P = dict(ratings={k: float(v) for k, v in rt.items()}, n_officials=len(rt), cut_lo=float(np.percentile(cs, 100 / 3)), cut_hi=float(np.percentile(cs, 200 / 3)), n_games_2025=int(len(cs)), frozen_at=now().isoformat(timespec='seconds'))
    json.dump(P, open(fp, 'w'), indent=1); print({k: v for k, v in P.items() if k != 'ratings'})
# ---------- capture ----------
def capture(m):
    d = D(m); t = now(); et = t.astimezone(ET).date()
    days = [str(datetime.date(2026, 11, 22) + datetime.timedelta(days=i)) for i in range(17)] if m == 'retro' else [str(et), str(et + datetime.timedelta(days=1))]
    for day in days:
        tc = now(); p = subprocess.run(['curl', '-s', '-A', 'Mozilla/5.0', '-m', '60', '-w', '\n%{http_code}', API.format(d=day)], capture_output=True, text=True); body, _, code = p.stdout.rpartition('\n')
        man = dict(capture_pt=tc.isoformat(timespec='seconds'), capture_utc=tc.astimezone(UTC).isoformat(timespec='seconds'), date=day, http=code, bytes=len(body), sha256=hashlib.sha256(body.encode()).hexdigest(), mode=m)
        try: rows = json.loads(body)['nba']['Table']['rows']
        except Exception: rows = None
        if code != '200' or rows is None: man['status'] = 'FAILED'
        else:
            g = [dict(date=day, away=r['away_team_abbr'], home=r['home_team_abbr'], game_code=r['game_code'], officials=[r.get(f'official{i}') for i in (1, 2, 3) if r.get(f'official{i}')], alternate=r.get('official4')) for r in rows]
            fn = f"refs_{day}_{tc.strftime('%Y%m%dT%H%M%S')}PT.json"; json.dump(dict(manifest=man, games=g), open(os.path.join(d, 'refs', fn), 'w')); man.update(status='ok', file=fn, n_games=len(g), n_with_3=sum(len(x['officials']) == 3 for x in g))
        open(os.path.join(d, 'capture_manifest.jsonl'), 'a').write(json.dumps(man) + '\n'); print(json.dumps(man)); time.sleep(1)
# ---------- freeze ----------
def freeze(m):
    d = D(m); sf = os.path.join(d, 'ladders.json'); St = json.load(open(sf)) if os.path.exists(sf) else dict(last_id=3300000 if m == 'retro' else 6200000, events={})
    lo, hi = (RETRO if m == 'retro' else (FWD0, '9999')) if m != 'dry' else (str(now().astimezone(ET).date()), '9999')
    c = sqlite3.connect(DB, uri=True, timeout=60); slots = collections.defaultdict(dict); meta = {}; mx = St['last_id']
    for i, ke, st, fa, fs, yb, ya, tk, sl in c.execute("select id,kalshi_event,start_utc,fetched_at,floor_strike,yes_bid,yes_ask,ticker,slot from kalshi_ladder_snapshot where id>? and series='KXNBATOTAL'", (St['last_id'],)):
        mx = max(mx, i)
        if not st or not ke or fs is None or yb is None or ya is None or not (0 < yb < ya < 1): continue
        gd, code = evdate(ke)
        if not (lo <= gd <= hi): continue
        slots[(ke, sl or fa[:16])][tk] = (float(yb), float(ya), float(fs), fa); meta[ke] = (st, gd, code)
    for (ke, sl), q in slots.items():
        st, gd, code = meta[ke]; fa = max(v[3] for v in q.values()); tst = datetime.datetime.fromisoformat(st).timestamp(); tfa = datetime.datetime.fromisoformat(fa).timestamp()
        cut = datetime.datetime.fromisoformat(gd + 'T13:30:00+00:00').timestamp(); lead = (tst - tfa) / 3600
        e = St['events'].setdefault(ke, dict(event=ke, start_utc=st, game_date_et=gd, code=code))
        for kind, ok in (('pre', tfa < cut), ('post', 0 < lead <= 3)):
            if ok and len(q) >= 3 and (kind not in e or fa > e[kind]['fetched_at']): e[kind] = dict(fetched_at=fa, slot=sl, lead_h=round(lead, 3), quotes={tk: list(v[:3]) for tk, v in q.items()})
    St['last_id'] = mx; St['frozen_at'] = now().isoformat(timespec='seconds'); json.dump(St, open(sf, 'w'))
    print(json.dumps(dict(mode=m, last_id=mx, events=len(St['events']), with_pre=sum('pre' in e for e in St['events'].values()), with_post=sum('post' in e for e in St['events'].values()))))
# ---------- score ----------
class Reg: n = 0
def info(S):
    dd = sorted({x['legdate'] for x in S}); return dict(n=len(S), n_games=len({x['game'] for x in S}), date_min=dd[0] if dd else None, date_max=dd[-1] if dd else None, n_days=len(dd), flag='ok' if len(dd) >= 14 else 'TOO SHORT')
def dif(A, B_, label):
    Reg.n += 1
    if len(A) < 3 or len(B_) < 3: return dict(label=label, n_a=len(A), n_b=len(B_), note='too few')
    d, ci = X.boot_diff([x['e'] for x in A], [x['game'] for x in A], [x['e'] for x in B_], [x['game'] for x in B_])
    return dict(label=label, **info(A + B_), n_a=len(A), n_b=len(B_), games_a=len({x['game'] for x in A}), games_b=len({x['game'] for x in B_}), e_a_c=X.pp(np.mean([x['e'] for x in A])), e_b_c=X.pp(np.mean([x['e'] for x in B_])), diff_c=X.pp(d), CI95_game=[X.pp(ci[0]), X.pp(ci[1])])
def fitq(q): return B67.fit_total([(x, (b + a) / 2) for b, a, x in q.values()])
def finals():
    """NBA finals from Kalshi settlement is per rung; realized total via nba_factors is not current -> use public GET of the ladder? Not needed: realized total only descriptive, from settled rungs bracket."""
    return {}
def score(m):
    d = D(m); St = json.load(open(os.path.join(d, 'ladders.json'))); P = json.load(open(os.path.join(H, 'exp271_forward', 'frozen_crew.json'))); rt = P['ratings']; cov = collections.Counter(); today = str(now().astimezone(ET).date())
    caps = {}
    for fn in sorted(os.listdir(os.path.join(d, 'refs'))):
        j = json.load(open(os.path.join(d, 'refs', fn))); ct = datetime.datetime.fromisoformat(j['manifest']['capture_utc']).timestamp()
        for g in j['games']: caps.setdefault((g['date'], g['away'] + g['home']), []).append((ct, g['officials']))
    import settle_status as SS
    res, voids = SS.load_known(); r2, _ = E65.results()
    for k, v in r2.items(): res.setdefault(k, v)
    games = []
    for ke, e in St['events'].items():
        if e['game_date_et'] >= today: cov['not_over'] += 1; continue
        tst = datetime.datetime.fromisoformat(e['start_utc']).timestamp(); cc = caps.get((e['game_date_et'], e['code']))
        if not cc: cov['no_assignment_capture'] += 1; continue
        pre_tip = [x for x in cc if x[0] < tst]
        if m == 'forward':
            if not pre_tip: cov['assignment_captured_only_after_tip'] += 1; continue
            offs = max(pre_tip)[1]
        else: offs = max(cc)[1]
        rr = [rt[o] for o in offs if o in rt]
        if len(rr) < 2: cov['crew_unrated'] += 1; continue
        cs = float(np.mean(rr)); terc = 'HIGH' if cs > P['cut_hi'] else ('LOW' if cs < P['cut_lo'] else 'MID')
        if 'post' not in e: cov['no_post_snapshot'] += 1; continue
        fpost = fitq(e['post']['quotes'])
        if not fpost: cov['post_fit_failed'] += 1; continue
        fpre = fitq(e['pre']['quotes']) if 'pre' in e else None
        if fpre is None: cov['no_pre_snapshot_or_fit'] += 1
        games.append(dict(ke=ke, date=e['game_date_et'], cs=cs, terc=terc, T_post=fpost['T'], sd_post=fpost['sd'], T_pre=fpre['T'] if fpre else None, quotes=e['post']['quotes'])); cov['games_scored_' + terc] += 1
    need = sorted({tk for g in games if g['terc'] != 'MID' for tk, (b, a, x) in g['quotes'].items() if abs(x - g['T_post']) >= 8 and tk not in res and tk not in voids})
    if need: r = SS.settle_status(need, res=res, voids=voids, label='exp271'); cov['settle_gets'] = r.get('status_gets')
    legs = []
    for g in games:
        if g['terc'] == 'MID': continue
        for tk, (b, a, x) in g['quotes'].items():
            dist = x - g['T_post']
            if abs(dist) < 8: continue
            r = res.get(tk)
            if r not in ('yes', 'no'): cov['far_unsettled_or_void_excluded'] += 1; continue
            ask, bid = 1 - b, 1 - a; mid = (ask + bid) / 2
            if not (0 < bid < ask < 1 and 0.03 < mid < 0.97): continue
            tail = 'above' if dist > 0 else 'below'; dis = (g['terc'] == 'HIGH' and tail == 'below') or (g['terc'] == 'LOW' and tail == 'above')
            y = 1.0 if r == 'no' else 0.0; legs.append(dict(e=X.e_leg(y, ask), y=y, ask=ask, game=g['ke'], legdate=g['date'], tail=tail, terc=g['terc'], dis=dis, dist=dist))
    Reg.n = 0; out = dict(ts=now().isoformat(timespec='seconds'), mode=m, coverage=dict(cov), crew_cutoffs=[P['cut_lo'], P['cut_hi']])
    sh = [g for g in games if g['T_pre'] is not None]
    if len(sh) >= 10:
        Reg.n += 1; xs = np.array([g['cs'] for g in sh]); ys = np.array([g['T_post'] - g['T_pre'] for g in sh]); A_ = np.column_stack([np.ones(len(xs)), xs]); b = np.linalg.lstsq(A_, ys, rcond=None)[0]; rng = np.random.default_rng(SEED); bs = []
        for _ in range(2000): ix = rng.integers(0, len(xs), len(xs)); bs.append(np.linalg.lstsq(A_[ix], ys[ix], rcond=None)[0][1])
        dd = sorted({g['date'] for g in sh})
        out['a_shift_slope'] = dict(n_games=len(sh), date_min=dd[0], date_max=dd[-1], n_days=len(dd), flag='ok' if len(dd) >= 14 else 'TOO SHORT', slope_pts_per_crew_fta=round(float(b[1]), 3), CI95=[round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)], crew_score_sd=round(float(xs.std()), 3), mean_shift=round(float(ys.mean()), 3))
        for k in ('HIGH', 'MID', 'LOW'):
            Reg.n += 1; v = [g['T_post'] - g['T_pre'] for g in sh if g['terc'] == k]; out[f'a_shift_mean_{k}'] = dict(n=len(v), mean=round(float(np.mean(v)), 3) if v else None, sd=round(float(np.std(v)), 3) if v else None)
    else: out['a_shift_slope'] = dict(n_games=len(sh), note='too few')
    D_ = [x for x in legs if x['dis']]; O_ = [x for x in legs if not x['dis']]
    out['b_primary_disfavored_minus_other'] = dif(D_, O_, 'NO far e: disfavored tail - other tail')
    for tail, nm in (('above', 'S1_above_T_NO_LOW_minus_HIGH'), ('below', 'S2_below_T_NO_LOW_minus_HIGH')):
        out[nm] = dif([x for x in legs if x['tail'] == tail and x['terc'] == 'LOW'], [x for x in legs if x['tail'] == tail and x['terc'] == 'HIGH'], nm)
    def opg(L):
        by = {}
        for x in L:
            k = (x['game'], x['tail'])
            if k not in by or abs(x['dist']) < abs(by[k]['dist']): by[k] = x
        return list(by.values())
    L1 = opg(legs)
    for tail in ('above', 'below'): out[f'S3_one_per_game_{tail}_LOW_minus_HIGH'] = dif([x for x in L1 if x['tail'] == tail and x['terc'] == 'LOW'], [x for x in L1 if x['tail'] == tail and x['terc'] == 'HIGH'], f'one per game {tail}')
    gl = {x['game'] for x in legs}; nd = len({x['legdate'] for x in legs}); out['gate'] = dict(n_dates=nd, high_low_games=len(gl), gate_met=bool(m == 'forward' and nd >= 14 and len(gl) >= 100))
    out['cells'] = Reg.n
    if out['gate']['gate_met'] and not os.path.exists(os.path.join(d, 'LOOK.json')):
        p = out['b_primary_disfavored_minus_other']; s = out['a_shift_slope']
        out['verdict'] = 'KILL' if p['diff_c'] <= 0 else ('PASS' if p['CI95_game'][0] > 0 and s['CI95'][0] <= 0 <= s['CI95'][1] else 'INCONCLUSIVE'); json.dump(out, open(os.path.join(d, 'LOOK.json'), 'w'), indent=1, default=float)
    if m == 'dry': out = dict(ts=out['ts'], mode=m, coverage=out['coverage'], gate=out['gate'])
    open(os.path.join(d, 'score_log.jsonl'), 'a').write(json.dumps(out, default=float) + '\n'); print(json.dumps(out, default=float, indent=0)[:4000]); return out
if __name__ == '__main__':
    a = sys.argv[1:]; m = mode(a)
    dict(crew=lambda: crew(), capture=lambda: capture(m), freeze=lambda: freeze(m), score=lambda: score(m))[a[0]]()
