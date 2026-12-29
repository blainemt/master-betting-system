# quant_eq_r2 forward-input capture (2026-12-11, Codex Manager, Grok work)

Audit finding (6:2x AM PT Dec 11): the quant_eq_r2 forward prereg (team_total_alt beta-binomial x4 sports, NHL Skellam spread) starts on tips >= Dec 12 PT, but nothing in the repo captured its inputs: recorder/kalshi_alt.py SERIES has no team-total series, and research/forward_tracker/log.jsonl has 0 TEAMTOTAL and 0 NHLSPREAD legs. Kalshi lists open KXNCAAMBTEAMTOTAL, KXNHLTEAMTOTAL and KXNFLTEAMTOTAL markets (KXNBATEAMTOTAL had 0 open at check).

capture.py: read-only, public Kalshi markets API, no auth/orders/outcomes; every 20 min appends ask/bid/size snapshots for those series + KXNHLSPREAD to data/<date>.jsonl (append-only). Paper-only.

Still missing for score_forward.py: model_p_asof per contract (no team-total model serves one; NHL spread needs the regulation-margin anchor noted in recorder/kalshi_alt_paper.py) and settlement timestamps. Asks are preserved now so they are not lost; a converter to the frozen CSV schema plus a model_p_asof source must be added before the first look. Nothing scored, no outcomes read.
