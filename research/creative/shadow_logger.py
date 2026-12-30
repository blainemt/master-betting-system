#!/usr/bin/env python3
"""Shadow logger for the side-first selector. RESEARCH ONLY. Never places orders, never touches live placement.
Each run, for every upcoming slate token in the prewarm pool:
  - fetch public Kalshi open markets (GET only) for the tracked series
  - run research/creative/side_first_selector.py logic (flag stays OFF) to get side-first picks
  - record the actual candidate picks (prewarm pool legs) and classify each as aligned/opposed to the model lean
  - append one JSON line per slate to research/creative/shadow_log.jsonl (dedup by slate + pool generated_pt)
Usage: python3 shadow_logger.py --once   |   python3 shadow_logger.py --loop --interval 1800
"""
import os, sys, json, time, argparse, subprocess, datetime, urllib.request, traceback
import numpy as np, pandas as pd

ROOT = '/workspace/master-betting'
sys.path.insert(0, f'{ROOT}/research/creative')
import side_first_selector as SF

LOG = f'{ROOT}/research/creative/shadow_log.jsonl'
FOLDER = f'{ROOT}/research/creative/work/shadow_markets'
SERIES = ['KXNBAREB', 'KXNBAREBPROT', 'KXNBAPTS', 'KXNBAPTSPROT', 'KXNBAAST', 'KXNBAASTPROT', 'KXNBA3PT', 'KXNBA3PTPROT', 'KXNBAPRA', 'KXNBAPRAPROT',
          'KXNBASPREAD', 'KXNBATOTAL', 'KXNBATEAMTOTAL', 'KXNHLPTS', 'KXNHLPTSPROT', 'KXNHLGOAL', 'KXNHLSPREAD', 'KXNHLTOTAL', 'KXNHLTEAMTOTAL',
          'KXNFLSPREAD', 'KXNFLTOTAL', 'KXNFLTEAMTOTAL', 'KXNFLRECYDS', 'KXNFLREC', 'KXNFLRSHYDS', 'KXNFLPASSYDS',
          'KXNCAAMBSPREAD', 'KXNCAAMBTOTAL', 'KXNCAAMBGAME', 'KXNCAAFSPREAD', 'KXNCAAFTOTAL', 'KXNCAAFGAME']

def fetch_all():
    os.makedirs(FOLDER, exist_ok=True)
    for s in SERIES:
        out, cursor = [], ''
        for _ in range(20):
            url = f'https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker={s}&status=open&limit=1000' + (f'&cursor={cursor}' if cursor else '')
            try:
                d = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'research-shadow'}), timeout=30))
            except Exception as e:
                print('fetch err', s, e, flush=True); break
            out += d.get('markets', []); cursor = d.get('cursor')
            if not cursor: break
            time.sleep(0.25)
        tmp = f'{FOLDER}/{s}.json.tmp'
        json.dump(out, open(tmp, 'w')); os.replace(tmp, f'{FOLDER}/{s}.json')

def seen_keys():
    ks = set()
    if os.path.exists(LOG):
        for line in open(LOG):
            try:
                r = json.loads(line); ks.add((r.get('slate_token'), r.get('pool_generated_pt'), r.get('kind')))
            except Exception:
                pass
    return ks

def token_to_date(tok):
    return datetime.datetime.strptime(tok, '%y%b%d').strftime('%Y-%m-%d')

def run_once():
    pool = json.load(open(f'{ROOT}/data/prewarm_pool/latest_pool.json'))
    gen = pool.get('generated_pt')
    tokens = sorted(set(l['game_key'][:7] for l in pool['legs']))
    fetch_all()
    seen = seen_keys()
    now = datetime.datetime.now().isoformat(timespec='seconds')
    written = 0
    for tok in tokens:
        date = token_to_date(tok)
        if (tok, gen, 'shadow') in seen: continue
        M = SF.load_markets(FOLDER, tok)
        if len(M) == 0: continue
        X = SF.build_sides(M)
        X = SF.attach_leans(X, date)
        band, cand, base = SF.select(X, 0.85)
        X['shape'] = np.select([(X.side == 'yes') & (X.k < X.k_main), (X.side == 'no') & (X.k > X.k_main)], ['YES_low', 'NO_high'], 'other')
        legs = [l for l in pool['legs'] if l['game_key'].startswith(tok)]
        Lp = pd.DataFrame(legs)
        J = Lp.merge(X[['ticker', 'side', 'k', 'k_main', 'shape', 'lean_val', 'lean_src', 'dir', 'league', 'mtype']], on=['ticker', 'side'], how='left')
        J['aligned'] = np.where(J.lean_val.isna() | (J.lean_val == 0), None, np.where(J.dir == 'over', 1, -1) == np.sign(J.lean_val))
        actual = [dict(ticker=r.ticker, side=r.side, ask=r.side_ask, model_p=None if pd.isna(r.model_p) else r.model_p, sport=r.sport,
                       shape=None if pd.isna(r.shape) else r.shape, lean=None if pd.isna(r.lean_val) else round(float(r.lean_val), 3),
                       lean_src=None if pd.isna(r.lean_src) else r.lean_src, aligned=None if r.aligned is None or (isinstance(r.aligned, float) and np.isnan(r.aligned)) else bool(r.aligned))
                  for r in J.itertuples()]
        cols = ['league', 'mtype', 'player', 'team', 'ticker', 'side', 'k', 'k_main', 'price', 'shape', 'lean_val', 'lean_src', 'fragility']
        sf = cand[cols].copy()
        with_lean = J[J.lean_val.notna()]
        rec = dict(kind='shadow', logged_pt=now, slate_token=tok, slate_date=date, pool_generated_pt=gen, flag='SIDE_FIRST_ALT default OFF; shadow only',
                   markets=int(M.ticker.nunique()), groups=int(X.grp.nunique()), groups_with_lean=int(X[X.lean_val.notna()].grp.nunique()),
                   side_first_picks=json.loads(sf.to_json(orient='records')),
                   price_only_picks=int(len(base)),
                   actual_pool_legs=actual,
                   summary=dict(side_first_n=int(len(cand)), actual_n=len(actual), actual_with_lean=int(len(with_lean)),
                                actual_opposed=int((with_lean.aligned == False).sum()),
                                overlap=int(len(set(zip(cand.ticker, cand.side)) & set(zip(Lp.ticker, Lp.side))))))
        # Thin-market shadow telemetry (research only: tracks volume, OI, spread, NHL edge, NFL unders)
        thin_rows = []
        for s_name in SERIES:
            fp_s = f'{FOLDER}/{s_name}.json'
            if not os.path.exists(fp_s):
                continue
            try:
                ms = json.load(open(fp_s))
            except Exception:
                continue
            for mk in ms:
                tk = str(mk.get('ticker') or '')
                if tok not in tk:
                    continue
                for sd, ak, bk in (('yes', 'yes_ask_dollars', 'yes_bid_dollars'), ('no', 'no_ask_dollars', 'no_bid_dollars')):
                    try:
                        a = float(mk.get(ak) or 0); b = float(mk.get(bk) or 0)
                    except Exception:
                        continue
                    if 0.80 <= a <= 0.97 and b > 0:
                        vol = float(mk.get('volume_fp') or mk.get('volume') or 0)
                        oi = float(mk.get('open_interest_fp') or mk.get('open_interest') or 0)
                        thin_rows.append(dict(ticker=tk, series=s_name, side=sd, ask=round(a, 4), bid=round(b, 4),
                                              spread=round(a - b, 4), volume=vol, open_interest=oi,
                                              zero_liq=(vol <= 0 and oi <= 0)))
        thin_summary = dict(
            n_80_97=len(thin_rows),
            n_zero_liq=sum(1 for r in thin_rows if r['zero_liq']),
            n_wide_spread_06=sum(1 for r in thin_rows if r['spread'] >= 0.06 - 1e-9),
            n_tight_traded_85=sum(1 for r in thin_rows if (not r['zero_liq']) and r['spread'] <= 0.04 + 1e-9 and r['ask'] >= 0.85),
        )
        rec['thin_market_shadow'] = thin_summary
        # GB-206 Attribution Shadow Telemetry (unproven / pending live L10 feed rules — shadow only)
        _attr_min_floor, _attr_buf_z, _attr_no_bench, _attr_mp_gap = 0, 0, 0, 0
        _game_counts = {}
        _epr_ranked = []
        for _l in legs:
            _gk = str(_l.get('game_key') or '')
            _game_counts[_gk] = _game_counts.get(_gk, 0) + 1
            _ask = _l.get('side_ask')
            _mp = _l.get('model_p')
            _pm = _l.get('projected_minutes')
            _sd = str(_l.get('side') or '').lower()
            _sp = str(_l.get('sport') or '').upper()
            _is_prop = 'PROT' in str(_l.get('ticker') or '').upper()
            if _ask is not None and _mp is not None:
                try:
                    _fa, _fm = float(_ask), float(_mp)
                    if _fm - _fa < -0.02:
                        _attr_mp_gap += 1
                    _epr = (_fm - _fa) / max(1.0 - _fa, 0.05)
                    _epr_ranked.append((round(_epr, 4), _l.get('ticker'), _sd, round(_fa, 3), round(_fm, 3)))
                except (TypeError, ValueError):
                    pass
            if _sp == 'NBA' and _is_prop:
                if _pm is not None:
                    try:
                        _fpm = float(_pm)
                        if _sd == 'yes' and _fpm < 24.0:
                            _attr_min_floor += 1
                        if _sd == 'no' and _fpm < 26.0:
                            _attr_no_bench += 1
                    except (TypeError, ValueError):
                        pass
                _mm, _msd, _ln = _l.get('model_mean'), _l.get('model_sd'), _l.get('rung') or _l.get('line')
                if _mm is not None and _msd is not None and _ln is not None:
                    try:
                        _bz = (float(_mm) - float(_ln)) / max(float(_msd), 0.5) if _sd == 'yes' else (float(_ln) - float(_mm)) / max(float(_msd), 0.5)
                        if _bz < 0.75:
                            _attr_buf_z += 1
                    except (TypeError, ValueError):
                        pass
        _epr_ranked.sort(reverse=True)
        rec['attribution_shadow'] = dict(
            r4_nba_yes_min_floor_flagged=_attr_min_floor,
            r5_nba_buffer_z_lt_075_flagged=_attr_buf_z,
            r6_nba_no_upside_bench_flagged=_attr_no_bench,
            r7_mp_ask_gap_lt_m02_flagged=_attr_mp_gap,
            r8_games_over_3_legs=sum(1 for _v in _game_counts.values() if _v > 3),
            r10_top5_epr_legs=[dict(epr=x[0], ticker=x[1], side=x[2], ask=x[3], model_p=x[4]) for x in _epr_ranked[:5]],
        )
        with open(LOG, 'a') as f:
            f.write(json.dumps(rec, default=str) + '\n')
        written += 1
        print(now, tok, rec['summary'], flush=True)
    return written

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--once', action='store_true')
    ap.add_argument('--loop', action='store_true')
    ap.add_argument('--interval', type=int, default=1800)
    a = ap.parse_args()
    if a.loop:
        while True:
            try:
                run_once()
            except Exception:
                traceback.print_exc()
            time.sleep(a.interval)
    else:
        run_once()

if __name__ == '__main__':
    main()
