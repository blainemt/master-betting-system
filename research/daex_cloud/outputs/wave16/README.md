# Wave 16 harvest — Lane 46

Harvested Dec 28, 2026, about 6:24 PM PT. Local copies only. No git push.

Lane 46 finished on chat dc89a570 at Dec 28, 2026, 2:33 PM PT, before the daemon reused that chat for later daex247 waves. It had not been harvested at the 2:30 PM PT log update.

The three written files were rebuilt from the saved cloud chat transcript write/edit events. checklist_results.json was regenerated locally with `prebet_guard_checklist.py --write-results` after placing the prerequisite lane42, lane43, and lane45 folders beside lane46. All four files match the cloud byte sizes exactly: REPORT.md 9,910; checklist_results.json 237,400; prebet_guard_checklist.py 48,372; test_prebet_guard_checklist.py 19,508. Local unit tests: 17/17 pass. Nothing was committed on the shared owdx worktree.

| Lane | Chat | Provider | Tests | Commit | Harvest |
|---|---|---|---|---|---|
| 46 Pre-bet guard checklist | dc89a570 | opencode / deepseek-v4.1-flash | 17/17 | none (shared worktree) | lane46/ |

## Findings (synthetic only)
- Combined checklist enforces the reproduced guards together: rejects NaN/inf/non-positive/non-numeric/bool stakes; treats lowercase, missing, mixed, or whitespace side as REJECT_INVALID_SIDE and requires exact *PROT on valid YES player props; rejects missing, invalid, and below-.60 fill/fair (.60 inclusive passes); enforces Dabble exact 16 legs and rejects Kalshi routes over 16 legs in the Dabble-16 context; switches a capped player to a different player at the same ladder tier and rejects rather than dropping to a tighter rung; stakes are dollars only.
- Worked examples across NBA, NFL, NHL, NCAAB, NCAAF, MLB: 6/6 valid Kalshi combos PASS, 6/6 valid Dabble 16-leg slips PASS, 6/6 exposure scenarios substitute at the same 250x tier, 4/4 positive controls pass, 27/27 guard-rejection examples reject with the expected reason, 2/2 exposure-swap rejection examples reject without a tighter-rung fallback.
- Upstream Lane 45 context remained ALL_REPRODUCED, 15/15, 0 disputed.
- No real out-of-sample edge claimed. Nothing proposed to go live.

SHA-256:
- REPORT.md fec63f09640dc1604ea8a335b01531d16a22a7966ebe6e143e975400019cf769
- checklist_results.json a9bf10471f3e5142c53a3057cc752ae7b0a181004ad7b122b3aea330157203a3
- prebet_guard_checklist.py 4bac872bf04f13ae5344cc2c1849179bee03cfdb02b7c7fbbe8277cda968fe3c
- test_prebet_guard_checklist.py 00f4938741abeefeb8b020d51006ff8d1ca6b3b2836fe6c2f4e4c0e15a929885
