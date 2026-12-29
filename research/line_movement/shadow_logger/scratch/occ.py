import json,urllib.request
B='https://api.elections.kalshi.com/trade-api/v2'
for ev in ['KXNBAGAME-26DEC08SASMEM','KXNBAGAME-26DEC08BOSATL','KXNHLGAME-26DEC08EDMMIN']:
    d=json.load(urllib.request.urlopen(f'{B}/markets?event_ticker={ev}',timeout=20))
    print(ev,[ (m['occurrence_datetime'],m['expected_expiration_time']) for m in d['markets']][:1])
