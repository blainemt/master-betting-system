#!/usr/bin/env python3
"""Exp 234 (IDEA-306, scout #243 late tips; claimed as 233 in the brief, renumbered). Spec exp234_SPEC_latetip.md (hash in exp234_SHA256.txt). PAPER, read-only.
Data: exp229_data/neartip_snapshots.json (Exp 229's read-only extract of data/snapshots.db kalshi_ladder_snapshot: last snapshot with 0<lead<=3h, games with start_utc in [2026-10-21, 2026-12-03T00:00Z)); outcomes: exp229_data/event_results.jsonl (Kalshi public GET cache; read only).
Scout #243 definition (research/web_scout/scout243_tip_hour.py): near-tip legs (<=3h, last logged) with mid >= .75; tip windows by ET tip hour: <7pm, 7-9pm, 9-10:30pm, 10:30pm+.
  python3 exp234_latetip.py score -> exp234_latetip_results.json / .md"""
import os, sys, json, datetime, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np
import exp225_drift_dose as X
M = X.M
SNAP = os.path.join(H, 'exp229_data', 'neartip_snapshots.json'); RES = os.path.join(H, 'exp229_data', 'event_results.jsonl'); M_START = 3855
ET = datetime.timezone(datetime.timedelta(hours=-5)); PT = datetime.timezone(datetime.timedelta(hours=-8))
BUCKETS = [(0, 19, 'tip before 7pm ET'), (19, 21, '7-9pm ET'), (21, 22.5, '9-10:30pm ET'), (22.5, 30, '10:30pm+ ET')]
class Reg: n = 0; labels = []
def T(s): return datetime.datetime.fromisoformat(s.replace('Z', '+00:00'))
def load_results():
    res = {}; scalar = 0; other = 0
    for l in open(RES):
        if not l.strip(): continue
        j = json.loads(l)
        for t, m in (j.get('markets') or {}).items():
            if m.get('status') in ('finalized', 'settled') and m.get('result') in ('yes', 'no'): res[t] = m['result']
            elif m.get('result') == 'scalar': scalar += 1
    return res, scalar
def build():
    d = json.load(open(SNAP)); res, nscalar = load_results(); legs = []; c = collections.Counter(); c['snapshot_tickers'] = len(d['legs']); c['results_scalar_markets_in_cache'] = nscalar
    for r in d['legs']:
        for side, b, a in (('yes', r['yes_bid'], r['yes_ask']), ('no', r['no_bid'], r['no_ask'])):
            if b is None or a is None or not (0 < b < a < 1): continue
            mid = (a + b) / 2
            if mid < 0.75: continue
            c['candidate_sides_mid_ge_75'] += 1; y = res.get(r['ticker'])
            if y is None: c['no_yes_no_result'] += 1; continue
            st = T(r['start_utc']); et = st.astimezone(ET); h = et.hour + et.minute / 60.0
            bk = next((nm for lo, hi, nm in BUCKETS if lo <= h < hi), None)
            legs.append(dict(ticker=r['ticker'], side=side, league=r['league'], game=M.gk(r['ticker']), legdate=st.astimezone(PT).strftime('%Y-%m-%d'), y=1.0 if y == side else 0.0, ask=a, bid=b, mid=mid, e=X.e_leg(1.0 if y == side else 0.0, a), et_hour=h, window=bk, weekend=et.weekday() >= 5))
    c['settled_sides_mid_ge_75'] = len(legs); return legs, dict(c)
def boot_by(v, cl, seed=X.SEED):
    m, ci = X.boot_mean(v, cl); return X.pp(m), [X.pp(ci[0]), X.pp(ci[1])]
def cell(S, label, reg=True):
    if reg: Reg.n += 1; Reg.labels.append(label)
    if not S: return dict(n=0, label=label)
    g = [x['game'] for x in S]; dd = [x['legdate'] for x in S]
    e, eg = boot_by([x['e'] for x in S], g); _, ed = boot_by([x['e'] for x in S], dd)
    hm, hmg = boot_by([x['y'] - x['mid'] for x in S], g); _, hmd = boot_by([x['y'] - x['mid'] for x in S], dd)
    return dict(label=label, n=len(S), n_games=len(set(g)), n_dates=len(set(dd)), n_days=len(set(dd)), date_min=min(dd), date_max=max(dd), flag='TOO SHORT (n_days<14)' if len(set(dd)) < 14 else 'ok',
                hit=round(float(np.mean([x['y'] for x in S])), 4), mid=round(float(np.mean([x['mid'] for x in S])), 4), ask=round(float(np.mean([x['ask'] for x in S])), 4), spread_c=round(float(np.mean([100 * (x['ask'] - x['bid']) for x in S])), 2),
                e_ask_c=e, e_CI95_game_c=eg, e_CI95_date_c=ed, hit_minus_mid_pp=hm, hit_minus_mid_CI95_game_pp=hmg, hit_minus_mid_CI95_date_pp=hmd)
def diff(S_a, S_b, label, field):
    Reg.n += 1; Reg.labels.append(label)
    if not S_a or not S_b: return dict(label=label, n_a=len(S_a), n_b=len(S_b), diff=None)
    va = [x['e'] if field == 'e' else x['y'] - x['mid'] for x in S_a]; vb = [x['e'] if field == 'e' else x['y'] - x['mid'] for x in S_b]
    d1, c1 = X.boot_diff(va, [x['game'] for x in S_a], vb, [x['game'] for x in S_b]); d2, c2 = X.boot_diff(va, [x['legdate'] for x in S_a], vb, [x['legdate'] for x in S_b])
    return dict(label=label, n_a=len(S_a), n_b=len(S_b), diff_c=X.pp(d1), CI95_game_c=[X.pp(c1[0]), X.pp(c1[1])], CI95_date_c=[X.pp(c2[0]), X.pp(c2[1])])
def score():
    Reg.n = 0; Reg.labels = []; legs, cnt = build(); out = dict(spec='exp234_SPEC_latetip.md', run_at=datetime.datetime.now(PT).isoformat(timespec='seconds'), counts=cnt)
    out['all_mid_ge_75'] = cell(legs, 'ALL mid>=.75'); W = {}
    for lo, hi, nm in BUCKETS:
        S = [x for x in legs if x['window'] == nm]; b = dict(all=cell(S, f'{nm} all')); b['by_league'] = {lg: cell([x for x in S if x['league'] == lg], f'{nm} {lg}') for lg in ('nba', 'nhl', 'nfl')}; W[nm] = b
    out['by_window'] = W
    late = [x for x in legs if x['window'] in ('9-10:30pm ET', '10:30pm+ ET')]; early = [x for x in legs if x['window'] in ('tip before 7pm ET', '7-9pm ET')]; pri = [x for x in legs if x['window'] == '9-10:30pm ET']
    out['LATE_ge_9pm_ET'] = cell(late, 'LATE tip>=9pm ET (primary late window)'); out['EARLY_lt_9pm_ET'] = cell(early, 'EARLY tip<9pm ET')
    out['LATE_minus_EARLY_e'] = diff(late, early, 'LATE-EARLY e at ask', 'e'); out['LATE_minus_EARLY_hit_minus_mid'] = diff(late, early, 'LATE-EARLY hit-mid', 'hm')
    out['late_by_league'] = {lg: cell([x for x in late if x['league'] == lg], f'LATE {lg}') for lg in ('nba', 'nhl', 'nfl')}
    lw = out['LATE_ge_9pm_ET']; pw = W['9-10:30pm ET']['all']
    def kil(c):
        if not c.get('n'): return 'no legs'
        return 'KILLED (late-window e point estimate <= 0)' if c['e_ask_c'] <= 0 else f"NOT KILLED (late-window e {c['e_ask_c']:+.2f}c > 0); lead only, needs forward"
    out['VERDICT_primary'] = kil(lw); out['VERDICT_scout_9_1030'] = kil(pw)
    out['m_accounting'] = dict(m_start=M_START, cells_added=Reg.n, m_new=M_START + Reg.n, labels=Reg.labels)
    json.dump(out, open(os.path.join(H, 'exp234_latetip_results.json'), 'w'), indent=1, default=float); write_md(out); print(json.dumps({k: out[k] for k in ('counts', 'VERDICT_primary', 'VERDICT_scout_9_1030', 'm_accounting')}, default=float)[:1500])
def cl(c):
    if not c or not c.get('n'): return 'n=0'
    return f"n {c['n']} games {c['n_games']} dates {c['n_dates']} date_min {c['date_min']} date_max {c['date_max']} {'TOO SHORT' if c['n_days']<14 else 'n_days>=14'} hit {c['hit']*100:.1f}% mid {c['mid']*100:.1f}c ask {c['ask']*100:.1f}c | e after fees {c['e_ask_c']:+.2f}c game {c['e_CI95_game_c']} date {c['e_CI95_date_c']} | hit-mid {c['hit_minus_mid_pp']:+.2f}pp game {c['hit_minus_mid_CI95_game_pp']} date {c['hit_minus_mid_CI95_date_pp']}"
def dl(d): return 'n/a' if not d or d.get('diff') is None and d.get('diff_c') is None else f"n {d['n_a']}/{d['n_b']} diff {d['diff_c']:+.2f} game {d['CI95_game_c']} date {d['CI95_date_c']}"
def write_md(o):
    t = [f"# Exp 234 results (IDEA-306, scout #243 late tips), run {o['run_at']}", f"Oct 21-Dec 2 ladder snapshots (NBA/NHL/NFL), near-tip <=3h, mid >= .75. Spec exp234_SPEC_latetip.md (hash in exp234_SHA256.txt). m: {o['m_accounting']['m_start']} + {o['m_accounting']['cells_added']} = {o['m_accounting']['m_new']}", f"Counts: {o['counts']}", f"**VERDICT (primary, tip >= 9pm ET): {o['VERDICT_primary']}**", f"Scout bucket 9-10:30pm ET: {o['VERDICT_scout_9_1030']}", '', '- ALL: ' + cl(o['all_mid_ge_75']), '']
    for nm, b in o['by_window'].items():
        t.append(f'### {nm}'); t.append('- all: ' + cl(b['all']))
        for lg, c in b['by_league'].items(): t.append(f'   - {lg}: ' + cl(c))
    t += ['', '### LATE (tip >= 9pm ET) vs EARLY (< 9pm ET)', '- LATE: ' + cl(o['LATE_ge_9pm_ET']), '- EARLY: ' + cl(o['EARLY_lt_9pm_ET']), '- LATE minus EARLY, e at ask: ' + dl(o['LATE_minus_EARLY_e']), '- LATE minus EARLY, hit-mid: ' + dl(o['LATE_minus_EARLY_hit_minus_mid'])]
    for lg, c in o['late_by_league'].items(): t.append(f'   - LATE {lg}: ' + cl(c))
    open(os.path.join(H, 'exp234_latetip_results.md'), 'w').write('\n'.join(t) + '\n')
if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'score': score()
    else: print(__doc__)
