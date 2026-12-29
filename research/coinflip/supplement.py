"""Coverage, last-trade and historical-book diagnostics, separate from the primary test."""
from collections import Counter, defaultdict
import gzip
import json
import statistics

from common import ROOT, HERE, day, load, ro, save, sha, stamp, wilson
from analyze import settlement


def run():
    markets=load(HERE/'settlements.json.gz')['markets']
    trades=load(HERE/'last_trade_rows.json.gz')
    trade_groups=[]
    for split in ['discovery','holdout']:
        for league in ['nba','nhl','nfl','cbb','cfb']:
            rr=[r for r in trades if r['league']==league and day(r['start_utc']) and
                '2026-10-21'<=day(r['start_utc'])<='2026-11-04' and
                (day(r['start_utc'])<'2026-10-29')==(split=='discovery')]
            yy=[settlement(markets.get(r['ticker'],{})) for r in rr]
            yy=[y for y in yy if y is not None]
            trade_groups.append(dict(split=split,league=league,selected=len(rr),n=len(yy),wins=sum(yy),
                hit_rate=sum(yy)/len(yy) if yy else None,wilson95=wilson(sum(yy),len(yy)),
                last_trade_not_executable=True))
    # Every historical game line is consumed, but none becomes a Kalshi fill.
    c=ro(ROOT/'data/game_lines.db')
    rows=[dict(r) for r in c.execute('''SELECT l.*,r.home_score,r.away_score,c.features_json FROM game_lines l
         LEFT JOIN game_results r USING(event_key) LEFT JOIN game_context c USING(event_key)''')]
    c.close();groups=defaultdict(dict)
    for r in rows:
        if r['market']!='moneyline' or r['home_price'] is None or r['price_assumed']:continue
        price=r['home_price']
        if abs(price)<100:continue  # reject unidentified price units
        p=100/(price+100) if price>0 else -price/(100-price)
        if not .35<=p<=.65:continue
        if r['home_score'] is None or r['away_score'] is None or r['home_score']==r['away_score']:continue
        split='before_2026' if r['game_date']<'2026-01-01' else '2026'
        status='opening' if r['is_open'] else 'other_observed_or_close'
        key=(r['sport'],split,status)
        # Deterministic source ordering chosen without outcomes, one HOME side/game.
        if r['event_key'] not in groups[key]:groups[key][r['event_key']]=dict(r,p=p,y=int(r['home_score']>r['away_score']))
    book=[]
    for key,rr in sorted(groups.items()):
        rr=list(rr.values());n=len(rr);w=sum(r['y'] for r in rr)
        book.append(dict(sport=key[0],split=key[1],source_type=key[2],n=n,wins=w,hit_rate=w/n,
            wilson95=wilson(w,n),median_book_implied=statistics.median(r['p'] for r in rr),
            kalshi_asks_available=0,limitation='Historical home-side book-implied probabilities; no synchronized Kalshi entry.'))
    # Timestamped sharp line rows supply news-lag coverage, not outcome evidence.
    s=ro(ROOT/'data/snapshots.db');m=ro(ROOT/'data/master.db')
    news_inventory=dict(master_news_log=m.execute('SELECT count(*) FROM news_log').fetchone()[0],
        snapshot_news_events=s.execute('SELECT count(*) FROM news_event').fetchone()[0],
        snapshot_injuries=s.execute('SELECT count(*) FROM injury_snapshot').fetchone()[0],
        lineup_rows=s.execute('SELECT count(*) FROM lineup_snapshot').fetchone()[0],
        line_groups=[dict(r) for r in s.execute('SELECT source,league,count(*) n FROM line_snapshot GROUP BY 1,2')])
    s.close();m.close()
    state_path=ROOT/'research/codex_live_2026-11-03/states.jsonl.gz'
    counts=Counter();events=defaultdict(set);elapsed=Counter();state_rows=0
    with gzip.open(state_path,'rt') as f:
        for line in f:
            r=json.loads(line);state_rows+=1;counts[r['split']]+=1;events[r['split']].add(r['event'])
            elapsed[r['elapsed']]+=1
    states=dict(path=str(state_path.relative_to(ROOT)),sha256=sha(state_path),rows=state_rows,
        split_rows=dict(counts),split_games={k:len(v) for k,v in events.items()},elapsed_minutes=dict(elapsed),
        first_10_minutes_rows=sum(n for t,n in elapsed.items() if 0<t<=10),
        limitation='Historical reconstructed PBP prefixes; no independently captured executable Kalshi quote attached.')
    safe_path=ROOT/'research/codex_live_2026-11-03/safe_rules_test.json'
    result=dict(generated_at=stamp(),last_trade_diagnostic=trade_groups,historical_book_diagnostic=book,
        all_game_line_rows_consumed=len(rows),news_coverage=news_inventory,pbp_state_coverage=states,
        existing_state_model_safe_rules=load(safe_path),existing_safe_rule_source_sha256=sha(safe_path),
        primary_test_extension=False,certification_changed=False,
        caveat='Supplement created after viewing primary results. Descriptive coverage/diagnostics only; no new promotion tests.')
    save(HERE/'supplement.json',result);print(json.dumps(dict(trade_groups=len(trade_groups),book_groups=len(book),state_rows=state_rows)))


if __name__=='__main__':run()
