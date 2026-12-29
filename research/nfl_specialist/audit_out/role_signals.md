
### szn_supports

                            n    hit  model    mkt
szn_supports                                      
season avg AGAINST side    41  0.585  0.851  0.547
season avg supports side  135  0.563  0.872  0.563

### l3_supports

                        n    hit  model    mkt
l3_supports                                   
last-3 AGAINST side    49  0.755  0.854  0.552
last-3 supports side  127  0.496  0.872  0.562

### proj_band

              n    hit  model    mkt
proj_band                           
(0.0, 0.5]   33  0.697  0.898  0.555
(0.5, 0.75]  89  0.618  0.859  0.564
(0.75, 1.0]  21  0.286  0.849  0.530
(1.0, 10.0]  14  0.214  0.849  0.553

### snap_trend

                         n    hit  model    mkt
snap_trend                                     
last snap% down >10pts  20  0.600  0.863  0.550
last snap% up >10pts    58  0.534  0.865  0.557
stable                  98  0.582  0.869  0.563

### inj_status

                n    hit  model    mkt
inj_status                            
Questionable   11  0.545  0.862  0.558
none          165  0.570  0.867  0.560

### all_under_szn

                             n    hit  model    mkt
szn_supports                                       
no history                   1  1.000  0.355  0.510
season avg AGAINST under   583  0.520  0.572  0.541
season avg supports under  399  0.546  0.717  0.555

### szn_by_period

                                        n    hit
late         szn_supports                       
Nov22+       season avg AGAINST side   20  0.500
             season avg supports side  66  0.636
before Nov22 season avg AGAINST side   21  0.667
             season avg supports side  69  0.493

### l3_by_period_model0.7

                                     n    hit  model    mkt
period       l3                                            
Nov22+       last-3 AGAINST side    71  0.648  0.780  0.544
             last-3 supports side  150  0.600  0.799  0.555
before Nov22 last-3 AGAINST side    72  0.694  0.786  0.549
             last-3 supports side  125  0.520  0.815  0.558

### l3_by_side_model0.7

                                  n    hit
selection l3                              
over      last-3 AGAINST side     2  0.500
          last-3 supports side   50  0.640
under     last-3 AGAINST side   141  0.674
          last-3 supports side  225  0.547

### l3_by_period_model0.8

                                    n    hit  model    mkt
period       l3                                           
Nov22+       last-3 AGAINST side   24  0.750  0.853  0.549
             last-3 supports side  62  0.548  0.872  0.561
before Nov22 last-3 AGAINST side   25  0.760  0.854  0.555
             last-3 supports side  65  0.446  0.872  0.563

### l3_by_side_model0.8

                                  n    hit
selection l3                              
over      last-3 supports side   12  0.750
under     last-3 AGAINST side    49  0.755
          last-3 supports side  115  0.470
