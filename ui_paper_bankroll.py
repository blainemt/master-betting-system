"""Read-only PAPER experiment page; no feeds or order clients."""
from html import escape
import sqlite3
from paper_bankroll import simulate, decimal_price, number


def saved_tickets(a):
    tickets, unavailable = [], 0
    try:
        with a.db() as c:
            rows = c.execute("SELECT * FROM pick_log WHERE flags LIKE '%paper:%' ORDER BY shown_at, id LIMIT 500").fetchall()
        for row in rows:
            row = dict(row)
            try:
                t = dict(american=row.get('venue_price'), label=str(row.get('player') or row.get('id')),
                         hit={'win': True, 'loss': False}.get(row.get('result')))
                decimal_price(t)
                p = row.get('model_prob')
                if p is not None and 0 <= number(p) <= 1:
                    t['joint_prob'] = number(p)
                t['line_clv'] = row.get('line_clv')
                t['prob_clv'] = row.get('prob_clv')
                tickets.append(t)
                unavailable += t['hit'] is None
            except (ValueError, TypeError, KeyError):
                unavailable += 1
    except sqlite3.Error:
        pass
    return tickets, unavailable


def render(a, qs=None):
    qs = qs or {}
    def get(k, default):
        return qs.get(k, [str(default)])[0]
    body = '<h1>PAPER bankroll experiments</h1><p>Default $100 is a hypothetical PAPER balance, never a personal bankroll or real stake. No orders or odds requests.</p>'
    body += '<form method=get action=/bankroll><section class=card>'
    for key, label, default, step in [('start', 'Start PAPER $', 100, 'any'), ('fraction', 'Active bankroll stake fraction', .05, 'any'), ('n', 'Tickets (synthetic)', 100, 1), ('paths', 'Paths', 1000, 1), ('reinvest', 'Partial reinvestment fraction', .5, 'any'), ('prob', 'Demo joint probability', .5, 'any'), ('decimal', 'Demo decimal payout (includes stake)', 2, 'any'), ('floor', 'Active bankroll ruin floor $', 1, 'any'), ('target', 'Target total wealth multiple', 2, 'any')]:
        body += f'<label>{label} <input type=number name="{key}" value="{escape(get(key, default), quote=True)}" step="{step}" required></label> '
    for key, options in [('mode', [('demo', 'SYNTHETIC demo'), ('saved', 'Saved settled paper replay'), ('forecast', 'SYNTHETIC saved pick probabilities')]), ('strategy', [('all', 'Compare all'), ('banking', 'Banking'), ('partial', 'Partial reinvestment'), ('full', 'Full reinvestment')])]:
        body += f'<label>{key} <select name={key}>' + ''.join(f'<option value={v}{" selected" if get(key, options[0][0]) == v else ""}>{label}</option>' for v, label in options) + '</select></label> '
    body += '<button>Simulate PAPER paths</button></section></form>'
    tickets, unavailable = saved_tickets(a)
    body += f'<p>Saved priced paper picks: {len(tickets)}. Missing outcomes or prices excluded/unavailable: {unavailable}. Individual picks are one-leg tickets; no joint probability is inferred from leg marginals.</p>'
    if not tickets:
        body += '<p>No usable saved paper tickets. SYNTHETIC demo is available; no historical wins are assumed.</p>'
    body += '<p>Stake rule: fixed fraction of active bankroll per ticket. Banking locks away all net winnings; partial reinvests r; full reinvests all. Losses reduce active funds. Banked funds cannot fund stakes. Ruin stops play at the active floor. Drawdowns and targets use active + banked funds. Synthetic tickets are independent Bernoulli trials; cross-ticket dependence is unmodeled. Replay preserves saved display order, uses hypothetical stakes, and has one deterministic path.</p>'
    try:
        mode = get('mode', 'demo')
        if mode not in ('demo', 'saved', 'forecast'):
            raise ValueError('Unknown source')
        n = int(get('n', 100))
        if not 1 <= n <= 500:
            raise ValueError('Tickets must be 1–500')
        if mode == 'demo':
            source = [dict(joint_prob=number(get('prob', .5)), decimal_payout=number(get('decimal', 2)))] * n
        elif mode == 'forecast':
            source = [t for t in tickets if 'joint_prob' in t][:n]
        else:
            source = tickets
        body += '<h2>' + ('Saved PAPER replay' if mode == 'saved' else 'SYNTHETIC path distribution') + '</h2>'
        body += '<div class=tw><table class=tbl><tr><th>Strategy</th><th>Ending total p5 / p50 / p95</th><th>Max drawdown p5 / p50 / p95</th><th>Median active / banked</th><th>Ruin</th><th>Target reached</th><th>Median tickets to target (among reached)</th></tr>'
        charts = ''
        strategy = get('strategy', 'all')
        for s in (['banking', 'partial', 'full'] if strategy == 'all' else [strategy]):
            result = simulate(source, start=number(get('start', 100)), fraction=number(get('fraction', .05)), strategy=s, reinvest=number(get('reinvest', .5)), paths=int(get('paths', 1000)), synthetic=mode != 'saved', floor=number(get('floor', 1)), target_multiple=number(get('target', 2)))
            for key, title in [('ending_samples', 'Ending total PAPER $'), ('drawdown_samples', 'Max drawdown fraction')]:
                samples = result[key]
                lo, hi = min(samples), max(samples)
                bins = [0] * 8
                for value in samples:
                    bins[min(7, int((value - lo) / (hi - lo) * 8)) if hi > lo else 0] += 1
                charts += f'<section class=card><h3>{escape(s)} · {title}</h3>'
                for i, count in enumerate(bins):
                    left = lo + (hi - lo) * i / 8
                    right = lo + (hi - lo) * (i + 1) / 8
                    charts += f'<div>{left:.2f}–{right:.2f} <meter min="0" max="{len(samples)}" value="{count}">{count}</meter> {count} paths</div>'
                charts += '</section>'
            money = ' / '.join(f'${v:,.2f}' for v in result['ending'].values())
            dd = ' / '.join(f'{v:.1%}' for v in result['drawdown'].values())
            body += f'<tr><td>{escape(s)}</td><td>{money}</td><td>{dd}</td><td>${result["active"]["p50"]:.2f} / ${result["banked"]["p50"]:.2f}</td><td>{result["ruin_probability"]:.1%}</td><td>{result["target_probability"]:.1%}</td><td>{result["median_time_to_target"] or "Unavailable"}</td></tr>'
        body += f'</table></div><p>{result["paths"]} paths · {result["tickets"]} tickets · {result["excluded"]} missing outcomes excluded · fixed seed 17. Percentiles describe this experiment, not validated forecasts.</p>'
        body += charts
    except (ValueError, TypeError, KeyError, OverflowError) as ex:
        body += '<p>Simulation unavailable: ' + escape(str(ex)) + '</p>'
    if not any(t.get('line_clv') is not None or t.get('prob_clv') is not None for t in tickets):
        body += '<p>CLV unavailable: no closing-line or closing-probability values saved for these priced paper picks. Missing CLV is not zero.</p>'
    def clv_text(t):
        return ' · Line CLV: ' + escape(str(t['line_clv'])) if t.get('line_clv') is not None else ' · Line CLV: unavailable'
    def prob_text(t):
        return ' · Probability CLV: ' + escape(str(t['prob_clv'])) if t.get('prob_clv') is not None else ' · Probability CLV: unavailable'
    if tickets:
        body += '<details><summary>Saved paper examples</summary><ul>' + ''.join('<li>' + escape(t['label']) + ' · ' + ('win' if t['hit'] is True else 'loss' if t['hit'] is False else 'outcome unavailable') + clv_text(t) + prob_text(t) + '</li>' for t in tickets[:10]) + '</ul></details>'
    return a.page('PAPER Bankroll', body, 'bankroll')
