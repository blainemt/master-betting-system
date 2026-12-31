#!/usr/bin/env python3
"""Leg Provenance Checker: pre-placement leg filter for Kalshi waves and Dabble slips.

Reads candidate legs (pools, placed files, slips, planner CSVs), applies the rules in
research/leg_provenance/rules.json, and writes research/leg_provenance/<date>_<wave>.json
with an allowlist and an exclude list (reason codes UNMODELED / UNCALIBRATED / STALE).

This is a leg FILTER only: it never places, cancels, pauses or stops anything, touches no live DB,
the recorder, :8787 or forever2.sh, and makes no network calls. Read-only on every input.

Rerun before every wave:
  python3 scripts/leg_provenance_check.py --date 2026-12-09 --wave kalshi_w1            # auto-discover candidates
  python3 scripts/leg_provenance_check.py --date 2026-12-09 --wave kalshi_w1 --candidates path/pool.json ...
  python3 scripts/leg_provenance_check.py --date 2026-12-09 --wave dabble_w1 --venue dabble
Placers can also import: from scripts.leg_provenance_check import load_decisions, leg_allowed
Details: research/leg_provenance/README.md
"""
import argparse, csv, glob, hashlib, json, os, re, subprocess, sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

try:
    from zoneinfo import ZoneInfo
    PT = ZoneInfo('America/Los_Angeles')
except Exception:  # pragma: no cover
    PT = timezone(timedelta(hours=-8))

ROOT = Path(__file__).resolve().parents[1]
OUTDIR = ROOT / 'research/leg_provenance'
RULES = OUTDIR / 'rules.json'
SCHEMA = 'leg_provenance/1'
MON = {m: i + 1 for i, m in enumerate('JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split())}
SPORT_BY_PREFIX = [('KXNCAAMB', 'cbb'), ('KXNCAAWB', 'cbbw'), ('KXNCAAF', 'ncaaf'), ('KXNFL', 'nfl'),
                   ('KXNBA', 'nba'), ('KXNHL', 'nhl'), ('KXMLB', 'mlb'), ('KXWNBA', 'wnba')]


# ---------- helpers ----------
def now_pt():
    return datetime.now(PT)


def parse_ts(v):
    if v in (None, '', 0):
        return None
    try:
        if isinstance(v, (int, float)):
            return datetime.fromtimestamp(float(v), timezone.utc)
        s = str(v).strip().replace('Z', '+00:00')
        if re.match(r'^\d{4}-\d{2}-\d{2} \d', s):
            s = s.replace(' ', 'T', 1)
        d = datetime.fromisoformat(s)
        return d if d.tzinfo else d.replace(tzinfo=PT)
    except Exception:
        return None


def iso(d):
    return d.astimezone(PT).isoformat(timespec='seconds') if d else None


def fnum(v):
    try:
        x = float(v)
        return x if x == x else None
    except (TypeError, ValueError):
        return None


def first(d, *keys):
    for k in keys:
        if k in d and d[k] not in (None, ''):
            return d[k]
    return None


def ticker_date(t):
    m = re.search(r'-(\d{2})([A-Z]{3})(\d{2})', t or '')
    if not m or m.group(2) not in MON:
        return None
    return f"20{m.group(1)}-{MON[m.group(2)]:02d}-{int(m.group(3)):02d}"


def series_of(t):
    return (t or '').split('-')[0]


def sport_of(t, hint=None):
    s = series_of(t)
    for p, sp in SPORT_BY_PREFIX:
        if s.startswith(p):
            return sp
    h = (hint or '').lower()
    return {'ncaab': 'cbb', 'cbb': 'cbb', 'nfl': 'nfl', 'nba': 'nba', 'nhl': 'nhl', 'mlb': 'mlb', 'ncaaf': 'ncaaf'}.get(h, h or None)


def git_has(commit):
    try:
        return subprocess.run(['git', 'cat-file', '-e', commit + '^{commit}'], cwd=ROOT,
                              capture_output=True).returncode == 0
    except Exception:
        return False


# ---------- calibration provenance (rules v2026-12-09.2) ----------
# pick_log.cal_p / pool p_cal has equalled the raw model_p since cal_blend_v1 went live=false (BUG-009). A p_cal is
# "calibrated" only when the leg says a calibrator produced it (cal_source present and not "raw", or cal_applied true).
CAL_STATE = {'live': None, 'detail': 'not probed'}
# BUG-053: planner cal_status values that name a calibrator (scripts/slate_planner.py CAL_MULT, family_table_shrink).
PLANNER_CALIBRATED_STATUSES = frozenset({'family_table_shrink'})


def probe_calibrator():
    """Read-only: engine.cal_source.calibrator_live() (reads data/iteration/cal_blend_v1.json + matchup_terms_v1.json only).
    live=None means unknown; unknown is treated like not live (conservative)."""
    global CAL_STATE
    try:
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        from engine import cal_source
        v = bool(cal_source.calibrator_live())
        CAL_STATE = {'live': v, 'detail': f'engine.cal_source.calibrator_live() = {v}'}
    except Exception as e:  # fall back to the params files directly
        try:
            P = json.loads((ROOT / 'data/iteration/cal_blend_v1.json').read_text())
            v = bool(P.get('live'))
            try:
                M = json.loads((ROOT / 'data/iteration/matchup_terms_v1.json').read_text())
                v = v or any(c.get('live') for c in M.get('terms', {}).values())
            except Exception:
                pass
            CAL_STATE = {'live': v, 'detail': f'cal_source import failed ({type(e).__name__}); params files say live={v}'}
        except Exception as e2:
            CAL_STATE = {'live': None, 'detail': f'calibrator state unknown ({type(e).__name__}/{type(e2).__name__})'}
    return CAL_STATE


def nested(raw, key):
    """Find key on the leg, or inside capture_probabilities / entry_snapshot_json (pick_log rows, BUG-009)."""
    if key in raw and raw[key] not in (None, ''):
        return raw[key]
    for holder in ('capture_probabilities', 'entry_snapshot_json'):
        h = raw.get(holder)
        if isinstance(h, str):
            try:
                h = json.loads(h)
            except Exception:
                h = None
        if isinstance(h, dict):
            if key in h and h[key] not in (None, ''):
                return h[key]
            c = h.get('capture_probabilities')
            if isinstance(c, dict) and c.get(key) not in (None, ''):
                return c[key]
    return None


def tobool(v):
    if isinstance(v, str):
        return v.strip().lower() in ('1', 'true', 'yes', 't')
    return bool(v) if v is not None else None


def classify_p_cal(L):
    """Return ('calibrated'|'raw'|'none', why)."""
    if L['p_cal'] is None:
        return 'none', 'no p_cal on leg'
    if L['cal_applied'] is True:
        return 'calibrated', 'cal_applied=true'
    if L['cal_applied'] is False:
        return 'raw', 'cal_applied=false'
    cs = L['cal_source']
    if cs is not None and str(cs).strip() != '':
        if str(cs).strip().lower() == 'raw':
            return 'raw', 'cal_source="raw"'
        return 'calibrated', f'cal_source={cs!r}'
    if L.get('cal_status') and 'UNCALIBRATED' in str(L['cal_status']).upper():
        return 'raw', f"cal_status={L['cal_status']!r}"
    # BUG-053 (Dec 16 2026): slate_planner names its calibrator in cal_status ('family_table_shrink', the
    # reliability_075_095 family shrink table) and writes no cal_source column, so its calibrated pool legs were
    # read as raw (Dec 16 kalshi_w3: 0 allowed). Only this explicit status counts; anything else still needs cal_source.
    if L.get('cal_status') and str(L['cal_status']).strip().lower() in PLANNER_CALIBRATED_STATUSES:
        return 'calibrated', f"cal_status={L['cal_status']!r} (slate_planner family shrink table; no cal_source column)"
    # cal_source missing (rows before BUG-009 / pool legs): infer
    if CAL_STATE['live'] is not True:
        return 'raw', f"cal_source missing and calibrator not live ({CAL_STATE['detail']}): p_cal treated as raw"
    if L['model_p'] is not None and abs(L['p_cal'] - L['model_p']) < 1e-6:
        return 'raw', 'cal_source missing and p_cal == model_p: p_cal is raw'
    if L['model_p'] is None:
        return 'raw', 'cal_source missing, calibrator live but no model_p to compare: treated as raw'
    return 'calibrated', 'cal_source missing, calibrator live and p_cal != model_p (inferred)'


def anchor_forms(ask, p):
    """Deterministic cal_use formulas that add no calibration: functions of (ask, raw p) only."""
    f = {}
    if p is not None:
        for off in (0.0, 0.015, 0.02):
            f[f'p-{off}'] = p - off
            if ask is not None:
                f[f'min(ask,p)-{off}'] = min(ask, p) - off
    if ask is not None:
        f['ask*0.973'] = ask * 0.973
        f['ask-0.015'] = ask - 0.015
        f['ask-0.02'] = ask - 0.02
    return f


def anchored_as(cal_use, ask, ps, tol=0.0011):
    """Name of the anchor formula that reproduces cal_use from ask and raw p (p_cal / model_p), else None."""
    if cal_use is None:
        return None
    for pn, p in ps:
        for name, v in anchor_forms(ask, p).items():
            if abs(v - cal_use) <= tol:
                return f'{name} with p={pn}' if 'p' in name else name
    return None


# ---------- normalisation ----------
def normalize(raw, ctx, venue):
    """Map any known leg shape to one flat dict. ctx = {file, ts, mtime}."""
    L = {'venue': venue, 'src_file': ctx['file'], 'raw_keys': None}
    t = first(raw, 'ticker', 't', 'market_ticker')
    L['ticker'] = t
    L['player'] = raw.get('player')
    L['text'] = first(raw, 'leg', 'sub', 'title')
    side = first(raw, 'bet_side', 'side')
    if str(side).lower() in ('home', 'away') and raw.get('side'):
        side = raw.get('bet_side') or side
    L['side'] = str(side).lower() if side is not None else None
    L['ask'] = fnum(first(raw, 'side_ask', 'ask', 'kalshi_ask', 'ask_at_place'))
    src = first(raw, 'model_source', 'p_source', 'src', 'model_src')
    L['model_source'] = src
    mp = fnum(first(raw, 'model_p', 'model_prob', 'model_probability', 'p_model'))
    pre = fnum(raw.get('pre'))
    if mp is None and pre is not None and str(src or '').startswith('model'):
        mp = pre
    p_plain = fnum(raw.get('p'))
    if mp is None and p_plain is not None and str(src or '').startswith('model'):
        mp = p_plain
    L['model_p'] = mp
    L['p_cal'] = fnum(first(raw, 'p_cal', 'cal_p', 'model_p_cal'))
    L['cal_use'] = fnum(raw.get('cal_use'))
    L['cal_source'] = nested(raw, 'cal_source')
    L['cal_applied'] = tobool(nested(raw, 'cal_applied'))
    L['cal_use_source'] = first(raw, 'cal_use_source', 'cal_use_method')
    L['cal_status'] = raw.get('cal_status')
    L['prob_label'] = raw.get('probability_label')
    L['blend'] = fnum(first(raw, 'blend_p', 'blend', 'p_blend'))
    if L['blend'] is None and str(raw.get('p_basis') or raw.get('basis') or '').lower() == 'blend':
        L['blend'] = fnum(first(raw, 'p_est', 'blend_p'))
    L['p_basis'] = first(raw, 'p_basis', 'basis')
    L['market_novig_p'] = fnum(raw.get('market_novig_p'))
    L['model_floor'] = fnum(raw.get('model_floor'))
    L['model_floor_source'] = raw.get('model_floor_source')
    L['live_p'] = fnum(raw.get('live_p'))
    # rules 2026-12-30.1: fields the live model gate reads
    L['raw_model_p'] = fnum(raw.get('raw_model_p'))
    L['prob_source'] = raw.get('prob_source')
    L['phase'] = raw.get('phase')
    L['prob_stale_pregame'] = raw.get('prob_stale_pregame')
    L['player_present'] = bool(raw.get('player')) and str(raw.get('player')).lower() != 'nan'
    _mg = raw.get('model_gate')
    L['recorded_recal_p'] = fnum(_mg.get('recal_p')) if isinstance(_mg, dict) else fnum(raw.get('recal_p'))
    L['nfl_props_fixed_p'] = fnum(raw.get('nfl_props_fixed_p'))
    g = str(raw.get('game') or '')
    L['live'] = (str(src) == 'live_ingame' or g.startswith('LIVE_') or bool(raw.get('live_state_reason'))
                 or str(raw.get('p_source')) == 'live_ingame')
    L['live_state_reason'] = raw.get('live_state_reason')
    if str(L['phase'] or '').lower() == 'live' or L['prob_stale_pregame'] is True:
        L['live'] = True
        L['live_state_reason'] = L['live_state_reason'] or 'pool phase=live (model_p is a pregame estimate, stale in live)'
    # kalshi 'LIVE_' games in pools: strip for text only
    # timestamps
    L['quote_ts'] = parse_ts(first(raw, 'ts_quote', 'quote_ts', 'observed_at'))
    L['quote_ts_source'] = 'leg' if L['quote_ts'] else None
    if L['quote_ts'] is None and ctx.get('ts'):
        L['quote_ts'], L['quote_ts_source'] = ctx['ts'], 'pool_file_ts'
    if L['quote_ts'] is None:
        L['quote_ts'], L['quote_ts_source'] = ctx['mtime'], 'file_mtime'
    L['book_ts'] = parse_ts(raw.get('book_line_fetched_at'))
    L['injury_ts'] = parse_ts(raw.get('fc_injury_fetched_at'))
    L['tip_ts'] = parse_ts(first(raw, 'tip', 'start_utc', 'start_ts', 'tip_utc'))
    L['projection_ts'] = parse_ts(first(raw, 'projection_ts', 'forecast_ts', 'pred_generated_at'))
    L['projection_source'] = first(raw, 'pred_source', 'projection_source', 'model_fields_from')
    # classification
    league = raw.get('league') or raw.get('sport') or raw.get('lg')
    L['sport'] = sport_of(t, league)
    stat = str(first(raw, 'stat', 'market') or '').lower()
    L['stat'] = stat
    ser = series_of(t)
    L['series'] = ser or None
    mk = None
    if ser:
        suffix = ser[len('KX' + (L['sport'] or '').upper().replace('CBB', 'NCAAMB')):] if False else None
        if ser.endswith('TEAMTOTAL'):
            mk = 'team_total'
        elif ser.endswith('TOTAL'):
            mk = 'game_total'
        elif ser.endswith('SPREAD'):
            mk = 'spread'
        elif ser.endswith('GAME'):
            mk = 'moneyline'
    elif raw.get('market') in ('TOTAL',) or 'total' in stat:
        mk = 'game_total' if not raw.get('player') else None
    L['market_kind'] = mk
    # over/under direction
    if mk == 'game_total':
        L['direction'] = 'over' if L['side'] in ('yes', 'over', 'more') else 'under' if L['side'] in ('no', 'under', 'less') else None
    elif venue == 'dabble' and 'total' in stat and not raw.get('player'):
        L['direction'] = 'over' if L['side'] in ('more', 'over') else 'under'
    else:
        L['direction'] = None
    # NFL prop?
    nfl_prop = False
    if (L['sport'] == 'nfl') and ser.startswith('KXNFL'):
        suf = ser[len('KXNFL'):]
        nfl_prop = suf not in set(ctx['rules']['nfl_props']['kalshi_game_line_series'])
    elif str(league or '').lower() == 'nfl' and raw.get('player'):
        nfl_prop = True
    L['nfl_prop'] = nfl_prop
    L['tip_date_from_ticker'] = ticker_date(t)
    L['leg_key'] = (f"{t}|{L['side']}" if t else
                    f"{ctx.get('slip_date') or ''}|{L['player']}|{raw.get('stat') or raw.get('market')}|{L['side']}|{raw.get('line')}")
    L['desc'] = L['text'] or (f"{L['player']} {raw.get('stat') or raw.get('market')} {L['side']} {raw.get('line')}" if L['player'] else t)
    L['ticket'] = ctx.get('tag') or ctx.get('slip_id')
    L['raw'] = raw  # CoS-039: model labels (model_id, paper_only, ...) for the shared validator
    return L


def _cos039_validator():
    try:
        from scripts import kalshi_order_validator as _v
    except ImportError:  # run as a script from scripts/
        import kalshi_order_validator as _v
    return _v


def ticket_paper_cap_violations(ticket_legs, ticket=None):
    """CoS-039 ticket-level check for placers: >2 legs from an uncertified/paper-only model.

    ticket_legs: the legs of ONE ticket (raw leg dicts). Returns the shared validator's
    PAPER_MODEL_LEG_CAP violations ([] when within the cap or explicitly waived).
    """
    return _cos039_validator().check_paper_model_cap(list(ticket_legs), ticket=ticket)


def read_candidates(path, venue, rules):
    """Yield (raw_leg, ctx) from one file. Never writes."""
    p = Path(path)
    mt = datetime.fromtimestamp(p.stat().st_mtime, PT)
    base = {'file': str(p.relative_to(ROOT)) if str(p).startswith(str(ROOT)) else str(p), 'mtime': mt, 'rules': rules}
    suf = p.suffix.lower()
    if suf == '.csv':
        with p.open() as f:
            for r in csv.DictReader(f):
                r = dict(r)
                lid = r.get('leg_id') or ''
                r['side'] = (r.get('side') or '').lower()
                r['ticker'] = r.get('ticker') or lid.split('|')[0]
                r['model_p_cal'] = r.get('model_p_cal')
                r['ask'] = r.get('kalshi_ask')
                r['model_source'] = 'model' if r.get('model_p') else None
                yield r, dict(base)
        return
    if suf == '.jsonl':
        for line in p.open():
            try:
                r = json.loads(line)
            except Exception:
                continue
            ctx = dict(base, ts=parse_ts(r.get('frozen_at')), slip_id=r.get('slip_id'),
                       slip_date=(r.get('slip_id') or '')[:10])
            if r.get('player') or r.get('ticker'):
                yield r, ctx
        return
    d = json.loads(p.read_text())
    ctx0 = dict(base, ts=parse_ts(d.get('ts') or d.get('ts_pt') or d.get('generated_at')) if isinstance(d, dict) else None,
                tag=d.get('tag') if isinstance(d, dict) else None,
                slip_id=d.get('slip_id') if isinstance(d, dict) else None,
                slip_date=(d.get('date') if isinstance(d, dict) else None))
    legs = d if isinstance(d, list) else (d.get('legs') if isinstance(d.get('legs'), list) else None)
    if legs is None:
        for v in (d.values() if isinstance(d, dict) else []):
            if isinstance(v, list) and v and isinstance(v[0], dict):
                legs = v
                break
    if isinstance(d, dict) and isinstance(d.get('legs'), list) and (d.get('tag') or d.get('ticket_id')):
        ctx0['_ticket'] = d  # CoS-039: ticket-shaped file (one receipt / ticket with its legs)
        ctx0['_ticket_id'] = d.get('tag') or d.get('ticket_id')
    for r in legs or []:
        if isinstance(r, dict):
            yield r, ctx0


def discover(date, venue):
    """Candidate files for a slate date (read-only globbing)."""
    d = datetime.strptime(date, '%Y-%m-%d')
    mmdd = d.strftime('%b%d').lower()          # dec09
    tdate = d.strftime('%y%b%d').upper()       # 26DEC09
    looked, files = [], []

    cutoff = (datetime.strptime(date, '%Y-%m-%d').replace(tzinfo=PT) - timedelta(hours=30)).timestamp()

    def add(pattern, note, recent_only=False):
        hits = sorted(glob.glob(str(ROOT / pattern)))
        if recent_only:   # broad globs: only files touched since ~6 PM the day before the slate
            hits = [h for h in hits if os.path.getmtime(h) >= cutoff]
        looked.append({'pattern': pattern, 'note': note, 'matches': [os.path.relpath(h, ROOT) for h in hits]})
        files.extend(hits)

    if venue == 'kalshi':
        add(f'research/live_snipe/{mmdd}*/*.json', 'Bet Placer pool/placed dirs for the date (dec09_*/)')
        add(f'research/slate_planner/{date}_leg_pool.csv', 'Slate Planner leg pool')
        add(f'research/slate_planner/{date}_cell_pools.csv', 'Slate Planner grid cell pools')
        add(f'research/live_snipe/*/*pool*.json', 'any live_snipe pool; kept only if legs carry a ' + tdate + ' ticker', recent_only=True)
        add(f'research/live_snipe/*/placed_*.json', 'placed files; kept only if legs carry a ' + tdate + ' ticker', recent_only=True)
        add('research/live_snipe/*/cbbpool.json', 'CBB candidate pool; kept only if legs carry a ' + tdate + ' ticker', recent_only=True)
    else:
        add(f'research/dabble_tracking/slips/{date}_*.json', 'Dabble Picks slip files')
        add(f'research/dabble_tracking/slips/{date}*.jsonl', 'Dabble slip legs jsonl')
    files = [f for f in dict.fromkeys(files)]
    # dedupe slate-planner csv named in both patterns is fine
    return files, looked


# ---------- live model gate alignment (rules 2026-12-30.1) ----------
NON_MODEL_SOURCES = ("live_market_price", "market_price", "market", "kalshi_mid", "mid", "sharp",
                     "market_fallback", "no_model_p")


def gate_on(rules, venue):
    g = rules.get('gate_alignment') or {}
    return bool(g.get('enabled')) and venue in (g.get('venues') or ['kalshi'])


def gate_model(L):
    """The gate's model_p for a leg, mirroring mandatory_model_gate.recorded_model. Returns (p, why_missing)."""
    if str(L.get('cal_source') or '').startswith('v2'):
        return L.get('raw_model_p'), (None if L.get('raw_model_p') is not None else 'v2 leg without raw_model_p')
    msrc = str(L.get('model_source') or '').strip().lower()
    if msrc in NON_MODEL_SOURCES:
        return None, 'non_model_source_rejected:' + msrc
    ps = str(L.get('prob_source') or '')
    if ps in ('sharp', 'market', 'market_fallback', 'NO_MODEL_P') and not L.get('model_source'):
        return None, 'market_or_sharp_price_not_model (prob_source %s)' % ps
    mp = L.get('model_p')
    if mp is None:
        mp = L.get('p_cal')
    return mp, (None if mp is not None else 'no model_p on leg')


def _gate_recal(mp, L):
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from research.live_snipe import forward_recal as fr
    leg = dict(L.get('raw') or {})
    leg.setdefault('ticker', L.get('ticker'))
    rc = fr.recalibrate(mp, leg)
    fee = fr.fee_per_contract(L['ask']) if (L.get('ask') is not None and 0.0 < L['ask'] < 1.0) else None
    return rc, fee


def gate_reasons_for(L, rules, ex, warns):
    """Apply the live gate's model/recalibration/band/veto rules. Returns (calibrated, recal_p, fee)."""
    g = rules['gate_alignment']
    floor, lo, hi = float(g['floor']), float(g['min_ask']), float(g['max_ask'])
    raw = L.get('raw') or {}
    ser = str(L.get('series') or '').upper()
    side = str(L.get('side') or '').lower()
    mp, why = gate_model(L)
    L['gate_model_p'] = mp
    if mp is None and not L['live'] and L.get('nfl_props_fixed_p') is None:
        ex('UNMODELED', 'NO_MODEL_P', f'no gate model_p ({why}); market/sharp prices are not a model probability')
    # vetoes / admissions that the live v2 policy applies
    if L.get('sport') == 'cbb' and 'TOTAL' in ser and side == 'yes':
        ex('UNCALIBRATED', 'GATE_VETO_NCAAB_TOTAL_YES', 'NCAAB total YES vetoed by leg_policy_v2 (veto_ncaab_total_yes)')
    if ser.startswith('KXNHLAST') and side == 'no':
        ex('UNCALIBRATED', 'GATE_VETO_NHL_AST_NO', 'NHL AST NO vetoed by leg_policy_v2 (veto_nhl_ast_no)')
    if ser.startswith('KXNCAAF'):
        try:
            if str(ROOT) not in sys.path:
                sys.path.insert(0, str(ROOT))
            from research.live_snipe.ncaaf_admission import ncaaf_problem
            prob = ncaaf_problem(dict(raw, ticker=L.get('ticker')))
        except Exception as e:  # fail closed
            prob = f'ncaaf_admission unavailable ({type(e).__name__})'
        if prob:
            ex('UNCALIBRATED', 'NCAAF_NOT_ADMITTED', prob + ' (research/live_snipe/ncaaf_admission.py)')
    try:
        from research.live_snipe.period_model import SHADOW_PERIOD_SERIES
        if ser in SHADOW_PERIOD_SERIES:
            ex('UNCALIBRATED', 'PERIOD_SHADOW_ONLY', f'{ser} period model is shadow-only (period_model.SHADOW_PERIOD_SERIES)')
    except Exception:
        pass
    ask = L.get('ask')
    if ask is None:
        ex('UNCALIBRATED', 'GATE_ASK_OUTSIDE_BAND', 'no side ask recorded; gate needs an ask in 0.85-0.95')
    elif ask < lo - 1e-9 or ask > hi + 1e-9:
        ex('UNCALIBRATED', 'GATE_ASK_OUTSIDE_BAND', f'ask {ask:.2f} outside gate band {lo:.2f}-{hi:.2f}')
    if mp is None:
        return False, None, None
    if mp < floor - 1e-9:
        ex('UNCALIBRATED', 'GATE_MODEL_P_BELOW_FLOOR', f'gate model_p {mp:.4f} < floor {floor:.2f}')
    if ask is not None and mp < ask - 1e-9:
        ex('UNCALIBRATED', 'GATE_MODEL_P_BELOW_ASK', f'gate model_p {mp:.4f} < side ask {ask:.4f}')
    try:
        rc, fee = _gate_recal(mp, L)
    except Exception as e:
        rc, fee = {'active': False, 'why': f'forward_recal error {type(e).__name__}: {e}'}, None
    if not rc.get('active'):
        ex('UNCALIBRATED', 'FORWARD_RECAL_UNAVAILABLE', f"forward recalibration inactive ({rc.get('why')}); gate model_p alone is not the forward-recalibrated number")
        return False, None, fee
    rp = rc['recal_p']
    L['recal_curve'] = rc.get('curve')
    if L.get('recorded_recal_p') is not None and abs(L['recorded_recal_p'] - rp) > 1e-4:
        warns.append(f"RECORDED_RECAL_P_DIFFERS (leg {L['recorded_recal_p']} vs recomputed {rp})")
    if rp < floor - 1e-9:
        ex('UNCALIBRATED', 'GATE_RECAL_P_BELOW_FLOOR', f"recal_p {rp:.4f} < floor {floor:.2f} (curve {rc.get('curve')})")
    if ask is not None and fee is not None and rp < ask + fee - 1e-9:
        ex('UNCALIBRATED', 'GATE_RECAL_P_BELOW_ASK_PLUS_FEE', f'recal_p {rp:.4f} < side ask {ask:.4f} + fee {fee:.4f}')
    return True, rp, fee


# ---------- evaluation ----------
def evaluate(L, rules, as_of, nfl_state):
    reasons, warns = [], []
    R = rules

    def ex(code, rule, detail):
        reasons.append({'code': code, 'rule': rule, 'detail': detail})

    ask, mp = L['ask'], L['model_p']
    price = ask if ask is not None else L['market_novig_p']

    # NFL props
    if L['nfl_prop']:
        n = R['nfl_props']
        if n['exclude_all'] and not n['allow_gated_fixed']:
            ex('UNCALIBRATED', 'NFL_PROPS_OFF', n['reason'] + ' (1ab057682; CoS-028)')
        else:
            fp = L['nfl_props_fixed_p']
            if fp is None:
                ex('UNCALIBRATED', 'NFL_PROP_NO_FIXED_P', 'NFL prop without nfl_props_fixed_p from scripts/nfl_props_fixed.py (gated)')
            if not nfl_state['ok']:
                ex('STALE', 'NFL_INPUTS_CHECK', nfl_state['detail'])
    # live
    if L['live']:
        lv = R['live_ingame']
        if lv['exclude_all'] or not lv['live_model_cleared'] or L['live_p'] is None:
            ex('UNMODELED', 'LIVE_INGAME_NO_LIVE_P',
               lv['reason'] + (f" State: {L['live_state_reason']}" if L['live_state_reason'] else ''))
    # model presence
    mf = R['model_floor']
    GATE = gate_on(R, L['venue'])
    if mp is None and L['nfl_props_fixed_p'] is None and not L['live'] and not GATE:
        why = f"model_source={L['model_source']}" if L['model_source'] else 'no model_p on leg'
        if str(L['p_basis'] or '').lower() in ('no-vig', 'novig'):
            why += '; priced off market no-vig (p_basis no-vig)'
        ex('UNMODELED', 'NO_MODEL_P', f'priced off market/ask only ({why}); no model_p recorded')
    if L['model_floor_source'] == mf.get('unpriced_source', 'unpriced_leg'):
        ex('UNMODELED', 'MODEL_FLOOR_UNPRICED_LEG',
           f"model_floor_source='unpriced_leg' (model_floor={L['model_floor']!r}): no model priced this leg (7a5cdeb65, "
           'leg_log_fields stamps None on market_fallback / live_ingame legs): treated as no model')
    elif L['model_floor'] is not None and abs(L['model_floor'] - mf['default_value']) < 1e-9 and \
            (L['model_floor_source'] not in mf['valid_sources']) and mf['default_is_no_model']:
        ex('UNMODELED', 'MODEL_FLOOR_IS_DEFAULT_085',
           f"model_floor {L['model_floor']} equals the 0.85 default and model_floor_source={L['model_floor_source']!r} is not 'env' "
           '(Blindspots 136b84102): treated as no model')
    # calibration (rules v2026-12-09.2: raw p_cal / raw-derived cal_use is NOT calibration)
    cal_use, derived = None, False
    cal = R['calibration_required']
    pstat, pwhy = classify_p_cal(L)
    explicit = (L['cal_applied'] is True) or (L['cal_source'] not in (None, '') and str(L['cal_source']).strip().lower() != 'raw')
    ps = [(n, v) for n, v in (('p_cal', L['p_cal']), ('model_p', mp)) if v is not None]
    anch = anchored_as(L['cal_use'], ask, ps)
    cal_why = None          # why calibration is missing (rule, detail)
    if L['cal_use'] is not None:
        src_ok = (str(L['cal_use_source'] or '').strip().lower() not in ('', 'raw', 'anchor', 'anchored', 'formula', 'policy', 'ask'))
        if explicit:
            cal_use, derived = L['cal_use'], False       # leg says a live calibrator produced it
        elif pstat == 'calibrated':
            cal_use, derived = L['cal_use'], False       # built on a calibrated p_cal (inferred: calibrator live, p_cal != model_p)
        elif anch is None and src_ok:
            cal_use, derived = L['cal_use'], False       # not a formula of raw p and names its own calibrator
        else:
            cal_why = ('CAL_USE_FROM_RAW_P', f"recorded cal_use {L['cal_use']} is "
                       + (f"the anchored formula {anch}" if anch else 'not explained by any calibrator (no cal_source/cal_applied/cal_use_source)')
                       + f" of a raw p ({pwhy}); not calibration")
    if cal_use is None and L['p_cal'] is not None and ask is not None and pstat == 'calibrated':
        cal_use, derived = round(min(ask, L['p_cal']) - 0.02, 4), True
    if cal_use is None and L['blend'] is not None and venue_is_dabble(L):
        label_off = 'live=false' in str(L['prob_label'] or '').lower().replace(' ', '')
        if CAL_STATE['live'] is True and not label_off:
            cal_use, derived = L['blend'], 'dabble_blend'
        else:
            cal_why = cal_why or ('DABBLE_BLEND_CAL_NOT_LIVE',
                                  f"Dabble blend_p {L['blend']} is cal_blend_v1 with live=false ({L['prob_label'] or 'label missing'}; "
                                  f"{CAL_STATE['detail']}): not a live calibrator")
    if cal_use is None and cal_why is None and L['p_cal'] is not None and pstat != 'calibrated':
        cal_why = ('RAW_P_CAL_NOT_CALIBRATED', f"p_cal {L['p_cal']} is raw ({pwhy}); p_cal == model_p is not calibration")
    if cal_use is None:
        for seg in cal.get('calibrated_segments', []):
            if seg.get('admit') and L['sport'] == seg.get('sport') and (seg.get('stat') in (None, L['stat'])) \
                    and (seg.get('side') in (None, L['side'])) and (seg.get('venue') in (None, L['venue'])):
                pbase = L['blend'] if L['blend'] is not None else mp
                if pbase is not None and (ask or L['market_novig_p']) is not None:
                    cal_use, derived = round(min(ask or L['market_novig_p'], pbase) - 0.02, 4), 'segment'
                    warns.append(f"CAL_FROM_SEGMENT_EVIDENCE:{seg['id']}")
                    cal_why = None
                    break
    cal_present = cal_use is not None
    gate_info = None
    if GATE:
        gcal, rp, fee = gate_reasons_for(L, R, ex, warns)
        gate_info = {'gate_model_p': L.get('gate_model_p'), 'recal_p': rp, 'fee': fee,
                     'recal_curve': L.get('recal_curve'), 'recorded_recal_p': L.get('recorded_recal_p')}
        cal_present = gcal
        if gcal:
            cal_use, derived = rp, 'forward_recal'
    if not GATE and mp is not None and not cal_present and not L['nfl_prop']:
        rule, det = cal_why or ('NO_CAL_USE', 'model_p present but no calibrated cal_use / p_cal: raw model p is not trusted for the floor')
        ex('UNCALIBRATED', rule, det)
    # segment blocks
    for b in R['segment_blocks']:
        if GATE and b['id'] in (R['gate_alignment'].get('dropped_exclusions') or {}):
            continue
        if L['sport'] == b['sport'] and L['market_kind'] == b['market_kind'] and L['direction'] == b['side']:
            if price is not None and price >= b['price_min']:
                ex(b['code'], b['id'], f"price {price:.2f} >= {b['price_min']}: " + b['detail'])
            elif price is None:
                ex(b['code'], b['id'], 'no price recorded for a CBB game over: ' + b['detail'])
    # freshness
    F = R['freshness']
    if L['tip_ts']:
        mins = (L['tip_ts'] - as_of).total_seconds() / 60
        if mins < F['min_minutes_before_tip'] and not L['live']:
            ex('STALE', 'GAME_STARTED_OR_IMMINENT', f"tip {iso(L['tip_ts'])} is {mins:.0f} min from as_of (< {F['min_minutes_before_tip']})")
    else:
        warns.append('NO_TIP_TS')
    if L['quote_ts']:
        age = (as_of - L['quote_ts']).total_seconds() / 60
        if age > F['quote_max_age_min'] and not L['live']:
            ex('STALE', 'QUOTE_OLD', f"ask/quote {iso(L['quote_ts'])} (source {L['quote_ts_source']}) is {age:.0f} min old (> {F['quote_max_age_min']})")
        if L['quote_ts_source'] == 'file_mtime':
            warns.append('QUOTE_TS_FROM_FILE_MTIME')
    if L['book_ts']:
        age = (as_of - L['book_ts']).total_seconds() / 3600
        if age > F['book_line_max_age_h']:
            ex('STALE', 'BOOK_LINE_OLD', f"book line fetched {iso(L['book_ts'])}, {age:.1f} h old (> {F['book_line_max_age_h']})")
    if L['injury_ts']:
        age = (as_of - L['injury_ts']).total_seconds() / 60
        if age > F['injury_max_age_min']:
            ex('STALE', 'INJURY_OLD', f"injury fetch {iso(L['injury_ts'])}, {age:.0f} min old (> {F['injury_max_age_min']})")
    if L['projection_ts']:
        age = (as_of - L['projection_ts']).total_seconds() / 3600
        if age > F['projection_max_age_h']:
            ex('STALE', 'PROJECTION_OLD', f"projection {iso(L['projection_ts'])}, {age:.1f} h old (> {F['projection_max_age_h']})")
    # warn-only rules
    W = R['warnings_only']
    if mp is not None and ask is not None and mp - ask > W['V2_MODELP_ABOVE_ASK_5PP']['threshold']:
        warns.append(f"V2_MODELP_ABOVE_ASK_5PP (model_p {mp:.3f} - ask {ask:.2f} = {mp-ask:+.3f}; Exp217 forward-only miss concentrator)")
    if L['sport'] == 'cbb' and ask is not None and ask >= W['CBB_ASK_GE_90']['threshold']:
        warns.append('CBB_ASK_GE_90 (Exp217 descriptive e -2.00pp)')
    ref = L['p_cal'] if (L['p_cal'] is not None and pstat == 'calibrated') else mp
    if ref is not None and ask is not None and ref < ask:
        warns.append(f'NO_EDGE_VS_ASK (p {ref:.3f} < ask {ask:.2f})')
    L['_gate_info'] = gate_info
    return reasons, warns, cal_use, derived


def raw_p_advisory(reasons, rules):
    """Report-only flag (rules.json report_only_fields). Returns (blocking_after_calibration_off, needs_requote).

    False only when the leg's blocking reasons, ignoring STALE, are non-empty and all among the raw-p rules
    (RAW_P_CAL_NOT_CALIBRATED, CAL_USE_FROM_RAW_P, NO_CAL_USE, DABBLE_BLEND_CAL_NOT_LIVE); needs_requote is True when
    such a leg is also STALE. True if the leg has any other blocking reason. Never changes codes or the allowlist.
    """
    cfg = rules.get('report_only_fields', {}).get('blocking_after_calibration_off', {})
    raw_rules = set(cfg.get('raw_p_rules', ['RAW_P_CAL_NOT_CALIBRATED', 'CAL_USE_FROM_RAW_P', 'NO_CAL_USE',
                                            'DABBLE_BLEND_CAL_NOT_LIVE']))
    nonstale = [r['rule'] for r in reasons if r['code'] != 'STALE']
    stale = any(r['code'] == 'STALE' for r in reasons)
    advisory = bool(nonstale) and all(x in raw_rules for x in nonstale)
    return (not advisory), (advisory and stale)


def venue_is_dabble(L):
    return L['venue'] == 'dabble'


def eligible_floors(cal_use, tiers):
    return [t for t in tiers if cal_use is not None and cal_use >= t - 1e-9]


def run(args):
    rules = json.loads(RULES.read_text())
    probe_calibrator()
    as_of = parse_ts(args.as_of) if args.as_of else now_pt()
    gen = now_pt()
    venue = args.venue or ('dabble' if args.wave.lower().startswith('dabble') else 'kalshi')
    # rule provenance
    src_check = {k: {'commit': v.get('commit'), 'commit_in_repo': (git_has(v['commit']) if v.get('commit') else None),
                     'files_exist': {f: (ROOT / f.split('#')[0]).exists() for f in v['files']}}
                 for k, v in rules['sources'].items()}
    nfl_state = {'ok': False, 'detail': 'INPUTS_CHECK.json missing'}
    try:
        j = json.loads((ROOT / 'data/raw/nfl_v2/INPUTS_CHECK.json').read_text())
        age = (as_of - parse_ts(j['checked_at'])).total_seconds() / 3600
        ok = bool(j.get('coverage', {}).get('ok')) and age <= rules['nfl_props']['max_inputs_check_age_h']
        nfl_state = {'ok': ok, 'detail': f"INPUTS_CHECK coverage_ok={j.get('coverage', {}).get('ok')}, {age:.1f} h old", 'checked_at': j['checked_at']}
    except Exception as e:
        nfl_state['detail'] = f'INPUTS_CHECK unreadable: {e}'
    if args.candidates:
        files, looked = [os.path.abspath(c) for c in args.candidates], [{'pattern': c, 'note': 'explicit --candidates', 'matches': [c]} for c in args.candidates]
    else:
        files, looked = discover(args.date, venue)
    allow, excl, skipped = [], [], Counter()
    cos039_groups = {}  # CoS-039: (source_file, ticket) -> raw legs, only for ticket-shaped inputs
    per_file = []
    seen = set()
    for f in files:
        n_in = n_used = 0
        try:
            for raw, ctx in read_candidates(f, venue, rules):
                L = normalize(raw, ctx, venue)
                n_in += 1
                if not args.ignore_date_filter:
                    td = L['tip_date_from_ticker']
                    if venue == 'kalshi' and td != args.date:
                        skipped['other_date_or_no_ticker'] += 1
                        continue
                    if venue == 'dabble':
                        sd = ctx.get('slip_date') or (ctx.get('slip_id') or '')[:10]
                        tip = L['tip_ts']
                        if sd and sd != args.date and not (tip and iso(tip)[:10] == args.date):
                            skipped['other_date'] += 1
                            continue
                key = (L['leg_key'], L['ticket'] if venue == 'dabble' else None)
                if key in seen:
                    skipped['duplicate_leg_in_inputs'] += 1
                    continue
                seen.add(key)
                n_used += 1
                if venue == 'kalshi' and ctx.get('_ticket_id') and isinstance(raw, dict) and isinstance(ctx.get('_ticket'), dict):
                    cos039_groups.setdefault((L['src_file'], str(ctx['_ticket_id'])), {'legs': [], 'ticket': ctx['_ticket']})['legs'].append(raw)
                reasons, warns, cal_use, derived = evaluate(L, rules, as_of, nfl_state)
                if venue == 'kalshi' and 'EXCLUDED_SERIES_COS037' not in ((rules.get('gate_alignment') or {}).get('dropped_exclusions') or {}):
                    # CoS-039 / CoS-037: excluded series (KXNCAAMB*, men's college basketball) never reach a ticket.
                    _xv = _cos039_validator().check_excluded_series([L.get('raw') or {}])
                    if _xv:
                        reasons = list(reasons) + [{'code': 'UNMODELED', 'rule': 'EXCLUDED_SERIES_COS037',
                                                    'detail': _xv[0]['detail'] + ' (CoS-037; scripts/kalshi_order_validator.py)'}]
                if L['sport'] == 'nhl':
                    # BUG-051/052: name-keyed NHL predictions can merge two same-name skaters (VAN Elias Pettersson #40/#25).
                    # Exclude such legs as UNMODELED; if the roster-based guard cannot be evaluated, exclude every NHL leg.
                    try:
                        from scripts import nhl_name_collision as _nhlc
                    except ImportError:  # run as a script from scripts/
                        import nhl_name_collision as _nhlc
                    _nm = _nhlc.norm_name(L['player']) if L.get('player') else _nhlc.name_from_description(L.get('desc'))
                    _blk, _why = _nhlc.blocked(L['tip_date_from_ticker'] or args.date, _nm)
                    if _blk:
                        reasons = list(reasons) + [{'code': 'UNMODELED', 'rule': 'NHL_NAME_COLLISION', 'detail': _why}]
                base = {
                    'leg_key': L['leg_key'], 'venue': venue, 'ticker': L['ticker'], 'description': L['desc'],
                    'sport': L['sport'], 'market_kind': L['market_kind'], 'side': L['side'],
                    'ticket_or_slip': L['ticket'], 'source_file': L['src_file'],
                }
                if reasons:
                    codes = sorted({r['code'] for r in reasons}, key=['STALE', 'UNMODELED', 'UNCALIBRATED'].index)
                    nonstale = [c for c in codes if c != 'STALE']
                    bco, nrq = raw_p_advisory(reasons, rules)
                    base.update({'reason_codes': codes, 'primary_code': codes[0], 'blocking_after_requote': nonstale,
                                 'blocking_after_calibration_off': bco,
                                 'reasons': reasons, 'warnings': warns,
                                 'ask': L['ask'], 'model_p': L['model_p'], 'model_source': L['model_source']})
                    if nrq:
                        base['needs_requote'] = True
                    if L.get('_gate_info') is not None:
                        base['gate'] = L['_gate_info']
                    excl.append(base)
                else:
                    base.update({
                        'ask': L['ask'], 'model_p': L['model_p'], 'p_cal': L['p_cal'], 'cal_use': cal_use,
                        'cal_use_derived': derived, 'blend': L['blend'], 'market_novig_p': L['market_novig_p'],
                        'model_floor': L['model_floor'], 'model_floor_source': L['model_floor_source'],
                        'model_floor_note': None if L['model_floor'] is not None else 'ticket-level: stamp MODEL_FLOOR via env at build; not on the leg yet',
                        'eligible_floors': eligible_floors(cal_use, rules['model_floor']['tier_floors']),
                        'sources': {'model_p': L['model_source'] or 'unrecorded (no model_source/p_source on the leg)', 'projection': L['projection_source'],
                                    'p_cal': 'recorded on leg' if L['p_cal'] is not None else None,
                                    'cal_source': L['cal_source'], 'cal_applied': L['cal_applied'],
                                    'cal_use': 'recorded on leg' if (L['cal_use'] is not None and not derived) else ('Dabble cal_blend_v1 blend (calibrator live)' if derived == 'dabble_blend' else 'calibrated segment evidence' if derived == 'segment' else 'derived min(ask,p_cal)-0.02 from a calibrated p_cal' if derived else None),
                                    'file': L['src_file']},
                        'input_timestamps': {'quote': iso(L['quote_ts']), 'quote_source': L['quote_ts_source'],
                                             'book_line': iso(L['book_ts']), 'injury': iso(L['injury_ts']),
                                             'tip': iso(L['tip_ts']), 'projection': iso(L['projection_ts'])},
                        'warnings': warns,
                    })
                    if L.get('_gate_info') is not None:
                        base['gate'] = L['_gate_info']
                        base['sources']['recal_p'] = 'research/live_snipe/forward_recal.py + forward_recal_artifact.json (recomputed)'
                    allow.append(base)
        except Exception as e:
            skipped[f'file_error:{os.path.basename(f)}:{type(e).__name__}'] += 1
        if n_in == 0 and not args.candidates:
            continue
        per_file.append({'file': os.path.relpath(f, ROOT) if f.startswith(str(ROOT)) else f, 'legs_read': n_in, 'legs_used': n_used})
    # CoS-039: ticket-level >2-leg uncertified/paper-only model cap (standing order, Nov 29; Pass 172).
    cos039_ticket_checks = []
    for (src_file, tag), g in sorted(cos039_groups.items()):
        viol = ticket_paper_cap_violations(g['legs'], ticket=g['ticket'])
        cos039_ticket_checks.append({'source_file': src_file, 'ticket': tag, 'n_legs': len(g['legs']),
                                     'n_uncertified': len(_cos039_validator().uncertified_legs(g['legs'])),
                                     'paper_cap_ok': not viol, 'violations': viol})
    codes = Counter(r['primary_code'] for r in excl)
    rule_ct = Counter(r['rule'] for e in excl for r in e['reasons'])
    nonstale_ct = Counter(c for e in excl for c in (e['blocking_after_requote'] or ['(stale only: passes if requoted)']))
    out = {
        'schema': SCHEMA,
        'generated_at': iso(gen),
        'as_of': iso(as_of),
        'date': args.date,
        'wave': args.wave,
        'wave_id': f'{args.date}_{args.wave}',
        'venue': venue,
        'status': 'ok' if (allow or excl) else 'no_candidates',
        'rerun_before_fills': f"python3 scripts/leg_provenance_check.py --date {args.date} --wave {args.wave}" + (f' --venue {venue}' if args.venue else '') + (' --candidates ' + ' '.join(args.candidates) if args.candidates else ''),
        'valid_for_minutes': rules['freshness']['quote_max_age_min'],
        'rules_version': rules['version'],
        'rules_file': 'research/leg_provenance/rules.json',
        'rules_sources_verified': src_check,
        'rules_summary': {
            'nfl_props': 'ALL excluded (UNCALIBRATED) unless allow_gated_fixed' if rules['nfl_props']['exclude_all'] else 'gated only',
            'live_ingame': 'ALL excluded (UNMODELED): no live_p yet' if rules['live_ingame']['exclude_all'] else 'needs live_p',
            'segment_blocks': [b['id'] for b in rules['segment_blocks']],
            'model_floor_0.85_default': 'UNMODELED unless model_floor_source == env',
            'model_floor_unpriced_leg': "UNMODELED when model_floor_source == 'unpriced_leg' (model_floor None)",
            'calibration': ('Kalshi (rules 2026-12-30.1): calibrated = forward-recalibrated recal_p from research/live_snipe/forward_recal.py; UNCALIBRATED on gate model_p < 0.85 or < ask, recal_p < 0.85 or < ask + fee, ask outside 0.85-0.95, NCAAB total YES / NHL AST NO vetoes, NCAAF not admitted, shadow periods. Dabble: p_cal / cal_p counts only with cal_source not raw (or cal_applied true); raw p_cal, raw-derived cal_use and Dabble blend_p while cal_blend_v1 live=false are UNCALIBRATED'),
            'gate_alignment': rules.get('gate_alignment'),
            'freshness': rules['freshness'],
        },
        'nfl_inputs_state': nfl_state,
        'calibrator_state': dict(CAL_STATE),
        'inputs_looked_for': looked,
        'inputs_read': [x for x in per_file if x['legs_used']],
        'files_read_with_no_matching_legs': [x['file'] for x in per_file if not x['legs_used']],
        'skipped': dict(skipped),
        'counts': {'candidates': len(allow) + len(excl), 'allowed': len(allow), 'excluded': len(excl),
                   'excluded_by_primary_code': dict(codes), 'excluded_by_rule': dict(rule_ct),
                   'excluded_by_code_ignoring_stale': dict(nonstale_ct),
                   'blocking_after_calibration_off': {
                       'false': sum(1 for e in excl if e['blocking_after_calibration_off'] is False),
                       'true': sum(1 for e in excl if e['blocking_after_calibration_off'] is True),
                       'false_and_needs_requote': sum(1 for e in excl if e.get('needs_requote') is True),
                       'note': 'report-only; false is NOT allowed (see report_only_fields in rules.json and STATUS.md)'}},
        'allowlist': allow,
        'exclude': excl,
        'cos039_ticket_paper_cap': cos039_ticket_checks,
        'apply': ('Before any fill: a leg may be used only if its leg_key is in allowlist. Drop every leg in exclude. '
                  'A leg absent from both lists is UNMODELED (not checked): rerun the script with the pool. '
                  'This is a leg filter, never a reason to pause or skip the whole wave.'),
    }
    if out['status'] == 'no_candidates':
        out['note'] = ('No candidate legs found for this date/wave yet. Looked for the inputs listed in inputs_looked_for '
                       '(Bet Placer pools in research/live_snipe/dec09*/, Slate Planner research/slate_planner/<date>_leg_pool.csv, '
                       'Dabble slips research/dabble_tracking/slips/<date>_*.json; older pools are kept only if legs carry a '
                       f'{datetime.strptime(args.date, "%Y-%m-%d").strftime("%y%b%d").upper()} ticker). '
                       'Rerun once Bet Placer / Slate Planner / Dabble Picks writes its pool.')
    outp = Path(args.out) if args.out else OUTDIR / f'{args.date}_{args.wave}.json'
    outp.parent.mkdir(parents=True, exist_ok=True)
    tmp = outp.with_suffix('.json.tmp')
    tmp.write_text(json.dumps(out, indent=1, default=str))
    os.replace(tmp, outp)
    print(f"wrote {outp}  status={out['status']} allowed={len(allow)} excluded={len(excl)} by_code={dict(codes)}")
    return out


def selftest():
    global CAL_STATE
    rules = json.loads(RULES.read_text())
    as_of = parse_ts('2026-12-09T09:30:00-08:00')
    ctx = {'file': 'selftest', 'ts': parse_ts('2026-12-09T09:25:00-08:00'), 'mtime': as_of, 'rules': rules}
    tip = '2026-12-10T03:00:00+00:00'
    OFF = {'live': False, 'detail': 'selftest: calibrator_live() False'}
    ON = {'live': True, 'detail': 'selftest: calibrator_live() True'}
    CAL = {'cal_source': 'cal_blend_v1', 'cal_applied': True}
    nba = {'ticker': 'KXNBAPTS-26DEC09LALBOS-BOSJTATUM0-20', 'side': 'no', 'ask': .8, 'model_p': .88, 'model_source': 'model',
           'ts_quote': '2026-12-09T09:20:00-08:00', 'tip': tip}
    dab = {'player': 'Test Skater', 'league': 'nhl', 'stat': 'points', 'line': 0.5, 'side': 'less', 'model_p': .69,
           'model_src': 'data/predictions/nhl_2026-12-09.json pmf (nhl-p0-cv-selected)', 'blend_p': .68, 'market_novig_p': .70,
           'probability_label': 'cal_blend_v1 (model + Dabble no-vig; params live=false)', 'start_utc': tip}
    live_label = 'cal_blend_v1 (model + Dabble no-vig; params live=true)'
    # (name, venue, calibrator state, raw leg, expected (code, rule) or None for clean, extra check on the result)
    cases = [
        ('nfl prop', 'kalshi', OFF, {'ticker': 'KXNFLRECYDS-26DEC09NYGPHI-PHIAJBROWN-60', 'side': 'no', 'ask': 0.8, 'model_p': .9, 'p_cal': .85, 'model_source': 'model', 'tip': tip}, ('UNCALIBRATED', 'NFL_PROPS_OFF')),
        ('live leg', 'kalshi', OFF, {'ticker': 'KXNBASPREAD-26DEC09LALBOS-BOS12', 'side': 'no', 'ask': .95, 'model_source': 'live_ingame', 'game': 'LIVE_LALBOS'}, ('UNMODELED', 'LIVE_INGAME_NO_LIVE_P')),
        ('cbb over high price', 'kalshi', OFF, dict({'ticker': 'KXNCAAMBTOTAL-26DEC09DUKEUNC-140', 'side': 'yes', 'ask': .88, 'model_p': .95, 'p_cal': .92, 'model_source': 'model', 'tip': tip}, **CAL), ('UNCALIBRATED', 'NCAAB_GAME_OVER_HIGH_PRICE')),
        ('market fallback', 'kalshi', OFF, {'ticker': 'KXNHLGOAL-26DEC09BOSFLA-BOSDPASTRNAK88-1', 'side': 'no', 'ask': .9, 'model_source': 'market_fallback', 'tip': tip}, ('UNMODELED', 'NO_MODEL_P')),
        ('default 0.85 floor', 'kalshi', OFF, dict(nba, ask=.9, model_p=.93, p_cal=.9, model_floor=.85, **CAL), ('UNMODELED', 'MODEL_FLOOR_IS_DEFAULT_085')),
        ('stale quote', 'kalshi', OFF, dict(nba, ask=.9, model_p=.93, p_cal=.9, ts_quote='2026-12-09T08:00:00-08:00', **CAL), ('STALE', 'QUOTE_OLD')),
        ('good nhl leg (calibrated p_cal)', 'kalshi', OFF, dict(nba, ticker='KXNHLPTS-26DEC09BOSFLA-BOSDPASTRNAK88-2', p_cal=.84, model_floor=.8, model_floor_source='env', **CAL), None),
        ('cbb over below price block', 'kalshi', OFF, dict({'ticker': 'KXNCAAMBTOTAL-26DEC09DUKEUNC-120', 'side': 'no', 'ask': .88, 'model_p': .9, 'p_cal': .88, 'model_source': 'model', 'tip': tip}, **CAL), None),
        # --- rules 2026-12-09.2: raw p_cal is not calibration ---
        ('p_cal with cal_source raw', 'kalshi', OFF, dict(nba, p_cal=.88, cal_source='raw', cal_applied=False), ('UNCALIBRATED', 'RAW_P_CAL_NOT_CALIBRATED')),
        ('p_cal, cal_source missing, calibrator off', 'kalshi', OFF, dict(nba, p_cal=.86), ('UNCALIBRATED', 'RAW_P_CAL_NOT_CALIBRATED')),
        ('p_cal == model_p, cal_source missing, calibrator live', 'kalshi', ON, dict(nba, p_cal=.88), ('UNCALIBRATED', 'RAW_P_CAL_NOT_CALIBRATED')),
        ('p_cal != model_p, cal_source missing, calibrator live (inferred)', 'kalshi', ON, dict(nba, p_cal=.85), None),
        ('cal_applied true, cal_source non-raw', 'kalshi', OFF, dict(nba, p_cal=.85, **CAL), None, lambda L, cu: cu == 0.78 and L['cal_applied'] is True),
        ('cal_source in capture_probabilities is raw', 'kalshi', OFF, dict(nba, p_cal=.88, capture_probabilities={'cal_source': 'raw', 'cal_applied': False}), ('UNCALIBRATED', 'RAW_P_CAL_NOT_CALIBRATED')),
        ('planner cal_status UNCALIBRATED_paper_model', 'kalshi', ON, dict(nba, p_cal=.85, cal_status='UNCALIBRATED_paper_model'), ('UNCALIBRATED', 'RAW_P_CAL_NOT_CALIBRATED')),
        ('cal_use = min(ask,p_cal)-0.02 of raw p_cal', 'kalshi', OFF, dict(nba, p_cal=.88, cal_use=.78, cal_source='raw'), ('UNCALIBRATED', 'CAL_USE_FROM_RAW_P')),
        ('cal_use = ask*0.973 policy anchor, p_cal raw', 'kalshi', OFF, dict(nba, p_cal=.88, cal_use=round(.8 * 0.973, 4), cal_source='raw'), ('UNCALIBRATED', 'CAL_USE_FROM_RAW_P')),
        ('cal_use recorded, no provenance, p_cal absent', 'kalshi', OFF, dict(nba, cal_use=.8), ('UNCALIBRATED', 'CAL_USE_FROM_RAW_P')),
        ('cal_use unexplained but names its calibrator', 'kalshi', OFF, dict(nba, p_cal=.88, cal_source='raw', cal_use=.7412, cal_use_source='isotonic_nba_pts_v2'), None),
        ('cal_use anchored but on a calibrated p_cal', 'kalshi', OFF, dict(nba, p_cal=.85, cal_use=.78, **CAL), None),
        ('model_p only, nothing else', 'kalshi', OFF, dict(nba), ('UNCALIBRATED', 'NO_CAL_USE')),
        # --- Dabble blend ---
        ('dabble blend, cal_blend_v1 live=false, real model_p', 'dabble', OFF, dict(dab), ('UNCALIBRATED', 'DABBLE_BLEND_CAL_NOT_LIVE')),
        ('dabble blend, label live=false even if calibrator says live', 'dabble', ON, dict(dab), ('UNCALIBRATED', 'DABBLE_BLEND_CAL_NOT_LIVE')),
        ('dabble blend, calibrator and label live', 'dabble', ON, dict(dab, probability_label=live_label), None),
        # --- unpriced leg ---
        ('model_floor None + unpriced_leg, with model_p', 'kalshi', OFF, dict(nba, p_cal=.85, model_floor=None, model_floor_source='unpriced_leg', **CAL), ('UNMODELED', 'MODEL_FLOOR_UNPRICED_LEG')),
        ('model_floor None + unpriced_leg, no model_p', 'kalshi', OFF, {'ticker': 'KXNBAPTS-26DEC09LALBOS-BOSJTATUM0-30', 'side': 'no', 'ask': .9, 'model_floor': None, 'model_floor_source': 'unpriced_leg', 'model_source': 'market_fallback', 'tip': tip}, ('UNMODELED', 'MODEL_FLOOR_UNPRICED_LEG')),
        ('model_floor env source is fine', 'kalshi', OFF, dict(nba, p_cal=.85, model_floor=.8, model_floor_source='env', **CAL), None),
        # --- report-only blocking_after_calibration_off (6th element = expected (blocking_after_calibration_off, needs_requote)) ---
        ('flag: raw p_cal only (+ stale quote) -> false, needs_requote', 'kalshi', OFF, dict(nba, p_cal=.88, cal_source='raw', ts_quote='2026-12-09T08:00:00-08:00'), ('UNCALIBRATED', 'RAW_P_CAL_NOT_CALIBRATED'), None, (False, True)),
        ('flag: raw p_cal + NCAAB high-price Over -> true', 'kalshi', OFF, {'ticker': 'KXNCAAMBTOTAL-26DEC09DUKEUNC-140', 'side': 'yes', 'ask': .88, 'model_p': .95, 'p_cal': .92, 'cal_source': 'raw', 'model_source': 'model', 'tip': tip}, ('UNCALIBRATED', 'NCAAB_GAME_OVER_HIGH_PRICE'), None, (True, False)),
        ('flag: NFL prop with raw p_cal -> true', 'kalshi', OFF, {'ticker': 'KXNFLRECYDS-26DEC09NYGPHI-PHIAJBROWN-60', 'side': 'no', 'ask': 0.8, 'model_p': .9, 'p_cal': .85, 'cal_source': 'raw', 'model_source': 'model', 'tip': tip}, ('UNCALIBRATED', 'NFL_PROPS_OFF'), None, (True, False)),
        ('flag: stale quote only -> true', 'kalshi', OFF, dict(nba, ask=.9, model_p=.93, p_cal=.9, ts_quote='2026-12-09T08:00:00-08:00', **CAL), ('STALE', 'QUOTE_OLD'), None, (True, False)),
        ('flag: dabble blend live=false -> false', 'dabble', OFF, dict(dab), ('UNCALIBRATED', 'DABBLE_BLEND_CAL_NOT_LIVE'), None, (False, False)),
    ]
    bad = 0
    adv_checked = 0
    rules_cur = rules
    rules = json.loads(json.dumps(rules))
    rules.setdefault('gate_alignment', {})['enabled'] = False
    print('-- legacy 2026-12-09.2 cases (gate_alignment disabled; Dabble still uses these rules) --')
    for case in cases:
        name, venue, cal_state, raw, want = case[:5]
        extra = case[5] if len(case) > 5 else None
        want_flag = case[6] if len(case) > 6 else None
        CAL_STATE = dict(cal_state)
        L = normalize(raw, dict(ctx), venue)
        reasons, _, cu, dv = evaluate(L, rules, as_of, {'ok': True, 'detail': ''})
        got = {(r['code'], r['rule']) for r in reasons}
        ok = (want in got) if want else (not got)
        if ok and extra:
            ok = bool(extra(L, cu))
        bad += not ok
        print(('PASS' if ok else 'FAIL'), '[legacy]', name, sorted(got))
        if want_flag is not None:
            got_flag = raw_p_advisory(reasons, rules)
            ok3 = tuple(got_flag) == tuple(want_flag)
            bad += not ok3
            adv_checked += 1
            print(('PASS' if ok3 else 'FAIL'), '  [legacy] explicit flag', got_flag, 'want', tuple(want_flag))
        elif reasons:
            # report-only flag: expected value derived from the reasons (labels themselves are unchanged)
            raw_rules = {'RAW_P_CAL_NOT_CALIBRATED', 'CAL_USE_FROM_RAW_P', 'NO_CAL_USE', 'DABBLE_BLEND_CAL_NOT_LIVE'}
            nonstale = [rl for c, rl in got if c != 'STALE']
            want_adv = bool(nonstale) and all(rl in raw_rules for rl in nonstale)
            bco, nrq = raw_p_advisory(reasons, rules)
            ok2 = (bco is (not want_adv)) and (nrq == (want_adv and any(c == 'STALE' for c, _ in got)))
            bad += not ok2
            adv_checked += 1
            print(('PASS' if ok2 else 'FAIL'), '  [legacy] blocking_after_calibration_off', bco, 'needs_requote', nrq)
    rules = rules_cur
    n_legacy = len(cases) + adv_checked
    bad_legacy = bad
    # ---- rules 2026-12-30.1: Kalshi legs judged on the live model gate (forward recalibration) ----
    print('-- rules', rules['version'], 'gate-alignment cases --')
    tip30 = '2026-12-31T06:00:00+00:00'
    g_nba = {'ticker': 'KXNBASPREAD-26DEC30LALBOS-BOS12', 'side': 'no', 'ask': .90, 'model_p': .93, 'model_source': 'models/sport_priors/team_scores.py:nba:joint-team-scores-recovery-v1:p',
             'prob_source': 'model', 'phase': 'pregame', 'ts_quote': '2026-12-09T09:20:00-08:00', 'tip': tip30}
    g_cases = [
        ('gate: NBA spread, model_p .93, ask .90, no cal_use/p_cal -> allowed via forward recal', 'kalshi', OFF, dict(g_nba), None),
        ('gate: raw p_cal no longer blocks a leg that passes the gate', 'kalshi', OFF, dict(g_nba, p_cal=.93, cal_source='raw', cal_applied=False), None),
        ('gate: NCAAB spread allowed (EXCLUDED_SERIES_COS037 dropped)', 'kalshi', OFF, dict(g_nba, ticker='KXNCAAMBSPREAD-26DEC30DUKEUNC-DUKE6', model_p=.97, ask=.90, model_source='ncaab_capture_forecast:x:cal_gb200'), None),
        ('gate: NCAAB total NO allowed', 'kalshi', OFF, dict(g_nba, ticker='KXNCAAMBTOTAL-26DEC30DUKEUNC-150', side='no', model_p=.97, ask=.88, model_source='ncaab_capture_forecast:x:cal_gb200'), None),
        ('gate: NCAAB total YES vetoed', 'kalshi', OFF, dict(g_nba, ticker='KXNCAAMBTOTAL-26DEC30DUKEUNC-150', side='yes', model_p=.97, ask=.88), ('UNCALIBRATED', 'GATE_VETO_NCAAB_TOTAL_YES')),
        ('gate: NCAAF spread with in-house cfb model allowed', 'kalshi', OFF, dict(g_nba, ticker='KXNCAAFSPREAD-26DEC30OREWASH-ORE7', model_p=.95, ask=.88, model_source='models/sport_priors/team_scores.py:cfb:joint-team-scores-recovery-v1'), None),
        ('gate: NCAAF moneyline not admitted', 'kalshi', OFF, dict(g_nba, ticker='KXNCAAFGAME-26DEC30OREWASH-ORE', side='yes', model_p=.95, ask=.88, model_source='models/sport_priors/team_scores.py:cfb:joint-team-scores-recovery-v1'), ('UNCALIBRATED', 'NCAAF_NOT_ADMITTED')),
        ('gate: NBA 1Q spread (live period model) allowed', 'kalshi', OFF, dict(g_nba, ticker='KXNBA1QSPREAD-26DEC30LALBOS-BOS4', model_p=.93, ask=.88), None),
        ('gate: NHL 1P shadow-only period excluded', 'kalshi', OFF, dict(g_nba, ticker='KXNHL1PSPREAD-26DEC30BOSFLA-BOS2', model_p=.95, ask=.88), ('UNCALIBRATED', 'PERIOD_SHADOW_ONLY')),
        ('gate: NHL AST NO vetoed', 'kalshi', OFF, dict(g_nba, ticker='KXNHLAST-26DEC30BOSFLA-BOSDPASTRNAK88-1', side='no', model_p=.95, ask=.88), ('UNCALIBRATED', 'GATE_VETO_NHL_AST_NO')),
        ('gate: ask .97 above 0.95', 'kalshi', OFF, dict(g_nba, ask=.97, model_p=.99), ('UNCALIBRATED', 'GATE_ASK_OUTSIDE_BAND')),
        ('gate: ask .80 below 0.85', 'kalshi', OFF, dict(g_nba, ask=.80), ('UNCALIBRATED', 'GATE_ASK_OUTSIDE_BAND')),
        ('gate: model_p .86 below ask .90', 'kalshi', OFF, dict(g_nba, model_p=.86, ask=.90), ('UNCALIBRATED', 'GATE_MODEL_P_BELOW_ASK')),
        ('gate: model_p .80 below floor', 'kalshi', OFF, dict(g_nba, model_p=.80, ask=.85), ('UNCALIBRATED', 'GATE_MODEL_P_BELOW_FLOOR')),
        ('gate: NCAAB spread recal_p below floor (model_p .86 -> recal .82)', 'kalshi', OFF, dict(g_nba, ticker='KXNCAAMBSPREAD-26DEC30DUKEUNC-DUKE6', model_p=.86, ask=.85, model_source='ncaab_capture_forecast:x:cal_gb200'), ('UNCALIBRATED', 'GATE_RECAL_P_BELOW_FLOOR')),
        ('gate: recal_p below ask + fee (NHL points model_p .90 -> recal .868, ask .87)', 'kalshi', OFF, dict(g_nba, ticker='KXNHLPTS-26DEC30BOSFLA-BOSDPASTRNAK88-2', model_p=.90, ask=.87), ('UNCALIBRATED', 'GATE_RECAL_P_BELOW_ASK_PLUS_FEE')),
        ('gate: sharp-only leg (prob_source sharp, no model_p) UNMODELED', 'kalshi', OFF, dict(g_nba, model_p=None, model_source=None, prob_source='sharp'), ('UNMODELED', 'NO_MODEL_P')),
        ('gate: market price stored as model_p UNMODELED', 'kalshi', OFF, dict(g_nba, model_source='kalshi_mid'), ('UNMODELED', 'NO_MODEL_P')),
        ('gate: v2 market-anchored leg uses raw_model_p', 'kalshi', OFF, dict(g_nba, cal_source='v2:game_line_model', model_p=.99, raw_model_p=.80), ('UNCALIBRATED', 'GATE_MODEL_P_BELOW_FLOOR')),
        ('gate: pool phase=live is live_ingame -> UNMODELED', 'kalshi', OFF, dict(g_nba, phase='live'), ('UNMODELED', 'LIVE_INGAME_NO_LIVE_P')),
        ('gate: NFL prop still excluded (CoS-028)', 'kalshi', OFF, dict(g_nba, ticker='KXNFLRECYDS-26DEC30NYGPHI-PHIAJBROWN-60'), ('UNCALIBRATED', 'NFL_PROPS_OFF')),
        ('gate: stale quote still STALE', 'kalshi', OFF, dict(g_nba, ts_quote='2026-12-09T08:00:00-08:00'), ('STALE', 'QUOTE_OLD')),
        ('gate: default 0.85 model_floor still UNMODELED', 'kalshi', OFF, dict(g_nba, model_floor=.85), ('UNMODELED', 'MODEL_FLOOR_IS_DEFAULT_085')),
        ('dabble unchanged: blend live=false still UNCALIBRATED', 'dabble', OFF, dict(dab), ('UNCALIBRATED', 'DABBLE_BLEND_CAL_NOT_LIVE')),
    ]
    n_gate = 0
    for name, venue, cal_state, raw, want in g_cases:
        CAL_STATE = dict(cal_state)
        L = normalize(raw, dict(ctx), venue)
        reasons, _, cu, dv = evaluate(L, rules, as_of, {'ok': True, 'detail': ''})
        got = {(r['code'], r['rule']) for r in reasons}
        ok = (want in got) if want else (not got)
        if ok and want is None and venue == 'kalshi':
            ok = dv == 'forward_recal' and cu is not None
        bad += not ok
        n_gate += 1
        print(('PASS' if ok else 'FAIL'), name, sorted(got))
    ok = rules.get('version') == '2026-12-30.1' and gate_on(rules, 'kalshi') and not gate_on(rules, 'dabble')
    bad += not ok
    n_gate += 1
    print(('PASS' if ok else 'FAIL'), 'rules 2026-12-30.1 gate alignment on for Kalshi, off for Dabble')
    # calibrated_segments admission path (empty in rules.json; synthetic here)
    CAL_STATE = dict(OFF)
    r2 = json.loads(json.dumps(rules))
    r2['calibration_required']['calibrated_segments'] = [{'id': 'selftest_seg', 'admit': True, 'sport': 'nhl', 'venue': 'dabble'}]
    L = normalize(dict(dab), dict(ctx), 'dabble')
    reasons, warns, cu, dv = evaluate(L, r2, as_of, {'ok': True, 'detail': ''})
    ok = (not reasons) and dv == 'segment' and cu is not None
    bad += not ok
    print(('PASS' if ok else 'FAIL'), 'calibrated_segments admits a Dabble leg (synthetic rules)', [r['rule'] for r in reasons])
    ok = not rules['calibration_required']['calibrated_segments']
    bad += not ok
    print(('PASS' if ok else 'FAIL'), 'rules.json admits no segment today')
    total = len(cases) + 2 + adv_checked + n_gate
    print(f'{total - bad}/{total} passed')
    sys.exit(1 if bad else 0)


# ---------- API for placers ----------
def load_decisions(path):
    """Return (allowed_keys:set, excluded:dict leg_key -> reason codes) from a provenance file."""
    d = json.loads(Path(path).read_text())
    return {l['leg_key'] for l in d['allowlist']}, {e['leg_key']: e['reason_codes'] for e in d['exclude']}


def leg_allowed(leg_key, allowed, excluded):
    if leg_key in excluded:
        return False, excluded[leg_key]
    return (leg_key in allowed), ([] if leg_key in allowed else ['NOT_CHECKED_UNMODELED'])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--date', default=now_pt().strftime('%Y-%m-%d'))
    ap.add_argument('--wave', default='kalshi_w1')
    ap.add_argument('--venue', choices=['kalshi', 'dabble'])
    ap.add_argument('--candidates', nargs='*', help='explicit candidate files (pool/placed/slip json, jsonl, planner csv)')
    ap.add_argument('--as-of', help='ISO time for freshness checks (default now, PT)')
    ap.add_argument('--out', help='override output path (default research/leg_provenance/<date>_<wave>.json)')
    ap.add_argument('--selftest', action='store_true', help='run synthetic rule checks and exit (writes nothing)')
    ap.add_argument('--ignore-date-filter', action='store_true', help='replay older pools (do not require the slate-date ticker)')
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    run(a)


if __name__ == '__main__':
    main()
