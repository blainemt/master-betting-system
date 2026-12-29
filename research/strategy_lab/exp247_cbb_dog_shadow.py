#!/usr/bin/env python3
"""Exp 247: Scout #250 CBB dog-side cushion shadow (p = Normal(c/11.2) - 1.5pp, |S|>=15, c in [14,22]). Spec exp247_SPEC_cbb_dog_shadow.md (hash exp247_SHA256.txt). PAPER, read-only.
  python3 exp247_cbb_dog_shadow.py freeze --date D   |   python3 exp247_cbb_dog_shadow.py score"""
import os, sys, json, re, math, hashlib, datetime, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np
import exp225_drift_dose as X
F, M = X.F, X.M
ROOT = os.path.abspath(os.path.join(H, '..', '..')); LOG = os.path.join(ROOT, 'research', 'forward_tracker', 'log.jsonl'); CLOSE = os.path.join(ROOT, 'data', 'cbb', 'closing_lines.parquet')
FWD = os.path.join(H, 'exp247_forward'); FROZEN = os.path.join(FWD, 'frozen.jsonl'); FWD0 = '2026-12-10'; SD = 11.2; SHIFT = 0.015; CLIP = (0.005, 0.995)
PT = datetime.timezone(datetime.timedelta(hours=-8))
def Phi(z): return 0.5 * (1 + math.erf(z / math.sqrt(2)))
def canon(o): return json.dumps(o, sort_keys=True, separators=(',', ':'), default=float)
def ll(p, y): p = min(max(p, CLIP[0]), CLIP[1]); return -(y * math.log(p) + (1 - y) * math.log(1 - p))
def latest():
    d = {}
    if os.path.exists(FROZEN):
        for l in open(FROZEN):
            if l.strip(): j = json.loads(l); d[(j['ticker'], j['side'])] = j
    return d
def team(tk): m = re.match(r'([A-Z]+)', tk.split('-')[-1]); return m.group(1) if m else None
def median_cross(pts):
    pts = sorted(pts); r = [p[0] for p in pts]; m = [p[1] for p in pts]
    for i in range(1, len(m)): m[i] = min(m[i], m[i - 1])
    for i in range(1, len(m)):
        if m[i - 1] >= 0.5 > m[i]: return r[i - 1] + (m[i - 1] - 0.5) / (m[i - 1] - m[i]) * (r[i] - r[i - 1]) if m[i - 1] != m[i] else r[i - 1]
    return None
def close_S(game_id, now_iso):
    try:
        import pandas as pd
        c = pd.read_parquet(CLOSE, columns=['game_id', 'home_spread', 'fetched_at']); c = c[(c.game_id.astype(str) == str(game_id)) & (c.fetched_at.astype(str) < now_iso)]
        return None if c.empty or c.home_spread.isna().all() else abs(float(c.home_spread.median()))
    except Exception: return None
def freeze(date):
    if date < FWD0: print(f'refused: ledger starts {FWD0}'); return
    os.makedirs(FWD, exist_ok=True); now = datetime.datetime.now(PT); nowe = now.timestamp(); last = {}
    for l in open(LOG):
        if '"ncaab"' not in l or '"spread"' not in l: continue
        try: r = json.loads(l)
        except Exception: continue
        if r.get('sport') != 'ncaab' or r.get('market') != 'spread' or r.get('player') or r.get('side') not in ('yes', 'no') or not r.get('tip') or not r.get('logged_at'): continue
        tip = X.ep(r['tip'])
        if tip <= nowe or datetime.datetime.fromtimestamp(tip, PT).strftime('%Y-%m-%d') != date: continue
        lead = (tip - X.ep(r['logged_at'])) / 3600.0
        if lead <= 0 or lead > 6: continue
        k = (r['ticker'], r['side'])
        if k not in last or lead < last[k][0]: last[k] = (lead, r)
    ev = collections.defaultdict(lambda: collections.defaultdict(list)); gid = {}
    for (tk, sd), (lead, r) in last.items():
        a, b = r.get('ask'), r.get('bid'); x = r.get('threshold')
        if a is None or b is None or x is None or not (0 < b < a < 1): continue
        mid = (a + b) / 2; ev[r['event']][team(tk)].append((float(x), mid if sd == 'yes' else 1 - mid)); gid[r['event']] = r.get('game_id')
    S = {}; cnt = collections.Counter()
    for e, teams in ev.items():
        best = None
        for t, pts in teams.items():
            m = median_cross(pts)
            if m is not None and m > 0 and (best is None or m > best[1]): best = (t, m)
        if best: S[e] = (best[0], best[1], 'kalshi_ladder')
        else:
            cs = close_S(gid[e], now.astimezone(datetime.timezone.utc).isoformat())
            if cs is not None:
                fav = max(teams, key=lambda t: max((p for x, p in teams[t] if x < cs), default=0)); S[e] = (fav, cs, 'closing_lines_pre_freeze')
            else: cnt['event_no_S'] += 1
    done = latest(); new = []
    for (tk, sd), (lead, r) in sorted(last.items()):
        if sd != 'no' or r['event'] not in S: continue
        fav, s, src = S[r['event']]
        if team(tk) != fav or s < 15: continue
        a, b, x = r.get('ask'), r.get('bid'), r.get('threshold')
        if a is None or b is None or x is None or not (0 < b < a < 1): continue
        c = float(x) - s
        if not (14 - 1e-9 <= c <= 22 + 1e-9): continue
        prev = done.get((tk, sd))
        if prev is not None and prev['late_logged'] == r['logged_at']: continue
        pN = Phi(c / SD); ent = dict(ticker=tk, side='no', game=M.gk(tk), game_id=r.get('game_id'), legdate=date, tip=r['tip'], late_logged=r['logged_at'], lead_h=round(lead, 3), ask=float(a), bid=float(b), mid=round((a + b) / 2, 4), S=round(s, 2), S_source=src, fav=fav, X=float(x), c=round(c, 2), p_normal=round(pN, 5), p_shadow=round(pN - SHIFT, 5), frozen_at=now.isoformat(timespec='seconds'), revision=0 if prev is None else prev['revision'] + 1)
        ent['entry_sha256'] = hashlib.sha256(canon(ent).encode()).hexdigest(); new.append(ent)
    with open(FROZEN, 'a') as fh:
        for e in new: fh.write(json.dumps(e, default=float) + '\n')
    row = dict(ts=F.now_pt(), cmd='freeze', date=date, n_events=len(ev), n_events_with_S=len(S), S_sources=dict(collections.Counter(v[2] for v in S.values())), events_S_ge15=sum(1 for v in S.values() if v[1] >= 15), n_new=len(new), n_ledger=len(latest()), counts=dict(cnt), ledger_sha256=hashlib.sha256(open(FROZEN, 'rb').read()).hexdigest() if os.path.exists(FROZEN) else None)
    open(os.path.join(FWD, 'freeze_log.jsonl'), 'a').write(json.dumps(row) + '\n'); print(json.dumps(row, indent=1))
def score():
    os.makedirs(FWD, exist_ok=True); now = datetime.datetime.now(PT).timestamp(); A = [r for r in latest().values() if r['legdate'] >= FWD0 and X.ep(r['tip']) < now]
    res, cp = F.results(); n = F.settle_public(sorted({r['ticker'] for r in A}), res, cp, max_get=50000); Sx = []
    for r in A:
        if res.get(r['ticker']) in ('yes', 'no'): y = 1.0 if res[r['ticker']] == 'no' else 0.0; Sx.append(dict(r, y=y))
    ds = sorted({x['legdate'] for x in Sx}); g = len({x['game'] for x in Sx})
    row = dict(ts=F.now_pt(), cmd='score', n_ledger=len(latest()), n_past_tip=len(A), n_settled=len(Sx), n_games=g, date_min=ds[0] if ds else None, date_max=ds[-1] if ds else None, n_days=len(ds), flag='TOO SHORT (n_days<14)' if len(ds) < 14 else 'ok', public_GET_needed=n)
    trig = len(Sx) >= 150 and g >= 60 and len(ds) >= 10; lf = os.path.join(FWD, 'LOOK.json')
    if os.path.exists(lf): row['look'] = 'REFUSED: one-shot look already taken'; row['LOOK_on_file'] = json.load(open(lf))
    elif not trig: row['look'] = f'REFUSED: look needs >= 150 settled legs, >= 60 games, >= 10 dates; have {len(Sx)}, {g}, {len(ds)}. Counts only.'
    else:
        gg = [x['game'] for x in Sx]; dd = [x['legdate'] for x in Sx]; d = [ll(x['mid'], x['y']) - ll(x['p_shadow'], x['y']) for x in Sx]; m, cg = X.boot_mean(d, gg); _, cd = X.boot_mean(d, dd)
        look = dict(n=len(Sx), games=g, n_days=len(ds), mean_LL_mid_minus_shadow=round(m, 5), CI95_game=[round(cg[0], 5), round(cg[1], 5)], CI95_date=[round(cd[0], 5), round(cd[1], 5)], hit=round(float(np.mean([x['y'] for x in Sx])), 4), mid=round(float(np.mean([x['mid'] for x in Sx])), 4), p_shadow=round(float(np.mean([x['p_shadow'] for x in Sx])), 4), p_normal=round(float(np.mean([x['p_normal'] for x in Sx])), 4), e_at_ask_c_descriptive=X.pp(np.mean([X.e_leg(x['y'], x['ask']) for x in Sx])))
        look['verdict'] = 'SHADOW-BETTER' if (m > 0 and cg[0] > 0) else ('KILL' if m <= 0 else 'INCONCLUSIVE'); look['counted_cells'] = 1; json.dump(look, open(lf, 'w'), indent=1); row['look'] = look
    open(os.path.join(FWD, 'score_log.jsonl'), 'a').write(json.dumps(row, default=float) + '\n'); print(json.dumps(row, indent=1, default=float))
if __name__ == '__main__':
    c = sys.argv[1] if len(sys.argv) > 1 else ''
    if c == 'freeze': freeze(sys.argv[sys.argv.index('--date') + 1])
    elif c == 'score': score()
    else: print(__doc__)
