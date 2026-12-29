from models.pick_tracking import compact_tracking_quotes, close_for


def test_stream_compaction_matches_closes_and_preserves_news_history():
    rows=[dict(event_id='e',market='PROP:player_points',player='P',start_utc='2026-10-31T20:00',flags='[]',selection='over',line=10.5)]
    quotes=[dict(event_id='e',market=rows[0]['market'],player='P',book=book,selection=side,line=line,price=-110,fetched_at=stamp)
            for book in ('A','B','Kalshi') for side in ('over','under') for line in (10.5,20.5)
            for stamp in ('2026-10-31T17:00','2026-10-31T19:00','2026-10-31T21:00')]
    compact=compact_tracking_quotes(rows,[iter(quotes[:18]),iter(quotes[18:])])
    assert len(compact)==8
    for line in (10.5,20.5,30.5):
        row=dict(rows[0],line=line)
        assert close_for(row,compact)==close_for(row,quotes)
    assert len(compact_tracking_quotes([dict(rows[0],flags='["paper:news_opp"]')],[iter(quotes)]))==len(quotes)
    # Rescheduled events need both old and new capture windows.
    assert len(compact_tracking_quotes(rows+[dict(rows[0],start_utc='2026-10-31T18:00')],[iter(quotes)]))==len(quotes)

    # News opportunity grading matches a canonical market and normalized player name.
    news_row=dict(rows[0],market='player_points',player='p',flags='["paper:news_opp"]')
    assert len(compact_tracking_quotes([news_row],[iter(quotes)]))==len(quotes)
