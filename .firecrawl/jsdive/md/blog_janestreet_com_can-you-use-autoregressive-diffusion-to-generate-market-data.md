[![Jane Street Blog logo](https://blog.janestreet.com/static/img/header.png)](https://blog.janestreet.com/)

- [Home](https://blog.janestreet.com/)
- [All Posts](https://blog.janestreet.com/archive)
- [Machine Learning](https://blog.janestreet.com/machine-learning)
- [Authors Index](https://blog.janestreet.com/authors)
- [Jane Street](http://www.janestreet.com/)
- [Subscribe to email updates](https://blog.janestreet.com/can-you-use-autoregressive-diffusion-to-generate-market-data/#)


### Subscribe to Email Updates

- [Featured Reads](https://blog.janestreet.com/can-you-use-autoregressive-diffusion-to-generate-market-data/#)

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

- [Tags](https://blog.janestreet.com/can-you-use-autoregressive-diffusion-to-generate-market-data/#)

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

### Can you use autoregressive diffusion to generate market data?

Sep 30, 2026 \|

9 min read

- [Share on Facebook](https://www.facebook.com/sharer.php?u=https://blog.janestreet.com/can-you-use-autoregressive-diffusion-to-generate-market-data/ "Share on Facebook")
- [Share on Twitter](https://twitter.com/intent/tweet?source=https://blog.janestreet.com/can-you-use-autoregressive-diffusion-to-generate-market-data/&text=Jane%20Street%20Blog%20-%20Can%20you%20use%20autoregressive%20diffusion%20to%20generate%20market%20data?%20https://blog.janestreet.com/can-you-use-autoregressive-diffusion-to-generate-market-data/ "Tweet")
- [Share on LinkedIn](http://www.linkedin.com/shareArticle?mini=true&url=https://blog.janestreet.com/can-you-use-autoregressive-diffusion-to-generate-market-data/&title=Jane%20Street%20Blog%20-%20Can%20you%20use%20autoregressive%20diffusion%20to%20generate%20market%20data?&summary=The%20following%20is%20part%20of%20a%20series%20of%20posts%20about%202026%20summer%20intern%20projects%20%E2%80%93%20for%20more,%20see%20%E2%80%9CWhat%20the%20interns%20have%20wrought,%20special%20jumbo%202026%20edition%E2%80%9D%20In%20quantitative%20finance%20we%20are%20used%20to%20models%20that%20take%20a%20stream%20of%20market%20data%20events%20for%20a%20given%20symbol%20(like%20resting%20orders...&source=https://blog.janestreet.com/can-you-use-autoregressive-diffusion-to-generate-market-data/ "Share on LinkedIn")

![dit-generative-10x.gif](https://blog.janestreet.com/can-you-use-autoregressive-diffusion-to-generate-market-data/dit-generative-10x.gif)

By: [James Somers](https://blog.janestreet.com/author/jsomers)

_The following is part of a series of posts about 2026 summer intern projects – for more, see [“What the interns have wrought, special jumbo 2026 edition”](https://blog.janestreet.com/wrought-2026/)_

In quantitative finance we are used to models that take a stream of market data events for
a given symbol (like resting orders being added to an order book, cancellations of those
orders, executions) and predict that symbol’s future price. _Generative_ models are less
common. Imagine a model that could give not just a point estimate of a symbol’s price, but
could actually synthesize book events—including the timing of their arrival on the
exchange. You’d get price predictions, of course, but your rollouts would have hugely more
texture than just that.

But what kind of data is market data? A generative model demands an answer to that
question. Is it more like video, or text? That is, is it continuous or discrete? Market
data seems to have features of both. An order book evolves via a series of turns as market
participants put on, or take away, resting orders; there is no doubt a discrete action
space. And yet, many of the most important parameters of a given order, like its price,
have such a high cardinality that they basically appear continuous. Some simply _are_
continuous: an easy one to overlook, but crucial for a generative model, is timing, as in
“when does the new order arrive at the exchange.” Even that oversimplifies things. In
practice the distributions are spiky: “pennying” (where you improve upon a price by one
tick) is much more common than improving by _two_ ticks, and orders tend to arrive in
bursts, for instance around whole-number times.

One way to explore these complications is to treat your data _as if_ it’s continuous and
see how that breaks down. This summer, a research intern, Kavish, built a diffusion
model for market data. Diffusion and flow-matching models are powerful tools for
representing sequential, multimodal data in regimes such as
[image](https://arxiv.org/abs/2006.11239), [video](https://arxiv.org/abs/2204.03458),
[robotics](https://arxiv.org/abs/2303.04137v5), and
[audio](https://arxiv.org/abs/2309.07195). Taking inspiration from [_Autoregressive Image_\\
_Generation without Vector Quantization_](https://arxiv.org/abs/2406.11838), Kavish created
an event-level generative model of market data using autoregressive diffusion.

There were some technical findings along the way—for example, Kavish found that DDPM,
while theoretically ideal for denoising in diffusion models, diverged, and that flow
matching performed much better. But the headline result was that fully continuous
diffusion did not lend itself to the jaggedness of real market data. Kavish’s various
attempts to handle point masses via smoothing, on the one hand, and discretizing some of
the model’s targets, on the other, have greatly clarified what an eventual generative
model of market data might look like.

## Modeling and setup

Kavish looked at four years of US equities data, with each row of data containing
timestamp, price, kind (trade, order, cancel, etc.), and other information. The diffusion
model would try to generate these features for the next event, which was then
autoregressively appended to the stream.

Following the Li et al. paper cited above, he used an encoder–diffuser architecture,
specifically a causally masked transformer encoder to produce a latent embedding at each
position. During training, the latent at each position was fed into a small event-kind
head, which outputs a 2-categorical probability distribution indicating whether the next
event is a trade or a BBO update (“best bid and offer”). The continuous targets, like the
price, elapsed time, etc., are generated via diffusion head that is conditioned on the
corresponding latent and the _true_ event-kind via standard [AdaLN\\
conditioning](https://arxiv.org/abs/2212.09748).

During inference, you pass only the encoded latent of the last event into the event-kind
head and sample an event from the output distribution. The next event’s continuous
features are generated via the diffusion head, conditioned on the last event’s latent and
the _sampled_ event.

## DDPM vs. Flow matching

A DDPM or “denoising diffusion probabilistic model” predicts the noise that was added to a
sample, and derives a clean estimate by subtracting the scaled noise prediction and
dividing by the remaining signal level. DDPMs are highly successful in areas such as image
generation, but at high noise levels, small errors in the noise prediction result in large
errors in the clean target estimate. Flow matching instead interpolates linearly between
noise and data, and trains the network to predict the velocity along that line (data minus
noise). As a result, the sampled trajectories are nearly straight, and flow models can be
integrated accurately in relatively few steps.

Fundamentally these are two different parameterizations of the same objective, but Kavish
found that the differences mattered quite a bit. His initial diffusion head predicted
ϵ on a 1,000 step cosine schedule, as recommended in [Improved\\
DDPM](https://arxiv.org/abs/2102.09672). At inference time, generation was run following
[DDIM](https://arxiv.org/abs/2010.02502). Unfortunately, this configuration was unstable,
and led to exploding denoising trajectories, with 88-95% of values over 8 standard
deviations away from the distribution mean on all 7 continuous targets. Note in the figure
how in the leftmost box, the trajectories (those thin pink filaments, just barely visible
against the background) quickly diverge to the edges.

![](https://blog.janestreet.com/can-you-use-autoregressive-diffusion-to-generate-market-data/image1.png)

This is caused by the scaling of ϵ when calculating x^0=xt−1−αt¯ϵ^αt¯. As the figure shows, using more sampling
steps reduces the increment per step, which prevents the amount of overflow. Additionally,
adding stochasticity to the sampling process (η=1) regularizes the denoising
process to a standard gaussian, reducing deviations. But while it is possible to tune the
noise schedule to account for this instability, or apply inference-time interventions to
prevent denoising explosion, Kavish found that a rectified flows approach performed well
out-of-the-box. So he switched to a flow-matching model.

![](https://blog.janestreet.com/can-you-use-autoregressive-diffusion-to-generate-market-data/image2.png)

## Handling discontinuities

Most of the project was spent grappling with a fundamental problem: market data is neither
fully continuous nor fully discrete. Video, for instance—for which diffusion models are
well suited—is continuous both in snapshots (each frame is a series of continuous pixel
intensities and colors) and in evolution (pixels can take on any continuous value from
frame to frame). Market data, by contrast, has continuous snapshots but evolves in a very
discrete way, governed by market microstructure.

This is evident when you look at the distributions of features, which are characterized by
sharp boundaries:

![](https://blog.janestreet.com/can-you-use-autoregressive-diffusion-to-generate-market-data/image3.png)

The timing of orders isn’t normally distributed, but rather quite clumpy, with point
masses around zero seconds (events that arrive simultaneously),
the-earliest-possible-reaction-time, and whole-number seconds. And prices tend to cluster
around the midpoint of the bid and ask, or the current bid, or the current ask, and thus
you see sharp discontinuities there too.

Because there’s also an imbalance in categorical predictions—only 8% of events are trades,
the rest being BBO changes; thus the categorical head overpredicts trades—Kavish
experimented with fracturing the number of classes predicted by the categorical head. He
broke BBO changes into a bunch of common classes, like “size only” (no change in price) or
“ask up”, “bid down”, etc. This had the added benefit of allowing him to factor out
“atoms” (or sharp discontinuities) in certain features, so that an elapsed time of zero
could be predicted as its own class. He ended up with a 20-class categorical head, and
simpler diffusion targets, like “how big was the non-zero time gap” (since zeroes are
accounted for categorically) and “what’s the magnitude of the bid price change” (since
direction is a category).

This approach led to materially better marginal distributions for both the event-kind and
continuous targets, but obviously involved lots of hand-engineering. Using a categorical
head to specially model every discontinuity in every feature becomes unscalable in larger
feature sets. For instance, real data is likely to have far more variables, including
high-cardinality ones like “which exchange was this on?”, potentially exploding the number
of categorical classes.

So Kavish went looking for another way to handle discontinuities.

## Atom smoothing

He used a procedure he ended up calling “atom smoothing.” The idea is to take the true,
spiky distribution, smooth it out, and then re-sculpt in the spike, in a way that captures
the probability mass there without creating a discontinuity. For example:

![](https://blog.janestreet.com/can-you-use-autoregressive-diffusion-to-generate-market-data/image4.png)

For this to work well, you have to be sure to pick the right representation of your
variables: sharp spikes under some representation will be less sharp under another, and
you need to expose and smooth any sharp spikes.

## Results and rollouts

Kavish found that the diffusion model with flow matching and atom smoothing worked pretty
well. He compared the marginal distribution of the model’s output, per target, against the
true marginal distribution. This was done in a one-step setting: he conditioned on a real
context of 10,240 events, drew a single next event from the model, and compared it to the
event that actually occurred. He quantified the deviation from the true per-target
marginal distribution via total variational (TV) divergence, calculated as

12∑x∈X\|P(x)−Q(x)\| between two distributions
P(x) and Q(x).

Although alignment of the marginal distributions is important, it doesn’t capture joint
relationships between features, or temporal consistency with prior context. So Kavish also
trained a classifier to discriminate between model-generated predictions and real
events. The classifier reads a window of real context events followed by a single
candidate next event, and predicts whether that candidate was drawn from the model or from
the data. The generator with feature representations optimized for atom smoothing
solicited much more realistic samples:

![](https://blog.janestreet.com/can-you-use-autoregressive-diffusion-to-generate-market-data/image5.png)

Of course the ultimate goal of the model was to produce autoregressive rollouts:

![](https://blog.janestreet.com/can-you-use-autoregressive-diffusion-to-generate-market-data/image6.png)

![](https://blog.janestreet.com/can-you-use-autoregressive-diffusion-to-generate-market-data/image7.png)

The model’s predictions naturally degrade the further into the future you get, and one
question for further research is: by how much? In the second plot you can see how the
spread in CME US widens in the synthetic rollout.

Kavish’s model is not yet accurate enough to be a realistic generator, but his research
during the internship clarified what the important knobs are: how much discreteness should
you bake into your model? (I.e., what exactly should you predict categorically, versus
with diffusion?) And how do you represent and smooth the distribution of features to give
diffusion its best chance?

The project helped us conceive of market data book events as simultaneously existing in a
continuous space (“ask size increase of 10%”) and in a discrete action space (“penny the
bid”). These are two ways of seeing the same thing. If you want to generate market data
you have to model that blend correctly.

## Looking forward to next summer…

_If you’re interested in doing work like this, consider applying! You can find more details here: [Jane Street Internships](https://www.janestreet.com/join-jane-street/internships/). Applications for our 2027 ML Research internship are now open!_

[#internship](https://blog.janestreet.com/tag/internship)

[previous post](https://blog.janestreet.com/a-study-of-sequence-weighting-at-scale/) [next post](https://blog.janestreet.com/mitigating-memorization-in-llms/)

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