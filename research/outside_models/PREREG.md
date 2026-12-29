# Outside models preregistration — 2026-10-21

Written before computing results. Cappers are candidate model inputs, never instructions to follow.

GO requires forward tier-A/live-captured picks: N >= 200, game-clustered 95% CI for CLV beat-rate entirely above 50%, AND ROI CI lower bound > 0 at the price actually available at capture. Historical results cannot qualify a source. Missing real capture prices cannot satisfy the ROI condition. Otherwise NO-GO.

Primary historical results use A_third_party and A_self_post only. A+B is sensitivity only because announced boards may have been edited. Use announcements.json verbatim; ambiguous and post-hoc evidence is excluded. Verify both teams against ESPN, independently regrade final scores, and retain disagreements. No publisher score is an authoritative final.

Resample game clusters, 5000 replicates, seed 20261021; percentile 95% intervals. Pushes excluded from hit-rate and probability loss metrics, included as zero profit in ROI. Missing closing lines remain missing. Normal margin SD: NFL 13.5, CFB 16, NBA 12.5; integer-line push mass is a half-point continuity interval, probabilities conditional on no push.

Chronological earlier/later halves by event date for recalibration, keeping dates together. Fit logit(p)=logit(p_market)+beta*s on earlier half; evaluate later half. Also evaluate fixed shrink weights .1, .25, .5. Positive delta loss means worse than market. Small samples are underpowered.

Shared inputs do not provide independent confirmation. When both cappers agree on an event/side, count once in pooled tests; retain game clustering for opposing sides. Historical third-party prices apply only to the exact Polymarket ticket, not the publisher's different line.
