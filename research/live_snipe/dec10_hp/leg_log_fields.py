"""Logging-only per-leg receipt fields for the Dec 8 wave placers (pp3.py / pp4.py).

Adds, per leg, the field names the main placer (place2.py) writes:
  side_ask      ask of the bought side (pool 'ask' is the side ask: fwpool/livepool read {side}_ask_dollars)
  side_bid      bid of the bought side (pool 'bid')
  bid_at_place  YES bid (legacy main-placer meaning): side bid for YES legs, 1 - side ask for NO legs
  model_p       model probability used for the leg (pool 'pre' when src starts with 'model'), else None.
                For CBB this is the calibrated/anchored p_cal, not raw (Bugs BUG-026)
  model_p_raw   raw model p (CBB: cbbpool model_p; NBA/NHL rerun: same as model_p), else None
  model_p_kind  'cbb_p_cal' / 'raw' / None: what model_p holds
  p_cal         calibrated model p (CBB pool 'pre' is cbbpool p_cal; NBA/NHL rerun pmf p is uncalibrated -> None)
  model_floor   ticket construction floor (MODEL_FLOOR env) on model-priced legs; None if unset or the leg
                has no model p (market_fallback/live_ingame); ask_floor logged separately
  model_source  source label: model / model_rerun_* / market_fallback / live_ingame (same value as p_source)
  live_state_reason  score/clock + cushion text for live_ingame legs, else None
Nothing here selects, prices, gates or changes thresholds.
"""
import os, re, json
_HERE_CAL = os.path.dirname(os.path.abspath(__file__))

def _yes_bid(side, side_ask, side_bid):
    if side == 'yes':
        return side_bid
    return None if side_ask is None else round(1 - float(side_ask), 4)

def live_reason(c):
    if c.get('src') != 'live_ingame':
        return None
    m = re.search(r'\[(.*)\]\s*$', str(c.get('sub') or ''))
    return m.group(1) if m else (c.get('sub') or None)

def ticket_model_floor():
    # Model construction floor: only from MODEL_FLOOR env, else None (exp157 scorer reads this as model floor).
    v = os.environ.get('MODEL_FLOOR')
    try:
        return float(v) if v not in (None, '') else None
    except ValueError:
        return None

def model_floor_source():
    return 'env' if ticket_model_floor() is not None else 'none'

def realized_ticket_floor(legs):
    """(floor, source): MODEL_FLOOR env if set ('env'), else min(model_p) over model-priced legs ('realized_min'),
    else (None, 'none'). Bugs BUG-034 (logging only): DEC10B and the GB tickets logged model_floor None whenever MODEL_FLOOR was unset."""
    f = ticket_model_floor()
    if f is not None:
        return f, 'env'
    ps = []
    for l in legs or []:
        v = l.get('model_p')
        if v is None and str(l.get('model_source') or l.get('p_source') or '').startswith('model'):
            v = l.get('p')
        if v is not None:
            try: ps.append(float(v))
            except (TypeError, ValueError): pass
    return (min(ps), 'realized_min') if ps else (None, 'none')

def finalize_ticket_floor(rec):
    """Fill rec['model_floor'] / rec['model_floor_source'] (and model-priced legs' model_floor) when unset. Never raises,
    never changes selection or an existing non-None floor. Call right before the receipt / jsonl row is written."""
    try:
        if rec.get('model_floor') is None:
            f, s = realized_ticket_floor(rec.get('legs'))
            rec['model_floor'], rec['model_floor_source'] = f, s
        else:
            rec.setdefault('model_floor_source', 'env')
        if rec.get('model_floor') is not None:
            for l in rec.get('legs') or []:
                if l.get('model_floor') is None and l.get('model_floor_source') != 'unpriced_leg':
                    l['model_floor'], l['model_floor_source'] = rec['model_floor'], rec['model_floor_source']
        if rec.get('model_floor') is None and any((l.get('model_p') is not None) for l in rec.get('legs') or []):
            rec['receipt_problems'] = 'model_floor is None'
    except Exception:
        pass
    return rec

def ask_floor():
    # Standing hard per-leg ask floor (Grok Bot, Dec 8 7:13 PM PT); override via ASK_FLOOR env.
    v = os.environ.get('ASK_FLOOR')
    try:
        return float(v) if v not in (None, '') else 0.85
    except ValueError:
        return 0.85

def ask_ceil():
    # Dec 9 2026 (Grok Bot): per-leg ask ceiling, legs with ask >= ASK_CEIL excluded from building pools (env ASK_CEIL, default 0.95).
    try:
        import guards
        return guards.ask_ceil()
    except Exception:
        v = os.environ.get('ASK_CEIL')
        try:
            return float(v) if v not in (None, '') else 0.95
        except ValueError:
            return 0.95

def leg_fields(c):
    src = str(c.get('src') or '')
    pre = c.get('pre')
    is_model = src.startswith('model')
    cbb_model = is_model and c.get('lg') == 'cbb'
    return dict(
        side_ask=c.get('ask'),
        side_bid=c.get('bid'),
        bid_at_place=_yes_bid(c.get('side'), c.get('ask'), c.get('bid')),
        model_p=pre if is_model else None,
        p_cal=pre if cbb_model else None,
        # Bugs Dec 9: a leg no model priced (market_fallback / live_ingame) carries no model floor.
        model_floor=ticket_model_floor() if is_model else None,
        model_floor_source=model_floor_source() if is_model else 'unpriced_leg',
        ask_floor=ask_floor(),
        ask_ceil=ask_ceil(),
        model_source=c.get('src'),
        live_state_reason=live_reason(c),
        # Bugs BUG-026 (logging only): model_p on a CBB model leg is the calibrated (and maybe market-anchored) p_cal,
        # not the raw model p. model_p_raw keeps the raw p; model_p_kind says which one model_p holds.
        model_p_raw=(c.get('p_raw') if cbb_model else (pre if is_model else None)),
        model_p_kind=('cbb_p_cal' if cbb_model else ('raw' if is_model else None)),
        **_merge_cal(c),
        **cbb_anchor_fields(c),
    )


def cbb_anchor_fields(c):
    """Bugs BUG-013 (Dec 9 2026, logging only): fwpool (6581f1650) now market-anchors cbbpool p_cal in memory, so a CBB
    model leg's 'pre' can be the anchored p while cal_source still says 'cbb_reliability_regular'. Log the unanchored
    reliability p from cbbpool.json on disk and whether the logged p is below it (anchor lowered it). None when unknown."""
    if not (str(c.get('src') or '').startswith('model') and c.get('lg') == 'cbb'):
        return dict(p_cal_preanchor=None, cal_mkt_anchored=None)
    pre = _num(c.get('pre')); base = _num(c.get('p_cal_preanchor'))
    if base is None:
        for k, r in _cal_index().get((c.get('t'), c.get('side')), []):
            if k == 'cbb':
                base = _num(r.get('p_cal_preanchor')) or _num(r.get('p_cal')); break
    if pre is None or base is None:
        return dict(p_cal_preanchor=base, cal_mkt_anchored=None)
    return dict(p_cal_preanchor=base, cal_mkt_anchored=bool(pre < base - 1e-9))


def cal_label(c):
    """Bugs BUG-010 (Dec 9 2026): every logged leg carries cal_p + cal_source + cal_applied (logging only).
    cal_p      = p_cal when a calibrated value exists (CBB pool 'pre' = cbbpool reliability p_cal);
                 else the raw model p (NBA/NHL rerun pmf, uncalibrated) with cal_source='raw';
                 None with cal_source='none' when no model priced the leg (market_fallback / live_ingame):
                 the ask is a price, not a model probability, so it is never copied into cal_p.
    cal_applied: True only when cal_p is a calibrated value."""
    src = str(c.get('src') or '')
    pre = c.get('pre')
    is_model = src.startswith('model')
    if is_model and c.get('lg') == 'cbb' and pre is not None:
        return dict(cal_p=pre, cal_source='cbb_reliability_regular', cal_applied=True)
    if is_model and pre is not None:
        return dict(cal_p=pre, cal_source='raw', cal_applied=False)
    return dict(cal_p=None, cal_source='none', cal_applied=False)

# ---- Dec 9 2026 (Bet Placer, Grok Bot decision; exp157 v2.2 reads cal_of = cal_use, else cal_p) ----
# Every logged leg gets cal_use + cal_p + cal_source. Calibrated sources only:
#   cal_use  = leg/pool 'cal_use' when it is a calibrated value (NBA/NHL pool: YES side = engine cal_prob blend; NO side pool
#              cal_use is the raw model p, so not used), or CBB build5 cal_use = min(ask, p_cal_regular) - haircut
#   p_cal    = CBB reliability p_cal (cbbpool), or market-anchored p (p_mkt_anchor / anchored)
# If none exists: cal_use=None and cal_source='none'. Logging only; no gate reads these.
_CAL_IDX = {}

def _cal_index():
    if 'idx' in _CAL_IDX: return _CAL_IDX['idx']
    idx = {}
    try:
        for l in json.load(open(os.path.join(_HERE_CAL, 'pool.json'))).get('legs') or []:
            idx.setdefault((l.get('t'), l.get('side')), []).append(('pool', l))
    except Exception: pass
    try:
        for l in json.load(open(os.path.join(_HERE_CAL, 'cbbpool.json'))):
            idx.setdefault((l.get('t'), l.get('bet_side')), []).append(('cbb', l))
    except Exception: pass
    _CAL_IDX['idx'] = idx
    return idx

def _num(v):
    try:
        return float(v) if v is not None and v != '' else None
    except (TypeError, ValueError):
        return None

def calibrated_fields(c, leg=None):
    """Return dict(cal_use, cal_p, cal_source) for a pool/selected leg `c` (and optionally the receipt leg dict).
    cal_source: existing cal_source passed through if present (e.g. Bugs BUG-010), else 'cal_use' / 'p_cal' / 'anchored' / 'none'."""
    out = dict(cal_use=None, cal_p=None, cal_source=None)
    try:
        src = str(c.get('src') or c.get('p_source') or '')
        lg = str(c.get('lg') or c.get('sport') or '').lower()
        side = str(c.get('side') or '').lower()
        t = c.get('t') or c.get('ticker')
        cands = [c] + ([leg] if isinstance(leg, dict) else [])
        idx = _cal_index().get((t, c.get('side')), [])
        pool_rows = [r for k, r in idx if k == 'pool']; cbb_rows = [r for k, r in idx if k == 'cbb']
        cu = None; cp = None; anchored = None
        for r in cands + cbb_rows:
            if anchored is None: anchored = _num(r.get('p_mkt_anchor'))
        if lg == 'cbb' or str(t or '').startswith('KXNCAAMB'):
            for r in cands + cbb_rows:
                if cp is None: cp = _num(r.get('p_cal'))
            if cp is None and src.startswith('model'):
                cp = _num(c.get('pre'))   # fw pool: CBB model 'pre' is cbbpool reliability p_cal
            for r in cands:
                # build5 CBB legs carry cal_use = min(ask, p_cal_regular) - haircut and shrink_cell 'cbb_reliability_regular'
                if cu is None and r.get('shrink_cell') == 'cbb_reliability_regular': cu = _num(r.get('cal_use'))
        else:
            if side == 'yes':
                for r in cands + pool_rows:
                    if cu is None: cu = _num(r.get('cal_use'))
        if cu is not None: out['cal_use'] = cu; out['cal_source'] = 'cal_use'
        if cp is not None: out['cal_p'] = cp; out['cal_source'] = out['cal_source'] or 'p_cal'
        if anchored is not None and out['cal_source'] is None:
            out['cal_p'] = anchored; out['cal_source'] = 'anchored'
        existing = None
        for r in cands:
            if r.get('cal_source') is not None: existing = r.get('cal_source'); break
        if existing is not None and out['cal_source'] is None:
            out['cal_source'] = existing   # pass through upstream label (e.g. 'raw') when no calibrated value exists
        if out['cal_source'] is None: out['cal_source'] = 'none'
    except Exception:
        out = dict(cal_use=None, cal_p=None, cal_source='none')
    return out

def _merge_cal(c):
    """Bugs cal_label (cal_p/cal_source/cal_applied) + cal_use. Adds cal_use (calibrated policy value or None).
    cal_p: filled with a calibrated p_cal/anchored value only if Bugs left it None; an existing Bugs value is never changed.
    cal_source: if a calibrated value is logged, 'cal_use'/'p_cal'/'anchored'; otherwise Bugs' label is passed through ('raw'/'none')."""
    b = cal_label(c)
    # Strategy Lab Dec 9: a leg no model priced must never look calibrated (pool cal_use can leak onto market_fallback YES legs).
    _src = str(c.get('src') or c.get('p_source') or '')
    if not _src.startswith('model'):
        # Bugs BUG-014: label must be 'none' (exp157 v2.3 UNCAL_SOURCES = raw/none); any other label makes the ticket
        # unscoreable (missing_cal_or_ask). The source itself is already logged in model_source.
        return dict(cal_p=None, cal_source='none', cal_applied=False, cal_use=None)
    k = calibrated_fields(c)
    out = dict(b)
    out['cal_use'] = k['cal_use']
    if out.get('cal_p') is None and k['cal_p'] is not None:
        out['cal_p'] = k['cal_p']
    if k['cal_use'] is not None:
        out['cal_source'] = 'cal_use'
    elif k['cal_p'] is not None and out.get('cal_source') in (None, 'none', 'raw'):
        out['cal_source'] = k['cal_source']
    elif out.get('cal_source') is None:
        out['cal_source'] = 'none'
    return out

def script_name(path):
    # BUG-024 (Bugs, Dec 9 2026): was hardcoded to research/live_snipe/dec08_hp/, so dec09_hp receipts named the wrong (older) script.
    p = os.path.abspath(path)
    root = '/workspace/master-betting/'
    if p.startswith(root):
        return p[len(root):]
    return 'research/live_snipe/' + os.path.basename(os.path.dirname(p)) + '/' + os.path.basename(p)
