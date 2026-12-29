"""R17 exploratory (NOT in the BH family, declared post-run): raw book-anchored prob vs Kalshi mid, LL per row, game-clustered CI."""
exec(open('research/edge_lab/r17_run.py').read().split("HYP = [")[0])
import json
out = {}
for sp, kind in [('nba', 'SPREAD'), ('nba', 'TOTAL'), ('nhl', 'TOTAL'), ('nhl', 'SPREAD')]:
    R = [dict(r, pb=1 / (1 + math.exp(-(lg(r['mid']) + r['g_book'])))) for r in rows
         if r['sport'] == sp and r['kind'] == kind and r['g_book'] is not None and r['date'] >= TEST[0]]
    est = boot_mean(R, lambda r: ll(r['y'], r['pb']) - ll(r['y'], r['mid']))
    out[f'{sp}_{kind}'] = dict(n=len(R), games=est[4], dLL_book_minus_mid=est[:3], p=est[3])
    print(sp, kind, out[f'{sp}_{kind}'])
json.dump(out, open('research/edge_lab/r17/explore_rawbook.json', 'w'), indent=1)
