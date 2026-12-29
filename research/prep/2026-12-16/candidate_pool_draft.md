# Draft candidate leg pool: Wed Dec 16 2026

Built Dec 15 2026, ~9:05 PM PT. DRAFT ONLY, nothing placed.

Rules applied: real model p only; raw p >= 0.50; skip bid/ask spread > 20c; no college total OVER legs priced .85-.95.

## Coverage
- CBB: 871 candidate legs from the CBB shadow model (cbb_track_travel_v1, run 8:56 PM PT Dec 15): winner, spread, total.
- NBA: no legs. There is no NBA model prediction file for Dec 15 or Dec 16 (latest is nba_2026-12-13*.json), and the :8787 app is down.
- NHL: no legs. The latest NHL prediction file is nhl_2026-12-12.json.

Drops: {"not Dec 16": 22, "raw p < 0.50": 1089, "no usable ask": 105, "no model p": 5, "spread > 20c": 37, "CBB total OVER .85-.95": 75, "bad model_p orientation (UWGA given home p)": 1}

## Highest model-p CBB legs priced .85-.97 (top 30)

- NO NOT (Oklahoma St. wins by over 46.5 points) | ORUOKST | Wed 5:00 PM PT | model p 0.994 | bid 0.91 / ask 0.96
- NO NOT (San Francisco wins by over 8.5 points) | SFTXST | Wed 5:30 PM PT | model p 0.993 | bid 0.90 / ask 0.94
- NO NOT (Northwestern wins by over 36.5 points) | MHUNW | Wed 5:00 PM PT | model p 0.992 | bid 0.91 / ask 0.97
- NO NOT (Georgetown wins by over 44.5 points) | SHUGTWN | Wed 3:30 PM PT | model p 0.992 | bid 0.90 / ask 0.97
- NO NOT (West Virginia wins by over 49.5 points) | NAUWVU | Wed 4:00 PM PT | model p 0.990 | bid 0.91 / ask 0.97
- NO NOT (Tennessee wins by over 53.5 points) | MORETENN | Wed 5:00 PM PT | model p 0.989 | bid 0.91 / ask 0.97
- NO NOT (Syracuse wins by over 49.5 points) | CANSYR | Wed 4:00 PM PT | model p 0.987 | bid 0.88 / ask 0.93
- YES Over 128.5 points | ECCCARPB | Wed 9:00 AM PT | model p 0.987 | bid 0.83 / ask 0.97
- NO NOT (Oakland wins by over 11.5 points) | OAKTOL | Wed 4:00 PM PT | model p 0.984 | bid 0.89 / ask 0.96
- YES Miami (FL) wins by over 24.5 points | ALCNMIA | Wed 4:00 PM PT | model p 0.984 | bid 0.90 / ask 0.97
- NO NOT (Oklahoma St. wins by over 41.5 points) | ORUOKST | Wed 5:00 PM PT | model p 0.983 | bid 0.87 / ask 0.92
- NO NOT (Temple wins by over 25.5 points) | DARTTEM | Wed 3:30 PM PT | model p 0.981 | bid 0.87 / ask 0.92
- NO NOT (San Francisco wins by over 3.5 points) | SFTXST | Wed 5:30 PM PT | model p 0.979 | bid 0.82 / ask 0.88
- NO NOT (Northwestern wins by over 31.5 points) | MHUNW | Wed 5:00 PM PT | model p 0.977 | bid 0.87 / ask 0.92
- NO NOT (Georgetown wins by over 39.5 points) | SHUGTWN | Wed 3:30 PM PT | model p 0.977 | bid 0.88 / ask 0.91
- NO NOT (UCF wins by over 34.5 points) | FIUUCF | Wed 4:00 PM PT | model p 0.977 | bid 0.87 / ask 0.93
- NO NOT (Penn St. wins by over 23.5 points) | UTMPSU | Wed 3:30 PM PT | model p 0.977 | bid 0.88 / ask 0.92
- NO NOT (Alabama wins by over 24.5 points) | ALAUSF | Wed 4:00 PM PT | model p 0.975 | bid 0.89 / ask 0.94
- YES Over 133.5 points | ECCCARPB | Wed 9:00 AM PT | model p 0.974 | bid 0.79 / ask 0.97
- NO NOT (Utah wins by over 27.5 points) | PORTUTAH | Wed 6:00 PM PT | model p 0.973 | bid 0.89 / ask 0.94
- NO NOT (West Virginia wins by over 44.5 points) | NAUWVU | Wed 4:00 PM PT | model p 0.972 | bid 0.85 / ask 0.91
- NO NOT (Tennessee wins by over 48.5 points) | MORETENN | Wed 5:00 PM PT | model p 0.969 | bid 0.86 / ask 0.92
- NO NOT (Georgia St. wins by over 8.5 points) | GASTJMU | Wed 4:00 PM PT | model p 0.968 | bid 0.88 / ask 0.94
- NO NOT (Oregon wins by over 48.5 points) | SOUORE | Wed 7:30 PM PT | model p 0.967 | bid 0.89 / ask 0.97
- YES Minnesota wins by over 12.5 points | TXSOMINN | Wed 5:30 PM PT | model p 0.967 | bid 0.90 / ask 0.97
- NO NOT (Buffalo wins by over 12.5 points) | AKRBUFF | Wed 3:30 PM PT | model p 0.966 | bid 0.89 / ask 0.96
- NO NOT (Syracuse wins by over 44.5 points) | CANSYR | Wed 4:00 PM PT | model p 0.965 | bid 0.81 / ask 0.86
- NO NOT (Western Kentucky wins by over 31.5 points) | LIPWKU | Wed 4:30 PM PT | model p 0.961 | bid 0.87 / ask 0.94
- NO NOT (Oakland wins by over 6.5 points) | OAKTOL | Wed 4:00 PM PT | model p 0.958 | bid 0.81 / ask 0.87
- YES Miami (FL) wins by over 29.5 points | ALCNMIA | Wed 4:00 PM PT | model p 0.957 | bid 0.85 / ask 0.89

## NBA starter flags (ESPN injuries, Dec 15 evening)

- Golden State Warriors (GS @ IND 4:00 PM PT): Draymond Green Day-To-Day; Moses Moody Out; Jimmy Butler III Out; Kristaps Porzingis Out
- New Orleans Pelicans (NY @ NO 5:00 PM PT): Karlo Matkovic Out; Bennedict Mathurin Out
- New York Knicks (NY @ NO 5:00 PM PT): Mohamed Diawara Out; Jordan Clarkson Out; Miles McBride Out
- San Antonio Spurs (SA @ TOR 4:30 PM PT): Dylan Harper Out; Luke Kornet Out; Jayden Quaintance Out; De'Aaron Fox Out; Keldon Johnson Out
- Utah Jazz (UTAH @ CHI 5:00 PM PT): Darryn Peterson Out; Josh Green Out
- Washington Wizards (WSH @ BOS 4:00 PM PT): Alex Sarr Day-To-Day; Tristan Vukcevic Out; Justin Champagnie Out; Jamir Watkins Out

Starters are not confirmed until lineups post; recheck about 30 min before tip.
