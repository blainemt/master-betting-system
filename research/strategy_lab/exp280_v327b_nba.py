#!/usr/bin/env python3
"""Exp 280 (V-327b): NBA total ladders, NO far cushions, AGREE minus SPLIT books (SBR NBA page). Spec exp280_SPEC_v327b_nba_agree.md (hash exp280_SHA256.txt). PAPER; read-only on exp271 ladders; public GETs only.
Repo root:
  python3 research/strategy_lab/exp280_v327b_nba.py capture            SBR NBA totals pages yesterday/today/tomorrow (PT) -> exp280_forward/captures/
  python3 research/strategy_lab/exp280_v327b_nba.py score              forward score (tip >= 2026-12-10; reads exp271_forward/ladders.json read-only); one look at 14 dates & 100 AGREE & 30 SPLIT games
  python3 research/strategy_lab/exp280_v327b_nba.py retro_capture|retro_score   IN-SAMPLE Nov 22-Dec 8 (closing-line proxy tags)"""
import os, sys, re, json, time, hashlib, datetime, subprocess, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.path.insert(0, os.path.join(H, '..', 'bugs')); sys.dont_write_bytecode = True
import numpy as np
import exp265_cbb_ml_resid as E65
import exp267_book_agree as B67
X = E65.X; PT = E65.PT; UTC = datetime.timezone.utc; ET = datetime.timezone(datetime.timedelta(hours=-5))
FWD0 = '2026-12-10'; SEED = 20261209; RETRO = ('2026-11-22', '2026-12-08')
URL = 'https://www.sportsbookreview.com/betting-odds/nba-basketball/totals/full-game/?date={d}'
AB = dict(NY='NYK', GS='GSW', SA='SAS', NO='NOP', BK='BKN', PHO='PHX', WSH='WAS', UTAH='UTA')
def ab(s): return AB.get(s, s)
def now(): return datetime.datetime.now(PT)
def dirs(m):
    d = os.path.join(H, 'exp280_' + m); os.makedirs(os.path.join(d, 'captures'), exist_ok=True); return d
def fetch(D, d, mode):
    tc = now(); p = subprocess.run(['curl', '-s', '-A', 'Mozilla/5.0', '-m', '60', '-w', '\n%{http_code}', URL.format(d=d)], capture_output=True, text=True); body, _, code = p.stdout.rpartition('\n')
    man = dict(capture_pt=tc.isoformat(timespec='seconds'), capture_utc=tc.astimezone(UTC).isoformat(timespec='seconds'), date=d, http=code, bytes=len(body), raw_sha256=hashlib.sha256(body.encode()).hexdigest(), mode=mode)
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', body, re.S)
    if code != '200' or not m: man.update(status='FAILED', n_games=0)
    else:
        games = []
        for tb in json.loads(m.group(1))['props']['pageProps'].get('oddsTables') or []:
            for g in tb['oddsTableModel']['gameRows']:
                gv = g['gameView']; books = {}
                for o in g.get('oddsViews') or []:
                    if o: books[o['sportsbook']] = dict(cur_total=(o.get('currentLine') or {}).get('total'), open_total=(o.get('openingLine') or {}).get('total'))
                st = gv.get('startDate'); pre = bool(st and datetime.datetime.fromisoformat(st).timestamp() > tc.timestamp())
                games.append(dict(sbr_id=gv.get('gameId'), start=st, away=ab(gv['awayTeam'].get('shortName')), home=ab(gv['homeTeam'].get('shortName')), away_score=gv.get('awayTeamScore'), home_score=gv.get('homeTeamScore'), status=gv.get('gameStatusText'), before_tip=pre, books=books))
        fn = f"cap_{tc.strftime('%Y%m%dT%H%M%S')}PT_{d}.json"; json.dump(dict(manifest=man, games=games), open(os.path.join(D, 'captures', fn), 'w'))
        man.update(status='ok', file=fn, n_games=len(games), n_pre_tip=sum(g['before_tip'] for g in games))
    open(os.path.join(D, 'capture_manifest.jsonl'), 'a').write(json.dumps(man) + '\n'); print(json.dumps(man)); time.sleep(1.5)
def capture(m):
    D = dirs(m); t = now()
    if m == 'retro':
        d0 = datetime.date.fromisoformat(RETRO[0]); days = [str(d0 + datetime.timedelta(days=i)) for i in range((datetime.date.fromisoformat(RETRO[1]) - d0).days + 1)]
    else: days = [(t + datetime.timedelta(days=o)).strftime('%Y-%m-%d') for o in (-1, 0, 1)]
    for d in days: fetch(D, d, m)
def tags(D, m, cov):
    best = {}; final = {}
    for fn in sorted(os.listdir(os.path.join(D, 'captures'))):
        j = json.load(open(os.path.join(D, 'captures', fn))); ct = datetime.datetime.fromisoformat(j['manifest']['capture_utc']).timestamp()
        for g in j['games']:
            if not g['start']: continue
            st = datetime.datetime.fromisoformat(g['start']); k = (str(st.astimezone(ET).date()), g['away'] + g['home'])
            if g.get('home_score') is not None and g.get('away_score') is not None and 'inal' in str(g.get('status')): final[k] = g['home_score'] + g['away_score']
            if m == 'forward':
                if ct >= st.timestamp(): cov['post_tip_rows_ignored_for_lines'] += 1; continue
                if st.timestamp() - ct > 3 * 3600: continue
            if k not in best or ct > best[k][0]: best[k] = (ct, g)
    out = {}
    for k, (ct, g) in best.items():
        v = [b['cur_total'] for b in g['books'].values() if b.get('cur_total') is not None]; nb = len(v); rng = (max(v) - min(v)) if v else None
        tag = 'lt4books' if nb < 4 else ('AGREE' if rng <= 0.5 else ('SPLIT' if rng >= 1.0 else 'MID')); cov['sbr_tag_' + tag] += 1
        out[k] = dict(tag=tag, n_books=nb, range=rng, final_total=final.get(k), median_total=float(np.median(v)) if v else None)
    return out
class Reg: n = 0
def info(S):
    dd = sorted({x['legdate'] for x in S}); return dict(n=len(S), n_games=len({x['game'] for x in S}), date_min=dd[0] if dd else None, date_max=dd[-1] if dd else None, n_days=len(dd), flag='ok' if len(dd) >= 14 else 'TOO SHORT')
def dif(A, B_, label):
    Reg.n += 1
    if len(A) < 3 or len(B_) < 3: return dict(label=label, n_a=len(A), n_b=len(B_), note='too few')
    d, ci = X.boot_diff([x['e'] for x in A], [x['game'] for x in A], [x['e'] for x in B_], [x['game'] for x in B_])
    return dict(label=label, **info(A + B_), n_a=len(A), n_b=len(B_), games_a=len({x['game'] for x in A}), games_b=len({x['game'] for x in B_}), e_a_c=X.pp(np.mean([x['e'] for x in A])), e_b_c=X.pp(np.mean([x['e'] for x in B_])), diff_c=X.pp(d), CI95_game=[X.pp(ci[0]), X.pp(ci[1])])
def score(m):
    D = dirs(m); lad = os.path.join(H, 'exp271_retro' if m == 'retro' else 'exp271_forward', 'ladders.json'); cov = collections.Counter(); today = str(now().astimezone(ET).date())
    out = dict(ts=now().isoformat(timespec='seconds'), mode=m, label='IN-SAMPLE retro (closing-line proxy tags)' if m == 'retro' else 'FORWARD')
    if not os.path.exists(lad): out['note'] = 'no ladders'; return finish(D, out)
    E = json.load(open(lad))['events']; tg = tags(D, m, cov)
    import settle_status as SS
    res, voids = SS.load_known(); r2, _ = E65.results()
    for k, v in r2.items(): res.setdefault(k, v)
    games = []
    for ke, e in E.items():
        gd = e['game_date_et']
        if m == 'forward' and (gd < FWD0 or gd >= today): cov['not_in_window_or_not_over'] += 1; continue
        if m == 'retro' and not (RETRO[0] <= gd <= RETRO[1]): continue
        if 'post' not in e: cov['no_post_snapshot'] += 1; continue
        t = tg.get((gd, e['code']))
        if not t: cov['no_sbr_join'] += 1; continue
        if t['tag'] not in ('AGREE', 'SPLIT'): cov['tag_' + t['tag'] + '_excluded'] += 1; continue
        f = B67.fit_total([(x, (b + a) / 2) for b, a, x in e['post']['quotes'].values()])
        if not f: cov['fit_failed'] += 1; continue
        games.append(dict(ke=ke, gd=gd, tag=t['tag'], T=f['T'], sd=f['sd'], final=t['final_total'], q=e['post']['quotes'], sbr_med=t['median_total']))
    need = sorted({tk for g in games for tk, (b, a, x) in g['q'].items() if abs(x - g['T']) >= 8 and tk not in res and tk not in voids})
    if need: r = SS.settle_status(need, res=res, voids=voids, label='exp280'); cov['settle_gets'] = r.get('status_gets')
    legs = []; resid = {'AGREE': [], 'SPLIT': []}
    for g in games:
        got = 0
        for tk, (b, a, x) in g['q'].items():
            dist = x - g['T']
            if abs(dist) < 8: continue
            r = res.get(tk)
            if r not in ('yes', 'no'): cov['far_unsettled_or_void_excluded'] += 1; continue
            ask, bid = 1 - b, 1 - a; mid = (ask + bid) / 2
            if not (0 < bid < ask < 1 and 0.03 < mid < 0.97): continue
            y = 1.0 if r == 'no' else 0.0; legs.append(dict(tag=g['tag'], e=X.e_leg(y, ask), y=y, ask=ask, game=g['ke'], legdate=g['gd'], dist=dist)); got = 1
        if got and g['final'] is not None: resid[g['tag']].append(g['final'] - g['T'])
        cov['games_with_legs_' + g['tag']] += got
    A = [x for x in legs if x['tag'] == 'AGREE']; S = [x for x in legs if x['tag'] == 'SPLIT']; nd = len({x['legdate'] for x in legs}); ga = len({x['game'] for x in A}); gs = len({x['game'] for x in S})
    out['coverage'] = dict(cov); out['gate'] = dict(n_dates=nd, agree_games=ga, split_games=gs, need='>=14 dates AND >=100 AGREE AND >=30 SPLIT games', gate_met=bool(m == 'forward' and nd >= 14 and ga >= 100 and gs >= 30))
    Reg.n = 0
    def opg(L):
        by = {}
        for x in L:
            if x['game'] not in by or (abs(x['dist']), -x['dist']) < (abs(by[x['game']]['dist']), -by[x['game']]['dist']): by[x['game']] = x
        return list(by.values())
    out['primary'] = dif(A, S, 'NO far-rung e AGREE - SPLIT'); out['S1_one_leg_per_game'] = dif(opg(A), opg(S), 'one leg per game')
    out['S2_above_T'] = dif([x for x in A if x['dist'] > 0], [x for x in S if x['dist'] > 0], 'above-T'); out['S3_below_T'] = dif([x for x in A if x['dist'] < 0], [x for x in S if x['dist'] < 0], 'below-T')
    Reg.n += 1; a = np.array(resid['AGREE']); b = np.array(resid['SPLIT']); rs = dict(n_agree=len(a), n_split=len(b))
    if len(a) > 2 and len(b) > 2:
        rng = np.random.default_rng(SEED); bs = [rng.choice(a, len(a)).std() - rng.choice(b, len(b)).std() for _ in range(2000)]
        rs.update(sd_agree=round(float(a.std()), 2), sd_split=round(float(b.std()), 2), mean_agree=round(float(a.mean()), 2), mean_split=round(float(b.mean()), 2), diff=round(float(a.std() - b.std()), 2), CI95=[round(float(np.percentile(bs, 2.5)), 2), round(float(np.percentile(bs, 97.5)), 2)])
    out['realized_sd_final_minus_T_fit'] = rs; out['cells'] = Reg.n
    out['by_tag_e'] = {k: dict(n=len(L), games=len({x['game'] for x in L}), e_c=X.pp(np.mean([x['e'] for x in L])) if L else None, hit=round(float(np.mean([x['y'] for x in L])), 4) if L else None, ask=round(float(np.mean([x['ask'] for x in L])), 4) if L else None) for k, L in (('AGREE', A), ('SPLIT', S))}
    lf = os.path.join(D, 'LOOK.json')
    if out['gate']['gate_met'] and not os.path.exists(lf):
        p = out['primary']; out['verdict'] = 'PASS' if p['CI95_game'][0] > 0 else ('KILL' if p['diff_c'] <= 0 else 'INCONCLUSIVE'); json.dump(out, open(lf, 'w'), indent=1, default=float)
    elif os.path.exists(lf): out['look'] = 'one-shot look already taken'
    return finish(D, out)
def finish(D, out):
    open(os.path.join(D, 'score_log.jsonl'), 'a').write(json.dumps(out, default=float) + '\n'); print(json.dumps(out, default=float, indent=0)[:5000]); return out
if __name__ == '__main__':
    c = sys.argv[1]
    dict(capture=lambda: capture('forward'), score=lambda: score('forward'), retro_capture=lambda: capture('retro'), retro_score=lambda: score('retro'))[c]()
