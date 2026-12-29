- [Home](https://gregorygundersen.com/)
- [Blog](https://gregorygundersen.com/blog)
- [RSS](https://gregorygundersen.com/feed.xml)

# Bayesian Online Changepoint Detection

#### Adams and MacKay's 2007 paper, "Bayesian Online Changepoint Detection", introduces a modular Bayesian framework for online estimation of changes in the generative parameters of sequential data. I discuss this paper in detail.

### Published

13 August 2019

## Introduction

Given sequential data such as stock market prices or streaming stories in a newswire, we might be interested in when these data change in some way, such as a stock price falling or the document topics shifting. If we view our data as observations from a generative process, then we care about when the generative parameters change. An abrupt change in these parameters is called a _changepoint_, and _changepoint detection_ is the modeling and inferring of these events.

The goal of this post is to explain Ryan P. Adams and David J.C. MacKay’s technical report on Bayesian online changepoint detection [(Adams & MacKay, 2007)](https://gregorygundersen.com/blog/2019/08/13/bocd/#adams2007bayesian) in my own words, and to work through the framework and code for a particular model. While I focus my discussion on Adams and MacKay’s paper, [(Fearnhead & Liu, 2007)](https://gregorygundersen.com/blog/2019/08/13/bocd/#fearnhead2007line) is a similar model for the same problem, and it is worth reading as a comparison.

Understanding this post will require understanding [conjugacy](https://gregorygundersen.com/blog/2019/03/16/conjugacy/) and the [exponential family](https://gregorygundersen.com/blog/2019/03/19/exponential-family/). The example implementation requires understanding [Bayesian inference for the Gaussian](https://gregorygundersen.com/blog/2019/04/04/bayesian-gaussian/).

## Model

Let xt​∈Rd denote the t-th observation in a data sequence, and let xs:t​ denote the sequence xs​,xs+1​,…,xt−1​,xt​ for s≤t. We assume that our T data points x1:T​ can be partitioned such that the data within each partition are i.i.d. samples from some distribution; this is the _product partition_ model [(Barry & Hartigan, 1992)](https://gregorygundersen.com/blog/2019/08/13/bocd/#barry1992product). Formally, let θ(p) denote the generative parameters for partition p and θ0​ denote the hyperprior. Then θ(p)∼p(θ0​) are i.i.d. for partitions p=1,2,…,P (Figure 1a).

![](https://gregorygundersen.com/image/bocd/conceptual_diagram.png)

Figure 1. Conceptual diagrams of **(a)** synthetic data partitioned by two changepoints—the changepoint for the third partition is unknown—and **(b)** the associated run length rt​ as a function of time t. Changepoints occur between partitions, and rt​ drops to 0 at a changepoint.


Bayesian online changepoint detection works by modeling the time since the last changepoint, called the _run length_. The run length at time t is denoted rt​. Logically, it can take one of two values,

rt​={0rt−1​+1​if changepoint at time telse.​

In words, the run length only ever increases by one or drops to zero (Figure 1b). The transition probabilities are modeled by the _changepoint prior_ p(rt​∣rt−1​), which is the assumption that rt​ is conditionally independent of everything else given rt−1​.

Ultimately, we want to infer both the run-length posterior distribution p(rt​∣x1:t​) and the _posterior predictive distribution_ p(xt+1​∣x1:t​) so that we can predict the next data point given all the data we have seen so far.

## Recursive RL posterior estimation

In Bayesian inference, if D is a set of N i.i.d. observations {xn​}n=1N​ and θ are model parameters, then the _posterior predictive distribution_ over a new observation x^ is

p(x^∣D)=∫∣∣∣∣​p(x^∣θ)​Model​∣∣∣∣​p(θ∣D)​Posterior​dθ.

In words, we weigh our probabilistic model’s predictions by our posterior uncertainty of the model’s parameters. Marginalization means doing this for every possible parameter value. In Bayesian online changepoint detection, this posterior takes a slightly different form. The posterior predictive is the probability of the next data point, xt+1​, given the observations so far, x1:t​, and it is computed by marginalizing out the run length rt​,

p(xt+1​∣x1:t​)​=rt​∑​p(xt+1​,rt​∣x1:t​)=rt​∑​∣∣∣∣​p(xt+1​∣rt​,x(ℓ))​UPM predictive​∣∣∣∣​p(rt​∣x1:t​)​RL posterior​.​(1)

We use x(ℓ) to denote all observations associated with rt​=ℓ. If this is confusing, think of rt​=ℓ as a hypothesis that a changepoint occurred ℓ time steps ago. Thus, only data within the past ℓ time points should contribute to our predictive distribution over xt+1​. This notation is a little sloppy, and we could write equation 1 more explicitly as

p(xt+1​∣x1:t​)=ℓ=0∑t​p(xt+1​∣rt​=ℓ,x(t−ℓ):t​)p(rt​=ℓ∣x1:t​).

While Adams and MacKay refer to the term analogous to “model” as a “marginal predictive”, I will use _underlying probabilistic model (UPM) predictive_ to clearly disambiguate it from other predictives in this discussion. In the next section, we will see how to efficiently compute this term. For now assume that it is straightforward.

If we can compute the UPM predictive, then we just need to compute the RL posterior, which is proportional to the joint,

p(rt​∣x1:t​)=∑rt′​​p(rt′​,x1:t​)p(rt​,x1:t​)​.(2)

We can write this joint recursively as

p(rt​,x1:t​)​=rt−1​∑​p(rt​,rt−1​,xt​,x1:t−1​)=rt−1​∑​p(rt​,xt​∣rt−1​,x1:t−1​)p(rt−1​,x1:t−1​)=rt−1​∑​p(xt​∣rt​,rt−1​​,x(ℓ))p(rt​∣rt−1​,x1:t−1​​)p(rt−1​,x1:t−1​)​

The first two steps are just marginalization and the chain rule. However, the third step is trickier because it only holds if our modeling assumptions are made. Both of these equations

p(rt​∣rt−1​,x1:t−1​)p(xt​∣rt​,rt−1​,x1:t−1​)​=p(rt​∣rt−1​),=p(xt​∣rt​,x(ℓ))​

fall out of our modeling assumptions. Summarizing and annotating the derivation, we have

p(rt​,x1:t​)=rt−1​∑​∣∣∣∣​p(xt​∣rt​,x(ℓ))​UPM predictive​∣∣∣∣​p(rt​∣rt−1​)​Changepoint prior​∣∣∣∣​p(rt−1​,x1:t−1​)​Message​.(3)

We now have a recursive algorithm for computing the RL posterior. The algorithm is recursive because after we compute the joint distribution p(rt−1​,x1:t−1​), we can forward message-pass this distribution’s mass to the calculation for p(rt​,x1:t​). Of course, a recursive algorithm must define its initial conditions (what is p(r0​)?), and we will address this [later](https://gregorygundersen.com/blog/2019/08/13/bocd/#initial-conditions).

As an aside, when I first read the paper, Equation 3 seemed as if it arose _ex nihilo_. In my mind, the authors dreamed up rt​, knew to marginalize out rt−1​, and _voilà!_ a recursive algorithm. In fact, Equation 3 is similar to the _forward algorithm_ for hidden Markov models. In this context, rt​ is the latent variable, and there are no generative parameters. [Wikipedia’s derivation](https://en.wikipedia.org/wiki/Forward_algorithm#Algorithm) is quite clear; for stable reference, consult either [(Bishop, 2006)](https://gregorygundersen.com/blog/2019/08/13/bocd/#bishop2006pattern) or [(Murphy, 2012)](https://gregorygundersen.com/blog/2019/08/13/bocd/#murphy2012machine).

It is useful to think about this recursive algorithm visually. Borrowing language from the paper, we can visualize the message-passing algorithm as living on a trellis (Figure 2). At each time point, mass is either passed “upward” such that the run-length is incremented or “downward” where it is truncated to zero. At each time point t, the discrete RL posterior distribution has support over t+1 values.

![](https://gregorygundersen.com/image/bocd/message_passing.png)

Figure 2. Diagram of the message-passing algorithm. Each node has associated mass. For example, the probability of p(r4​=2,x1:4​) is associated with the node indexed by t=4 and rt​=2.


This observation has an important algorithmic consequence. When we compute what Adams and MacKay call the _growth probabilities_ or the probability that the run-length increases, the summation in Equation 3 disappears because each term in the summation is zero except when rt​=rt−1​+1. It is only when calculating the _changepoint probabilities_, when the mass is passed downwards, that we sum over previous joint probabilities.

In summary, provided we can compute the UPM predictive and the changepoint prior in Equation 3 and can initialize our recursive algorithm, we will have everything we need for both inference and prediction. Let’s tackle these in that order.

## Underlying probabilistic model

Computing the UPM predictive leverages conjugacy and the exponential family. In principle, one could abbreviate this section as most of it is not methodologically novel to the paper. However, when I first read the paper, computing the UPM predictive was not obvious to me, and I will go into detail to explain it.

We assume our model is from an exponential family (EF) member with parameters η. To compute p(xt+1​∣rt​=ℓ,x(ℓ)), we could integrate over the model’s parameters,

∣∣∣∣​p(xt+1​∣rt​,x(ℓ))​UPM predictive​=∫∣∣∣∣​p(xt+1​∣η)​EF model​∣∣∣∣​p(η∣rt​,x1:t​)​EF posterior​dη.(4)

We know the EF model in Equation 4 because it is by construction; we can decide that our data is best modeled by any member of the exponential family. But what is our EF posterior and how do we compute this integral? A useful fact about exponential family models is that we can avoid computing these integrals directly.

### Posterior predictive for conjugate models

Before discussing the exponential family, let’s review the prior predictive for any conjugate model. Let D be our observations, x^ be a new observation, θ be our parameters, and α be our hyperparameters. The _prior predictive distribution_ is the distribution on x^ given α marginalized over θ,

p(x^∣α)=∫∣∣∣∣​p(x^∣θ)​Model​∣∣∣∣​p(θ∣α)​Prior​dθ.

Since our prior on θ is conjugate, we know that

p(θ∣D,α)=p(θ∣α′)

for some different hyperparameters α′. This is not a deep statement; we are just observing that if we are using a conjugate prior, then the prior is same functional form as the posterior. This implies

p(x^∣D,α)​=∫p(x^∣θ)p(θ∣D,α)dθ=∫p(x^∣θ)p(θ∣α′)dθ=p(x^∣α′).​

Thus, the posterior predictive is the same as the prior predictive but with hyperparameter α′ instead of α. If we can compute α′, we can compute the posterior predictive _without integration_ and _without computing the posterior_ p(θ∣D,α). And conjugate-exponential models allow us to efficiently compute α′.

### Posterior predictive for exponential family models

Now let’s discuss the prior predictive for the exponential family. Recall that the general form for any member of the exponential family is

p(x∣η)=h(x)g(η)exp{η⊤u(x)}

where η is the _natural parameter_, h(x) is the _underlying measure_, u(x) is the _sufficient statistic_ of the data, and g(η) is a _normalizer_. The conjugate prior with hyperparameters ν and χ is

p(η∣χ,ν)=f(χ,ν)g(η)νexp{η⊤χ}

where f(χ,ν) depends on the form of the exponential family member and η and g(η) are the same as before. If we multiply the likelihood times the prior to get the posterior, we have

p(η∣X,χ,ν)​=∣∣∣∣∣∣​((i=1∏N​h(xn​))g(η)nexp{η⊤n=1∑N​u(xn​)})​Likelihood​∣∣∣∣∣∣​(f(χ,ν)g(η)νexp{η⊤χ})​Prior​=(i=1∏N​h(xn​))f(χ,ν)g(η)N+νexp{η⊤n=1∑N​u(xn​)+η⊤χ}.​

Since the first N+1 terms are constant with respect to η, we can write

p(η∣X,χ,ν)∝g(η)N+νexp{η⊤(n=1∑N​u(xn​)+χ)}.

Note that this is the same exponential family form as the prior, with parameters:

ν′χ′​=νprior​+N=χprior​+n=1∑N​u(xn​).​(5)

In other words, we have an efficient way to compute the updated hyperparameters ν′ and χ′, which allow us to compute the posterior predictive (Equation 3) without integration and without computing the posterior over η. This is what Adams and MacKay mean when they write,

> This \[UPM predictive\] distribution, while generally not itself an exponential-family distribution, is usually a simple function of the sufficient statistics.

Importantly, these sufficient statistics are additive and can therefore be computed sequentially.

### Message-passing parameters

The upshot of the previous subsection is that rather than computing the UPM predictive by computing the EF posterior and integrating out the parameters, we just need to keep track of the exponential family parameters by time t−1 to make a prediction at time t. Recall that at each time point t, rt−1​ can take t possible values (Figure 2). Let νt−1(ℓ)​ and χt−1(ℓ)​ denote exponential family parameters at time t when rt−1​ takes value ℓ, then

p(xt​∣rt−1​=ℓ,x(ℓ))denoted byp(xt​∣νt−1(ℓ)​,χt−1(ℓ)​).

While Adams and MacKay do not describe it this way in the paper, I find it useful to imagine the parameter updates as another message-passing algorithm living on a trellis of possible run lengths, similar to Figure 2 (Figure 3).

![](https://gregorygundersen.com/image/bocd/parameter_updates.png)

Figure 3. Diagram of the parameter updates living on a trellis of possible values. **(Left)** The ν parameters are always incremented by 1, while **(Right)** the χ parameters are always incremented by the sufficient statistic of the next observation.


At each time point t, we want to model a new possible run-length. In this case, each parameter value is just its prior. Otherwise, we compute νt(ℓ)​ and χt(ℓ)​ for each run length value rt​=ℓ by message-passing up the trellis. Formally,

νt(0)​χt(0)​νt(ℓ)​χt(ℓ)​​=νprior​=χprior​=νt−1(ℓ−1)​+1=χt−1(ℓ−1)​+u(xt​).​(6)

## Changepoint prior

The changepoint prior allows us to encode our knowledge about our data’s changepoints into the model. Let T be a discrete, nonnegative random variable for the current run length. Let f(τ) denote the probability that the current run length is τ. Let S(τ) be the _survival function_ at τ, which is the probability that T takes a value greater than τ or

S(τ)=P{T≥τ}=τ′=τ∑∞​f(τ′)

Then _hazard function_ H(τ) is

H(τ)=S(τ)f(τ)​.

The hazard function quantifies the answer to the question: “Provided a changepoint has not occurred by run length τ, what is the probability that it will occur at τ?” The actual form of the hazard function clearly depends on the distribution of T (Figure 4).

![](https://gregorygundersen.com/image/bocd/changepoint_prior.png)

Figure 4. Diagram of the probability H(τ) for a hypothetical prior distribution f(τ).


Our modeling assumption is that our changepoint prior is

p(rt​∣rt−1​)=⎩⎪⎪⎨⎪⎪⎧​H(rt−1​+1)1−H(rt−1​+1)0​if rt​=0if rt​=rt−1​+1otherwise.​(7)

For Equation 7, we only need to compute two cases. The first case is the probability of a changepoint, which is just the hazard function. The second case is the probability that a changepoint does not occur, which is just one minus the probability of a changepoint. This prior is computationally efficient because we only have two cases with nonzero mass, and we only need to compute the hazard function once to compute both cases.

If T is a geometric random variable with a probability of success p, then H(τ)=p [(Forbes et al., 2011)](https://gregorygundersen.com/blog/2019/08/13/bocd/#forbes2011statistical). This kind of process is called _memoryless_ because the hazard function does not depend on time.

## Initial conditions

Earlier, we punted on discussing the initial conditions of our recursive algorithm,

p(r0​=0,x1:t​=∅)=p(r0​=0).

We now have the notation to address this question. We have two scenarios. The first scenario is that a changepoint occurred just before the first data point is observed or p(r0​=0)=1. This may not be the most realistic modeling assumption, but it is simple to implement.

The second scenario is that the first changepoint is in the future but we have access to some recent data. The example Adams gives is that of climate change. We have access to historic and current climate data and hypothesize that a changepoint will occur in the future. In this case, the prior over the initial run length is the normalized survival function

p(r0​=τ)=Z1​τ′=τ+1∑∞​f(τ′)

where Z is an appropriate normalizing constant. In words, this is all the mass in the _future_ (note the sum starts at τ+1, not τ) divided by all the mass of the distribution f(⋅). The greater the value of τ, the more mass the sum accumulates or the higher the probability that a changepoint will occur by some large τ.

## Sequential inference algorithm

We are now prepared to understand Bayesian online changepoint detection in algorithmic detail. This algorithm estimates the RL posterior distribution and performs prediction at each time point t. Let’s walk through the paper’s Algorithm 1 with annotations as needed:

01. **Set priors and initial conditions.**

    p(r0​)ν1(0)​χ1(0)​t​={1p(r0​=τ)​if changepoint at time t=0else​=νprior​=χprior​=1.​

02. **Observe new datum xt​.**

03. **Compute UPM predictive probabilities.** This calculation is for each possible run length value ℓ,

    πt−1(ℓ)​=p(xt​∣νt−1(ℓ)​,χt−1(ℓ)​).

    At time t−1, there are t possible run lengths; we forward message-pass the mass for these values up the trellis to compute the UPM predictive over xt​; therefore there are t probabilities πt−1(ℓ)​.

04. **Compute growth probabilities.** The _growth probabilities_ are the probabilities p(rt​=rt−1​+1,x1:t​) for each possible run length value. To compute the probability for a specific value rt​=ℓ, Equation 3 is

    p(rt​=ℓ,x1:t​)=p(rt−1​,x1:t−1​)πt−1(ℓ)​(1−H(rt−1​)).

    Note that there is no sum over rt−1​ because for a given run length, the only valid “growth value” is rt−1​=ℓ−1.

05. **Compute changepoint probability.** The _changepoint probability_ is the probability that the run length drops to 0. Again using Equation 3, we see

    p(rt​=0,x1:t​)=rt−1​∑​p(rt−1​,x1:t−1​)πt−1(ℓ)​H(rt−1​).

    In this case we have a sum over rt−1​ because rt−1​ can take any value between 0 and t.

06. **Compute the evidence.** This is just the normalizer in Equation 2.

07. **Compute the RL posterior.** Equation 2.

08. **Update sufficient statistics.** Equation 6.

09. **Perform Prediction.** Equation 1.

10. **Set t=t+1. Return to Step 2.**


## A complete example

Now let’s work through a complete example and implementation of the algorithm. Consider the sequence of T=200 i.i.d. observations, D={xt​}t=1T​, in Figure 5a. The groundtruth changepoints are denoted with red dashed lines. We might guess that these data look approximately Gaussian distributed and that while the mean μ sometimes changes, the variance σ2 looks fairly consistent. Thus, to model these data, let’s use a Gaussian model with unknown μ and fixed precision λ=1/σ2. The posterior predictive (the UPM predictive) for this model is

p(x^∣D)=N(x^∣μT​,λ1​+λT​1​)

where x^∈R is a new observation and μT​ and λT​ are defined as

μT​λT​​=λprior​T​+λ1​λμprior​​+λprior​∑t=1T​xt​​​=λprior​+Tλ​

See my post on [Bayesian Inference for the Gaussian](https://gregorygundersen.com/blog/2019/04/04/bayesian-gaussian/#estimating-mu-with-known-sigma2) or [(Murphy, 2007)](https://gregorygundersen.com/blog/2019/08/13/bocd/#murphy2007conjugate) for a complete derivation. To make the algebra easier, assume that λ=λprior​=1; then we have

μT​λT​​=T+1μprior​+∑t=1T​xt​​=λprior​+T​

In changepoint detection, the number of samples T is just the current time point t. So the parameter updates for μt(ℓ)​ and λt(ℓ)​ as t increases are

μ0(ℓ)​μ1(ℓ)​μ2(ℓ)​μ3(ℓ)​λ0(ℓ)​λ1(ℓ)​λ2(ℓ)​λ3(ℓ)​​=μprior(ℓ)​=2μ0​+x1​​=32μ1​+x2​​=43μ2​+x3​​…=λprior(ℓ)​=1+λ1(ℓ)​=1+λ2(ℓ)​=1+λ3(ℓ)​…​

In both instances, the parameter update is a simple function of the previous parameters and the next data point.

![](https://gregorygundersen.com/image/bocd/rl_posterior.png)

Figure 5. **(Top)** Synthetic data generated from a Gaussian distribution with fixed variance and a changing mean. Groundtruth changepoints are denoted with red dashed lines. **(Bottom)** The RL posterior at each time step using a logarithmic color scale. Darker indicates higher probability. The saw-toothed red line is the max probability at each time point.


To make things easy, let’s assume a memoryless hazard function, H(τ)=1/60 because we see three changepoints in 200 data points. The actual changepoint probability I used to generate the data was 1/80. It is beyond the scope of this post, but clearly this hazard function is an important hyperparameter.

Now we are ready for code. While we have leveraged a lot of conceptual machinery, the code is strikingly simple:

```
import numpy as np
from   scipy.stats import norm

R        = np.zeros((T+1, T+1))
R[0, 0]  = 1
max_R    = np.empty(T+1)
max_R[0] = 1

H           = 1/60
mu_params   = np.array([mu0])
lamb_params = np.array([lamb0])

rl_pred = lambda x, mu, lamb: norm.pdf(x, mu, 1/lamb + 1)

for t in range(1, T+1):
    x = data[t-1]

    pis = np.array([rl_pred(x, mu_params[i], lamb_params[i]) for i in range(t)])

    R[t, 1:t+1] = R[t-1, :t] * pis * (1-H)
    R[t, 0]     = sum(R[t-1, :t] * pis * H)
    R[t, :]    /= sum(R[t, :])

    max_R[t] = np.argmax(R[t, :])

    offsets     = np.arange(1, t+1)
    mu_params   = np.append([mu0], (mu_params * offsets + x) / (offsets + 1))
    lamb_params = np.append([lamb0], lamb_params + 1)
```

Note that the above code is a _didactic snippet_, i.e. you cannot paste this into a file and run it. For a complete example, see my [GitHub](https://github.com/gwgundersen/bocd/). We can visualize the results of this algorithm by plotting both the RL posterior and the max posterior value (Figure 5b).

Finally, note that Bayesian online changepoint detection is a modular algorithm because both computing the UPM predictive and updating the parameters could be methods on a distribution class that keeps track of the state of its own parameters. Adams notes this in the paper by saying that the framework delineates “between the implementation of the changepoint algorithm and the implementation of the model.”

## Conclusions

Bayesian online changepoint detection is a modular Bayesian framework for online estimation of changepoints. It models changes in the generative parameters of data by estimating the posterior over the run length, and it leverages conjugate-exponential models to achieve modularity and efficient parameter estimation. The method is _Bayesian_ in that the changepoint prior allows us to encode knowledge about the world and it models uncertainty about θ, and it is _online_ because it computes the RL posterior at each time step using only previously seen data.

This paper is from 2007, and I am not up-to-date on the literature on extending this work. However, I would guess that key areas for future work would be addressing the memory usage, which grows quadratically with T; robustly handling a misspecified model or prior; and developing approximate inference routines for non-conjugate models.

### Acknowledgements

I thank [Diana Cai](http://www.dianacai.com/) for giving me an introductory overview of this model and providing working code and [Ryan Adams](https://www.cs.princeton.edu/~rpa/) for answering questions about the paper.

1. Adams, R. P., & MacKay, D. J. C. (2007). Bayesian online changepoint detection. _ArXiv Preprint ArXiv:0710.3742_.
2. Fearnhead, P., & Liu, Z. (2007). On-line inference for multiple changepoint problems. _Journal of the Royal Statistical Society: Series B (Statistical Methodology)_, _69_(4), 589–605.
3. Barry, D., & Hartigan, J. A. (1992). Product partition models for change point problems. _The Annals of Statistics_, 260–279.
4. Bishop, C. M. (2006). _Pattern Recognition and Machine Learning_.
5. Murphy, K. P. (2012). _Machine learning: a probabilistic perspective_. MIT press.
6. Forbes, C., Evans, M., Hastings, N., & Peacock, B. (2011). _Statistical distributions_. John Wiley & Sons.
7. Murphy, K. P. (2007). Conjugate Bayesian analysis of the Gaussian distribution. _Def_, _1_(2\\sigma2), 16.