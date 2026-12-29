[![Jane Street Blog logo](https://blog.janestreet.com/static/img/header.png)](https://blog.janestreet.com/)

- [Home](https://blog.janestreet.com/)
- [All Posts](https://blog.janestreet.com/archive)
- [Machine Learning](https://blog.janestreet.com/machine-learning)
- [Authors Index](https://blog.janestreet.com/authors)
- [Jane Street](http://www.janestreet.com/)
- [Subscribe to email updates](https://blog.janestreet.com/a-study-of-sequence-weighting-at-scale/#)


### Subscribe to Email Updates

- [Featured Reads](https://blog.janestreet.com/a-study-of-sequence-weighting-at-scale/#)

  - [![](https://blog.janestreet.com/using-ascii-waveforms-to-test-hardware-designs/scientist_testing.jpg)\\
    \\
    * * *\\
    \\
    Read more\\
    \\
    * * *\\
    \\
    Using ASCII waveforms to test hardware designs](https://blog.janestreet.com/using-ascii-waveforms-to-test-hardware-designs/)
  - [![](https://blog.janestreet.com/finding-memory-leaks-with-memtrace/memory-leak.jpg)\\
    \\
    * * *\\
    \\
    Read more\\
    \\
    * * *\\
    \\
    Finding memory leaks with Memtrace](https://blog.janestreet.com/finding-memory-leaks-with-memtrace/)

- [Tags](https://blog.janestreet.com/a-study-of-sequence-weighting-at-scale/#)

  - [async](https://blog.janestreet.com/tag/async)
  - [book](https://blog.janestreet.com/tag/book)
  - [c](https://blog.janestreet.com/tag/c)
  - [camlp4](https://blog.janestreet.com/tag/camlp4)
  - [code-review](https://blog.janestreet.com/tag/code-review)
  - [comments](https://blog.janestreet.com/tag/comments)
  - [compiler](https://blog.janestreet.com/tag/compiler)
  - [core](https://blog.janestreet.com/tag/core)
  - [hackerschool](https://blog.janestreet.com/tag/hackerschool)
  - [hg](https://blog.janestreet.com/tag/hg)
  - [incremental](https://blog.janestreet.com/tag/incremental)
  - [internship](https://blog.janestreet.com/tag/internship)
  - [interviewing](https://blog.janestreet.com/tag/interviewing)
  - [machine-learning](https://blog.janestreet.com/tag/machine-learning)
  - [ocaml](https://blog.janestreet.com/tag/ocaml)
  - [parallel-programming](https://blog.janestreet.com/tag/parallel-programming)
  - [performance](https://blog.janestreet.com/tag/performance)
  - [ppx](https://blog.janestreet.com/tag/ppx)
  - [real-world-ocaml](https://blog.janestreet.com/tag/real-world-ocaml)
  - [registers](https://blog.janestreet.com/tag/registers)
  - [speed](https://blog.janestreet.com/tag/speed)
  - [ui](https://blog.janestreet.com/tag/ui)

- [Get the RSS feed](https://blog.janestreet.com/feed.xml)
- [Jane Street Open Source](https://opensource.janestreet.com/)
- [Join Our Team](https://www.janestreet.com/technology/)

[![Jane Street logo](https://blog.janestreet.com/static/img/header.png)](https://blog.janestreet.com/)

### A study of sequence weighting at scale

Sep 14, 2026 \|

10 min read

- [Share on Facebook](https://www.facebook.com/sharer.php?u=https://blog.janestreet.com/a-study-of-sequence-weighting-at-scale/ "Share on Facebook")
- [Share on Twitter](https://twitter.com/intent/tweet?source=https://blog.janestreet.com/a-study-of-sequence-weighting-at-scale/&text=Jane%20Street%20Blog%20-%20A%20study%20of%20sequence%20weighting%20at%20scale%20https://blog.janestreet.com/a-study-of-sequence-weighting-at-scale/ "Tweet")
- [Share on LinkedIn](http://www.linkedin.com/shareArticle?mini=true&url=https://blog.janestreet.com/a-study-of-sequence-weighting-at-scale/&title=Jane%20Street%20Blog%20-%20A%20study%20of%20sequence%20weighting%20at%20scale&summary=TL;DR:%20We%20study%20the%20scaling%20laws%20of%20data%20weighting%20across%20in-house%20and%20open-weight%20LMs,%20finding%20non-monotonic%20behavior%20across%20scales.%20We%20vary%20the%20weight%20assigned%20to%20sequences%20during%20training%20and%20measure%20how%20strongly%20the%20model%E2%80%99s%20loss%20reduction%20on%20a%20sequence%20depends%20on%20the%20sequence%E2%80%99s%20weight.%20Taken%20together,%20our%20results%20are%20consistent...&source=https://blog.janestreet.com/a-study-of-sequence-weighting-at-scale/ "Share on LinkedIn")

![featimg.jpg](https://blog.janestreet.com/a-study-of-sequence-weighting-at-scale/featimg.jpg)

By: [Alex Renda](https://blog.janestreet.com/author/arenda)

By: [Nitya Mani](https://blog.janestreet.com/author/nmani)

_TL;DR: We study the scaling laws of data weighting across in-house and open-weight LMs, finding non-monotonic behavior across scales._ _We vary the weight assigned to sequences during training and measure how strongly the model’s loss reduction on a sequence depends on the sequence’s weight._ _Taken together, our results are consistent with a general trend: as models transition from small to medium scale, they transition from learning general patterns independent of data weight to learning data-specific patterns proportional to the data weights._ _As models then transition from medium to large scale they are able to learn all patterns present in the data, once again independent of data weight._

When training neural networks, we spend a lot of time thinking about precisely what we want our models to learn.
How much do we care about our models being generally intelligent across all coding tasks versus being good at OCaml specifically?
How useful is data from an older market regime compared to data collected recently?
Generally, how much do we want to upweight high-quality data versus allowing our models to learn from everything?
These questions are ultimately _data mixing_ questions, questions about how and where to spend our models’ representational capacity and our FLOPs.

Further complicating these questions is that in practice, many of the experiments we would like to run are prohibitively expensive.
It’s intractable to run a dense multi-dimensional grid search over hyperparameters even at medium scales, let alone at the largest scales (where we may only be able to train one model for a given task).
The standard approach to this is to fit hyperparameters like data mix weights via a _scaling law_ approach, in which we fit hyperparameters at small scales and then extrapolate those hyperparameters to larger scales (the canonical example of this being [Chinchilla scaling](https://arxiv.org/abs/2203.15556)).

![An example Chinchilla-style fit for learning rate across scales.](https://blog.janestreet.com/a-study-of-sequence-weighting-at-scale/figure1.png)
Figure 1: An example Chinchilla-style fit for learning rate across scales.

A core challenge for scaling laws is that for the extrapolation to hold, large-scale models must have behaviors that are either (a) invariant with scale (e.g., [MuP-style results](https://arxiv.org/abs/2203.03466) in which many hyperparameter optima remain stable across scales) or (b) predictable via extrapolating changes in behavior at small scale (e.g., [Kaplan-style results](https://arxiv.org/abs/2001.08361) in which loss decreases predictably with scale).
Unfortunately, not all behaviors have these characteristics: some behaviors are emergent at scale and are not predictable via scaling laws.
For the rest of this post, we’ll call such non-predictable scaling behaviors _aberrant_.

Our internal experiments have shown that data mixing is a setting particularly prone to aberrant scaling behaviors.
This parallels findings in the [MAI-Thinking-1 technical report (section 2.5.2)](https://microsoft.ai/pdf/mai-thinking-1.pdf), where the relative ordering in quality of training with a code-heavy and a STEM-heavy mix reversed as model size increased.
We therefore set out to precisely characterize the extent to which language models actually learn patterns in the data proportional to the weight accorded to that data in a data mix, and how that behavior changes across scales.

Data mix experiments can conflate the effect of the data’s weight in a corpus with other important but different considerations.
Most notably, results from data mix experiments are heavily affected by variation in data quality across different sources and by differences in the uniqueness of marginal tokens in any given data source.
To isolate the effects of mix weight alone, in this post we specifically analyze _data weighting_, a variant of data mixing in which each individual sequence in our training dataset receives a different weight in our loss.
We measure the extent to which a model has learned a training sequence with a given weight by first assigning random _sequence weights_ to each sequence in the dataset, training a model on the dataset, then re-evaluating it on the same training dataset.

We then define a metric, the _effective sequence weight exponent_ (denoted by p∗) that measures what power of a sequence’s weight is closest to proportional to the model’s expected loss decrease on that sequence (e.g., p∗=1 says that the model’s expected loss decrease on sequences is directly proportional to their weight, while p∗=0 says that the model’s expected loss decrease on sequences is the same for all possible sequence weights).

Previous work makes mixed predictions for how p∗ scales: ( [Byrd & Lipton 2019](https://arxiv.org/abs/1812.03372)) and the general phenomenon of [large-scale interpolation](https://arxiv.org/abs/1611.03530) predict that larger models should asymptote towards p∗=0, while [Li et al. 2026](https://arxiv.org/abs/2608.14071) find that at fixed tokens-per-parameter, optimal token repetition count for valuable domains mildly increases with model size.
We ask: is the effective sequence weight exponent p∗ a smooth power law with scale, or is it aberrant?

We evaluate the effects of sequence weighting on an internal text-based benchmark.
To test across model families and scales, we evaluate two families of in-house-pretrained LLMs ranging from tens of millions to hundreds of billions of parameters and one open-weight model family ( [Qwen 2.5](https://arxiv.org/abs/2412.15115)) ranging from 500M to 72B parameters.

We find a number of aberrant scaling behaviors (reasoning about data mixing across scales is complicated!) and some striking trends.
Taken together, our results are consistent with a non-monotonic rise-then-fall in the effective sequence weight exponent: small-scale models fit small effective sequence weight exponents, learning patterns across the entire dataset independent of data weight; medium-scale models fit larger effective sequence weight exponents, learning patterns in data proportional to their data weight.
Large-scale models once again fit small effective sequence weight exponents, learning all patterns present in the data regardless of weight.
Epoching shifts the effective sequence weight peak towards smaller models.

Aberrant scaling laws are inconvenient for our model training methodologies, but identifying them lets us avoid bad extrapolations.
In our science we are vigilant for such aberrant behaviors, and when we discover one, we redesign our scaling experiments and evaluations such that they become predictable.[1](https://blog.janestreet.com/a-study-of-sequence-weighting-at-scale/#fn:1)
Our experiments suggest a number of possible remedies, from evaluating and extrapolating data-mix results only from sufficiently large models, to adjusting training weights to compensate for the observed p∗.[2](https://blog.janestreet.com/a-study-of-sequence-weighting-at-scale/#fn:2)
And we keep on measuring how far off our models are from our predictions to keep on catching the next place that our scaling laws break down, and to allow us to train larger, better models with even more confidence.

## Methodology

**Dataset.**
We evaluate the effects of sequence weighting on an internal text benchmark.
We weight sequences in this dataset using sequence weights wi drawn log-uniform between 0.01 and 10.
We train for 3 epochs and evaluate after each epoch.

**Models.** We evaluate three different model families on this dataset:

- _JS-dense_, a family of in-house pretrained dense LMs comprising 9 models
- _JS-sparse_, a family of in-house pretrained MoE LMs comprising 8 models
- [Qwen 2.5](https://arxiv.org/abs/2412.15115), an open-weight family of dense LMs ranging from 500M parameters to 72B parameters.

The JS-dense and JS-sparse models range from tens of millions to hundreds of billions of parameters.
Note that in all contexts, held-out performance is increasing with scale for these models.

**Measuring the effect of sequence weighting.**
We first train our model on the training dataset (with each sequence weighted corresponding to wi), re-evaluate the model on its training dataset, and for each sequence measure the loss reduction on that sequence achieved from training.
We then fit a p∗ such that (appropriately normalized) the loss reduction on a given sequence with weight wi is best explained by wip∗.

We make this fit more precise in an attached [note](https://blog.janestreet.com/a-study-of-sequence-weighting-at-scale/sequence-weighting-note.pdf), but to better understand what different p∗ values mean, let’s consider a few scenarios:

- p∗=0: the expected loss reduction on sequences is not affected by their weight (i.e., we don’t reduce the loss on high-weight sequences any more than we do on low-weight sequences).
- 0<p∗≤1: higher weight sequences have their loss reduced more than lower-weight sequences, but the reduction scales sublinearly according to exponent p∗ (when p∗=1, the loss reduction of a sequence is proportional to its train weight).
- p∗>1: higher weight sequences have loss reduced more than lower weight sequences in a more concentrated way than implied by the sequence weights (an example: if the model memorized yj for the sequence j=argmaxiwi with highest weight and randomly sampled a prediction for all other rows, we would see p∗≫1)

**Hyperparameters.**
We tune hyperparameters to minimize loss against a validation set.[3](https://blog.janestreet.com/a-study-of-sequence-weighting-at-scale/#fn:3)
Because the largest in-house models are too large to economically tune hyperparameters on, we set hyperparameters via a Chinchilla-style power law scaling law, fitting optimal hyperparameters as a function of scale.

## Results and Analysis

![p* as a function of model size (ladder rung) and number of epochs of training data, for each of the three model families.](https://blog.janestreet.com/a-study-of-sequence-weighting-at-scale/figure2.png)

Figure 2: p∗ as a function of model size (ladder rung #) and number of epochs of training data.
The three dimensional surfaces for each model family can be found below.
For reference, the very smallest model across all three ladders is rung 1 of JS-dense and the very largest model across all three ladders is rung 8 of JS-sparse.

Here are the interactive 3D surfaces for each model family:

JS-denseJS-sparseQwen 2.5

WebGL is not supported by your browser - visit https://get.webgl.org for more info

ep1ep2ep3

[plotly-logomark](https://plotly.com/)

Within a given model family and number of epochs, p∗ often increases at small scales (particularly through tens of billions of parameters) and decreases at larger scales as we near the hundreds of billions of parameters regime (for reference, the largest pictured JS-dense rung has fewer than 100B parameters).

Training for more epochs shifts the p∗ peak towards smaller model scales.
Between model families, we find little relationship between the actual values of p∗ – the smallest model in JS-sparse is substantially larger than the smallest model in JS-dense, yet has a smaller p∗; the largest model in JS-sparse is also substantially larger than the largest model in Qwen 2.5, yet has a larger p∗.

Why does p∗ sometimes rise then fall?
We hypothesize that this is because models learn different patterns present in the data at different rates.
Some patterns generalize well across all sequences (for example, understanding English), while others are idiosyncratic to smaller groups of sequences.
In this dataset, there is more loss reduction possible due to idiosyncratic patterns than there is to general patterns.
We therefore hypothesize that smaller models use their limited capacity to learn general patterns and cannot represent idiosyncratic patterns, medium-sized models learn both the general and the most important idiosyncratic patterns (by sequence weight), and large models have the capacity to learn all idiosyncratic patterns with all weights.
Epoching allows the model to learn more of both the general and idiosyncratic patterns.

More broadly, we find that the behavior of sequence weighting at small scales does not cleanly predict behavior at the largest scales.
This nicely encapsulates an all-too-common result; larger models can have behaviors that differ in kind from those exhibited by smaller models.
Accordingly, our scaling research requires spending as much if not more time and care trying to understand why we’re off our predicted curves as it does fitting the curves themselves.

_If this kind of thing is interesting to you, consider [applying](https://www.janestreet.com/join-jane-street/machine-learning/)._
_You’ll join a close-knit group of brilliant, supportive colleagues, harnessing tens of thousands of GPUs, petabytes of training data, and the agility and resources to invest in the best ideas._

1. A classic example of such a fix to an aberrant scaling law is in [multiple-choice question answering](https://arxiv.org/abs/2304.15004): while small-scale models often hover around the noise floor with sampled responses until a discrete jump when the model learns to follow instructions, measuring continuous metrics like bits-per-byte on answers often reveals smooth, non-aberrant scaling. [↩](https://blog.janestreet.com/a-study-of-sequence-weighting-at-scale/#fnref:1)

2. In particular, if effective sequence weights scale as wip∗, then achieving target loss reduction weights wi might require training with damped weights e.g. wi1/p∗. We have not tested this hypothesis. [↩](https://blog.janestreet.com/a-study-of-sequence-weighting-at-scale/#fnref:2)

3. We apply heavy regularization in all cases such that the resulting model approximately maximizes performance on a held-out set; while we could likely tune all but the very smallest of these architectures to memorize the entire input data in the first pass, this isn’t representative of the scenario that we care about. [↩](https://blog.janestreet.com/a-study-of-sequence-weighting-at-scale/#fnref:3)


Alex has been a researcher at Jane Street since 2024, working on LLM
training. Previously he did a PhD in computer science at MIT.

Nitya is a machine learning researcher at Jane Street, where she has been
since 2019. She previously studied math at Stanford and MIT, and outside
of work, she particularly enjoys making meals with surprising ingredients.

[#machine-learning](https://blog.janestreet.com/tag/machine-learning)

[previous post](https://blog.janestreet.com/protocol-emulator-asic-competition/) [next post](https://blog.janestreet.com/can-you-use-autoregressive-diffusion-to-generate-market-data/)

### Subscribe to Email Updates

### Signals & Threads Podcast

[![](https://blog.janestreet.com/static/img/signals-and-threads-promo.jpg)](https://signalsandthreads.com/the-changing-craft-of-programming/)[Listen to the latest episode](https://signalsandthreads.com/the-changing-craft-of-programming/)

### Featured Tech Talk

[The Algorithm for Precision Medicine\\
![](https://blog.janestreet.com/static/img/youtube.png)](https://www.youtube.com/watch?v=Rt3XyeFHvt4) [Jane Street YouTube Channel](https://www.youtube.com/channel/UCDsVC_ewpcEW_AQcO-H-RDQ/videos)

### Featured Reads

- [![](https://blog.janestreet.com/using-ascii-waveforms-to-test-hardware-designs/scientist_testing.jpg)\\
\\
* * *\\
\\
Read more\\
\\
* * *\\
\\
Using ASCII waveforms to test hardware designs](https://blog.janestreet.com/using-ascii-waveforms-to-test-hardware-designs/)
- [![](https://blog.janestreet.com/finding-memory-leaks-with-memtrace/memory-leak.jpg)\\
\\
* * *\\
\\
Read more\\
\\
* * *\\
\\
Finding memory leaks with Memtrace](https://blog.janestreet.com/finding-memory-leaks-with-memtrace/)

### Tags

- [async](https://blog.janestreet.com/tag/async)
- [book](https://blog.janestreet.com/tag/book)
- [c](https://blog.janestreet.com/tag/c)
- [camlp4](https://blog.janestreet.com/tag/camlp4)
- [code-review](https://blog.janestreet.com/tag/code-review)
- [comments](https://blog.janestreet.com/tag/comments)
- [compiler](https://blog.janestreet.com/tag/compiler)
- [core](https://blog.janestreet.com/tag/core)
- [hackerschool](https://blog.janestreet.com/tag/hackerschool)
- [hg](https://blog.janestreet.com/tag/hg)
- [incremental](https://blog.janestreet.com/tag/incremental)
- [internship](https://blog.janestreet.com/tag/internship)
- [interviewing](https://blog.janestreet.com/tag/interviewing)
- [machine-learning](https://blog.janestreet.com/tag/machine-learning)
- [ocaml](https://blog.janestreet.com/tag/ocaml)
- [parallel-programming](https://blog.janestreet.com/tag/parallel-programming)
- [performance](https://blog.janestreet.com/tag/performance)
- [ppx](https://blog.janestreet.com/tag/ppx)
- [real-world-ocaml](https://blog.janestreet.com/tag/real-world-ocaml)
- [registers](https://blog.janestreet.com/tag/registers)
- [speed](https://blog.janestreet.com/tag/speed)
- [ui](https://blog.janestreet.com/tag/ui)

### RSS

[Get the RSS feed](https://blog.janestreet.com/feed.xml)

### Jane Street Open Source

[From committing patches to the Linux kernel to releasing our own projects, we’re always looking for ways to participate in the open source community.](https://opensource.janestreet.com/)

### Join Our Team

[![Jane Street](https://blog.janestreet.com/static/img/janestreet_logo.jpg)\\
Where FP meets the real world.\\
\\
If you're interested in working at a place where functional programming meets the real world, then apply for a job at Jane Street.\\
\\
Learn more](https://www.janestreet.com/technology/)

- [Who We Are](https://www.janestreet.com/who-we-are/)

- [What We Do](https://www.janestreet.com/what-we-do/overview/)

- [Client Offering](https://www.janestreet.com/what-we-do/client-offering/)

- [The Latest](https://www.janestreet.com/the-latest/)

- [Culture](https://www.janestreet.com/culture/overview/)

- [Join Jane Street](https://www.janestreet.com/join-jane-street/overview/)

- [Contact Us](https://www.janestreet.com/contact-us/)

[Disclosures & Policies](https://www.janestreet.com/disclosures-and-policies/)

© Copyright 2015-2026 Jane Street Group, LLC. All rights reserved. Services are provided in the U.S. by Jane Street Capital, LLC and Jane Street Execution Services, LLC, each of which is a SEC-registered broker dealer and member of FINRA ( [www.finra.org](https://www.finra.org/)). Regulated activities are undertaken in Europe by Jane Street Financial Limited, an investment firm authorized and regulated by the U.K. Financial Conduct Authority, and Jane Street Netherlands B.V., an investment firm authorized and regulated by the Netherlands Authority for the Financial Markets ( _Autoriteit Financiële Markten_), and in Hong Kong by Jane Street Hong Kong Limited, a regulated entity under the Hong Kong Securities and Futures Commission (CE No. BAL548). Each of these entities is a wholly owned subsidiary of Jane Street Group, LLC. This material is provided for informational purposes only and does not constitute an offer or solicitation for the purchase or sale of any security or other financial instrument. \| Jane Street and the concentric circle mark are registered trademarks of Jane Street.


[Privacy](https://www.janestreet.com/privacy-notice/) [Cookies](https://www.janestreet.com/ad-cookie-policy/)

Jane Street Group, LLC uses cookies and similar technologies, including third-party cookies, on this Site to provide basic functionalities and perform analytics. You may accept or decline cookies by selecting “Accept” or “Reject”. For information regarding our cookie practices, see Jane Street’s
[Ad and Cookie Policy](https://www.janestreet.com/ad-cookie-policy).


Accept AllReject All