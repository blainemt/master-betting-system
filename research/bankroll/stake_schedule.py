"""Blaine's stake-scaling rule (Dec 30 2026 8:31 PM PT).
From 2026-12-31 PT: $5 per ticket, then $10, $25, $50, $100 after every 3 qualifying 250x+ wins.
Previous rule (Dec 29 2026 8:32 PM PT), still used before 2026-12-31:
$2.50 until the first win, then $5 for the next 3 wins, $10 for 3 more, $25 for 3 more,
then $50, $100 ... (every 3 wins). Only winning tickets paying 250x+ count. Wins counted from real Kalshi tickets placed on/after 2026-12-29.
Prints the current per-ticket stake in dollars."""
import json, math, subprocess, sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

STEPS = [2.50, 5.0, 10.0, 25.0, 50.0, 100.0]
NEW_STEPS = [5.0, 10.0, 25.0, 50.0, 100.0]
NEW_STAKE_START = '2026-12-31'
FALLBACK_STAKE = 2.50
START = '2026-12-29'
PT = ZoneInfo('America/Los_Angeles')
ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PATH = ROOT / 'data' / 'real_kalshi_combos.jsonl'
FILLS = ('combo_fill', 'accept_fill', 'accept_fill_reconstructed', 'combo_placed')
IGNORED = ('leg_grades', 'leg_grades_update', 'missed_legs_final_regrade', 'close', 'ev_correction')

def _num(v):
    try:
        if v is None or isinstance(v, bool): return None
        x = float(v)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None

def _first(d, keys):
    for k in keys:
        if d.get(k) not in (None, ''):
            return d[k]
    return None

def _day(v):
    if v is None or v == '': return None
    s = str(v)
    if len(s) > 10:
        try:
            dt = datetime.fromisoformat(s.replace('Z', '+00:00'))
            if dt.tzinfo is not None:
                dt = dt.astimezone(PT)
            return dt.date().isoformat()
        except ValueError:
            pass
    return s[:10]

def _placed(d):
    return _day(_first(d, ('placed_at', 'ts_pt', 'created_at', 'ts', 'date')))

def _ticker(d):
    return d.get('market_ticker') or d.get('ticker')

def _paper(d):
    return d.get('live') is False or d.get('placed') is False or str(d.get('mode') or '').lower() in ('paper', 'dry_run', 'dry-run')

_FIELDS = (
    'event','row_type','ref_id','tag','ticket','ticket_id','label','ticker','market_ticker',
    'order_id','slate_date','result','status','outcome','side','won','payout','revenue',
    'stake','cost','corrects_ref_id','supersedes_ref_id','ts_pt','placed_at','created_at',
    'ts','date','live','mode','placed')

def wins(path=None):
    rows = []
    with open(path if path is not None else DEFAULT_PATH) as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                rows.append({})
                continue
            rows.append({k: d[k] for k in _FIELDS if k in d} if isinstance(d, dict) else {})

    by_order, by_ticker = {}, {}
    for i, d in enumerate(rows):
        if d.get('event') in FILLS and not _paper(d):
            if d.get('order_id'):
                by_order[str(d['order_id'])] = i
            if _ticker(d):
                by_ticker.setdefault(str(_ticker(d)), []).append(i)

    outcomes = {}
    for i, d in enumerate(rows):
        ev = d.get('event')
        if ev in IGNORED or d.get('row_type') in IGNORED or _paper(d):
            continue
        if ev in FILLS and not any(k in d for k in ('result', 'status', 'outcome')):
            continue

        fill = None
        fill_i = None
        if d.get('order_id') and str(d['order_id']) in by_order:
            fill_i = by_order[str(d['order_id'])]
        elif _ticker(d) and str(_ticker(d)) in by_ticker and ev not in FILLS:
            fill_i = by_ticker[str(_ticker(d))][0]
        if fill_i is not None:
            fill = rows[fill_i]

        st = str(d.get('result') or d.get('status') or d.get('outcome') or '').lower()
        if isinstance(d.get('won'), bool):
            won = d['won']
        elif st in ('yes', 'no') and str(d.get('side') or '').lower() in ('yes', 'no'):
            won = st == str(d['side']).lower()
        else:
            won = st in ('won', 'win', 'yes', 'settled_won')

        key = None
        if fill is not None:
            key = ('fill', fill_i)
        elif d.get('order_id'):
            key = ('order', str(d['order_id']))
        elif d.get('ref_id') and ev == 'settlement':
            key = ('ref', str(d['ref_id']))
        else:
            key = ('row', i)
        corr = d.get('supersedes_ref_id') or (d.get('corrects_ref_id') if ev in ('settlement', 'correction') else None)
        if corr:
            for j, prev in enumerate(rows[:i]):
                if prev.get('ref_id') == corr:
                    for k in list(outcomes):
                        if outcomes[k][0] == j:
                            key = k
                            break
                    break

        if ev == 'correction' or ev == 'fill_reconciliation':
            continue
        if ev not in ('settlement',) and not won and ev not in FILLS:
            # Unrelated rows do not reverse an earlier settlement.
            if st not in ('lost', 'loss', 'no', 'yes', 'void', 'voided'):
                continue

        day = _placed(fill) if fill is not None else _placed(d)
        if day is None and fill is not None:
            day = _day(fill.get('slate_date'))
        if day is None and fill is None:
            day = _day(d.get('placed_at')) or _day(d.get('slate_date'))
        if day is None:
            lab = str(d.get('label') or '')
            # Legacy standalone rows without timestamps.
            eligible = lab == 'D29' or lab.startswith(('D29_', 'D30_', 'D31_'))
        else:
            eligible = day >= START

        src = d
        stake_ = _num(_first(src, ('stake', 'cost')))
        if (stake_ is None or stake_ <= 0) and fill is not None:
            stake_ = _num(_first(fill, ('stake', 'cost')))
        pay = _num(d.get('payout'))
        if pay is None:
            pay = _num(d.get('revenue'))
        qualifies = bool(eligible and won and stake_ and stake_ > 0 and pay is not None and pay / stake_ >= 250)
        outcomes[key] = (i, qualifies)
    return sum(1 for _, q in outcomes.values() if q)

def _today(now=None):
    now = now or datetime.now(PT)
    if now.tzinfo is not None:
        now = now.astimezone(PT)
    return now.date().isoformat()

def stake(w, now=None):
    if _today(now) >= NEW_STAKE_START:
        return NEW_STEPS[min(max(int(w), 0) // 3, len(NEW_STEPS) - 1)]
    if w < 1: return STEPS[0]
    i = 1 + (w - 1) // 3
    return STEPS[min(i, len(STEPS) - 1)]

def fallback_stake(now=None):
    return stake(0, now)

_cache = {}

def default_stake():
    """Current scheduled dollars per ticket; the date's base stake if the schedule cannot be read."""
    try:
        st = DEFAULT_PATH.stat()
        key = (str(DEFAULT_PATH), st.st_ino, st.st_size, st.st_mtime_ns, _today())
        if _cache.get('key') == key:
            return _cache['value']
        p = subprocess.run([sys.executable, str(Path(__file__).resolve())],
                           capture_output=True, text=True, timeout=15, check=True)
        v = float(json.loads(p.stdout.strip().splitlines()[-1])['stake_per_ticket'])
        if not math.isfinite(v) or v <= 0:
            raise ValueError('invalid stake')
        _cache.update(key=key, value=v)
        return v
    except Exception as exc:
        fb = fallback_stake()
        print('stake schedule unavailable (%s); using $%.2f per ticket' % (type(exc).__name__, fb), file=sys.stderr)
        return fb

if __name__ == '__main__':
    w = wins(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_PATH)
    print(json.dumps({'wins_since_dec29': w, 'stake_per_ticket': stake(w)}))
