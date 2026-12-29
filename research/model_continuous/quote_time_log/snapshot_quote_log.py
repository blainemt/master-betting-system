#!/usr/bin/env python3
"""Quote-time model-p + Kalshi-ask snapshot logger (paper only, read-only on everything else).

One run = one snapshot: for every open, PRE-GAME Kalshi market in the modeled sports/series it records, at the same
moment, the Kalshi bid/ask (both sides) next to the model probability already served on disk, and writes ONE new
parquet file under log/ (append-only: files are never rewritten; dedupe at scoring time).

Reads (read-only):  data/predictions/{nba,nhl}_<date>.json (served pmf), models.serve_cap (clamp), game_model.probability
(NFL + any NBA/NHL game-line bucket that is certified), research/cbb_track_2026-11-30/shadow/quotes.jsonl (frozen NCAAB model p),
public Kalshi GETs (/markets only), public ESPN scoreboard GETs (start times / game state).
Never touches: live daemons/DBs, orders/portfolio endpoints, NBA predict, candidate-builder, cal_prob, frozen scripts (Exp 131).
Refuses to log any row whose game start has passed (or ESPN says not 'pre').

Usage:  python3 snapshot_quote_log.py            # one real snapshot
        python3 snapshot_quote_log.py --dry-run  # build + print, write nothing
"""
from __future__ import annotations
import argparse, fcntl, json, math, os, re, sys, time, urllib.parse, urllib.request, urllib.error, hashlib
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from models.serve_cap import cap_served_p, serve_p_or_nan  # read-only import

LOG_DIR = HERE / 'log'
PT = ZoneInfo('America/Los_Angeles')
KALSHI = 'https://api.elections.kalshi.com/trade-api/v2'
UA = 'quote-time-log/1.0 (paper research; public GET only; no orders)'
TIMEOUT = 30
SLEEP = 0.25
MAX_REQ = 220
PRED_DIR = ROOT / 'data' / 'predictions'
SHADOW_Q = ROOT / 'research' / 'cbb_track_2026-11-30' / 'shadow' / 'quotes.jsonl'
FORBIDDEN = ('/orders', '/rfq', '/portfolio', '/order_groups', '/fills')
BUCKET_MIN = 10   # idempotency bucket (UTC minutes)
SAT_HI, SAT_LO = 0.999, 0.001
CLAMP_LO, CLAMP_HI = 0.01, 0.99

# series -> (sport, market_type, kind)
SERIES = {
    'KXNBAPTS': ('NBA', 'prop_points', 'prop'), 'KXNBAREB': ('NBA', 'prop_rebounds', 'prop'),
    'KXNBAAST': ('NBA', 'prop_assists', 'prop'), 'KXNBA3PT': ('NBA', 'prop_threes', 'prop'),
    'KXNHLPTS': ('NHL', 'prop_points', 'prop'),
    'KXNBAGAME': ('NBA', 'moneyline', 'game'), 'KXNBASPREAD': ('NBA', 'spread', 'game'), 'KXNBATOTAL': ('NBA', 'total', 'game'),
    'KXNHLGAME': ('NHL', 'moneyline', 'game'), 'KXNHLSPREAD': ('NHL', 'spread', 'game'), 'KXNHLTOTAL': ('NHL', 'total', 'game'),
    'KXNFLGAME': ('NFL', 'moneyline', 'game'), 'KXNFLSPREAD': ('NFL', 'spread', 'game'), 'KXNFLTOTAL': ('NFL', 'total', 'game'),
    'KXNCAAMBGAME': ('NCAAB', 'moneyline', 'game'), 'KXNCAAMBSPREAD': ('NCAAB', 'spread', 'game'), 'KXNCAAMBTOTAL': ('NCAAB', 'total', 'game'),
}
PRED_MARKET = {'prop_points': 'player_points', 'prop_rebounds': 'player_rebounds', 'prop_assists': 'player_assists', 'prop_threes': 'player_threes'}
# Series we have no served model for. Fetched only to COUNT them as gaps (never logged).
GAP_SERIES = {'KXNBATEAMTOTAL': ('NBA', 'team_total'), 'KXNHLAST': ('NHL', 'prop_assists'), 'KXNHLANYGOAL': ('NHL', 'prop_anytime_goal'),
              'KXNBAREBPROT': ('NBA', 'prop_rebounds_protected'), 'KXNBA3PTPROT': ('NBA', 'prop_threes_protected')}
ESPN = {'NBA': 'basketball/nba', 'NHL': 'hockey/nhl', 'NFL': 'football/nfl'}
ALIAS = {  # ESPN abbr -> other abbreviations seen in Kalshi codes / prediction files
    'NY': ['NYK'], 'GS': ['GSW'], 'SA': ['SAS'], 'NO': ['NOP'], 'UTAH': ['UTA'], 'WSH': ['WAS'], 'PHX': ['PHO'],
    'TB': ['TBL'], 'NJ': ['NJD'], 'SJ': ['SJS'], 'LA': ['LAK'], 'VGK': ['LV', 'VEG'], 'CBJ': ['CLB'], 'MTL': ['MON'],
    'NSH': ['NAS'], 'WPG': ['WIN'], 'JAX': ['JAC'], 'LAC': [], 'LAR': ['LA'], 'KC': ['KAN'], 'GB': ['GNB'], 'NE': ['NWE'],
    'SF': ['SFO'], 'TB ': [], 'LV': ['LVR'],
}


def aliasset(a):
    a = (a or '').upper()
    s = {a}
    for k, v in ALIAS.items():
        if a == k.strip() or a in v:
            s.add(k.strip()); s.update(v)
    return s


def utcnow():
    return datetime.now(timezone.utc)


def norm_name(n):
    return re.sub(r'[^a-z ]', '', str(n).lower().replace(' jr.', '').replace(' sr.', '').replace(' iii', '').replace(' iv', '').replace(' ii', '')).strip()


def fnum(x):
    try:
        if x is None or x == '': return None
        return float(x)
    except (TypeError, ValueError):
        return None


class Http:
    def __init__(self, max_req=MAX_REQ):
        self.n = 0; self.max = max_req; self.errors = []

    def get(self, url, retries=3):
        parsed = urllib.parse.urlsplit(url)
        if parsed.scheme != 'https': raise ValueError('https only')
        if any(t in parsed.path.lower() for t in FORBIDDEN): raise RuntimeError('trading endpoint forbidden: ' + parsed.path)
        last = None
        for i in range(retries):
            if self.n >= self.max: raise RuntimeError('request budget exhausted')
            self.n += 1
            try:
                req = urllib.request.Request(url, headers={'User-Agent': UA})
                with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                    obj = json.loads(r.read())
                time.sleep(SLEEP)
                return obj
            except urllib.error.HTTPError as e:
                last = e
                time.sleep(min(2 ** (i + 1), 10) if e.code in (429, 500, 502, 503, 504) else 0.5)
                if e.code not in (429, 500, 502, 503, 504): break
            except Exception as e:
                last = e; time.sleep(min(2 ** i, 8))
        self.errors.append(f'{url}: {last}')
        raise last


def kalshi_open_markets(http, series):
    rows, cur = [], ''
    while True:
        q = {'series_ticker': series, 'status': 'open', 'limit': '1000'}
        if cur: q['cursor'] = cur
        j = http.get(KALSHI + '/markets?' + urllib.parse.urlencode(q))
        b = j.get('markets') or []
        rows += b
        cur = j.get('cursor') or ''
        if not cur or not b: break
    return rows


def parse_ev(event_ticker):
    """KXNBAPTS-26DEC03UTAPOR -> (date, code)"""
    try:
        tok = event_ticker.split('-')[1]
        return datetime.strptime(tok[:7], '%y%b%d').date(), tok[7:]
    except Exception:
        return None, None


def iso(s):
    try: return datetime.fromisoformat(str(s).replace('Z', '+00:00')).astimezone(timezone.utc)
    except Exception: return None


# ---------------------------------------------------------------- game index (ESPN, public GET)
def espn_games(http, sport, dates):
    out = []
    for d in dates:
        try:
            j = http.get(f'https://site.api.espn.com/apis/site/v2/sports/{ESPN[sport]}/scoreboard?dates={d.strftime("%Y%m%d")}')
        except Exception:
            continue
        for e in j.get('events', []):
            try:
                c = e['competitions'][0]; t = {x['homeAway']: x['team'] for x in c['competitors']}
                out.append(dict(sport=sport, id=str(e['id']), start=iso(e['date']), state=e['status']['type']['state'],
                                home=t['home']['displayName'], away=t['away']['displayName'],
                                home_abbr=t['home']['abbreviation'], away_abbr=t['away']['abbreviation']))
            except Exception:
                continue
    uniq = {(g['sport'], g['id']): g for g in out}
    return list(uniq.values())


def match_game(games, sport, code, occ_start):
    """Match Kalshi event code (away+home) to an ESPN game. Returns game or None."""
    for g in games:
        if g['sport'] != sport: continue
        for a in aliasset(g['away_abbr']):
            for h in aliasset(g['home_abbr']):
                if code == a + h:
                    return g
    return None


# ---------------------------------------------------------------- served model sources
class PropModels:
    def __init__(self):
        self.cache = {}

    def load(self, sport, day):
        key = (sport, day)
        if key in self.cache: return self.cache[key]
        f = PRED_DIR / f'{sport.lower()}_{day.isoformat()}.json'
        res = None
        if f.exists():
            d = json.load(open(f))
            idx = {}
            for v in d['players'].values():
                idx.setdefault(norm_name(v['display']), []).append(v)
            res = dict(file=str(f.relative_to(ROOT)), mtime=datetime.fromtimestamp(f.stat().st_mtime, timezone.utc),
                       generated=d.get('generated'), version=d.get('model_version'), idx=idx)
        self.cache[key] = res
        return res


def read_shadow_model_p(max_bytes=24_000_000):
    """Latest frozen NCAAB model p per ticker from the shadow capture's own quote log (tail only)."""
    out = {}
    if not SHADOW_Q.exists(): return out, None
    sz = SHADOW_Q.stat().st_size
    with open(SHADOW_Q, 'rb') as f:
        f.seek(max(0, sz - max_bytes))
        data = f.read().decode('utf-8', 'ignore')
    lines = data.split('\n')
    if sz > max_bytes: lines = lines[1:]
    for ln in lines:
        if not ln.startswith('{'): continue
        try: r = json.loads(ln)
        except Exception: continue
        if r.get('record_type') != 'quote' or r.get('dry_run'): continue
        t = r.get('ticker'); ts = r.get('observed_at')
        if t and ts and (t not in out or ts > out[t]['observed_at']):
            out[t] = dict(model_p=r.get('model_p'), observed_at=ts, run_id=r.get('run_id'), model_id=r.get('model_id'),
                          game_id=r.get('game_id'), start_utc=r.get('start_utc'))
    return out, datetime.fromtimestamp(SHADOW_Q.stat().st_mtime, timezone.utc)


_GM = {}
def game_model_p(league, date, ev, market, selection, line):
    key = (league, date, ev['home_abbr'], ev['away_abbr'], market, selection, line)
    if key in _GM: return _GM[key]
    try:
        import game_model
        r = game_model.probability(league, date, ev, market, selection, line)
    except Exception as e:  # uncertified / missing -> no p, never a fallback
        r = None
    _GM[key] = r
    return r


# ---------------------------------------------------------------- build rows
def build(now, http, args):
    today = now.astimezone(PT).date()
    days = [today + timedelta(days=i) for i in range(-1, 4)]
    notes = dict(refused=dict(), skipped=dict(), gaps=dict(), errors=[])
    def bump(d, k, n=1): d[k] = d.get(k, 0) + n

    # 1) Kalshi markets
    mk = []
    for s, (sport, mtype, kind) in SERIES.items():
        try:
            ms = kalshi_open_markets(http, s)
        except Exception as e:
            notes['errors'].append(f'{s}: {e}'); continue
        for m in ms: m['_series'] = s
        mk += ms
    gap_counts = {}
    if not args.no_gap_scan:
        for s, (sport, mtype) in GAP_SERIES.items():
            try: ms = kalshi_open_markets(http, s)
            except Exception as e:
                notes['errors'].append(f'{s}: {e}'); continue
            n = 0
            for m in ms:
                occ = iso(m.get('occurrence_datetime') or m.get('expected_expiration_time'))
                if occ and now < occ - timedelta(hours=3) <= now + timedelta(hours=args.horizon_hours) and m.get('status') == 'active': n += 1
            gap_counts[f'{sport}|{mtype}|{s}'] = n
    notes['gap_series_open_pregame_markets'] = gap_counts

    # 2) horizon filter on derived start (occurrence - 3h), then ESPN refinement
    cand = []
    for m in mk:
        sport, mtype, kind = SERIES[m['_series']]
        occ = iso(m.get('occurrence_datetime') or m.get('expected_expiration_time'))
        d, code = parse_ev(m['event_ticker'])
        if not occ or code is None: bump(notes['skipped'], 'no occurrence/event parse'); continue
        occ_start = occ - timedelta(hours=3)
        if m.get('status') != 'active': bump(notes['skipped'], 'status!=active'); continue
        if occ_start <= now: bump(notes['refused'], 'start passed (kalshi occurrence-3h)'); continue
        if occ_start > now + timedelta(hours=args.horizon_hours): bump(notes['skipped'], 'beyond horizon'); continue
        m.update(_sport=sport, _mtype=mtype, _kind=kind, _occ_start=occ_start, _date=d, _code=code); cand.append(m)

    games = []
    for sport in ('NBA', 'NHL', 'NFL'):
        if any(m['_sport'] == sport for m in cand):
            ds = sorted({m['_occ_start'].astimezone(PT).date() for m in cand if m['_sport'] == sport})
            ds = sorted({x + timedelta(days=k) for x in ds for k in (-1, 0, 1)})  # ESPN dates are ET-ish
            games += espn_games(http, sport, ds)

    shadow, shadow_mtime = read_shadow_model_p()
    PM = PropModels()
    rows, unmatched_events = [], set()
    ts_utc = now.isoformat(timespec='seconds'); ts_pt = now.astimezone(PT).isoformat(timespec='seconds')
    sid = args.snapshot_id

    for m in cand:
        sport, mtype, kind = m['_sport'], m['_mtype'], m['_kind']
        et = m['event_ticker']; tk = m['ticker']; code = m['_code']
        start = m['_occ_start']; start_src = 'kalshi_occurrence-3h'; espn = None; game_id = None
        if sport in ESPN:
            espn = match_game(games, sport, code, start)
            if espn is None:
                unmatched_events.add((sport, et))
            else:
                if espn['state'] != 'pre' and not args.asof:  # asof = test mode only
                    bump(notes['refused'], 'espn state != pre'); continue
                if espn['start'] and espn['start'] < start:
                    start, start_src = espn['start'], 'espn(min with kalshi)'
                elif espn['start']:
                    start_src = 'min(kalshi-3h,espn)'
                game_id = espn['id']
        elif sport == 'NCAAB':
            sh = shadow.get(tk)
            if sh:
                game_id = sh['game_id']; s0 = iso(sh['start_utc'])
                if s0 and s0 < start: start, start_src = s0, 'shadow(min with kalshi)'
        if start <= now:
            bump(notes['refused'], 'start passed'); continue
        mtt = (start - now).total_seconds() / 60.0
        yb, ya = fnum(m.get('yes_bid_dollars')), fnum(m.get('yes_ask_dollars'))
        nb, na = fnum(m.get('no_bid_dollars')), fnum(m.get('no_ask_dollars'))
        base = dict(snapshot_id=sid, snapshot_ts_utc=ts_utc, snapshot_ts_pt=ts_pt, sport=sport, series=m['_series'], market_type=mtype,
                    event_ticker=et, game_key=f"{sport}|{et.split('-')[1]}", ticker=tk, kalshi_title=m.get('title'), yes_sub_title=m.get('yes_sub_title'),
                    line=fnum(m.get('floor_strike')), strike_type=m.get('strike_type'), game_id=game_id,
                    game_start_utc=start.isoformat(timespec='seconds'), game_start_pt=start.astimezone(PT).isoformat(timespec='seconds'),
                    game_date_pt=start.astimezone(PT).date().isoformat(), start_source=start_src,
                    kalshi_occurrence_utc=m.get('occurrence_datetime'), minutes_to_tip=round(mtt, 2), pregame=True,
                    yes_bid=yb, yes_ask=ya, no_bid=nb, no_ask=na, yes_bid_size=fnum(m.get('yes_bid_size_fp')), yes_ask_size=fnum(m.get('yes_ask_size_fp')),
                    volume=fnum(m.get('volume_fp')), open_interest=fnum(m.get('open_interest_fp')), market_status=m.get('status'),
                    player=None, team=None, proj_minutes=None, injury_status=None, model_source=None, model_version=None, model_file=None,
                    model_file_mtime_utc=None, model_generated_utc=None, model_obs_utc=None, model_age_min=None, model_status='no_served_model',
                    yes_p_raw=None, yes_p_unmodeled_reason=None)
        yes_p, meta = None, {}
        # ---- model p (YES side, raw)
        if kind == 'prop' and espn is not None or (kind == 'prop' and sport == 'NHL'):
            g = espn
            try:
                title = m.get('title') or ''
                pname = title.split(':')[0].strip(); seg = tk.split('-')[2]
                if g is None and sport == 'NHL':
                    # NHL: ESPN scoreboard may be missing; match team from ticker prefix against prediction file by name only
                    pass
                pm = PM.load(sport, m['_date'])
                base['player'] = pname
                if pm is None:
                    base['yes_p_unmodeled_reason'] = 'no prediction file for date'
                else:
                    pool = pm['idx'].get(norm_name(pname), [])
                    team_codes = None
                    if g is not None:
                        for side_abbr in (g['away_abbr'], g['home_abbr']):
                            for a in aliasset(side_abbr):
                                if seg.startswith(a): team_codes = aliasset(side_abbr)
                    if team_codes:
                        pool = [v for v in pool if aliasset(v['team']) & team_codes]
                        base['team'] = sorted(team_codes)[0]
                    if sport == 'NBA' and g is not None:
                        pool = [v for v in pool if str(v.get('event_id')) == g['id']]
                    pool = [v for v in pool if (v['markets'].get(PRED_MARKET[mtype]) or {}).get('pmf')]
                    if len(pool) != 1:
                        base['yes_p_unmodeled_reason'] = 'player not uniquely modeled in game' if pool else 'player not in prediction file'
                    else:
                        v = pool[0]; mm = v['markets'][PRED_MARKET[mtype]]
                        k = int(math.ceil(float(m['floor_strike'])))
                        yes_p = float(min(1.0, max(0.0, sum(mm['pmf'][k:]))))
                        base.update(team=v.get('team'), proj_minutes=v.get('projected_minutes'),
                                    injury_status=v.get('injury_effective_status') or v.get('injury_status'),
                                    model_source=f"{pm['version']}|{mm.get('family')}", model_version=pm['version'], model_file=pm['file'],
                                    model_file_mtime_utc=pm['mtime'].isoformat(timespec='seconds'), model_generated_utc=pm['generated'],
                                    model_obs_utc=pm['generated'])
            except Exception as e:
                base['yes_p_unmodeled_reason'] = f'error {type(e).__name__}'
        elif kind == 'prop':
            base['yes_p_unmodeled_reason'] = 'game not matched to ESPN schedule'
        elif sport == 'NCAAB':
            sh = shadow.get(tk)
            if sh and sh['model_p'] is not None:
                yes_p = float(sh['model_p'])
                base.update(model_source=f"ncaab_shadow:{sh['model_id']}", model_version=sh['model_id'], model_file=str(SHADOW_Q.relative_to(ROOT)),
                            model_file_mtime_utc=shadow_mtime.isoformat(timespec='seconds'), model_obs_utc=sh['observed_at'],
                            model_generated_utc=sh['observed_at'])
            else:
                base['yes_p_unmodeled_reason'] = 'ticker not in shadow forecast join (no p yet)' if not sh else 'shadow model_p null'
        else:  # NBA/NHL/NFL game lines via the serving adapter (certified-only; returns None otherwise)
            if espn is None:
                base['yes_p_unmodeled_reason'] = 'game not matched to ESPN schedule'
            else:
                ev = dict(home=espn['home'], away=espn['away'], home_abbr=espn['home_abbr'], away_abbr=espn['away_abbr'])
                date = start.astimezone(PT).date().isoformat()
                sel = mk_ = None; line = None
                seg = tk.split('-')[-1]
                def side_of(prefix):
                    if any(prefix.startswith(a) for a in aliasset(espn['home_abbr'])): return 'home'
                    if any(prefix.startswith(a) for a in aliasset(espn['away_abbr'])): return 'away'
                    return None
                if mtype == 'moneyline': mk_, sel = 'ML', side_of(seg)
                elif mtype == 'spread' and base['line'] is not None: mk_, sel, line = 'SPREAD', side_of(seg), -base['line']
                elif mtype == 'total' and base['line'] is not None: mk_, sel, line = 'TOTAL', 'over', base['line']
                if mk_ and sel:
                    r = game_model_p(sport.lower(), date, ev, mk_, sel, line)
                    if r and r.get('prob') is not None:
                        yes_p = float(r['prob'])
                        base.update(model_source=f"game_model:{r.get('version')}", model_version=r.get('version'), model_file='game_model.probability',
                                    model_file_mtime_utc=None, model_generated_utc=r.get('features_asof'), model_obs_utc=None)  # computed live at snapshot time; features_asof recorded; age n/a
                    else:
                        base['yes_p_unmodeled_reason'] = 'serving adapter returned None (uncertified / no model)'
                else:
                    base['yes_p_unmodeled_reason'] = 'could not map team/line'
        base['yes_p_raw'] = yes_p
        for side, bid, ask in (('yes', yb, ya), ('no', nb, na)):
            r = dict(base); r['side'] = side; r['bid'] = bid; r['ask'] = ask
            r['ask_valid'] = bool(ask is not None and 0 < ask < 1)
            r['mid'] = (bid + ask) / 2 if (bid is not None and ask is not None and 0 < bid <= ask < 1) else None
            if yes_p is not None:
                raw = yes_p if side == 'yes' else 1 - yes_p
                raw = min(1.0, max(0.0, raw))
                r['model_p_raw'] = raw; r['model_p'] = cap_served_p(raw, CLAMP_LO, CLAMP_HI)
                r['model_p_capped'] = bool(r['model_p'] != raw)
                r['saturated'] = bool(raw >= SAT_HI or raw <= SAT_LO)
                r['serve_missing_p05_p95'] = bool(math.isnan(serve_p_or_nan(raw)))
                r['model_status'] = 'ok'
                obs = iso(r['model_obs_utc'])
                r['model_age_min'] = round((now - obs).total_seconds() / 60.0, 1) if obs else None
            else:
                r.update(model_p_raw=None, model_p=None, model_p_capped=None, saturated=None, serve_missing_p05_p95=None)
            rows.append(r)

    df = pd.DataFrame(rows)
    if not df.empty:
        # main-line rank (spread/total): rank of |yes mid - 0.5| inside the event_ticker, pre-declared at snapshot time
        rank = {}
        y = df[df.side == 'yes']
        for et, g in y[y.market_type.isin(['spread', 'total'])].groupby('event_ticker'):
            mid = (g.yes_bid + g.yes_ask) / 2
            d = (mid - 0.5).abs().where((g.yes_ask > 0) & (g.yes_ask < 1) & (g.yes_bid > 0))
            for t, v in zip(g.ticker, d.rank(method='first')): rank[t] = v
        df['main_line_rank'] = df.ticker.map(rank).astype(float)
        df.loc[df.market_type == 'moneyline', 'main_line_rank'] = 1.0
        assert not df.duplicated(['ticker', 'side']).any(), 'duplicate (ticker, side) in a snapshot'
    if not df.empty:
        for c in ('game_id', 'model_generated_utc', 'model_obs_utc', 'model_file_mtime_utc', 'yes_p_unmodeled_reason', 'player', 'team', 'injury_status', 'model_source', 'model_version', 'model_file'):
            df[c] = df[c].map(lambda x: None if x is None or (isinstance(x, float) and math.isnan(x)) else str(x)).astype('object')
    notes['unmatched_events'] = sorted(f'{s}:{e}' for s, e in unmatched_events)
    notes['n_kalshi_markets_fetched'] = len(mk)
    return df, notes


def coverage(df):
    if df.empty: return {}
    y = df[df.side == 'yes']
    g = y.groupby(['sport', 'market_type']).agg(n_markets=('ticker', 'size'), n_with_model_p=('model_p', lambda s: int(s.notna().sum())),
                                                 n_games=('game_key', 'nunique'))
    g['join_coverage'] = (g.n_with_model_p / g.n_markets).round(4)
    return {f'{a}|{b}': {k: (int(v) if k != 'join_coverage' else float(v)) for k, v in r.items()} for (a, b), r in g.iterrows()}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--force', action='store_true', help='write even if this 10-min bucket already has a snapshot (new file name)')
    ap.add_argument('--horizon-hours', type=float, default=36.0)
    ap.add_argument('--no-gap-scan', action='store_true')
    ap.add_argument('--out-dir', default=str(LOG_DIR))
    ap.add_argument('--asof', default=None, help='TEST ONLY: pretend now=<ISO UTC>')
    ap.add_argument('--market-status', default='open', help='TEST ONLY (e.g. finalized with --asof) for plumbing checks; output must go to --out-dir elsewhere')
    args = ap.parse_args()
    out = Path(args.out_dir); out.mkdir(parents=True, exist_ok=True)
    lockf = open(out / '.snapshot.lock', 'w')
    try: fcntl.flock(lockf, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print('LOCKED: another snapshot run is active; exiting 0'); return 0
    now = iso(args.asof) if args.asof else utcnow()
    b = now.replace(minute=(now.minute // BUCKET_MIN) * BUCKET_MIN, second=0, microsecond=0)
    args.snapshot_id = b.strftime('%Y%m%dT%H%MZ')
    target = out / f'snap_{args.snapshot_id}.parquet'
    if target.exists() and not args.force and not args.dry_run:
        print(f'IDEMPOTENT: {target.name} already exists; nothing to do'); return 0
    if args.market_status != 'open':
        global kalshi_open_markets
        _orig = kalshi_open_markets
        def kalshi_open_markets(http, series, _o=_orig):  # noqa: F811 (test hook)
            rows, cur = [], ''
            while True:
                q = {'series_ticker': series, 'limit': '1000', 'min_close_ts': str(int(now.timestamp()))}  # test hook: markets closing after asof
                if cur: q['cursor'] = cur
                j = http.get(KALSHI + '/markets?' + urllib.parse.urlencode(q)); bb = j.get('markets') or []
                for m in bb: m['status'] = 'active'
                rows += bb; cur = j.get('cursor') or ''
                if not cur or not bb or len(rows) > 3000: break
            return rows
    t0 = time.time(); http = Http()
    df, notes = build(now, http, args)
    cov = coverage(df)
    summary = dict(snapshot_id=args.snapshot_id, snapshot_ts_utc=now.isoformat(timespec='seconds'), rows=int(len(df)),
                   markets=int((df.side == 'yes').sum()) if len(df) else 0, http_requests=http.n, runtime_s=round(time.time() - t0, 1),
                   rows_by_sport=df.groupby('sport').size().to_dict() if len(df) else {}, coverage_by_sport_market=cov,
                   rows_both_model_p_and_valid_ask=int((df.model_p.notna() & df.ask_valid).sum()) if len(df) else 0,
                   saturated_rows=int(df.saturated.fillna(False).sum()) if len(df) else 0, notes=notes, test_mode=bool(args.asof))
    if not args.dry_run and len(df):
        tmp = out / f'.tmp_{args.snapshot_id}.parquet'
        if target.exists(): target = out / f'snap_{args.snapshot_id}_{int(time.time())}.parquet'
        df.to_parquet(tmp, index=False, compression='zstd'); os.replace(tmp, target)
        with open(out / 'manifest.jsonl', 'a') as f:
            f.write(json.dumps(dict(file=target.name, sha256=hashlib.sha256(target.read_bytes()).hexdigest(), **summary), default=str) + '\n')
        summary['file'] = str(target)
    print(json.dumps(summary, indent=1, default=str))
    return 0


if __name__ == '__main__':
    sys.exit(main())
