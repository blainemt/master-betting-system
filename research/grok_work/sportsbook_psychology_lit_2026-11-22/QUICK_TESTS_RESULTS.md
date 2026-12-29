# Quick tests (read-only), run 2026-11-22T22:27 PT

## T1 YES/over bias on Kalshi ladders (r = hit_yes - mid_yes; negative = YES/over overpriced)
- nfl props: n=10909 mean r -2.48 pts [95% CI -4.92, +0.07] p=0.055 games=39; FLB slope -6.51 pts [95% CI -13.60, +0.11] p=0.052 games=39 (positive slope = favourite-longshot bias); ROI buy-all YES@ask+fee -12.5%, NO +0.9%
- nfl game lines: n=1739 mean r +2.99 pts [95% CI -1.21, +7.17] p=0.178 games=39; FLB slope +9.83 pts [95% CI -0.47, +19.43] p=0.058 games=39 (positive slope = favourite-longshot bias); ROI buy-all YES@ask+fee +3.2%, NO -7.3%
    nfl props mid 0.00-0.15: n=3905 mean r -0.79 pts [95% CI -2.66, +1.22] p=0.414 games=39; ROI YES -25.2% NO -0.7%
    nfl props mid 0.15-0.40: n=3078 mean r -1.58 pts [95% CI -4.39, +1.28] p=0.288 games=39; ROI YES -12.7% NO -0.5%
    nfl props mid 0.40-0.60: n=1715 mean r -4.89 pts [95% CI -9.08, -0.46] p=0.032 games=39; ROI YES -13.9% NO +4.9%
    nfl props mid 0.60-0.85: n=1910 mean r -4.92 pts [95% CI -9.45, -0.71] p=0.024 games=39; ROI YES -9.4% NO +9.4%
    nfl props mid 0.85-1.01: n=301 mean r -4.37 pts [95% CI -10.48, +0.90] p=0.116 games=39; ROI YES -6.4% NO +21.7%
- nba props: n=34557 mean r -0.00 pts [95% CI -0.78, +0.77] p=0.997 games=173; FLB slope +0.58 pts [95% CI -1.12, +2.28] p=0.503 games=173 (positive slope = favourite-longshot bias); ROI buy-all YES@ask+fee -6.3%, NO -4.3%
- nba game lines: n=10648 mean r -0.54 pts [95% CI -2.99, +1.90] p=0.649 games=173; FLB slope -2.03 pts [95% CI -8.19, +4.10] p=0.511 games=173 (positive slope = favourite-longshot bias); ROI buy-all YES@ask+fee -6.2%, NO -2.0%
    nba props mid 0.00-0.15: n=8767 mean r +0.33 pts [95% CI -0.34, +1.01] p=0.330 games=173; ROI YES -19.6% NO -2.6%
    nba props mid 0.15-0.40: n=9588 mean r -0.18 pts [95% CI -1.24, +0.94] p=0.764 games=173; ROI YES -10.3% NO -3.3%
    nba props mid 0.40-0.60: n=6381 mean r -1.09 pts [95% CI -2.50, +0.37] p=0.152 games=173; ROI YES -7.1% NO -3.0%
    nba props mid 0.60-0.85: n=7450 mean r +0.41 pts [95% CI -0.87, +1.73] p=0.504 games=173; ROI YES -3.5% NO -11.6%
    nba props mid 0.85-1.01: n=2371 mean r +1.14 pts [95% CI -0.12, +2.37] p=0.082 games=173; ROI YES -1.4% NO -28.6%
- nhl props: n=14554 mean r +1.10 pts [95% CI -0.07, +2.31] p=0.066 games=163; FLB slope +1.49 pts [95% CI -4.07, +6.60] p=0.593 games=163 (positive slope = favourite-longshot bias); ROI buy-all YES@ask+fee -5.0%, NO -3.8%
- nhl game lines: n=2023 mean r +1.46 pts [95% CI -1.46, +4.37] p=0.315 games=158; FLB slope +2.08 pts [95% CI -2.96, +7.11] p=0.422 games=158 (positive slope = favourite-longshot bias); ROI buy-all YES@ask+fee -0.4%, NO -5.7%
    nhl props mid 0.00-0.15: n=7932 mean r +1.08 pts [95% CI +0.31, +1.81] p=0.002 games=163; ROI YES -8.9% NO -2.9%
    nhl props mid 0.15-0.40: n=4518 mean r +0.85 pts [95% CI -1.11, +2.59] p=0.380 games=163; ROI YES -5.7% NO -4.2%
    nhl props mid 0.40-0.60: n=1634 mean r +0.71 pts [95% CI -2.50, +3.89] p=0.672 games=162; ROI YES -4.0% NO -6.6%
    nhl props mid 0.60-0.85: n=468 mean r +5.22 pts [95% CI +0.71, +9.62] p=0.026 games=158; ROI YES +3.8% NO -21.4%

## T2 NFL primetime (kickoff >= 00:00Z, i.e. TNF/SNF/MNF) minus daytime, mean r on props
- primetime n=2087 games=7 mean r -5.41; day n=8822 mean r -1.79
- difference (primetime - day): -3.62 pts [95% CI -9.43, +2.04] p=0.175 games=39

## T3 Liquidity: longshot-side residual in tails by displayed YES-ask size tercile (positive = longshot hits MORE than mid)
- nfl size tercile 1 (size 0-260): n=1402 longshot residual +0.25 pts [95% CI -2.15, +2.88] p=0.902 games=39
- nfl size tercile 2 (size 260-3385): n=1402 longshot residual -0.94 pts [95% CI -2.99, +1.32] p=0.388 games=39
- nfl size tercile 3 (size 3386-68034): n=1402 longshot residual -0.57 pts [95% CI -2.78, +1.69] p=0.618 games=39
  nfl low-minus-high tercile: +0.82 pts [95% CI -2.09, +3.87] p=0.530 games=39
- nba size tercile 1 (size 0-105): n=3712 longshot residual -0.25 pts [95% CI -1.16, +0.64] p=0.624 games=173
- nba size tercile 2 (size 105-611): n=3712 longshot residual +0.49 pts [95% CI -0.47, +1.33] p=0.296 games=173
- nba size tercile 3 (size 611-30472): n=3714 longshot residual -0.21 pts [95% CI -1.10, +0.64] p=0.646 games=173
  nba low-minus-high tercile: -0.05 pts [95% CI -1.22, +1.14] p=0.908 games=173
- nhl size tercile 1 (size 0-147): n=2644 longshot residual +1.72 pts [95% CI +0.30, +3.01] p=0.016 games=163
- nhl size tercile 2 (size 147-5010): n=2644 longshot residual +0.44 pts [95% CI -0.69, +1.58] p=0.412 games=163
- nhl size tercile 3 (size 5010-32015): n=2646 longshot residual +1.06 pts [95% CI +0.16, +1.93] p=0.018 games=163
  nhl low-minus-high tercile: +0.69 pts [95% CI -0.73, +2.12] p=0.382 games=163

## Addendum: NFL props r by stat type and by date half (stability), same filters
- PROP:player_pass_yds: n=716 mean r -2.06 pts [95% CI -8.73, +4.44] p=0.562 games=39; ROI NO +0.5%
- PROP:player_reception_yds: n=4938 mean r -2.52 pts [95% CI -5.18, +0.29] p=0.084 games=39; ROI NO +1.0%
- PROP:player_receptions: n=3195 mean r -3.05 pts [95% CI -5.73, -0.38] p=0.028 games=39; ROI NO +1.7%
- PROP:player_rush_yds: n=2060 mean r -1.63 pts [95% CI -4.97, +1.70] p=0.358 games=39; ROI NO -0.3%
- Oct30-Nov9: n=3906 mean r -3.45 pts [95% CI -8.08, +2.50] p=0.214 games=14; ROI NO +2.4%
- Nov10-Nov22: n=7003 mean r -1.94 pts [95% CI -4.41, +0.95] p=0.160 games=25; ROI NO +0.1%
