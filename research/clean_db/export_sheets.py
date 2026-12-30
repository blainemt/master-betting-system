#!/usr/bin/env python3
"""Export the phone-view workbook (xlsx + per-tab json chunks) from betting_clean.db."""
import json, os, re, sqlite3, sys, datetime as dt
from zoneinfo import ZoneInfo
import xlsxwriter

DBP = sys.argv[1] if len(sys.argv) > 1 else '/var/tmp/clean_db/betting_clean.db'
OUT = sys.argv[2] if len(sys.argv) > 2 else '/var/tmp/clean_db/sheets'
os.makedirs(OUT, exist_ok=True)
db = sqlite3.connect('file:%s?mode=ro' % DBP, uri=True)
PT = ZoneInfo('America/Los_Angeles')
built = db.execute("select value from build_info where key='built_at_pt'").fetchone()[0]

def pt(u):
    if not u:
        return ''
    return dt.datetime.strptime(u, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=dt.timezone.utc).astimezone(PT).strftime('%Y-%m-%d %H:%M')

def rows(sql, *a):
    cur = db.execute(sql, a)
    return [d[0] for d in cur.description], [['' if v is None else v for v in r] for r in cur]

MK = "replace(replace(%s,'player_',''),'_',' ')"

def legdesc(label, player, market, ticker):
    if label:
        return label[:90] + (' (protected)' if market.endswith('_protected') else '')
    if ticker:
        p = ticker.split('-')
        return '%s: %s' % (market.replace('kalshi_', '').replace('_', ' '), ' '.join(p[2:]))
    return market

tabs = []
# Summary
h, r = rows("""select upper(sport) Sport, case venue when 'kalshi' then 'Kalshi' else 'Dabble' end Venue, count(*) Bets,
 sum(result='won') Won, sum(result='lost') Lost, sum(result='cashed_out') "Cashed out", sum(result='open') Open,
 round(sum(case when count_in_pnl then stake_usd end),2) "Staked $", round(sum(case when count_in_pnl then pnl_usd end),2) "P&L $",
 round(sum(case when count_in_pnl then pnl_usd end)/sum(case when count_in_pnl then stake_usd end),4) ROI
 from bets group by sport, venue order by "P&L $" is null, "P&L $" """)
tot = db.execute("""select 'ALL', '', count(*), sum(result='won'), sum(result='lost'), sum(result='cashed_out'), sum(result='open'),
 round(sum(case when count_in_pnl then stake_usd end),2), round(sum(case when count_in_pnl then pnl_usd end),2),
 round(sum(case when count_in_pnl then pnl_usd end)/sum(case when count_in_pnl then stake_usd end),4) from bets""").fetchone()
notes = [['Updated %s PT' % built],
 ['Staked $ and P&L $ count only settled bets with a recorded dollar result. P&L is after fees.'],
 ['MULTI = one parlay with legs from more than one sport. Its dollars are not split across sports.'],
 ['Won includes only tickets that paid in full; most profit came from cash-outs.'],
 ['On the Legs tab, Pick describes the YES outcome. NO means you bet against it.'],
 ['Dabble slips without a recorded dollar result are counted as bets but left out of Staked $ and P&L $.'],
 ['Fill vs fair = the payout multiple you got divided by the multiple implied by the leg prices (1.00 = full price).'],
 ['Probabilities: Model p is the raw model, Cal p is the calibrated model. Blank means none was logged.'],
 ['Predictions and Odds tabs are recent samples. The full history is in the clean database.']]
tabs.append(('Summary', h, [['' if v is None else v for v in tot]] + r + [[''] * len(h)] + [n + [''] * (len(h) - 1) for n in notes]))

h, r = rows("""select slate_date Date, result Result, round(pnl_usd,2) "P&L $", round(stake_usd,2) "Stake $", round(payout_usd,2) "Paid $",
 coalesce(n_hit,'?')||'W '||coalesce(n_miss,'?')||'L' "Legs W/L", n_legs Legs, upper(sport) Sport, round(fill_multiple,1) "Fill x", target_multiple "Target x",
 round(fair_multiple,1) "Fair x", round(fill_vs_fair,2) "Fill vs fair", model_p "Model p", cal_p "Cal p",
 round(max_payout_usd,2) "Max payout $", tag Ticket, substr(placed_at_pt,1,16) "Placed (PT)", substr(settled_at_pt,1,16) "Settled (PT)",
 venue Venue, sport_mix "Sport mix", placed_status Placed, bet_id "Bet ID" from bets order by slate_date desc, placed_at_pt desc""")
for x in r:
    if x[5] in ('?W ?L',) or (x[1] == 'open' and x[5] == '0W 0L'): x[5] = ''
tabs.append(('Bets', h, r))

h, r = rows("""select date Date, upper(sport) Sport, pnl_usd "P&L $", settled_stake_usd "Staked $", returned_usd "Paid $", bets Bets, won Won, lost Lost,
 cashed_out "Cashed out", open Open, open_stake_usd "Open $" from v_daily_pnl order by date desc, sport""")
tabs.append(('Daily P&L', h, r))

L = [['Date', 'Leg result', 'Pick', 'Side', 'Market', 'Game', 'Actual', 'Model p', 'Price', 'Sport', 'Ticket', 'Ticket result', 'Ticker']]
MAXL = 25000
for d, res, lab, pl, mk, t, sd, g, act, mp, ask, sp, tag, br in db.execute("""select b.slate_date, l.result, l.label, l.player_name, l.market, l.kalshi_ticker, l.side,
   l.game, l.actual, l.model_p, l.ask, upper(l.sport), b.tag, b.result from bet_legs l join bets b using(bet_id)
   order by b.slate_date desc, b.placed_at_pt desc, b.bet_id, case l.result when 'miss' then 0 when 'void' then 1 when 'hit' then 3 else 2 end, l.leg_no limit ?""", (MAXL,)):
    L.append([v if v is not None else '' for v in (d, res, legdesc(lab, pl, mk or '', t), (sd or '').upper(), (mk or '').replace('player_', '').replace('_protected', '').replace('_', ' '), g, act,
              round(mp, 3) if mp is not None else None, ask, sp, tag, br, t)])
if len(L) > MAXL:
    tabs[0][2].append(['Legs tab shows the newest %d legs.' % MAXL] + [''] * 9)
tabs.append(('Legs', L[0], L[1:]))

P = []
for (sp,) in db.execute("select distinct sport from model_predictions where source_store='master.forecasts' order by sport").fetchall():
    for d, pl, mk, line, mp, mean, st, act, o, g, model, at in db.execute("""select p.event_date, p.player_name, p.market, p.line, round(p.model_p,3), round(p.projected_mean,1),
        p.status, p.actual, p.outcome, e.matchup, p.model, p.predicted_at_utc from model_predictions p left join events e using(event_id)
        where p.sport=? and p.source_store='master.forecasts' and p.event_date >= date((select max(event_date) from model_predictions where sport=? and source_store='master.forecasts'),'-2 day')
        order by p.event_date desc, e.matchup, p.player_name, p.market limit 2500""", (sp, sp)):
        P.append([v if v is not None else '' for v in (sp.upper(), d, pl, mk.replace('player_', '').replace('_', ' '), line, mp, mean,
                  {1: 'went over', 0: 'went under'}.get(o, 'pending' if st == 'locked' else st), act, g, model, pt(at))])
tabs.append(('Predictions', ['Sport', 'Date', 'Player', 'Market', 'Line', 'P(over)', 'Projection', 'Result', 'Actual', 'Game', 'Model', 'Locked (PT)'], P))

O = []
for (sp,) in db.execute("select distinct sport from odds_quotes where source_store='master.quotes' order by sport").fetchall():
    base = """select o.sport, o.event_date, e.matchup, pl.name, m.market, o.selection, o.line, o.price_american, round(o.implied_prob,3), o.book, o.quoted_at_utc
      from odds_quotes o join events e using(event_id) join markets m using(market_id) left join players pl on pl.player_id=o.player_id
      where o.source_store='master.quotes' and o.sport=? and o.book in ('Pinnacle','DraftKings','FanDuel','Caesars','BetMGM','Kalshi','Dabble','Underdog') and %s
      group by o.event_id, o.market_id, o.player_id, o.book, o.selection order by e.start_utc desc, e.matchup, pl.name, m.market, o.book limit ?"""
    g1 = db.execute(base % "m.category='game'", (sp, 300)).fetchall()
    g2 = db.execute(base % "m.category='prop' and o.implied_prob between 0.4 and 0.6", (sp, 700)).fetchall()
    for row in g1 + g2:
        row = list(row); row[0] = row[0].upper()
        if row[5] in ('home', 'away') and ' @ ' in row[2]:
            row[5] = row[2].split(' @ ')[1 if row[5] == 'home' else 0]
        row[4] = row[4].replace('player_', '').replace('_', ' '); row[10] = pt(row[10])
        O.append(['' if v is None else v for v in row])
tabs.append(('Odds', ['Sport', 'Date', 'Game', 'Player', 'Market', 'Side', 'Line', 'Odds', 'Implied p', 'Book', 'Quoted (PT)'], O))

wb = xlsxwriter.Workbook(os.path.join(OUT, 'betting_data.xlsx'), {'strings_to_numbers': False, 'strings_to_formulas': False, 'strings_to_urls': False})
F = lambda **k: wb.add_format(k)
hdr = F(bold=True, bg_color='#1F3A5F', font_color='white')
money, pct, dec = F(num_format='$#,##0.00;[Red]-$#,##0.00'), F(num_format='0.0%'), F(num_format='0.000%')
red, green = F(font_color='#C00000', bold=True), F(font_color='#1E7B34', bold=True)
MONEY = {h for _, hs, _ in tabs for h in hs if h.endswith('$')}
meta = []
for f in os.listdir(OUT):
    if f.endswith(('.json', '.tsv')):
        os.remove(os.path.join(OUT, f))
for i, (name, hs, rs) in enumerate(tabs):
    ws = wb.add_worksheet(name)
    ws.write_row(0, 0, hs, hdr)
    ws.freeze_panes(1, 0)
    for j, hname in enumerate(hs):
        fmt = money if hname in MONEY else dec if (name == 'Bets' and hname in ('Model p', 'Cal p')) else pct if hname in ('ROI', 'Model p', 'Price', 'P(over)', 'Implied p') else None
        w = max([len(hname)] + [len(str(x[j])) for x in rs[:200] if x[j] != ''])
        ws.set_column(j, j, min(max(w + 1, 6), 38), fmt)
    for k, x in enumerate(rs, 1):
        ws.write_row(k, 0, [int(v) if isinstance(v, float) and v.is_integer() else v for v in x])
    if name != 'Summary' and rs:
        ws.autofilter(0, 0, len(rs), len(hs) - 1)
    files = []
    allr = [hs] + [[(v if not isinstance(v, str) else ("'" + v if re.match(r'^[=+@]', v) or re.fullmatch(r'-?\d+(\.\d+)?[:/-]?\d*[%xX]?', v) and hs[j] in ('Ticker','Bet ID','Ticket') else v.replace('\t', ' ').replace('"', "'").replace('\n', ' '))) for j, v in enumerate(x)] for x in rs]
    for k in range(0, len(allr), 5000):
        fn = '%d_%05d.tsv' % (i, k)
        with open(os.path.join(OUT, fn), 'w') as fh:
            fh.write('\n'.join('\t'.join(str(v) for v in x) for x in allr[k:k + 5000]))
        files.append({'file': fn, 'row': k})
    fm = {}
    for j, hname in enumerate(hs):
        if hname in MONEY: fm[j] = ['CURRENCY', '$#,##0.00;[Red]-$#,##0.00']
        elif name == 'Bets' and hname in ('Model p', 'Cal p'): fm[j] = ['PERCENT', '0.000%']
        elif hname in ('ROI', 'Model p', 'Price', 'P(over)', 'Implied p'): fm[j] = ['PERCENT', '0.0%']
    meta.append({'tab': name, 'rows': len(allr), 'cols': len(hs), 'formats': fm, 'files': files})
wb.close()
json.dump({'built_at_pt': built, 'tabs': meta}, open(os.path.join(OUT, 'manifest.json'), 'w'), indent=1)
print(json.dumps([(m['tab'], m['rows'] - 1, m['cols']) for m in meta]))
