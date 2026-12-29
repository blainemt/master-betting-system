#!/usr/bin/env python3
"""Exp 227 forward addendum (IDEA-296 spread/ask-bid split, IDEA-297 NEWS tag, V-296a, V-295c, V-295d). Reads exp225_forward/frozen.jsonl (never writes it) and exp227_idea296_297.py functions.
Spec: exp227_SPEC_idea296_297.md (hash in exp227_SHA256.txt). PAPER, read-only. Writes only exp227_forward/.
  python3 exp227_idea296_addendum.py freeze --date YYYY-MM-DD   (fetches the official NBA PDFs for D-1 and D by plain public GET, then appends split + NEWS columns for exp225 forward legs of D that have a late quote; append-only, one row per exp225 entry revision)
  python3 exp227_idea296_addendum.py score                       (grades settled rows; WIDENED/TIGHT, ASK-MOVED/BID-ONLY, NEWS/NO-NEWS, V-295c, V-295d; one look when >= 300 faded legs, >= 120 games, >= 14 dates)
Run it AFTER exp225_drift_dose.py freeze for the same date in the same cycle."""
import os, sys, json, hashlib, datetime
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np
import exp227_idea296_297 as Z
X = Z.X; F = X.F
FWD = os.path.join(H, 'exp227_forward'); SPLIT = os.path.join(FWD, 'split_frozen.jsonl'); SRC = os.path.join(X.FWD, 'frozen.jsonl')
def canon(o): return json.dumps(o, sort_keys=True, separators=(',', ':'), default=float)
def latest_src():
    d = {}
    if os.path.exists(SRC):
        for l in open(SRC):
            if l.strip(): j = json.loads(l); d[(j['ticker'], j['side'])] = j
    return d
def load_split():
    d = {}
    if os.path.exists(SPLIT):
        for l in open(SPLIT):
            if l.strip(): j = json.loads(l); d[(j['ticker'], j['side'])] = j
    return d
def freeze(date):
    os.makedirs(FWD, exist_ok=True); prev = (datetime.date.fromisoformat(date) - datetime.timedelta(days=1)).isoformat()
    nf = Z.fetch_day(prev) + Z.fetch_day(date); Z.refresh_editions(); Z.trk_index.__globals__['_TRK'] = None
    now = datetime.datetime.now(F.PT); done = load_split(); new = []
    for k, e in sorted(latest_src().items()):
        if e['legdate'] != date or not e.get('late'): continue
        if k in done and done[k]['exp225_entry_sha256'] == e['entry_sha256']: continue
        if X.ep(e['tip']) <= now.timestamp(): continue
        ea, eb, la, lb = e['early']['ask'], e['early']['bid'], e['late']['ask'], e['late']['bid']; sp = e['sport']
        tag = Z.combine(sp, e['ticker'], e['early']['logged'], e['late']['logged']) if sp in ('nba', 'nhl') else dict(pdf='N/A', trk='N/A', comb='N/A')
        r = dict(ticker=e['ticker'], side=e['side'], game=e['game'], legdate=date, tip=e['tip'], sport=sp, market=e['market'], bin=e['bin'], drift_c=e['drift_c'], ask_ge_070=e['ask_ge_070'], early_ask=ea, early_bid=eb, late_ask=la, late_bid=lb,
                 spread_early_c=round(100 * (ea - eb)), spread_late_c=round(100 * (la - lb)), widened=round(100 * (la - lb)) - round(100 * (ea - eb)) >= 2, ask_moved=round(100 * ea) - round(100 * la) >= 2, ask_rose=round(100 * la) > round(100 * ea),
                 tag_pdf=tag['pdf'], tag_trk=tag['trk'], tag_comb=tag['comb'], exp225_entry_sha256=e['entry_sha256'], exp225_revision=e['revision'], frozen_at=now.isoformat(timespec='seconds'), revision=0 if k not in done else done[k]['revision'] + 1)
        r['entry_sha256'] = hashlib.sha256(canon(r).encode()).hexdigest(); new.append(r)
    with open(SPLIT, 'a') as fh:
        for r in new: fh.write(json.dumps(r, default=float) + '\n')
    row = dict(ts=F.now_pt(), cmd='freeze', date=date, pdfs_fetched=nf, editions_parsed=len(Z.editions()), n_new=len(new), n_new_faded_ask70=sum(1 for r in new if r['ask_ge_070'] and r['bin'] in (1, 2)), n_new_widened=sum(1 for r in new if r['widened']),
               n_news=sum(1 for r in new if r['tag_comb'] == 'NEWS'), n_no_news=sum(1 for r in new if r['tag_comb'] == 'NO'), n_uncovered=sum(1 for r in new if r['tag_comb'] == 'UNC'), split_file_sha256=hashlib.sha256(open(SPLIT, 'rb').read()).hexdigest() if os.path.exists(SPLIT) else None)
    open(os.path.join(FWD, 'freeze_log.jsonl'), 'a').write(json.dumps(row) + '\n'); print(json.dumps(row, indent=1))
def score():
    os.makedirs(FWD, exist_ok=True); rows = [r for r in load_split().values() if r['legdate'] >= X.FWD_START and r['ask_ge_070']]; now = datetime.datetime.now(F.PT).timestamp()
    ym, nget = X.settle([dict(ticker=r['ticker'], side=r['side'], tip=r['tip']) for r in rows if X.ep(r['tip']) < now]); items = []
    for r in rows:
        if X.ep(r['tip']) >= now: continue
        y = ym(r['ticker'], r['side'])
        if y is None: continue
        a = r['late_ask']; m = (r['late_ask'] + r['late_bid']) / 2
        items.append(dict(y=y, ask=a, mid=m, e=X.e_leg(y, a), game=r['game'], legdate=r['legdate'], drift=r['drift_c'], bin=r['bin'], sport=r['sport'], market=r['market'], ticker=r['ticker'], side=r['side'], widened=r['widened'], ask_moved=r['ask_moved'],
                         ask_rose=r['ask_rose'], late_bid=r['late_bid'], sw_e=r['spread_early_c'], sw_l=r['spread_late_c'], comb=r['tag_comb'], pdf=r['tag_pdf'], trk=r['tag_trk']))
    Z.REG.n = 0; Z.REG.labels = []
    row = dict(ts=F.now_pt(), cmd='score', n_split_rows=len(load_split()), n_settled_ask70=len(items), public_GET_needed=nget)
    if items:
        row['IDEA296_fade'] = Z.split_block(items, 'fade', 'FWD IDEA-296'); row['V296a_steam'] = Z.split_block(items, 'steam', 'FWD V-296a'); Fd = [x for x in items if x['drift'] <= -4]; Fl = [x for x in items if -2 < x['drift'] < 2]
        row['V295c_faded_one_per_game'] = Z.C('FWD V-295c faded one per game', Z.one_per_game(Fd, lambda x: (x['drift'], x['ticker'], x['side']))); row['V295d'] = Z.v295d(items)
        nb = [x for x in items if x['sport'] in ('nba', 'nhl')]; n297 = {}
        for sp in ('nba', 'nhl', 'both'):
            S = [x for x in nb if sp == 'both' or x['sport'] == sp]
            for arm, f in (('faded', lambda x: x['drift'] <= -4), ('flat', lambda x: -2 < x['drift'] < 2)):
                A = [x for x in S if f(x)]; nw = [x for x in A if x['comb'] == 'NEWS']; nn = [x for x in A if x['comb'] == 'NO']
                n297[f'{sp}_{arm}'] = dict(n=len(A), covered=sum(1 for x in A if x['comb'] in ('NEWS', 'NO')), NEWS=Z.C(f'FWD IDEA-297 {sp} {arm} NEWS', nw), NO_NEWS=Z.C(f'FWD IDEA-297 {sp} {arm} NO-NEWS', nn))
        row['IDEA297'] = n297
        nf = len(Fd); ng = len({x['game'] for x in Fd}); nd = len({x['legdate'] for x in items}); trig = nf >= 300 and ng >= 120 and nd >= 14; lf = os.path.join(FWD, 'LOOK.json')
        if trig:
            if os.path.exists(lf): row['verdict'] = 'LOOK ALREADY TAKEN; refuse second look'
            else:
                W = row['IDEA296_fade']['fade_WIDENED']; WT = row['IDEA296_fade']['fade_W_minus_T']
                p296 = bool(W.get('n') and W['e_ask_c'] > 0 and W['e_ask_CI95_game_c'][0] > 0 and WT.get('diff_c') is not None and WT['diff_c'] > 0 and WT['CI95_game_c'][0] > 0)
                p297 = any(c.get('n') and c['n_days'] >= 14 and c['e_ask_c'] > 0 and c['e_ask_CI95_game_c'][0] > 0 for k, v in n297.items() if k.endswith('faded') for c in (v['NEWS'], v['NO_NEWS']))
                row['verdict'] = dict(IDEA296='PASS' if p296 else 'NOT PASSED', IDEA297='PASS' if p297 else 'NOT PASSED'); json.dump(dict(ts=row['ts'], state=row), open(lf, 'w'), indent=1, default=float)
        else: row['verdict'] = f'NO LOOK (trigger: >=300 settled faded legs, >=120 games, >=14 dates; have {nf}, {ng}, {nd}); TOO SHORT'
    else: row['verdict'] = 'NO SETTLED FORWARD LEGS YET'
    row['m_cells_this_score_call'] = Z.REG.n
    open(os.path.join(FWD, 'score_log.jsonl'), 'a').write(json.dumps(row, default=float) + '\n'); print(json.dumps(row, indent=1, default=float)[:5000])
if __name__ == '__main__':
    c = sys.argv[1] if len(sys.argv) > 1 else ''
    if c == 'freeze': freeze(sys.argv[sys.argv.index('--date') + 1])
    elif c == 'score': score()
    else: print(__doc__)
