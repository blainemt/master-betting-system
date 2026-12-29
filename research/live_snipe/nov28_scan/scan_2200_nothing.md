# Nov 28 ~10:00 PM PT 90/90 scan for Sun Nov 29 — placed nothing
Cash <redacted> (index 1; 0/2/3 = <redacted>), 0 resting, last order 5:47:40 PM PT (BEUWDVQWW). ESPN NBA injuries refreshed 9:59 PM PT: no status changes vs 9:06 PM.
scan.py (live asks): 61 legs on 7 NBA games pass model>=90/ask>=90/model>ask+fee; 0 NHL; NFL/CFB uncalibrated (skipped).
Same injury kills as 8:49/9:37 for ORL@DET, DEN@TOR, LAL@MEM, MIN@SAC, MIA@CLE (BOS@SAS, ATL@NYK, NOP@POR not in passing set).
Correction to earlier notes: Curry has been out since Nov 11 (missed last 6 games), so GSW history already contains Curry-less games;
Markkanen out since ~Nov 9, JJJ since Oct 26. Only two games have non-adverse legs:
- LAC@GSW: GSW TT o90.5 model .985 / ask .97 (+fee .972); LAC TT o88.5 .9735 / .96 (+fee .9627). Santos (GSW) Q.
- PHX@UTA: UTA TT o90.5 .9718 / .96 (+fee .9627); Bamba, Mykhailiuk Q (adverse-leaning).
Quote-only RFQs ($1 target, 25 s, then deleted; logged to safe_leg_requote_log.jsonl):
- GSW91+UTA91: posted 1.074x, best quote 1.087x (yes .92), 10 quotes; joint model p .957 (indep), mkt .931.
- LAC89+UTA91: posted 1.085x, best quote 1.093x (yes .915), 11 quotes; joint model p .946.
Not placed: no third non-adverse game, so the base+3-5 safe-leg variant rule can't be met; ~1.09x is a "flag 1.1x" payout,
not the high-payout ticket asked for; per-leg edge ~1pp sits inside the uncertified NBA 95%+ model's known overconfidence; UTA leg has two Q's.
