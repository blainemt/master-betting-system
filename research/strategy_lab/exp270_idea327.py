#!/usr/bin/env python3
"""Exp 270 (IDEA-327) forward SHADOW: NO-side far total cushions, AGREE minus SPLIT books. Spec exp270_SPEC_idea327_shadow.md (hash exp270_SHA256.txt). PAPER, read-only; public GETs only (SBR page, Kalshi settlement).
Run from the repo root (or this folder):
  python3 research/bugs/settle_status.py prewarm
  python3 research/strategy_lab/exp270_idea327.py capture [--dry]     SBR totals pages for yesterday/today/tomorrow (PT) -> exp270_forward/captures/cap_<PT stamp>_<date>.json + capture_manifest.jsonl
  python3 research/strategy_lab/exp270_idea327.py freeze  [--dry]     latest pre-tip Kalshi CBB total ladder per event (tip date >= 2026-12-10) -> exp270_forward/frozen.jsonl
  python3 research/strategy_lab/exp270_idea327.py score   [--dry --from D]   forward score + one-shot look gate (14 dates AND 150 AGREE games) -> exp270_forward/score_log.jsonl, LOOK.json
--dry writes to exp270_dry/ and (score) prints coverage counts only, never effect sizes."""
import os, sys, re, json, math, gzip, time, hashlib, datetime, subprocess, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.path.insert(0, os.path.join(H, '..', 'bugs')); sys.dont_write_bytecode = True
import numpy as np, pandas as pd
import exp265_cbb_ml_resid as E65
import exp267_book_agree as B67
X, F = E65.X, E65.F; PT = E65.PT; ROOT = E65.ROOT
FWD0 = '2026-12-10'; SEED = 20261209
URL = 'https://www.sportsbookreview.com/betting-odds/ncaa-basketball/totals/full-game/?date={d}'
def dirs(dry):
    d = os.path.join(H, 'exp270_dry' if dry else 'exp270_forward'); os.makedirs(os.path.join(d, 'captures'), exist_ok=True); return d
def now(): return datetime.datetime.now(PT)
# ---------------- capture ----------------
def capture(dry=False):
    D = dirs(dry); t = now(); tu = t.astimezone(datetime.timezone.utc); stamp = t.strftime('%Y%m%dT%H%M%S') + 'PT'
    for off in (-1, 0, 1):
        d = (t + datetime.timedelta(days=off)).strftime('%Y-%m-%d'); url = URL.format(d=d); tc = now()
        p = subprocess.run(['curl', '-s', '-A', 'Mozilla/5.0', '-m', '60', '-w', '\n%{http_code}', url], capture_output=True, text=True); body, _, code = p.stdout.rpartition('\n')
        man = dict(capture_pt=tc.isoformat(timespec='seconds'), capture_utc=tc.astimezone(datetime.timezone.utc).isoformat(timespec='seconds'), date=d, url=url, http=code, bytes=len(body), raw_sha256=hashlib.sha256(body.encode()).hexdigest(), dry=dry)
        m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', body, re.S)
        if code != '200' or not m: man.update(status='FAILED', n_games=0)
        else:
            games = []
            for tb in json.loads(m.group(1))['props']['pageProps'].get('oddsTables') or []:
                for g in tb['oddsTableModel']['gameRows']:
                    gv = g['gameView']; books = {}
                    for o in g.get('oddsViews') or []:
                        if not o: continue
                        cl = o.get('currentLine') or {}; ol = o.get('openingLine') or {}; books[o['sportsbook']] = dict(cur_total=cl.get('total'), open_total=ol.get('total'))
                    start = gv.get('startDate'); pre = bool(start and datetime.datetime.fromisoformat(start).timestamp() > tc.timestamp())
                    games.append(dict(sbr_id=gv.get('gameId'), start=start, home=gv['homeTeam'].get('fullName'), away=gv['awayTeam'].get('fullName'), home_score=gv.get('homeTeamScore'), away_score=gv.get('awayTeamScore'), status=gv.get('gameStatusText'), before_tip=pre, books=books))
            fn = f'cap_{stamp}_{d}.json'; json.dump(dict(manifest=man, games=games), open(os.path.join(D, 'captures', fn), 'w'))
            man.update(status='ok', file=fn, n_games=len(games), n_pre_tip=sum(g['before_tip'] for g in games), n_post_tip=sum(not g['before_tip'] for g in games), n_with_ge4_books=sum(1 for g in games if sum(1 for b in g['books'].values() if b['cur_total'] is not None) >= 4))
        open(os.path.join(D, 'capture_manifest.jsonl'), 'a').write(json.dumps(man) + '\n'); print(json.dumps(man)); time.sleep(2)
# ---------------- freeze ----------------
def freeze(dry=False):
    D = dirs(dry); fp = os.path.join(D, 'frozen.jsonl'); t = now(); today = t.strftime('%Y-%m-%d'); tip, gid = E65.tipmap(); have = set()
    if os.path.exists(fp):
        for l in open(fp):
            if l.strip(): j = json.loads(l); have.add((j['event'], j['run_id']))
    lo = today if dry else FWD0; hi = today if dry else '9999'
    runs = collections.defaultdict(lambda: collections.defaultdict(dict)); c = collections.Counter(); nt = set()
    for l in open(E65.REC):
        if 'KXNCAAMBTOTAL' not in l: continue
        try: r = json.loads(l)
        except Exception: continue
        if r.get('series') != 'KXNCAAMBTOTAL' or r.get('floor_strike') is None: continue
        code = r['event_ticker'].split('-')[1]
        if code not in tip: c['recorder_events_without_tip_dropped'] += 0 if code in nt else 1; nt.add(code); continue
        td = datetime.datetime.fromtimestamp(tip[code], PT).strftime('%Y-%m-%d')
        if not (lo <= td <= hi): continue
        lead = (tip[code] - X.ep(r['observed_at'])) / 3600.0
        if not (0 < lead <= 3): continue
        yb, ya = r.get('yb'), r.get('ya')
        if yb is None or ya is None or not (0 < yb < ya < 1): continue
        s = runs[code][r['run_id']]; s['lead'] = lead; s['obs'] = r['observed_at']; s.setdefault('q', {})[r['ticker']] = [float(yb), float(ya), float(r['floor_strike'])]
    n = 0
    for code, rr in runs.items():
        ok = [(v['lead'], rid) for rid, v in rr.items() if len(v['q']) >= 3]
        if not ok: c['no_run_>=3_quotes'] += 1; continue
        lead, rid = min(ok)
        if (code, rid) in have: c['already_frozen'] += 1; continue
        v = rr[rid]; f = B67.fit_total([(x, (b + a) / 2) for b, a, x in v['q'].values()])
        if f is None: c['fit_failed'] += 1; continue
        row = dict(event=code, game_id=gid.get(code), run_id=rid, observed_at=v['obs'], lead_h=round(lead, 3), tip_utc=datetime.datetime.fromtimestamp(tip[code], datetime.timezone.utc).isoformat(timespec='seconds'), tip_date_pt=datetime.datetime.fromtimestamp(tip[code], PT).strftime('%Y-%m-%d'),
                   T=f['T'], sd=f['sd'], rmse=f['rmse'], n_points=f['n_points'], quotes=v['q'], frozen_at=t.isoformat(timespec='seconds'), frozen_before_tip=bool(t.timestamp() < tip[code]), dry=dry)
        open(fp, 'a').write(json.dumps(row) + '\n'); n += 1; c['new'] += 1
    log = dict(ts=t.isoformat(timespec='seconds'), cmd='freeze', dry=dry, events_seen=len(runs), **c); open(os.path.join(D, 'freeze_log.jsonl'), 'a').write(json.dumps(log) + '\n'); print(json.dumps(log))
# ---------------- score ----------------
def espn_index():
    g = pd.read_parquet(os.path.join(ROOT, 'data', 'cbb', 'games.parquet'), columns=['game_id', 'final', 'start_utc', 'home_score', 'away_score']); g = g[g.final == True]; by = collections.defaultdict(list); tot = {}
    for r in g.itertuples():
        ts = pd.Timestamp(r.start_utc).timestamp(); gi = str(int(r.game_id)); by[(int(r.home_score), int(r.away_score))].append((ts, gi)); by[(int(r.away_score), int(r.home_score))].append((ts, gi)); tot[gi] = float(r.home_score + r.away_score)
    return by, tot
def tags_from_captures(D, cov):
    caps = []
    for fn in sorted(os.listdir(os.path.join(D, 'captures'))):
        j = json.load(open(os.path.join(D, 'captures', fn))); caps.append((datetime.datetime.fromisoformat(j['manifest']['capture_utc']).timestamp(), j['games']))
    by, tot = espn_index(); best = {}; final = {}
    for ct, games in caps:
        for g in games:
            sid = g['sbr_id']
            if not g['start']: continue
            st = datetime.datetime.fromisoformat(g['start']).timestamp()
            if g.get('home_score') is not None and g.get('away_score') is not None and 'inal' in str(g.get('status')): final[sid] = (g['home_score'], g['away_score'], st)
            if ct >= st: cov['post_tip_capture_rows_ignored_for_lines'] += 1; continue
            if st - ct > 3 * 3600: continue
            if sid not in best or ct > best[sid][0]: best[sid] = (ct, st, g)
    out = {}
    for sid, (ct, st, g) in best.items():
        cov['sbr_games_with_pretip_capture_le3h'] += 1
        v = [b['cur_total'] for b in g['books'].values() if b.get('cur_total') is not None]; nb = len(v); rng = (max(v) - min(v)) if v else None
        tag = 'lt4books' if nb < 4 else ('AGREE' if rng <= 0.5 else ('SPLIT' if rng >= 1.0 else 'MID'))
        if sid not in final: cov['no_final_score_yet'] += 1; continue
        hs, as_, st2 = final[sid]; cand = [z for z in by.get((int(hs), int(as_)), []) if abs(z[0] - st2) <= 3 * 3600]
        if len(cand) != 1: cov['unjoined_or_ambiguous'] += 1; continue
        out[cand[0][1]] = dict(tag=tag, n_books=nb, range=rng, capture_utc=datetime.datetime.fromtimestamp(ct, datetime.timezone.utc).isoformat(timespec='seconds'), lead_h=round((st - ct) / 3600, 2), final_total=tot[cand[0][1]])
        cov['tag_' + tag] += 1
    return out
class Reg: n = 0
def info(S):
    dd = sorted({x['legdate'] for x in S}); return dict(n=len(S), n_games=len({x['game'] for x in S}), date_min=dd[0] if dd else None, date_max=dd[-1] if dd else None, n_days=len(dd), flag='ok' if len(dd) >= 14 else 'TOO SHORT')
def dif(A, B_, label):
    Reg.n += 1
    if len(A) < 3 or len(B_) < 3: return dict(label=label, n_a=len(A), n_b=len(B_), note='too few')
    d, ci = X.boot_diff([x['e'] for x in A], [x['game'] for x in A], [x['e'] for x in B_], [x['game'] for x in B_])
    return dict(label=label, **info(A + B_), n_a=len(A), n_b=len(B_), games_a=len({x['game'] for x in A}), games_b=len({x['game'] for x in B_}), e_a_c=X.pp(np.mean([x['e'] for x in A])), e_b_c=X.pp(np.mean([x['e'] for x in B_])), diff_c=X.pp(d), CI95_game=[X.pp(ci[0]), X.pp(ci[1])])
def score(dry=False, frm=None):
    D = dirs(dry); fp = os.path.join(D, 'frozen.jsonl'); today = now().strftime('%Y-%m-%d'); lo = frm or FWD0; cov = collections.Counter(); out = dict(ts=now().isoformat(timespec='seconds'), dry=dry, from_date=lo)
    if not os.path.exists(fp): out['note'] = 'no frozen ladders yet'; return finish(D, out, dry)
    best = {}
    for l in open(fp):
        if not l.strip(): continue
        j = json.loads(l)
        if j['tip_date_pt'] < lo or (j['tip_date_pt'] >= today if not dry else datetime.datetime.fromisoformat(j['tip_utc']).timestamp() > now().timestamp()): cov['rows_out_of_window_or_not_yet_over'] += 1; continue
        if j['event'] not in best or j['observed_at'] > best[j['event']]['observed_at']: best[j['event']] = j
    cov['events_frozen_in_window'] = len(best); cov['events_frozen_before_tip'] = sum(1 for j in best.values() if j['frozen_before_tip'])
    tg = tags_from_captures(D, cov); import settle_status as SS
    res, voids = SS.load_known(); r2, _ = E65.results()
    for k, v in r2.items(): res.setdefault(k, v)
    legs = []; need = []
    for code, j in best.items():
        if not j.get('game_id') or str(j['game_id']) not in tg: cov['event_untagged_no_join_or_capture'] += 1; continue
        t = tg[str(j['game_id'])]
        if t['tag'] not in ('AGREE', 'SPLIT'): cov['event_tag_' + t['tag']] += 1; continue
        for tk, (b, a, x) in j['quotes'].items():
            if abs(x - j['T']) >= 8: need.append(tk)
    need = sorted({t for t in need if t not in res and t not in voids})
    if need: SS.settle_status(need, res=res, voids=voids, label='exp270')
    ev = {'AGREE': [], 'SPLIT': []}; resid = {'AGREE': [], 'SPLIT': []}
    for code, j in best.items():
        if not j.get('game_id') or str(j['game_id']) not in tg or tg[str(j['game_id'])]['tag'] not in ev: continue
        t = tg[str(j['game_id'])]; got = 0
        for tk, (b, a, x) in j['quotes'].items():
            dist = x - j['T']
            if abs(dist) < 8: continue
            r = res.get(tk)
            if r not in ('yes', 'no'): cov['far_ticket_unsettled_or_void_excluded'] += 1; continue
            ask, bid = 1 - b, 1 - a; mid = (ask + bid) / 2
            if not (0 < bid < ask < 1 and 0.03 < mid < 0.97): continue
            y = 1.0 if r == 'no' else 0.0; legs.append(dict(tag=t['tag'], e=X.e_leg(y, ask), y=y, ask=ask, game=code, legdate=j['tip_date_pt'], dist=dist)); got = 1
        if got: ev[t['tag']].append(code); resid[t['tag']].append(dict(r=t['final_total'] - j['T'], date=j['tip_date_pt']))
    A = [x for x in legs if x['tag'] == 'AGREE']; S = [x for x in legs if x['tag'] == 'SPLIT']; nd = len({x['legdate'] for x in legs}); ngA = len({x['game'] for x in A})
    out['coverage'] = dict(cov); out['gate'] = dict(n_dates=nd, agree_games=ngA, split_games=len({x['game'] for x in S}), need='>=14 dates AND >=150 AGREE games', gate_met=bool(nd >= 14 and ngA >= 150))
    if dry: return finish(D, out, dry)
    Reg.n = 0
    def one_per_game(L):
        by = {}
        for x in L:
            if x['game'] not in by or (abs(x['dist']), -x['dist']) < (abs(by[x['game']]['dist']), -by[x['game']]['dist']): by[x['game']] = x
        return list(by.values())
    res_ = dict(primary=dif(A, S, 'NO far-rung e AGREE - SPLIT'), S1_one_leg_per_game=dif(one_per_game(A), one_per_game(S), 'one leg per game AGREE - SPLIT'),
                S2_above_T=dif([x for x in A if x['dist'] > 0], [x for x in S if x['dist'] > 0], 'above-T tail AGREE - SPLIT'), S3_below_T=dif([x for x in A if x['dist'] < 0], [x for x in S if x['dist'] < 0], 'below-T tail AGREE - SPLIT'))
    rs = {}; Reg.n += 1
    for k in ('AGREE', 'SPLIT'):
        v = np.array([z['r'] for z in resid[k]]); rs[k] = dict(n=len(v), sd=round(float(v.std()), 2) if len(v) > 2 else None, mean=round(float(v.mean()), 2) if len(v) else None)
    if len(resid['AGREE']) > 2 and len(resid['SPLIT']) > 2:
        a = np.array([z['r'] for z in resid['AGREE']]); b = np.array([z['r'] for z in resid['SPLIT']]); rng = np.random.default_rng(SEED); bs = [rng.choice(a, len(a)).std() - rng.choice(b, len(b)).std() for _ in range(2000)]
        rs['sd_diff_agree_minus_split'] = dict(diff=round(float(a.std() - b.std()), 2), CI95_event=[round(float(np.percentile(bs, 2.5)), 2), round(float(np.percentile(bs, 97.5)), 2)])
    res_['realized_sd_final_total_minus_T_fit'] = rs; out.update(res_); out['cells'] = Reg.n
    lf = os.path.join(D, 'LOOK.json')
    if out['gate']['gate_met'] and not os.path.exists(lf):
        p = res_['primary']; out['verdict'] = 'PASS' if p['CI95_game'][0] > 0 else ('KILL' if p['diff_c'] <= 0 else 'INCONCLUSIVE'); json.dump(out, open(lf, 'w'), indent=1, default=float)
    elif os.path.exists(lf): out['look'] = 'one-shot look already taken (LOOK.json)'
    return finish(D, out, dry)
def finish(D, out, dry):
    open(os.path.join(D, 'score_log.jsonl'), 'a').write(json.dumps(out, default=float) + '\n'); print(json.dumps(out, default=float)[:3000]); return out
if __name__ == '__main__':
    a = sys.argv[1:]; dry = '--dry' in a
    if a[0] == 'capture': capture(dry)
    elif a[0] == 'freeze': freeze(dry)
    elif a[0] == 'score': score(dry, a[a.index('--from') + 1] if '--from' in a else None)
