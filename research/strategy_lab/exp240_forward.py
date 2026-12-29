#!/usr/bin/env python3
"""Exp 240 forward (see exp240_FORWARD_SPEC.md; hash in exp240_FORWARD_SHA256.txt). PAPER; snapshots.db mode=ro; public GETs for settlement only.
  python3 exp240_forward.py freeze --date D   |  python3 exp240_forward.py score"""
import os, sys, json, sqlite3, hashlib, datetime, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np
import exp225_drift_dose as X
import exp239_nba_threes_tails as A9
import exp240_nba_yes_lean as E
F, M = X.F, X.M
FWD = os.path.join(H, 'exp240_forward'); FROZEN = os.path.join(FWD, 'frozen.jsonl'); HOLD0 = '2026-12-09'; STATS = E.STATS
def canon(o): return json.dumps(o, sort_keys=True, separators=(',', ':'), default=float)
def latest():
    d = {}
    if os.path.exists(FROZEN):
        for l in open(FROZEN):
            if l.strip(): j = json.loads(l); d[j['ticker']] = j
    return d
def freeze(date):
    os.makedirs(FWD, exist_ok=True); now = datetime.datetime.now(F.PT); nowe = now.timestamp(); d0 = datetime.date.fromisoformat(date); lo = (d0).isoformat(); hi = (d0 + datetime.timedelta(days=2)).isoformat()
    c = sqlite3.connect(A9.DB, uri=True, timeout=60); last = {}; minr = {}; ts = {}
    q = "select ticker,series,start_utc,yes_bid,yes_ask,fetched_at from kalshi_ladder_snapshot where league='nba' and series in ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT') and start_utc >= ? and start_utc < ?"
    for tk, se, st, yb, ya, fa in c.execute(q, (lo, hi)):
        k = E.pkey(tk, se); rg = E.rung(tk)
        if k and rg is not None and rg < minr.get(k, 10 ** 9): minr[k] = rg
        if not st or not fa or yb is None or ya is None: continue
        if st not in ts: ts[st] = A9.T(st)
        if ts[st] <= nowe: continue
        lead = (ts[st] - A9.T(fa)) / 3600.0
        if lead <= 0 or lead > 6: continue
        if tk not in last or lead < last[tk][0]: last[tk] = (lead, se, st, float(yb), float(ya), fa)
    done = latest(); new = []
    for tk in sorted(last):
        lead, se, st, b, a, fa = last[tk]
        if datetime.datetime.fromtimestamp(A9.T(st), A9.PT).strftime('%Y-%m-%d') != date: continue
        if not (0 < b < a < 1): continue
        mid = (a + b) / 2; inb = bool(0.80 - 1e-9 <= mid < 0.99 - 1e-9); prev = done.get(tk)
        if prev is None and not inb: continue
        if prev is not None and prev['late_fetched'] == fa: continue
        k = E.pkey(tk, se); rg = E.rung(tk)
        ent = dict(ticker=tk, side='yes', series=se, stat=STATS[se], game=M.gk(tk), player=k[2] if k else None, legdate=date, start_utc=st, late_fetched=fa, lead_h=round(lead, 3), ask=a, bid=b, mid=round(mid, 4), in_band=inb, rung=rg, pos='LOWEST' if (k and rg == minr.get(k)) else 'HIGHER', frozen_at=now.isoformat(timespec='seconds'), revision=0 if prev is None else prev['revision'] + 1)
        ent['entry_sha256'] = hashlib.sha256(canon(ent).encode()).hexdigest(); new.append(ent)
    with open(FROZEN, 'a') as fh:
        for e in new: fh.write(json.dumps(e, default=float) + '\n')
    L = latest(); row = dict(ts=F.now_pt(), cmd='freeze', date=date, n_new=len(new), n_new_in_band=sum(e['in_band'] for e in new), n_ledger=len(L), n_ledger_in_band=sum(1 for e in L.values() if e['in_band']), ledger_sha256=hashlib.sha256(open(FROZEN, 'rb').read()).hexdigest() if os.path.exists(FROZEN) else None)
    open(os.path.join(FWD, 'freeze_log.jsonl'), 'a').write(json.dumps(row) + '\n'); print(json.dumps(row, indent=1))
def tickets(S):
    out = []; bd = collections.defaultdict(list)
    for x in S: bd[x['legdate']].append(x)
    for d in sorted(bd):
        legs = sorted(bd[d], key=lambda x: hashlib.sha1(f"{x['ticker']}|yes".encode()).hexdigest()); cur = []; P = 1.0; used = set()
        for x in legs:
            if x['player'] in used: continue
            cur.append(x); used.add(x['player']); P *= x['ask']
            if P <= 0.10 + 1e-12:
                if P >= 0.02 - 1e-12: out.append((d, cur))
                cur = []; P = 1.0; used = set()
    return out
def score():
    os.makedirs(FWD, exist_ok=True); now = datetime.datetime.now(F.PT).timestamp(); A = [r for r in latest().values() if r['in_band'] and r['legdate'] >= HOLD0 and A9.T(r['start_utc']) < now]
    res, cp = F.results(); n = F.settle_public(sorted(r['ticker'] for r in A), res, cp, max_get=50000); S = []; scal = 0
    for r in A:
        if r['ticker'] in res: S.append(dict(r, y=1.0 if res[r['ticker']] == 'yes' else 0.0, e=X.e_leg(1.0 if res[r['ticker']] == 'yes' else 0.0, r['ask'])))
        else: scal += 1
    ds = sorted({x['legdate'] for x in S}); games = len({x['game'] for x in S}); row = dict(ts=F.now_pt(), cmd='score', n_ledger=len(latest()), n_in_band_past_tip=len(A), n_settled=len(S), unsettled_or_scalar=scal, n_games=games, date_min=ds[0] if ds else None, date_max=ds[-1] if ds else None, n_days=len(ds), flag='TOO SHORT (n_days<14)' if len(ds) < 14 else 'ok', public_GET_needed=n)
    T = tickets(S); win = 0; staked = 0.0; ret = 0.0; expw = 0.0
    for d, legs in T:
        P = float(np.prod([x['ask'] for x in legs])); c = P; fee = 0.07 * c * (1 - c); w = all(x['y'] == 1.0 for x in legs); staked += (c + fee) / 1.0; ret += 1.0 if w else 0.0; win += w; expw += float(np.prod([x['mid'] for x in legs]))
    row['paper_ticket_arm'] = dict(tickets=len(T), wins=int(win), expected_wins_from_mids=round(expw, 3), paper_cost_incl_fee_sum_for_1usd_payout_each=round(staked, 3), paper_payout_sum=round(ret, 3), note='descriptive; settled-legs-only tickets; independent-product cost proxy')
    trig = len(S) >= 600 and games >= 40 and len(ds) >= 14; lf = os.path.join(FWD, 'LOOK.json')
    if os.path.exists(lf): row['look'] = 'REFUSED: one-shot look already taken'; row['LOOK_on_file'] = json.load(open(lf))
    elif not trig: row['look'] = f'REFUSED: look needs >= 600 settled legs, >= 40 games, >= 14 dates; have {len(S)} legs, {games} games, {len(ds)} dates. Counts only.'
    else:
        look = dict(E.cell(S, 'forward NBA YES (all frozen in-band legs)')); hm = look['hit_minus_mid_CI95_game_pp'][0] > 0 and look['hit_minus_mid_CI95_date_pp'][0] > 0; me = look['e_ask_c'] > 0 and look['e_CI95_game_c'][0] > 0
        look['verdict'] = dict(CALIBRATION_HOLDS=bool(hm), MONEY_EDGE=bool(me), KILL_MONEY=bool(look['e_ask_c'] <= 0)); look['counted_cells'] = 2; json.dump(look, open(lf, 'w'), indent=1, default=float); row['look'] = look
    open(os.path.join(FWD, 'score_log.jsonl'), 'a').write(json.dumps(row, default=float) + '\n'); print(json.dumps(row, indent=1, default=float))
if __name__ == '__main__':
    c = sys.argv[1] if len(sys.argv) > 1 else ''
    if c == 'freeze': freeze(sys.argv[sys.argv.index('--date') + 1])
    elif c == 'score': score()
    else: print(__doc__)
