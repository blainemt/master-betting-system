# [Jerry’s Newsletter](https://jeremiasengelmann.substack.com/)

SubscribeSign in

![User's avatar](https://substackcdn.com/image/fetch/$s_!-2mD!,w_64,h_64,c_fill,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fbucketeer-e05bbc84-baa3-437e-9518-adb32be77984.s3.amazonaws.com%2Fpublic%2Fimages%2F3116fe0b-35a3-492d-934a-d426b820f53c_144x144.png)

Discover more from Jerry’s Newsletter

Basketball Analytics

Subscribe

By subscribing, you agree to Substack's [Terms of Use](https://substack.com/tos), and acknowledge its [Information Collection Notice](https://substack.com/ccpa#personal-data-collected) and [Privacy Policy](https://substack.com/privacy).

Already have an account? Sign in

# How to accurately predict NBA player stats

### Our technical series continues with three methods for projecting a player's stats

[![Jeremias Engelmann's avatar](https://substackcdn.com/image/fetch/$s_!-2mD!,w_36,h_36,c_fill,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fbucketeer-e05bbc84-baa3-437e-9518-adb32be77984.s3.amazonaws.com%2Fpublic%2Fimages%2F3116fe0b-35a3-492d-934a-d426b820f53c_144x144.png)](https://substack.com/@jeremiasengelmann)[![Royce Webb's avatar](https://substackcdn.com/image/fetch/$s_!PlYi!,w_36,h_36,c_fill,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F670c9428-4d7e-4d83-8aeb-266e044ca85f_512x512.png)](https://substack.com/@roycewebb)

[Jeremias Engelmann](https://substack.com/@jeremiasengelmann) and [Royce Webb](https://substack.com/@roycewebb)

Mar 14, 2026

19

4

Share

[![](https://substackcdn.com/image/fetch/$s_!zvAp!,w_1456,c_limit,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F13d2bbc3-ff3d-442b-8876-fcda4d566556_1456x1008.webp)](https://substackcdn.com/image/fetch/$s_!zvAp!,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F13d2bbc3-ff3d-442b-8876-fcda4d566556_1456x1008.webp)

Player stats are fairly volatile — more volatile than fans realize — as they depend on many external factors and lots of random chance.

Some statistics stabilize quickly, such as 2-point percentage and rebounding rate. Others, like 3-point percentage, can take years to settle.

Naturally, when creating advanced NBA metrics, we want to determine a player’s **true skill level**. Estimating this accurately is the key to building metrics from box-score statistics, similar to Box Plus-Minus (BPM) and similar all-in-one stats.

Today, I’ll cover three methods based on statistical and machine-learning techniques for estimating a player’s true skill level for virtually any individual statistical category.

We can use these methods for percentage-based stats — 3-point percentage is an example — or for per-possession stats, such as assist rate.

Additionally, these methods allow us to create **confidence intervals** — essentially a range in which we’re relatively certain the player’s skill resides.

**Example**

Imagine a rookie coming into the NBA and making 5 of his first 10 attempts from 3-point range. Obviously, if we are projecting his performance forward, it’d be unwise to expect him to continue to make 50% of his 3s.

But what’s our best guess? And how narrow can we make our prediction of his true skill?

When it comes to three-pointers, [previous analysis](https://fansided.com/2014/08/29/long-take-three-point-shooting-stabilize/) has pointed out that 750 three point attempts are necessary before signal outweighs noise.

But that is far from saying the first 750 3s provide no information: We can say more about a player who shot 10-for-20 than about someone who shot 5-for-10.

**Prior information**

Even before a new player enters the league, we have enough data to predict the likely range of his stats — for example, we know that NBA players hit about 36% of their 3-pointers overall, while virtually no players hit more than 50% consistently.

Plotting the distribution of NBA player 3-point shooting in a histogram, we get the following picture, showing a realistic range of 22% to 45%.

[![](https://substackcdn.com/image/fetch/$s_!vaoX!,w_1456,c_limit,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2Ffcf49dcb-6843-4b8c-9ea5-d36a95a31ad4_2048x1162.png)](https://substackcdn.com/image/fetch/$s_!vaoX!,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2Ffcf49dcb-6843-4b8c-9ea5-d36a95a31ad4_2048x1162.png)

For any player, it makes sense to assume that his skill lies somewhere within the above distribution, with the extremes on the left and right being less likely: It’s more likely for an NBA player to be a 36% shooter than a 31% or 41% one.

Depending on the statistic in question, the player distribution can vary greatly. Here is a histogram for blocks per 100 possessions:

[![](https://substackcdn.com/image/fetch/$s_!9cum!,w_1456,c_limit,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F104d1d5c-3c7a-45b3-8d6a-850c1d571d88_2048x1170.png)](https://substackcdn.com/image/fetch/$s_!9cum!,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F104d1d5c-3c7a-45b3-8d6a-850c1d571d88_2048x1170.png)

* * *

**Three different approaches**

**1\. Penalized regression and machine learning**

Most machine learning algorithms — from regression to neural networks — require us to transform the data into an X matrix and a “results vector” called y.

In our 3-point shooting example:

**y:** Holds the outcomes of each shot (makes and misses), coded as ones and zeros.

**X:** Holds the variables. As with Adjusted Plus-Minus (APM), we use “dummy variables” to denote a player’s presence on the court, also represented by ones and zeros.

The number of columns in the X matrix equals the number of players in the dataset, with each column corresponding to one specific player. Each individual 3-point shot — whether a make or a miss — is an “observation” and gets its own row.

For a player who goes 5-for-10, the X-matrix and results vector would look like this:

[![](https://substackcdn.com/image/fetch/$s_!6JCK!,w_1456,c_limit,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2Fb1d27437-6574-4da3-bce0-5c60c250e2c9_1332x804.png)](https://substackcdn.com/image/fetch/$s_!6JCK!,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2Fb1d27437-6574-4da3-bce0-5c60c250e2c9_1332x804.png)

Since the X-matrix is even sparser than the one used in APM — it contains only a single “1” per row — it makes sense to use sparse matrices if your programming language supports them.

If we used a standard least-squares regression, the coefficient for our example player would be 0.5. With no constraint put on the coefficient, it ends up fitting the data perfectly. But we know the 50% figure is not a good prediction of that player’s true skill.

To get more accurate predictions, the methods below use **penalization**. Through internal cross-validation, they determine how strongly to pull coefficients toward the league average, and whether they should penalize strong deviations linearly, quadratically, or a mix between the two. [1](https://jeremiasengelmann.substack.com/p/how-to-accurately-predict-nba-player#footnote-1)

```
clf_el = linear_model.ElasticNetCV()
clf_lasso = linear_model.LassoCV()
clf_ridge = linear_model.RidgeCV(alphas = [..])
clf.fit (X, y)
```

Note that, for many of the ML algorithms to perform better, we need to put everyone’s attempts into X and y, even if we’re interested in the skill of just one player. This will allow the algorithms to more accurately determine the optimal penalization.

Using the above Ridge Regression setup, we get the following estimates for some select players:

Using the [technique laid out by Justin Jacobs](https://squared2020.com/2019/10/03/exercising-error-quantifying-statistical-tests-under-rapm-part-iv/) allows us to also compute the 95% confidence intervals.

Plotting attempts against the uncertainty of each player’s skill estimate, we see how a larger number of attempts leads to less uncertainty but that the downslope flattens out with more attempts.

[![](https://substackcdn.com/image/fetch/$s_!i9-M!,w_1456,c_limit,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2Fa51ddf65-41aa-4e89-93f4-7ace95b240ce_2048x1116.png)](https://substackcdn.com/image/fetch/$s_!i9-M!,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2Fa51ddf65-41aa-4e89-93f4-7ace95b240ce_2048x1116.png)

Initial attempts help us narrow down the player’s true ability more than attempts when we already have a decent sample.

* * *

**Optimizing with weights**

To save memory and processing power, we can take advantage of the fact that many rows in our matrix are identical. Instead of repeating them, we can weight the rows by the number of occurrences.

![](https://substackcdn.com/image/fetch/$s_!Mhfz!,w_1456,c_limit,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2Ff6bfd4b4-7c8a-4fa8-bd3f-4f5558ef139a_1142x262.png)

Python’s sklearn’s Ridge function allows for weighing observations like this:

```
clf.fit(X, y, sample_weights = [.., 5, 5, ..])
```

Or we can weigh them “manually” [2](https://jeremiasengelmann.substack.com/p/how-to-accurately-predict-nba-player#footnote-2):

```
for i in range(0, numpy.shape(X)[0]):
  X[i] *= sqrt(occurances)
  y[i] *= sqrt(occurances)
```

With huge amounts of space saved — instead of thousands of rows per player, we need only two — we can now also use the method for per-possession statistics. To do so, we replace the numerator and denominator from the 3-point analysis — makes and attempts — with blocks and possessions:

As an example, let’s use a player with 20 blocks in 1,000 possessions:

The initial X-matrix stays the same, but the weights change to 20 and 980, with 20 representing the number of possessions with blocks, and 980 representing the possessions without a block.

If we do any of the above regression techniques, we then have to calculate new penalization parameters, since these are going to be different for every statistic.

* * *

**Two ways to further improve projections**

(1)

In our [technical article explaining RAPM](https://www.roycewebb.com/p/nba-adjusted-plus-minus-how-to-build), we showed how to incorporate priors — an initial guess about our variables. Depending on the statistic, this can be a helpful tool.

Take, for instance, block rate. If we create two histograms — one for the taller half of the NBA, and one for the shorter half — we can easily see that the distribution appears to be dependent on height.

[![](https://substackcdn.com/image/fetch/$s_!sc2B!,w_1456,c_limit,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F04900c2a-cb93-490a-acab-ceff38bb1d57_2048x1169.png)](https://substackcdn.com/image/fetch/$s_!sc2B!,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F04900c2a-cb93-490a-acab-ceff38bb1d57_2048x1169.png)

Other stats, like steals or points, might show distributions dependent on age.

So, rather to have an implied “zero” prior for everyone, it seems intuitive to create individual priors based on player attributes.

Some considerations have to be made regarding how to model these relationships, such as deciding on the size of the buckets.

(2)

A technique that aims to estimate a player’s skill level “in a vacuum” (as if he were playing for an average team) is to adjust for impact of teammates.

Most people would agree, for instance, that it’s easier to sport a good shooting percentage when playing with Nikola Jokić or Luka Dončić compared to playing on this year’s Wizards team. And playing alongside Victor Wembanyama might cost his Spurs teammates some defensive rebounds.

To adjust for this, we can introduce a second set of variables to our X-matrix.

The first set denotes the player’s own ability.

The second set of variables has the same size: the total number of players. But the dummy variables within this subset denote whether a specific teammate was on the court.

![](https://substackcdn.com/image/fetch/$s_!wIpP!,w_1456,c_limit,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F66bf79e1-ac68-4505-9e99-1ab3bd2f5d89_1588x228.png)

The coefficients of these new variables denote the size of each player’s **teammate effect**.

Using cross-validation, we can compute different penalization values for each variable type.

When we run this analysis for points-per-shot, we see several high-usage players at the top when it comes to positively influencing their teammates’ efficiency:

**2\. Using combined probabilities**

For this method, we are going to use the information represented in the 3-point percentage histogram above.

We can easily compute the average and standard deviation for the above player population using traditional methods, but let’s use a probabilistic method — Monte Carlo simulation — to compute these two numbers, as the method will come in handy later:

Using a (uniform) random number generator, we draw a number on the histogram’s X-axis and create two lists:

1. Contains the 3-point percentage drawn (the number on the x-axis)

2. Contains the probability of that 3-point percentage, according to the histogram (the number on the y-axis). This second list can be viewed as **weights**.


We then calculate a weighted average and standard deviation. This will lead to the exact same results as usual methods, assuming we draw a sufficient number of times.

But so far, we haven’t made use of the 3-point data of the player in question. To do so, we have to modify the second list:

For every number drawn from the x-axis, we compute the probability of this number leading to the exact number of makes, given the number of attempts.

Taking our example player who went 5-for-10 on 3s:

If we first draw “37%” on the x-axis, we compute the probability of a 37% shooter going 5-for-10, and so on. The probability of drawing 37% multiplied by the probability of a 37% shooter going 5-for-10 is one of the new weights in our second list.

The first part of the weights stems from our knowledge about the population, while the second part of the weights stems from the data of the player in question.

With the new weights, we can once again compute a weighted average — a best guess for the player’s true 3p% — and a standard deviation to derive a confidence interval.

* * *

**3\. Using the PyMC library**

The above mentioned Ridge Regression implicitly assumed a prior of zero (=average) for every variable, and tends to force a Gaussian distribution on the coefficients.

PyMC - a probabilistic programming library for Python, which can be used for Bayesian statistical modeling - allows for a wider variety of prior distributions, which we’ll have to explicitly specify.

For example, the case has often been made that NBA player impact doesn’t follow a Normal-, but rather a Half-Normal distribution, i.e. only the right-hand side of a Normal distribution.

In PyMC, we can specify a 3p% model like this:

```
with pm.Model():
  p = pm.Normal(”p”, mu = mean, sigma = stdev, shape=(1,))
  y = pm.Binomial(’y’, n = attempts, p = p, observed = makes, shape=(1,))
  idata = pm.sampling_jax.sample_numpyro_nuts()
print (idata.posterior[’p’])
```

- _y_ represents the likelihood, which follows a [binomial distribution, defined as “a discrete probability distribution of the number of successes in a sequence of](https://en.wikipedia.org/wiki/Binomial_distribution) _[n](https://en.wikipedia.org/wiki/Binomial_distribution)_ [independent” yes/no experiments](https://en.wikipedia.org/wiki/Binomial_distribution).

- _p_ is our prior. While a normal distribution was chosen above, there are [lots of probability distributions to potentially choose from](https://www.pymc.io/projects/docs/en/stable/api/distributions.html). The PyMC function `find_constrained_prior`can help in finding reasonable priors.


Compared to the other methods, this one is a lot more flexible, also allowing hierarchical modeling, e.g. putting priors on priors. The downside is that runtime can be manyfold that of e.g. Ridge Regression.

[1](https://jeremiasengelmann.substack.com/p/how-to-accurately-predict-nba-player#footnote-anchor-1)

We can potentially throw the above set of (X, y) into a huge variety of ML algorithms. These are just some examples.

[2](https://jeremiasengelmann.substack.com/p/how-to-accurately-predict-nba-player#footnote-anchor-2)

y will have to be mean subtracted before the weighing occurs

* * *

#### Subscribe to Jerry’s Newsletter

Launched 2 years ago

Basketball Analytics

Subscribe

By subscribing, you agree to Substack's [Terms of Use](https://substack.com/tos), and acknowledge its [Information Collection Notice](https://substack.com/ccpa#personal-data-collected) and [Privacy Policy](https://substack.com/privacy).

[![Noname's avatar](https://substackcdn.com/image/fetch/$s_!ZKPw!,w_32,h_32,c_fill,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F57a48604-d0a4-4853-9b52-5e7e1319b85a_144x144.png)](https://substack.com/profile/85184633-noname)[![Daniel M's avatar](https://substackcdn.com/image/fetch/$s_!wdPi!,w_32,h_32,c_fill,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2Fe88c7198-d5c1-42a5-aa1f-32c1be172cf4_500x500.png)](https://substack.com/profile/431154365-daniel-m)[![Thomas Schmidt's avatar](https://substackcdn.com/image/fetch/$s_!HNEy!,w_32,h_32,c_fill,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F99da5429-a798-410b-8d7f-6715fc68f051_144x144.png)](https://substack.com/profile/277684578-thomas-schmidt)[![DG's avatar](https://substackcdn.com/image/fetch/$s_!5ugL!,w_32,h_32,c_fill,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F57db3566-e5f8-435e-94fe-8d5b19c0d7f7_750x748.jpeg)](https://substack.com/profile/172617060-dg)[![Nuno Bastos's avatar](https://substackcdn.com/image/fetch/$s_!wIw7!,w_32,h_32,c_fill,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F00e6c95f-6667-4e90-bf0c-63b15d6f07eb_640x640.png)](https://substack.com/profile/185737176-nuno-bastos)

19 Likes

19

4

Share

#### Discussion about this post

CommentsRestacks

![User's avatar](https://substackcdn.com/image/fetch/$s_!TnFC!,w_32,h_32,c_fill,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack.com%2Fimg%2Favatars%2Fdefault-light.png)

[![Wizards Points's avatar](https://substackcdn.com/image/fetch/$s_!DTTt!,w_32,h_32,c_fill,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2Ffc5b6814-9c49-468c-b85c-c6d9f8f2db43_400x400.png)](https://substack.com/profile/4706703-wizards-points?utm_source=comment)

[Wizards Points](https://substack.com/profile/4706703-wizards-points?utm_source=substack-feed-item)

[Mar 14](https://jeremiasengelmann.substack.com/p/how-to-accurately-predict-nba-player/comment/227699585 "Mar 14, 2026, 9:39 AM")

Liked by Jeremias Engelmann

A good reminder that I need to break my Stan habit and play around with PyMC more. I like Stan for the ease of fitting hierarchical priors to each parameter which builds on what you laid out. Great explanations here and I appreciate the code snippets!

Like (2)

Reply

Share

[1 reply by Jeremias Engelmann](https://jeremiasengelmann.substack.com/p/how-to-accurately-predict-nba-player/comment/227699585)

[![copans's avatar](https://substackcdn.com/image/fetch/$s_!GCvZ!,w_32,h_32,c_fill,f_auto,q_auto:good,fl_progressive:steep/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F18801f1f-178b-4633-b185-3a0a4ce39a23_144x144.png)](https://substack.com/profile/841501-copans?utm_source=comment)

[copans](https://substack.com/profile/841501-copans?utm_source=substack-feed-item)

[Mar 14](https://jeremiasengelmann.substack.com/p/how-to-accurately-predict-nba-player/comment/227899311 "Mar 14, 2026, 5:55 PM")

When factoring in point differential, do you try to normalize or dampen extremes of point differential? With new numbers of teams tanking it does seem we get more lopsided victories. OKC is an historically great team but I suspect the Plus Minus available to their players increases because a there are more teams tanking. Just a theory.

Like

Reply

Share

[1 reply by Jeremias Engelmann](https://jeremiasengelmann.substack.com/p/how-to-accurately-predict-nba-player/comment/227899311)

[2 more comments...](https://jeremiasengelmann.substack.com/p/how-to-accurately-predict-nba-player/comments)

TopLatestDiscussions

[ESPN just released NET points, a new NBA metric. Here's how to DIY.](https://jeremiasengelmann.substack.com/p/espn-just-released-net-points-a-new)

[The full recipe, plus the advanced data you'll need](https://jeremiasengelmann.substack.com/p/espn-just-released-net-points-a-new)

Mar 7, 2025•[Jeremias Engelmann](https://substack.com/@jeremiasengelmann)

46

3

4

![](https://substackcdn.com/image/fetch/$s_!9XC5!,w_320,h_213,c_fill,f_auto,q_auto:good,fl_progressive:steep,g_center/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F20ce9d98-9bf8-4574-b465-a4ccb9370c7a_1260x660.png)

[NBA Adjusted Plus-Minus: How to Build It, plus Pro Tips and Tricks](https://jeremiasengelmann.substack.com/p/nba-adjusted-plus-minus-how-to-build)

[Methods for creating the best possible player metric](https://jeremiasengelmann.substack.com/p/nba-adjusted-plus-minus-how-to-build)

Jan 20•[Jeremias Engelmann](https://substack.com/@jeremiasengelmann)

35

2

1

![](https://substackcdn.com/image/fetch/$s_!_2bZ!,w_320,h_213,c_fill,f_auto,q_auto:good,fl_progressive:steep,g_center/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F214ab3ee-7695-41db-a8bc-611c3c4ff124_1536x895.png)

[Did the Lakers Make an Actual Good Trade?](https://jeremiasengelmann.substack.com/p/did-the-lakers-make-an-actual-good)

[Why this looks like a win for the Lakers ... and reasons for concern](https://jeremiasengelmann.substack.com/p/did-the-lakers-make-an-actual-good)

Dec 30, 2024•[Jeremias Engelmann](https://substack.com/@jeremiasengelmann)

2

![](https://substackcdn.com/image/fetch/$s_!gOfV!,w_320,h_213,c_fill,f_auto,q_auto:good,fl_progressive:steep,g_center/https%3A%2F%2Fsubstack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2F6bfa5203-0e12-4393-b17a-2ad815f546ed_1529x1080.jpeg)

See all

### Ready for more?

Subscribe