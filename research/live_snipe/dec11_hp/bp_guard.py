"""Bet Placer Dec 11 2026 guards for dec11_hp/pp3.py + pp4.py (Step A fixes).

- gate_string(): receipt gate text built from the ACTUAL target / gate settings (no hard-coded "500x/1000x").
- spent_on_ticker(): per-combo-ticker spend from GET /portfolio/fills?ticker=<mve> plus open/resting orders.
- check_spend(): refuse if spent > 0 (no second RFQ/accept on a ticker), if spent + chosen all-in > CAP (1.10),
  or if the chosen all-in is outside the $1.00-$1.10 band.
- TickerLock: one O_EXCL lock file per combo ticker in dec11_hp/locks/ (never auto-removed, so a second
  run on the same ticker fails).
- leg_screen(): skip legs with bid/ask spread > 0.20 or raw model_p < 0.50 -> screen 'spread_or_lowp'.
- fill_ok(): pct_of_posted (all-in) >= 0.50 floor; shop_ok(): requote toward fill/fair >= 0.85; tickets with
  > 30 legs need >= 30 s of requoting and >= 2 quotes before accepting.
"""
import os, json, time
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
LOCKDIR = os.path.join(HERE, 'locks')
ALLIN_LO = 1.00
ALLIN_HI = 1.10
FILL_FLOOR = 0.50
FILL_FAIR_TARGET = 0.85
BIG_TICKET_LEGS = 30
BIG_MIN_REQUOTE_S = 30
BIG_MIN_QUOTES = 2
MAX_SPREAD = 0.20
MIN_RAW_P = 0.50


class GuardRefused(Exception):
    pass


def gate_string(target, nmax, posted_min=None, extra=''):
    env = os.environ
    parts = [f"target {int(target)}x",
             f"nmax {nmax}",
             f"ask band [{env.get('ASK_FLOOR', '0.85')},{env.get('ASK_CEIL', '0.95')})",
             'model p required (ALLOW_MKT_FALLBACK=%s)' % env.get('ALLOW_MKT_FALLBACK', '0'),
             'gap veto p>ask+0.05',
             'CBB_ONE_LINE=%s' % env.get('CBB_ONE_LINE', '1'),
             'CORR_FIRM_AVOID on',
             'rank ask asc (0.825 band first)' + (' SORTDESC' if env.get('SORTDESC') else ''),
             f'leg screen spread<={MAX_SPREAD} raw_p>={MIN_RAW_P}',
             f'fill floor pct_of_posted>={FILL_FLOOR} requote target {FILL_FAIR_TARGET}',
             f'per-ticker spend cap ${ALLIN_HI:.2f} band ${ALLIN_LO:.2f}-${ALLIN_HI:.2f}',
             'EV gate cal_joint*contracts/allin>=%s' % env.get('EV_MIN', '1.05')]
    if posted_min is not None: parts.insert(1, f'min posted {posted_min}')
    if extra: parts.append(extra)
    return ' + '.join(parts)


def spent_on_ticker(kq, P, mve):
    """(spent_dollars, detail). Fills: count*yes_price + fee_cost. Open/resting orders: remaining count*yes_price."""
    spent = 0.0; det = dict(fills=0, open_orders=0)
    s, f = kq.req('GET', P + f'/portfolio/fills?ticker={mve}&limit=200')
    if s != 200: raise GuardRefused(f'fills lookup failed status {s}')
    for z in (f.get('fills') or []):
        if z.get('market_ticker') not in (None, mve) and z.get('ticker') not in (None, mve): continue
        c = float(z.get('count_fp') or z.get('count') or 0)
        y = float(z.get('yes_price_dollars') or (float(z.get('yes_price') or 0) / 100))
        spent += c * y + float(z.get('fee_cost') or 0); det['fills'] += 1
    s, o = kq.req('GET', P + f'/portfolio/orders?ticker={mve}&limit=200')
    if s != 200: raise GuardRefused(f'orders lookup failed status {s}')
    for x in (o.get('orders') or []):
        if x.get('ticker') not in (None, mve): continue
        if str(x.get('status')) in ('resting', 'open', 'pending'):
            rem = float(x.get('remaining_count_fp') or x.get('remaining_count') or 0)
            y = float(x.get('yes_price_dollars') or (float(x.get('yes_price') or 0) / 100))
            spent += rem * y; det['open_orders'] += 1
        elif str(x.get('status')) in ('executed', 'filled') and not det['fills']:
            # executed order whose fills did not show up yet: count it as spent
            c = float(x.get('fill_count_fp') or x.get('initial_count_fp') or 0)
            y = float(x.get('yes_price_dollars') or 0)
            spent += c * y + float(x.get('taker_fees_dollars') or 0); det['open_orders'] += 1
    det['spent'] = round(spent, 6)
    return spent, det


def check_spend(kq, P, mve, chosen_allin=None, stage='rfq'):
    """Raise GuardRefused unless this ticker has no spend and (if given) the quote all-in is in band and under cap."""
    spent, det = spent_on_ticker(kq, P, mve)
    if spent > 0: raise GuardRefused(f'{stage}: ticker {mve} already has spend ${spent:.4f} ({det}); no second RFQ/accept')
    if chosen_allin is not None:
        if not (ALLIN_LO <= chosen_allin <= ALLIN_HI): raise GuardRefused(f'{stage}: all-in ${chosen_allin:.4f} outside ${ALLIN_LO}-${ALLIN_HI}')
        if spent + chosen_allin > ALLIN_HI: raise GuardRefused(f'{stage}: spent ${spent:.4f} + all-in ${chosen_allin:.4f} > ${ALLIN_HI}')
    return dict(det, stage=stage, ts_utc=datetime.now(timezone.utc).isoformat())


class TickerLock:
    """One lock file per combo ticker. Created with O_EXCL; NOT removed on exit (a placed ticker stays locked)."""
    def __init__(self, mve, lockdir=None):
        self.mve = mve; self.dir = lockdir or LOCKDIR; os.makedirs(self.dir, exist_ok=True)
        self.path = os.path.join(self.dir, mve.replace('/', '_') + '.lock')

    def acquire(self, info=''):
        try:
            fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            raise GuardRefused(f'lock exists for {self.mve}: {self.path}')
        os.write(fd, json.dumps(dict(pid=os.getpid(), ts=datetime.now(timezone.utc).isoformat(), info=info)).encode()); os.close(fd)
        return self.path

    def release_unplaced(self):
        """Only for runs that created no order (RFQ deleted, nothing accepted)."""
        try: os.remove(self.path)
        except FileNotFoundError: pass


def leg_screen(l):
    """'spread_or_lowp' if bid/ask spread > 0.20 or raw model p < 0.50 (or missing), else ''."""
    try:
        a = float(l.get('ask')); b = l.get('bid')
        if b is not None and a - float(b) > MAX_SPREAD + 1e-9: return 'spread_or_lowp'
        p = l.get('p_raw') if l.get('p_raw') is not None else l.get('pre')
        if p is None or float(p) < MIN_RAW_P: return 'spread_or_lowp'
    except Exception:
        return 'spread_or_lowp'
    return ''


def fill_ok(pct_allin):
    return pct_allin is not None and pct_allin >= FILL_FLOOR


def shop_ok(n_legs, elapsed_s, n_quotes, best_pct, wait_s):
    """True when we may stop requoting: target fill/fair reached (and big-ticket minimums met) or the wait ran out."""
    big = n_legs > BIG_TICKET_LEGS
    mins = (not big) or (elapsed_s >= BIG_MIN_REQUOTE_S and n_quotes >= BIG_MIN_QUOTES)
    if not mins: return False
    return (best_pct is not None and best_pct >= FILL_FAIR_TARGET) or elapsed_s >= wait_s


def big_ticket_ready(n_legs, elapsed_s, n_quotes):
    return n_legs <= BIG_TICKET_LEGS or (elapsed_s >= BIG_MIN_REQUOTE_S and n_quotes >= BIG_MIN_QUOTES)
