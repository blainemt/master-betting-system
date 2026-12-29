#!/usr/bin/env python3
"""Exp 275 (IDEA-331): reaction window of Kalshi NBA total ladders to referee-assignment posts. Spec exp275_SPEC_idea331_window.md (hash exp275_SHA256.txt). PAPER; snapshots.db mode=ro; exp271 files read-only.
  python3 research/strategy_lab/exp275_idea331.py cadence                 Part 1 (descriptive) -> exp275_data/cadence.json
  python3 research/strategy_lab/exp275_idea331.py timing                  Part 2 retro half-shift (runs only if cadence ADEQUATE) -> exp275_data/timing.json
  python3 research/strategy_lab/exp275_idea331.py score --retro           Part 3 scorer on exp271_retro (IN-SAMPLE, assumed first-seen = 14:00 UTC)
  python3 research/strategy_lab/exp275_idea331.py score                   Part 3 forward at the exp271 look (reads exp271_forward/ read-only) -> exp275_forward/score_log.jsonl, LOOK.json"""
import os, sys, json, glob, datetime, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import sqlite3, numpy as np
import exp265_cbb_ml_resid as E65
import exp267_book_agree as B67
from scipy.stats import spearmanr
X = E65.X; PT = E65.PT; ROOT = E65.ROOT; UTC = datetime.timezone.utc; SEED = 20261209
DB = 'file:' + os.path.join(ROOT, 'data', 'snapshots.db') + '?mode=ro'
DD = os.path.join(H, 'exp275_data'); FD = os.path.join(H, 'exp275_forward'); os.makedirs(DD, exist_ok=True)
ts = lambda s: datetime.datetime.fromisoformat(s).timestamp()
def now(): return datetime.datetime.now(PT)
def load_rows(first_id):
    c = sqlite3.connect(DB, uri=True, timeout=60); by = collections.defaultdict(list)
    for ke, fa, tk, yb, ya, fs in c.execute("select kalshi_event,fetched_at,ticker,yes_bid,yes_ask,floor_strike from kalshi_ladder_snapshot where id>? and series='KXNBATOTAL'", (first_id,)): by[ke].append((ts(fa), tk, yb, ya, fs))
    for ke in by: by[ke].sort()
    return by
def states(rows, t0, t1):
    """list of (t, quotes) for each distinct fetch time t in rows; quotes = carry-forward valid ladder at t. only t in [t0,t1] returned, plus the state just before t0 as ('pre')"""
    cur = {}; out = []; times = sorted({r[0] for r in rows}); i = 0; pre = None
    for t in times:
        while i < len(rows) and rows[i][0] <= t:
            _, tk, yb, ya, fs = rows[i]; cur[tk] = (yb, ya, fs); i += 1
        q = {tk: (float(b), float(a), float(x)) for tk, (b, a, x) in cur.items() if b is not None and a is not None and x is not None and 0 < b < a < 1}
        if t < t0: pre = (t, dict(q))
        elif t <= t1: out.append((t, dict(q)))
    return pre, out
def fitq(q):
    if len(q) < 3: return None
    return B67.fit_total([(x, (b + a) / 2) for b, a, x in q.values()])
def events():
    return json.load(open(os.path.join(H, 'exp271_retro', 'ladders.json')))['events']
def base(gd): return ts(gd + 'T00:00:00+00:00')
def q3(v): return [round(float(np.percentile(v, p)), 2) for p in (0, 10, 25, 50, 75, 90, 100)] if len(v) else None
# ---------- Part 1 ----------
def cadence():
    ev = events(); by = load_rows(3300000); L1 = []; ncand = []; gaps = []; hist = collections.Counter(); used = 0; per = {}
    for ke, e in ev.items():
        if 'pre' not in e or 'post' not in e: continue
        b = base(e['game_date_et']); W0 = b + 14 * 3600; tip = ts(e['start_utc']); times = sorted({r[0] for r in by[ke]})
        for t in times: hist[datetime.datetime.fromtimestamp(t, UTC).hour] += 1
        aft = [t for t in times if t >= W0]
        if not aft: continue
        used += 1; l1 = (aft[0] - W0) / 60; L1.append(l1)
        post = [t for t in times if 0 < (tip - t) / 3600 <= 3]; pe = max(post) if post else None
        n = [t for t in times if W0 <= t <= (pe if pe else tip)]; ncand.append(len(n))
        w = [t for t in times if W0 <= t <= W0 + 3 * 3600]; gaps += list(np.diff(w) / 60); per[ke] = dict(L1_min=round(l1, 1), n_cand=len(n))
    ds = sorted({e['game_date_et'] for e in ev.values()})
    out = dict(ts=now().isoformat(timespec='seconds'), label='CADENCE (descriptive; assumed W0 = 14:00 UTC = 9 AM ET)', n_events=used, date_min=ds[0], date_max=ds[-1], n_days=len(ds),
               L1_min_dist_min_p10_p25_med_p75_p90_max=q3(L1), share_L1_le_60min=round(float(np.mean(np.array(L1) <= 60)), 3), n_candidates_W0_to_POST_dist=q3(ncand), median_n_cand=float(np.median(ncand)), gaps_W0_to_W0plus3h_min_dist=q3(gaps), n_gaps=len(gaps),
               fetch_times_by_UTC_hour={str(k): v for k, v in sorted(hist.items())})
    out['ADEQUATE'] = bool(out['share_L1_le_60min'] >= 0.75 and out['median_n_cand'] >= 3); json.dump(out, open(os.path.join(DD, 'cadence.json'), 'w'), indent=1); print(json.dumps(out, indent=0))
# ---------- crew ----------
def crew_terc(m_dir):
    P = json.load(open(os.path.join(H, 'exp271_forward', 'frozen_crew.json'))); rt = P['ratings']; caps = {}
    for fn in sorted(glob.glob(os.path.join(m_dir, 'refs', '*.json'))):
        j = json.load(open(fn)); ct = ts(j['manifest']['capture_utc'])
        for g in j['games']: caps.setdefault((g['date'], g['away'] + g['home']), []).append((ct, g['officials'], ))
    return P, rt, caps
# ---------- Part 2 ----------
def timing():
    cj = os.path.join(DD, 'cadence.json')
    if not os.path.exists(cj) or not json.load(open(cj))['ADEQUATE']: print('cadence not ADEQUATE or not run: Part 2 not run'); return
    ev = events(); by = load_rows(3300000); P, rt, caps = crew_terc(os.path.join(H, 'exp271_retro')); rows = []; cov = collections.Counter()
    for ke, e in ev.items():
        if 'pre' not in e or 'post' not in e: continue
        b = base(e['game_date_et']); t0 = b + 13.5 * 3600; W0 = b + 14 * 3600; tip = ts(e['start_utc'])
        pre, st = states(by[ke], t0, tip)
        if pre is None: cov['no_pre_state'] += 1; continue
        fp = fitq(pre[1])
        if not fp: cov['pre_fit_fail'] += 1; continue
        ser = []
        for t, q in st:
            f = fitq(q)
            if f: ser.append((t, f['T']))
        endc = [(t, T) for t, T in ser if 0 < (tip - t) / 3600 <= 3]
        if not endc: cov['no_end'] += 1; continue
        tend, Tend = max(endc); dT = Tend - fp['T']
        cc = caps.get((e['game_date_et'], e['code'])); cs = None; terc = None
        if cc:
            offs = max(cc)[1]; rr = [rt[o] for o in offs if o in rt]
            if len(rr) >= 2: cs = float(np.mean(rr)); terc = 'HIGH' if cs > P['cut_hi'] else ('LOW' if cs < P['cut_lo'] else 'MID')
        r = dict(ke=ke, date=e['game_date_et'], dT=dT, cs=cs, terc=terc, defined=bool(abs(dT) >= 1.0))
        if r['defined']:
            th = [t for t, T in ser if np.sign(T - fp['T']) == np.sign(dT) and abs(T - fp['T']) >= 0.5 * abs(dT)]
            r['t_half_h_after_W0'] = (min(th) - W0) / 3600; r['t_half_h_before_tip'] = (tip - min(th)) / 3600
            def share(mark):
                s = [T for t, T in ser if t <= mark]; return (s[-1] - fp['T']) / dT if s else 0.0
            r['share_first'] = ((lambda a: (a[0][1] - fp['T']) / dT if a else None)([x for x in ser if x[0] >= W0])); r['share_W0p1h'] = share(W0 + 3600); r['share_W0p2h'] = share(W0 + 7200)
        else: cov['no_shift_lt1pt'] += 1
        rows.append(r)
    D = [r for r in rows if r['defined']]; bar = [r for r in D if r['date'] in ('2026-11-28', '2026-11-29')]
    def cell(R, key, label):
        v = [r[key] for r in R if r.get(key) is not None]
        if len(v) < 5: return dict(label=label, n=len(v), note='too few')
        rng = np.random.default_rng(SEED); bs = [np.median(rng.choice(v, len(v))) for _ in range(2000)]; dd = sorted({r['date'] for r in R if r.get(key) is not None})
        return dict(label=label, n=len(v), date_min=dd[0], date_max=dd[-1], n_days=len(dd), flag='ok' if len(dd) >= 14 else 'TOO SHORT', median=round(float(np.median(v)), 3), CI95=[round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)])
    out = dict(ts=now().isoformat(timespec='seconds'), label='RETRO IN-SAMPLE half-shift timing; assumed post W0 = 14:00 UTC (9 AM ET)', coverage=dict(cov), n_events=len(rows), n_shift_defined=len(D))
    out['t_half_h_after_W0_all'] = cell(D, 't_half_h_after_W0', 'all'); out['t_half_HIGH'] = cell([r for r in D if r['terc'] == 'HIGH'], 't_half_h_after_W0', 'HIGH'); out['t_half_LOW'] = cell([r for r in D if r['terc'] == 'LOW'], 't_half_h_after_W0', 'LOW')
    out['t_half_h_before_tip_all'] = cell(D, 't_half_h_before_tip', 'all (hours before tip, descriptive)')
    out['share_realized_at_W0p1h_median'] = cell(D, 'share_W0p1h', 'share of DeltaT realized by W0+1h'); out['share_realized_at_W0p2h_median_desc'] = cell(D, 'share_W0p2h', 'W0+2h (descriptive extra)')
    S = [r for r in D if r['cs'] is not None]
    if len(S) >= 10:
        rho = spearmanr([r['cs'] for r in S], [r['t_half_h_after_W0'] for r in S])[0]; rng = np.random.default_rng(SEED); bs = []
        for _ in range(2000):
            ix = rng.integers(0, len(S), len(S)); a = [S[i]['cs'] for i in ix]; b_ = [S[i]['t_half_h_after_W0'] for i in ix]
            bs.append(spearmanr(a, b_)[0])
        out['spearman_t_half_vs_crew_score'] = dict(n=len(S), rho=round(float(rho), 3), CI95=[round(float(np.nanpercentile(bs, 2.5)), 3), round(float(np.nanpercentile(bs, 97.5)), 3)])
    out['nov28_29_separate'] = dict(n=len(bar), t_half_h_after_W0=[round(r['t_half_h_after_W0'], 2) for r in bar])
    out['mean_signed_shift_by_tercile_pts'] = {k: dict(n=len([r for r in rows if r['terc'] == k]), mean_dT=round(float(np.mean([r['dT'] for r in rows if r['terc'] == k])), 3)) for k in ('HIGH', 'MID', 'LOW') if [r for r in rows if r['terc'] == k]}
    out['cells'] = 6; json.dump(dict(summary=out, rows=rows), open(os.path.join(DD, 'timing.json'), 'w'), indent=1, default=float); print(json.dumps(out, indent=0, default=float))
# ---------- Part 3 ----------
def score(retro):
    d_ev = 'exp271_retro' if retro else 'exp271_forward'; out_dir = DD if retro else FD; os.makedirs(out_dir, exist_ok=True); lf = os.path.join(H, d_ev, 'ladders.json'); cov = collections.Counter()
    out = dict(ts=now().isoformat(timespec='seconds'), mode='RETRO IN-SAMPLE (first-seen assumed 14:00 UTC)' if retro else 'FORWARD', coverage=cov)
    if not os.path.exists(lf): out['note'] = d_ev + '/ladders.json not present (exp271 forward freeze has not run)'; open(os.path.join(out_dir, 'score_log.jsonl'), 'a').write(json.dumps(out) + '\n'); print(out); return
    ev = json.load(open(lf))['events']; P, rt, caps = crew_terc(os.path.join(H, d_ev)); by = load_rows(3300000 if retro else 6200000); today = str(now().astimezone(datetime.timezone(datetime.timedelta(hours=-5))).date())
    # first-seen per game from refs files (forward): earliest capture with 3 officials; lower bound = previous capture of that date without it
    fs = {}
    if not retro:
        files = sorted(glob.glob(os.path.join(H, d_ev, 'refs', '*.json')), key=lambda f: json.load(open(f))['manifest']['capture_utc'])
        seen = collections.defaultdict(list); dcap = collections.defaultdict(list)
        for fn in files:
            j = json.load(open(fn)); ct = ts(j['manifest']['capture_utc']); dcap[j['manifest']['date']].append(ct)
            for g in j['games']: seen[(g['date'], g['away'] + g['home'])].append((ct, len(g['officials']) == 3))
        for k, v in seen.items():
            hit = sorted(t for t, ok in v if ok)
            if hit: lo = [t for t in dcap[k[0]] if t < hit[0]]; fs[k] = (hit[0], max(lo) if lo else None)
    rows = []; legs = []
    for ke, e in ev.items():
        if 'post' not in e: cov['no_post'] += 1; continue
        if not retro and e['game_date_et'] >= today: cov['not_over'] += 1; continue
        tip = ts(e['start_utc']); key = (e['game_date_et'], e['code']); b = base(e['game_date_et'])
        cc = caps.get(key)
        if not cc: cov['no_assignment_capture'] += 1; continue
        offs = max(cc)[1] if retro else None
        if not retro:
            pt = [x for x in cc if x[0] < tip]
            if not pt: cov['assignment_only_after_tip'] += 1; continue
            offs = max(pt)[1]
        rr = [rt[o] for o in offs if o in rt]
        if len(rr) < 2: cov['crew_unrated'] += 1; continue
        cs = float(np.mean(rr)); terc = 'HIGH' if cs > P['cut_hi'] else ('LOW' if cs < P['cut_lo'] else 'MID')
        if terc == 'MID': cov['MID_skipped'] += 1; continue
        if retro: tseen = b + 14 * 3600; lower = None
        else:
            if key not in fs: cov['no_first_seen'] += 1; continue
            tseen, lower = fs[key]
        _, st = states(by[ke], tseen, tip); first = None
        for t, q in st:
            f = fitq(q)
            if f: first = (t, q, f); break
        if first is None: cov['no_first_state'] += 1; continue
        qt = {tk: tuple(v[:3]) for tk, v in e['post']['quotes'].items()}; tip_t = ts(e['post']['fetched_at'])
        if (tip_t - first[0]) / 60 < 30: cov['first_not_30min_before_tip'] += 1; continue
        T0 = first[2]['T']; n = 0
        for tk, (b1, a1, x) in first[1].items():
            dist = x - T0
            if abs(dist) < 8 or not ((terc == 'HIGH' and dist < 0) or (terc == 'LOW' and dist > 0)): continue
            if tk not in qt: continue
            b2, a2, _ = qt[tk]
            if not (0 < b2 < a2 < 1): continue
            af, bf, at, bt = 1 - b1, 1 - a1, 1 - b2, 1 - a2
            if not (0 < bf < af < 1 and 0.03 < (af + bf) / 2 < 0.97 and 0 < bt < at < 1 and 0.03 < (at + bt) / 2 < 0.97): continue
            legs.append(dict(e=(at - af) + 0.07 * (at * (1 - at) - af * (1 - af)), game=ke, legdate=e['game_date_et'], terc=terc, ask_first=af, ask_tip=at)); n += 1
        if n: rows.append(dict(ke=ke, terc=terc, first_seen_utc=datetime.datetime.fromtimestamp(tseen, UTC).isoformat(timespec='seconds'), lower_bound_utc=None if lower is None else datetime.datetime.fromtimestamp(lower, UTC).isoformat(timespec='seconds'), first_state_utc=datetime.datetime.fromtimestamp(first[0], UTC).isoformat(timespec='seconds'), n_legs=n)); cov['games_scored_' + terc] += 1
    def mean(A, lab):
        if len(A) < 3: return dict(label=lab, n=len(A), note='too few')
        mu, ci = X.boot_mean([x['e'] for x in A], [x['game'] for x in A]); dd = sorted({x['legdate'] for x in A})
        return dict(label=lab, n=len(A), n_games=len({x['game'] for x in A}), date_min=dd[0], date_max=dd[-1], n_days=len(dd), flag='ok' if len(dd) >= 14 else 'TOO SHORT', mean_e_first_minus_tip_c=X.pp(mu), CI95_game=[X.pp(ci[0]), X.pp(ci[1])], mean_ask_first=round(float(np.mean([x['ask_first'] for x in A])), 4), mean_ask_tip=round(float(np.mean([x['ask_tip'] for x in A])), 4))
    H_ = [x for x in legs if x['terc'] == 'HIGH']; L_ = [x for x in legs if x['terc'] == 'LOW']
    out['PRIMARY_pooled'] = mean(legs, 'pooled HIGH+LOW disfavored-tail NO'); out['S1_HIGH'] = mean(H_, 'HIGH'); out['S2_LOW'] = mean(L_, 'LOW')
    if len(H_) >= 3 and len(L_) >= 3:
        d, ci = X.boot_diff([x['e'] for x in L_], [x['game'] for x in L_], [x['e'] for x in H_], [x['game'] for x in H_]); out['S3_LOW_minus_HIGH'] = dict(diff_c=X.pp(d), CI95_game=[X.pp(ci[0]), X.pp(ci[1])])
    nd = len({x['legdate'] for x in legs}); ng = len({x['game'] for x in legs}); out['gate'] = dict(n_dates=nd, high_low_games=ng, gate_met=bool((not retro) and nd >= 14 and ng >= 100)); out['cells'] = 4
    out['first_seen_timing'] = rows[:5] if not retro else 'assumed 14:00 UTC for all (retro)'
    if retro: out['first_seen_note'] = 'retro refs carry no real posting time; W0 assumed'
    if out['gate']['gate_met'] and not os.path.exists(os.path.join(FD, 'LOOK.json')):
        p = out['PRIMARY_pooled']; out['verdict'] = 'KILL' if p['mean_e_first_minus_tip_c'] <= 0 else ('KEEP' if p['CI95_game'][0] > 0 else 'INCONCLUSIVE'); json.dump(out, open(os.path.join(FD, 'LOOK.json'), 'w'), indent=1, default=float)
    open(os.path.join(out_dir, 'score_log.jsonl'), 'a').write(json.dumps(out, default=float) + '\n'); print(json.dumps(out, default=float, indent=0)[:5000])
if __name__ == '__main__':
    a = sys.argv[1:]
    {'cadence': cadence, 'timing': timing, 'score': lambda: score('--retro' in a)}[a[0]]()
