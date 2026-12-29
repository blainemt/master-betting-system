import json
for d in ['21','22','23','24','25','26','27']:
    s=json.load(open(f'schedule_122{d}.json'))
    print('==',d, s.get('previousStartDate'), s.get('nextStartDate'))
    for wk in s.get('gameWeek',[]):
        print(' week', wk['date'], len(wk['games']), [g.get('gameType') for g in wk['games']][:20])
        if wk['date'] == '2026-12-'+d:
            for g in wk['games']:
                print('  ',g['id'],g.get('gameType'),g['startTimeUTC'],g['awayTeam']['abbrev'],g['awayTeam'].get('score'),'@',g['homeTeam']['abbrev'],g['homeTeam'].get('score'),g.get('gameState'))
