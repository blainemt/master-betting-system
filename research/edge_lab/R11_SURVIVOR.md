# R11 median-price statistical survivor — NOT_GO

No promotion; all R11 flags OFF.

R11-05 NHL points: **67 bets/48 games, 52 wins/15 losses, all Unders**. Median-price ROI **+18.75%**, 95%CI[+1.99%,+34.07%], p=.0067, round-wide BH q=.0804.

Fails the existing minimum200bets/100games and the incremental prediction gates:

- LL gain versus matched NB: -0.000021, 95%CI [-0.0007651936116920294, 0.0007452221577011803], q=0.9711.
- Brier gain versus matched NB: -0.000013, 95%CI [-0.00037500048676137736, 0.0003532472762895666], q=0.9711.

All66 R7/R8/R10 bets recur, plus one already-exposed historical loss. The NB baseline itself selects the known66 bets. This is inherited price evidence, not independent replication or proof that the zero-hurdle change helps.

Raw-book LL also survives FDR (gain+.00384249, CI[+.00136362,+.00627741], q=.0216); this does not override the failed NB comparison. Current-live archived pairs are unavailable, and no measured later-close CLV exists.

Frozen forward ledger:0entries/0settled/0games,0profit,ROI undefined. No refit/backfill; future pregame captures and200settled/100games are needed for the formal review. See RESULTS_R11.md and run overlap.json/forward_audit.json.
