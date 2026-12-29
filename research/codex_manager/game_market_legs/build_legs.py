#!/usr/bin/env python3
"""Game-market legs (CBB + NBA moneyline/spread/total/team-total) for Bet Placer's pool.
READ-ONLY: reads forecast files + public Kalshi GETs; writes only legs_*.json beside this file.
No orders, RFQs, DB writes, or account endpoints. Rerunnable (idempotent)."""
import json, sys, math, time, urllib.request, collections, datetime as dt
from pathlib import Path
ROOT = Path('/workspace/master-betting'); sys.path.insert(0, str(ROOT))
from models.serve_cap import serve_p_or_none
from engine.alt_ladder import cal_prob, load_params
from research.live_snipe.preplacement_check import kalshi_taker_fee
HERE = Path(__file__).parent
API = 'https://api.elections.kalshi.com/trade-api/v2'
MARGIN = 0.01; MIN_START_MIN = 10; MAX_FC_AGE_H = 3.0; ASK_LO, ASK_HI = 0.03, 0.97
NOW = dt.datetime.now(dt.timezone.utc)
P = load_params()

def get(url):
    for i in range(3):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=45))
        except Exception as e:
            err = e; time.sleep(2 * (i + 1))
    raise err

def live(series):
    out, cur, n = {}, '', 0
    while True:
        j = get(f'{API}/markets?series_ticker={series}&status=open&limit=1000' + (f'&cursor={cur}' if cur else '')); n += 1
        for m in j.get('markets', []): out[m['ticker']] = m
        cur = j.get('cursor')
        if not cur or not j.get('markets') or n > 8: break
    return out

def f(x):
    try: return float(x)
    except (TypeError, ValueError): return None

def ts(s): return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))

# ---- model sources -------------------------------------------------------------------
MODELS = {}   # ticker -> dict(model_yes_p, issued_at, start_utc, game_id, lg, mk, k, team_text, provenance, calib_status)
# CBB: hourly price-free frozen shadow forecasts (research/cbb_track_2026-11-30), newest run per ticker
CBB_SRC = ROOT / 'research/cbb_track_2026-11-30/shadow/quotes.jsonl'
last_run = None
newest = {}
for line in open(CBB_SRC):
    try: r = json.loads(line)
    except ValueError: continue
    if r.get('record_type') != 'quote' or r.get('dry_run') or r.get('model_p') is None: continue
    t = r['ticker']
    if t not in newest or r['observed_at'] > newest[t]['observed_at']: newest[t] = r
MK = {'winner': 'game_ml', 'spread': 'game_spread', 'total': 'game_total'}
for t, r in newest.items():
    MODELS[t] = dict(model_yes_p=float(r['model_p']), issued_at=r['observed_at'], start_utc=r['start_utc'], game_id=str(r['game_id']), lg='cbb',
                     mk=MK[r['family']], k=r.get('floor_strike'), label=r.get('yes_sub_title'), ser=r['series'],
                     provenance=f"{r['model_id']} sha256={r['frozen_model_sha256'][:12]} (price-free shadow forecast, research/cbb_track_2026-11-30)",
                     calib='uncalibrated: frozen shadow, calibration passthrough live:false; model worse than closing market (research/cbb/REPORT.md) and than Kalshi ask on Dec 1 freeze; no OOS promotion',
                     identity='ticker<->team match by shadow capture title match; not independently audited')
# NBA: forward watch lane nba_gamelines round_6 (price-free team-form baseline), newest per ticker
NBA_SRC = ROOT / 'research/codex_buckwild_2026-11-17/lanes/nba_gamelines/round_6/forecasts.jsonl'
nb = {}
for line in open(NBA_SRC):
    try: r = json.loads(line)
    except ValueError: continue
    if not r.get('market_eligible') or r.get('yes_model_p') is None: continue
    t = r['ticker']
    if t not in nb or r['issued_at'] > nb[t]['issued_at']: nb[t] = r
for t, r in nb.items():
    k = (r.get('native_market') or {}).get('floor_strike')
    mk = {'KXNBAGAME': 'game_ml', 'KXNBASPREAD': 'game_spread', 'KXNBATOTAL': 'game_total', 'KXNBATEAMTOTAL': 'team_total'}[r['series']]
    MODELS[t] = dict(model_yes_p=float(r['yes_model_p']), issued_at=r['issued_at'], start_utc=r['start_utc'], game_id=str(r['event_id']), lg='nba',
                     mk=mk, k=k, label=(r.get('native_market') or {}).get('yes_sub_title'), ser=r['series'],
                     provenance='nba_gamelines round_6 watch.py team-form baseline (10-game decayed pts for/against + 1.5 home, normal margin/total sd; price-free)',
                     calib='uncalibrated: forward-watch baseline, discovery sealed to Dec 9 noon PT, no OOS score; production leg_prob nba|game w=0 (cal p = ask)',
                     identity='native rules verified exact-text by watch.py identify()')

# ---- live prices (public GET) ---------------------------------------------------------
SERIES = ['KXNCAAMBGAME', 'KXNCAAMBSPREAD', 'KXNCAAMBTOTAL', 'KXNBAGAME', 'KXNBASPREAD', 'KXNBATOTAL', 'KXNBATEAMTOTAL']
LIVE, price_obs = {}, NOW.isoformat(timespec='seconds')
for s in SERIES: LIVE.update(live(s))
nhl_open = {s: len(live(s)) for s in ('KXNHLGAME', 'KXNHLSPREAD', 'KXNHLTOTAL')}

legs, skipped = [], collections.Counter()
for t, M in MODELS.items():
    m = LIVE.get(t)
    if not m: skipped['no live open market'] += 1; continue
    start = ts(M['start_utc'])
    if (start - NOW).total_seconds() < MIN_START_MIN * 60: skipped['started/too close'] += 1; continue
    age_h = (NOW - ts(M['issued_at'])).total_seconds() / 3600
    if age_h > MAX_FC_AGE_H: skipped[f'stale forecast >{MAX_FC_AGE_H}h (no fallback to older)'] += 1; continue
    for side in ('yes', 'no'):
        yp = M['model_yes_p']; raw = yp if side == 'yes' else 1 - yp
        ask = f(m.get(f'{side}_ask_dollars')); bid = f(m.get(f'{side}_bid_dollars'))
        reasons = []; sat = False
        mp = serve_p_or_none(min(1.0, max(0.0, raw)))
        if mp is None: sat = True; reasons.append('model_p_saturated: serve_cap p<=0.05 or >=0.95 -> NaN, skip')
        if ask is None or not (ASK_LO < ask < ASK_HI): reasons.append('ask_missing_or_empty_book_placeholder: ask<=0.03 or >=0.97')
        fee = kalshi_taker_fee(ask, 1) if ask and 0 < ask < 1 else None
        cp = None
        if mp is not None and ask and 0 < ask < 1:
            cp = cal_prob(mp, ask, M['lg'], 'GAME', P)
            if cp is None: reasons.append(f"no_calibrator: {M['lg']}|game has no leg_prob/blend cell (cal_prob None)")
        gate = None
        if cp is not None and fee is not None:
            gate = cp >= ask + fee + MARGIN and (cp / (ask + fee)) >= 1.0
            if not gate: reasons.append('beats_ask_gate_fail: calibrated p < ask + fee + 0.01 (nba|game leg_prob w=0 => cal p = ask)')
        raw_pass = bool(mp is not None and ask and fee is not None and mp >= ask + fee + MARGIN and mp / (ask + fee) >= 1.0)
        elig = bool(gate) and not sat and not reasons
        legs.append(dict(t=t, ev=m['event_ticker'], lg=M['lg'], game=M['game_id'], tip=M['start_utc'], player=None, ser=M['ser'], mk=M['mk'], k=M['k'],
                         side=side, label=M['label'], ask=ask, bid=bid, fee=fee, status=m.get('status'),
                         model_p=None if sat else mp, model_p_raw=raw, model_p_saturated=sat, cal_p=cp, cal_use=cp,
                         model_minus_ask=None if (mp is None or not ask) else round(mp - ask, 4),
                         raw_gate_pass_diagnostic=raw_pass, model_exceeds_ask_by_8pp_plus=bool(mp is not None and ask and mp-ask>0.08), eligible=elig, ineligible_reasons=reasons,
                         model_id=M['lg']+':'+M['provenance'].split(' ')[0], model_provenance=M['provenance'], calibration_status=M['calib'][:60], identity_status=M['identity'][:40],
                         forecast_issued_at=M['issued_at'], forecast_age_min=round(age_h * 60, 1), live_price_observed_at=price_obs,
                         ask_size=f(m.get(f'{side}_ask_size_fp') or m.get(f'{side}_ask_size')) ))
meta = dict(built_at_utc=price_obs, built_pt=NOW.astimezone(dt.timezone(dt.timedelta(hours=-8))).isoformat(timespec='seconds'),
            gate='eligible iff calibrated p >= ask + fee + 0.01 and calibrated p/(ask+fee) >= 1.0, p not saturated (serve_cap), forecast <=3h old, game >=10 min from start',
            calibration_params='data/engine/alt_ladder_v1.json leg_prob (nba|game w=0.0; no cbb cell)',
            nhl_open_markets_no_model=nhl_open, skipped_models=dict(skipped), n_models=len(MODELS))
summ = collections.Counter()
for l in legs:
    summ[(l['lg'], l['mk'], 'legs')] += 1
    if l['model_p_saturated']: summ[(l['lg'], l['mk'], 'saturated')] += 1
    if l['raw_gate_pass_diagnostic']: summ[(l['lg'], l['mk'], 'raw_gate_pass_diagnostic')] += 1
    if l['eligible']: summ[(l['lg'], l['mk'], 'eligible')] += 1
meta['counts'] = {f'{a}|{b}|{c}': v for (a, b, c), v in sorted(summ.items())}
meta['eligible_total'] = sum(1 for l in legs if l['eligible'])
meta['models'] = {m['lg']: dict(provenance=m['provenance'], calibration_status=m['calib'], identity_status=m['identity']) for m in MODELS.values()}
out = dict(meta=meta, legs=legs)
for name in ('legs_2026-12-02.json', 'legs_latest.json'):
    (HERE / name).write_text(json.dumps(out, default=str, separators=(',',':')))
print(json.dumps(meta, indent=1))
