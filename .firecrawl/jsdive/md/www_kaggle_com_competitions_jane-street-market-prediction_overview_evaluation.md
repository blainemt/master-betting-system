menu

[Skip to\\
\\
content](https://www.kaggle.com/competitions/jane-street-market-prediction/overview/evaluation#site-content)

[![](https://www.kaggle.com/static/images/new-site-logo-light.svg)](https://www.kaggle.com/)

Create

​

- [Home](https://www.kaggle.com/)

- [Competitions](https://www.kaggle.com/competitions)

- [Benchmarks](https://www.kaggle.com/benchmarks)

- [Arenas](https://www.kaggle.com/arenas)

- [Game Arena](https://www.kaggle.com/game-arena)


- [Data Hub](https://www.kaggle.com/competitions/jane-street-market-prediction/overview/evaluation#)


- [More](https://www.kaggle.com/competitions/jane-street-market-prediction/overview/evaluation#)


menu

[Skip to\\
\\
content](https://www.kaggle.com/competitions/jane-street-market-prediction/overview/evaluation#site-content)

[![](https://www.kaggle.com/static/images/new-site-logo-light.svg)](https://www.kaggle.com/)

​

[Login](https://www.kaggle.com/account/login?phase=startSignInTab&returnUrl=%2Fcompetitions%2Fjane-street-market-prediction%2Foverview%2Fevaluation) [Sign Up](https://www.kaggle.com/account/login?phase=startRegisterTab&returnUrl=%2Fcompetitions%2Fjane-street-market-prediction%2Foverview%2Fevaluation)

[Jane Street Group's profile](https://www.kaggle.com/organizations/jane-street-group) Jane Street Group  · Featured Code Competition · 5 years ago

Late Submission

more\_horiz

# Jane Street Market Prediction

Test your model against future real market data

![](https://www.kaggle.com/competitions/23304/images/header)

## Jane Street Market Prediction

[Overview](https://www.kaggle.com/competitions/jane-street-market-prediction/overview) [Data](https://www.kaggle.com/competitions/jane-street-market-prediction/data) [Code](https://www.kaggle.com/competitions/jane-street-market-prediction/code) [Models](https://www.kaggle.com/competitions/jane-street-market-prediction/models) [Discussion](https://www.kaggle.com/competitions/jane-street-market-prediction/discussion) [Leaderboard](https://www.kaggle.com/competitions/jane-street-market-prediction/leaderboard) [Rules](https://www.kaggle.com/competitions/jane-street-market-prediction/rules)

## Overview

Start

Nov 23, 2020

Close

Aug 23, 2021

Merger & Entry

### Description

link

keyboard\_arrow\_up

**_“Buy low, sell high.” It sounds so easy…._**

In reality, trading for profit has always been a difficult problem to solve, even more so in today’s fast-moving and complex financial markets. Electronic trading allows for thousands of transactions to occur within a fraction of a second, resulting in nearly unlimited opportunities to potentially find and take advantage of price differences in real time.

In a perfectly efficient market, buyers and sellers would have all the agency and information needed to make rational trading decisions. As a result, products would always remain at their “fair values” and never be undervalued or overpriced. However, financial markets are not perfectly efficient in the real world.

Developing trading strategies to identify and take advantage of inefficiencies is challenging. Even if a strategy is profitable now, it may not be in the future, and market volatility makes it impossible to predict the profitability of any given trade with certainty. As a result, it can be hard to distinguish good luck from having made a good trading decision.

In the first three months of this challenge, you will build your own quantitative trading model to maximize returns using market data from a major global stock exchange. Next, you’ll test the predictiveness of your models against future market returns and receive feedback on the leaderboard.

Your challenge will be to use the historical data, mathematical tools, and technological tools at your disposal to create a model that gets as close to certainty as possible. You will be presented with a number of potential trading opportunities, which your model must choose whether to accept or reject.

In general, if one is able to generate a highly predictive model which selects the right trades to execute, they would also be playing an important role in sending the market signals that push prices closer to “fair” values. That is, a better model will mean the market will be more efficient going forward. However, developing good models will be challenging for many reasons, including a very low signal-to-noise ratio, potential redundancy, strong feature correlation, and difficulty of coming up with a proper mathematical formulation.

Jane Street has spent decades developing their own trading models and machine learning solutions to identify profitable opportunities and quickly decide whether to execute trades. These models help Jane Street trade thousands of financial products each day across 200 trading venues around the world.

Admittedly, this challenge far oversimplifies the depth of the quantitative problems Jane Streeters work on daily, and Jane Street is happy with the performance of its existing trading model for this particular question. However, there’s nothing like a good puzzle, and this challenge will hopefully serve as a fun introduction to a type of data science problem that a Jane Streeter might tackle on a daily basis. Jane Street looks forward to seeing the new and creative approaches the Kaggle community will take to solve this trading challenge.

> **This is a Code Competition. Refer to [Code Requirements](https://www.kaggle.com/c/jane-street-market-prediction/overview/code-requirements) for details.**

### Evaluation

link

keyboard\_arrow\_up

This competition is evaluated on a utility score. Each row in the test set represents a trading opportunity for which you will be predicting an `action` value, 1 to make the trade and 0 to pass on it. Each trade `j` has an associated `weight` and `resp`, which represents a return.

For each `date` i, we define:

pi=∑j(weightij∗respij∗actionij),

t=∑pi∑pi2∗250\|i\|,

where \|i\| is the number of unique dates in the test set. The utility is then defined as:

u=min(max(t,0),6)∑pi.

## Submission File

You must submit to this competition using the provided python time-series API, which ensures that models do not peek forward in time. To use the API, follow the following template in Kaggle Notebooks:

```dns
import janestreet
env = janestreet.make_env() # initialize the environment
iter_test = env.iter_test() # an iterator which loops over the test set

for (test_df, sample_prediction_df) in iter_test:
    sample_prediction_df.action = 0 #make your 0/1 prediction here
    env.predict(sample_prediction_df)
content_copy
```

### Timeline

link

keyboard\_arrow\_up

### This is a forecasting competition with an active training phase and a second period where models will be run against real market returns.

### Training Timeline:

- **February 15, 2021** \- Entry deadline. You must accept the competition rules before this date in order to compete.

- **February 15, 2021** \- Team Merger deadline. This is the last day participants may join or merge teams.

- **February 22, 2021** \- Final submission deadline.


All deadlines are at 11:59 PM UTC on the corresponding day unless otherwise noted. The competition organizers reserve the right to update the contest timeline if they deem it necessary.

### Forecasting Timeline:

Starting after the final submission deadline there will be periodic updates to the leaderboard to reflect market data updates that will be run against selected notebooks.

- **August 23, 2021** \- Competition End Date

### Prizes

link

keyboard\_arrow\_up

- 1st Place - $40,000
- 2nd Place - $20,000
- 3rd Place - $10,000
- 4th - 9th Place - $5,000

### Code Requirements

link

keyboard\_arrow\_up

![](https://storage.googleapis.com/kaggle-media/competitions/general/Kerneler-white-desc2_transparent.png)

### This is a Code Competition

Submissions to this competition must be made through Notebooks. For this competition, training is not required in Notebooks. In order for to be eligible for submission, the following conditions must be met:

### Training Phase

- Your notebook must use the time-series module to make predictions
- CPU Notebook <= 5 hours run-time
- GPU Notebook <= 5 hours run-time
- TPU Notebooks are not supported
- Freely & publicly available external data is allowed, including pre-trained models

### Forecasting Phase

**Because the size of the test set will change during the live forecasting phase, the time limits will be adjusted in proportion to the test set size**, with a 10% added time allowance. As a hypothetical example, if there are 1,000,000 test rows and a 5 hour runtime limit during the training phase and the forecasting phase has 2,000,000 rows, your notebook will be allowed 10 hours + 10% = 11 hours during the forecasting phase.

Please see the [Code Competition FAQ](https://www.kaggle.com/docs/competitions#kernels-only-FAQ) for more information on how to submit.

### Citation

link

keyboard\_arrow\_up

cnyberg, dd\_engi, janestreet-jjia, Maggie, and Will Cukierski. Jane Street Market Prediction. https://www.kaggle.com/competitions/jane-street-market-prediction, 2020. Kaggle.

Cite

## Competition Host

Jane Street Group

[Jane Street Group's profile](https://www.kaggle.com/organizations/jane-street-group)

## Prizes & Awards

$100,000

Awards Points & Medals

## Participation

29,182 Entrants

4,884 Participants

4,245 Teams

7,211 Submissions

## Tags

[Finance](https://www.kaggle.com/competitions?tagIds=11108-Finance) [Tabular](https://www.kaggle.com/competitions?tagIds=14101-Tabular)

Custom Metric

Table of Contents

collapse\_all

[Description](https://www.kaggle.com/competitions/jane-street-market-prediction/overview/description) [Evaluation](https://www.kaggle.com/competitions/jane-street-market-prediction/overview/evaluation) [Timeline](https://www.kaggle.com/competitions/jane-street-market-prediction/overview/timeline) [Prizes](https://www.kaggle.com/competitions/jane-street-market-prediction/overview/prizes) [Code Requirements](https://www.kaggle.com/competitions/jane-street-market-prediction/overview/code-requirements) [Citation](https://www.kaggle.com/competitions/jane-street-market-prediction/overview/citation)

reCAPTCHA

Recaptcha requires verification.

protected by **reCAPTCHA**