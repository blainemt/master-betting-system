#!/usr/bin/env python3
"""Exp 230 (IDEA-303, V-303a): out-of-sample holdout of the FADE on the Oct 21 - Dec 2 ladder snapshots (same data as Exp 229). Spec exp230_SPEC_fade_holdout.md (hash in exp230_SHA256.txt). PAPER, read-only.
Reads data/snapshots.db table kalshi_ladder_snapshot with mode=ro (never written; raw_json column never selected); public unauthenticated GET /markets?event_ticker= for results not in exp229's cache.
Writes only exp230_* files. Reuses exp225_drift_dose (cell, boot_mean, boot_diff, e_leg, pp) and exp227 one_per_game unchanged.
  python3 exp230_fade_holdout.py extract   one read-only pass -> exp230_data/legs_both_windows.json (no outcomes)
  python3 exp230_fade_holdout.py count     step one: coverage counts and the <100-faded-legs stop rule -> exp230_fade_holdout_counts.json
  python3 exp230_fade_holdout.py fetch     results for needed events (exp229 cache first, then public GET) -> exp230_data/event_results_extra.jsonl
  python3 exp230_fade_holdout.py score     arm tables, verdict -> exp230_fade_holdout_results.json / .md"""
import os, sys, json, sqlite3, datetime, collections, time, urllib.request, concurrent.futures as cf
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np
import exp225_drift_dose as X
import exp227_idea296_297 as Z
M = X.M
D = os.path.join(H, 'exp230_data'); LEGS = os.path.join(D, 'legs_both_windows.json'); EXTRA = os.path.join(D, 'event_results_extra.jsonl'); C229 = os.path.join(H, 'exp229_data', 'event_results.jsonl')
DB = 'file:/workspace/master-betting/data/snapshots.db?mode=ro'; M_START = 3753; BAND = (0.74, 0.82); PT = datetime.timezone(datetime.timedelta(hours=-8))
def T(s): return datetime.datetime.fromisoformat(s.replace('Z', '+00:00')).timestamp()
def inband(a): return BAND[0] - 1e-9 <= a <= BAND[1] + 1e-9
def arm_of(d):
    d = round(d, 6)
    if d <= -4: return 'FADED'
    if d >= 4: return 'STEAMED'
    if -2 < d < 2: return 'FLAT'
    return 'MID'
PICK = {'FADED': lambda x: (x['drift'], x['ticker'], x['side']), 'STEAMED': lambda x: (-x['drift'], x['ticker'], x['side']), 'FLAT': lambda x: (-abs(x['drift']), x['ticker'], x['side'])}
class Reg:
    n = 0; labels = []
def C(label, items, key='game'):
    Reg.n += 1; Reg.labels.append(label)
    if not items: return dict(n=0, label=label)
    c = X.cell(items); c['label'] = label; dd = [x['legdate'] for x in items]; m, ci = X.boot_mean([x['e'] for x in items], dd); c['e_ask_c_DATE_cluster'] = [X.pp(ci[0]), X.pp(ci[1])]; return c
def Df(label, a, b):
    Reg.n += 1; Reg.labels.append(label)
    if not a or not b: return dict(label=label, n_a=len(a), n_b=len(b), diff_c=None)
    dd, dc = X.boot_diff([x['e'] for x in a], [x['game'] for x in a], [x['e'] for x in b], [x['game'] for x in b]); dd2, dc2 = X.boot_diff([x['e'] for x in a], [x['legdate'] for x in a], [x['e'] for x in b], [x['legdate'] for x in b])
    return dict(label=label, n_a=len(a), n_b=len(b), games_a=len({x['game'] for x in a}), games_b=len({x['game'] for x in b}), dates_a=len({x['legdate'] for x in a}), dates_b=len({x['legdate'] for x in b}), diff_c=X.pp(dd), CI95_game_c=[X.pp(dc[0]), X.pp(dc[1])], CI95_date_c=[X.pp(dc2[0]), X.pp(dc2[1])])
# ---------------- extract ----------------
def extract():
    os.makedirs(D, exist_ok=True); c = sqlite3.connect(DB, uri=True, timeout=30); E = {}; Lt = {}; meta = {}; n = 0; ts = {}
    q = "select ticker,league,series,kalshi_event,start_utc,yes_bid,yes_ask,no_bid,no_ask,fetched_at from kalshi_ladder_snapshot where start_utc >= '2026-10-21' and start_utc < '2026-12-03T00:00'"
    for tk, lg, se, ke, st, yb, ya, nb, na, fa in c.execute(q):
        n += 1
        if not st or not fa: continue
        if st not in ts: ts[st] = T(st)
        lead = (ts[st] - T(fa)) / 3600.0
        if lead <= 0: continue
        if lead < 8 and lead > 3: continue
        meta[tk] = (lg, se, ke, st)
        for side, b, a in (('yes', yb, ya), ('no', nb, na)):
            if a is None or b is None: continue
            k = (tk, side); r = (lead, float(a), float(b), fa)
            if lead >= 8:
                if k not in E or lead > E[k][0]: E[k] = r
            else:
                if k not in Lt or lead < Lt[k][0]: Lt[k] = r
    legs = []
    for k in E:
        if k in Lt: lg, se, ke, st = meta[k[0]]; legs.append(dict(ticker=k[0], side=k[1], league=lg, series=se, kalshi_event=ke, start_utc=st, early=E[k], late=Lt[k]))
    json.dump(dict(rows_scanned=n, n_early_sides=len(E), n_late_sides=len(Lt), legs=legs), open(LEGS, 'w')); print(n, len(E), len(Lt), len(legs))
def build():
    d = json.load(open(LEGS)); legs = []; cnt = collections.Counter(); W = X.WMAX
    cnt['rows_scanned'] = d['rows_scanned']; cnt['sides_with_early_8h'] = d['n_early_sides']; cnt['sides_with_late_3h'] = d['n_late_sides']; cnt['sides_with_both_windows'] = len(d['legs']); cnt['tickers_with_both_windows'] = len({g['ticker'] for g in d['legs']})
    for g in d['legs']:
        e, l = g['early'], g['late']
        if not (e[2] > 0 and l[2] > 0 and e[1] - e[2] <= W + 1e-9 and l[1] - l[2] <= W + 1e-9): continue
        cnt['both_narrow_le_6c'] += 1
        if not (0.70 <= l[1] < 0.99): continue
        cnt['late_ask_070_099'] += 1; em = (e[1] + e[2]) / 2; lm = (l[1] + l[2]) / 2; dr = 100 * (lm - em)
        dt = datetime.datetime.fromtimestamp(T(g['start_utc']), PT).strftime('%Y-%m-%d')
        legs.append(dict(ticker=g['ticker'], side=g['side'], game=M.gk(g['ticker']), legdate=dt, league=g['league'], series=g['series'], event=g['kalshi_event'], drift=round(dr, 6), arm=arm_of(dr), ask=l[1], bid=l[2], mid=lm, early_ask=e[1], early_bid=e[2], early_lead=e[0], late_lead=l[0]))
    return legs, cnt
def summ(S):
    return dict(n_legs=len(S), n_games=len({x['game'] for x in S}), n_dates=len({x['legdate'] for x in S}), date_min=min([x['legdate'] for x in S], default=None), date_max=max([x['legdate'] for x in S], default=None))
def count():
    legs, cnt = build(); out = dict(spec='exp230_SPEC_fade_holdout.md', run_at=datetime.datetime.now(PT).isoformat(timespec='seconds'), counts=dict(cnt)); F = [x for x in legs if x['arm'] == 'FADED']
    out['legs_ask_070_099'] = summ(legs); out['faded_all'] = summ(F); out['arms_all_asks'] = {a: summ([x for x in legs if x['arm'] == a]) for a in ('FADED', 'FLAT', 'STEAMED', 'MID')}
    out['faded_in_band_74_82'] = summ([x for x in F if inband(x['ask'])]); out['faded_by_league'] = {lg: summ([x for x in F if x['league'] == lg]) for lg in ('nba', 'nhl', 'nfl')}
    out['faded_in_band_by_league'] = {lg: summ([x for x in F if x['league'] == lg and inband(x['ask'])]) for lg in ('nba', 'nhl', 'nfl')}
    out['flat_in_band_74_82'] = summ([x for x in legs if x['arm'] == 'FLAT' and inband(x['ask'])])
    out['STOP_RULE'] = 'INCONCLUSIVE (insufficient coverage): faded legs %d < 100' % len(F) if len(F) < 100 else f'faded legs {len(F)} >= 100: proceed to fetch + score'
    json.dump(out, open(os.path.join(H, 'exp230_fade_holdout_counts.json'), 'w'), indent=1); print(json.dumps(out, indent=1))
# ---------------- results ----------------
def load_results():
    res = {}
    for p in (C229, EXTRA):
        if os.path.exists(p):
            for l in open(p):
                if not l.strip(): continue
                j = json.loads(l)
                for t, m in (j.get('markets') or {}).items():
                    if m.get('status') in ('finalized', 'settled') and m.get('result') in ('yes', 'no'): res[t] = m['result']
    return res
def have_events():
    s = set()
    for p in (C229, EXTRA):
        if os.path.exists(p):
            for l in open(p):
                if l.strip():
                    j = json.loads(l)
                    if 'markets' in j: s.add(j['event'])
    return s
def fetch():
    legs, _ = build(); need = sorted({x['event'] for x in legs if x['arm'] in ('FADED', 'FLAT', 'STEAMED')} - have_events()); print('events needed', len(need), flush=True)
    def get(e):
        url = f'https://api.elections.kalshi.com/trade-api/v2/markets?event_ticker={e}&limit=1000'; err = ''
        for k in range(4):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={'Accept': 'application/json'}), timeout=20) as r: ms = json.load(r).get('markets', [])
                return dict(event=e, markets={m['ticker']: dict(status=m.get('status'), result=m.get('result')) for m in ms})
            except Exception as x: err = str(x)[:100]; time.sleep(2 * (k + 1))
        return dict(event=e, error=err)
    with open(EXTRA, 'a') as f, cf.ThreadPoolExecutor(4) as ex:
        for i, r in enumerate(ex.map(get, need)):
            f.write(json.dumps(r) + '\n')
            if i % 200 == 0: print(i, flush=True); f.flush()
    print('done')
# ---------------- score ----------------
def verdict_block(O_F, O_L, tag):
    f = C(f'{tag} FADED opg', O_F); l = C(f'{tag} FLAT opg', O_L); d = Df(f'{tag} FADED-FLAT opg', O_F, O_L); return dict(FADED=f, FLAT=l, FADED_minus_FLAT=d)
def score():
    Reg.n = 0; Reg.labels = []; legs, cnt = build(); res = load_results(); S = []
    for x in legs:
        if x['arm'] not in ('FADED', 'FLAT', 'STEAMED'): continue
        r = res.get(x['ticker'])
        if r is None: continue
        y = 1.0 if r == x['side'] else 0.0; x = dict(x); x['y'] = y; x['e'] = X.e_leg(y, x['ask']); S.append(x)
    out = dict(spec='exp230_SPEC_fade_holdout.md', run_at=datetime.datetime.now(PT).isoformat(timespec='seconds'), counts=dict(cnt), n_settled_arm_legs=len(S), n_unsettled_arm_legs=sum(1 for x in legs if x['arm'] in ('FADED', 'FLAT', 'STEAMED')) - len(S))
    B = [x for x in S if inband(x['ask'])]; arms = {a: [x for x in B if x['arm'] == a] for a in ('FADED', 'FLAT', 'STEAMED')}; O = {a: Z.one_per_game(arms[a], PICK[a]) for a in arms}
    out['primary_band_74_82'] = verdict_block(O['FADED'], O['FLAT'], 'IDEA-303 band .74-.82')
    out['primary_all_legs'] = dict(FADED=C('IDEA-303 FADED all legs', arms['FADED']), FLAT=C('IDEA-303 FLAT all legs', arms['FLAT']), FADED_minus_FLAT=Df('IDEA-303 FADED-FLAT all legs', arms['FADED'], arms['FLAT']))
    out['steamed_opg'] = C('IDEA-303 STEAMED opg', O['STEAMED']); out['steamed_minus_flat_opg'] = Df('V-300a holdout STEAMED-FLAT opg', O['STEAMED'], O['FLAT'])
    out['unmatched_all_asks_070_099_faded_vs_flat_opg'] = None
    LG = {}
    for lg in ('nba', 'nhl', 'nfl'):
        fo = [x for x in O['FADED'] if x['league'] == lg]; fl = [x for x in O['FLAT'] if x['league'] == lg]; LG[lg] = verdict_block(fo, fl, f'V-303a {lg}')
        LG[lg]['n_faded_games'] = len({x['game'] for x in fo}); LG[lg]['n_flat_games'] = len({x['game'] for x in fl})
    out['V303a_by_league'] = LG
    # unmatched context (all late asks .70-.99), counted once each
    Fa = [x for x in S if x['arm'] == 'FADED']; Fl = [x for x in S if x['arm'] == 'FLAT']
    out['context_all_asks'] = dict(FADED=C('ctx FADED all asks all legs', Fa), FLAT=C('ctx FLAT all asks all legs', Fl), FADED_minus_FLAT=Df('ctx FADED-FLAT all asks all legs', Fa, Fl))
    # alt-rung skew descriptives (no outcomes needed)
    def mix(Sx): return dict(yes_share=round(float(np.mean([x['side'] == 'yes' for x in Sx])), 3) if Sx else None, series=dict(collections.Counter(x['series'] for x in Sx).most_common(8)), legs_per_game=round(len(Sx) / max(1, len({x['game'] for x in Sx})), 2), mean_early_lead_h=round(float(np.mean([x['early_lead'] for x in Sx])), 1) if Sx else None)
    out['alt_rung_skew_descriptives'] = dict(FADED_in_band_all_legs=mix(arms['FADED']), FLAT_in_band_all_legs=mix(arms['FLAT']), note='ladders: many rungs of one player share a game; opg handles it; no CBB in this data')
    # verdict
    p = out['primary_band_74_82']; f, d = p['FADED'], p['FADED_minus_FLAT']
    def pos(c, k): return bool(c.get('n') and c[k][0] > 0)
    fe_ok = f.get('n') and f['e_ask_c'] > 0 and f['e_ask_c_DATE_cluster'][0] > 0; fd_ok = d.get('diff_c') is not None and d['diff_c'] > 0 and d['CI95_date_c'][0] > 0
    lsign = {}
    for lg in ('nba', 'nhl'):
        b = LG[lg]; lsign[lg] = None if (b['n_faded_games'] < 10 or b['n_flat_games'] < 10 or b['FADED_minus_FLAT'].get('diff_c') is None) else bool(b['FADED']['e_ask_c'] > 0 and b['FADED_minus_FLAT']['diff_c'] > 0)
    out['league_sign_check_nba_nhl'] = lsign
    if None in lsign.values(): v = 'INCONCLUSIVE (a league has <10 faded or <10 flat games in band, so the NBA/NHL same-sign check cannot be run)' if (fe_ok and fd_ok) else 'NOT PASSED (date-clustered FADED e>0 and FADED-FLAT>0 CI rule not met; league check unavailable)' if True else ''
    elif fe_ok and fd_ok and all(lsign.values()): v = 'PASS (FADED e>0 and FADED-FLAT>0 with date-clustered CI above 0, same positive sign in NBA and NHL)'
    else: v = 'NOT PASSED (FADED e>0 date CI: %s; FADED-FLAT>0 date CI: %s; NBA/NHL same sign positive: %s)' % (bool(fe_ok), bool(fd_ok), lsign)
    out['VERDICT'] = v; out['m_accounting'] = dict(m_start=M_START, cells_added=Reg.n, labels=Reg.labels)
    json.dump(out, open(os.path.join(H, 'exp230_fade_holdout_results.json'), 'w'), indent=1, default=float); write_md(out); print(json.dumps({k: out[k] for k in ('VERDICT', 'league_sign_check_nba_nhl', 'm_accounting')}, default=float)[:1500])
def cl(c):
    if not c or not c.get('n'): return 'n=0'
    return f"n {c['n']} games {c['n_games']} dates {c['n_days']} date_min {c['date_min']} date_max {c['date_max']} {'TOO SHORT(n_days<14)' if c['n_days']<14 else 'n_days>=14'} hit {c['hit']*100:.1f}% ask {c['late_ask']*100:.1f}c e {c['e_ask_c']:+.2f}c game CI [{c['e_ask_CI95_game_c'][0]:+.2f}, {c['e_ask_CI95_game_c'][1]:+.2f}] date CI {c['e_ask_c_DATE_cluster']}"
def dl(d): return 'n/a' if not d or d.get('diff_c') is None else f"n {d['n_a']}/{d['n_b']} games {d['games_a']}/{d['games_b']} dates {d['dates_a']}/{d['dates_b']} diff {d['diff_c']:+.2f}c game CI {d['CI95_game_c']} date CI {d['CI95_date_c']}"
def write_md(o):
    t = [f"# Exp 230 results (IDEA-303 fade holdout, V-303a), run {o['run_at']}", f"Oct 21-Dec 2 ladder snapshots (NBA/NHL/NFL props, no CBB). Spec exp230_SPEC_fade_holdout.md (hash in exp230_SHA256.txt). m: {o['m_accounting']['m_start']} + {o['m_accounting']['cells_added']} = {o['m_accounting']['m_start']+o['m_accounting']['cells_added']}", f"**VERDICT: {o['VERDICT']}**", '', '## Counts', '```', json.dumps(o['counts'], indent=1), f"settled arm legs {o['n_settled_arm_legs']}, unsettled {o['n_unsettled_arm_legs']}", '```', '', '## Primary: band .74-.82, one leg per game']
    p = o['primary_band_74_82']; t += ['- FADED: ' + cl(p['FADED']), '- FLAT: ' + cl(p['FLAT']), '- FADED minus FLAT: ' + dl(p['FADED_minus_FLAT']), '- STEAMED: ' + cl(o['steamed_opg']), '- STEAMED minus FLAT (V-300a): ' + dl(o['steamed_minus_flat_opg']), '', '## Same band, all legs']
    a = o['primary_all_legs']; t += ['- FADED: ' + cl(a['FADED']), '- FLAT: ' + cl(a['FLAT']), '- FADED minus FLAT: ' + dl(a['FADED_minus_FLAT']), '', '## V-303a by league (band .74-.82, opg)']
    for lg, b in o['V303a_by_league'].items(): t += [f"### {lg} (faded games {b['n_faded_games']}, flat games {b['n_flat_games']})", '- FADED: ' + cl(b['FADED']), '- FLAT: ' + cl(b['FLAT']), '- FADED minus FLAT: ' + dl(b['FADED_minus_FLAT'])]
    t += ['', f"NBA/NHL sign check: {o['league_sign_check_nba_nhl']}", '', '## Context (all late asks .70-.99, all legs)']; c = o['context_all_asks']; t += ['- FADED: ' + cl(c['FADED']), '- FLAT: ' + cl(c['FLAT']), '- FADED minus FLAT: ' + dl(c['FADED_minus_FLAT']), '', '## Alt-rung skew descriptives', '```', json.dumps(o['alt_rung_skew_descriptives'], indent=1), '```']
    open(os.path.join(H, 'exp230_fade_holdout_results.md'), 'w').write('\n'.join(t) + '\n')
if __name__ == '__main__':
    c = sys.argv[1] if len(sys.argv) > 1 else ''
    {'extract': extract, 'count': count, 'fetch': fetch, 'score': score}.get(c, lambda: print(__doc__))()
