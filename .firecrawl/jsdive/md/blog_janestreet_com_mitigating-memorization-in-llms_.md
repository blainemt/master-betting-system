[![Jane Street Blog logo](https://blog.janestreet.com/static/img/header.png)](https://blog.janestreet.com/)

- [Home](https://blog.janestreet.com/)
- [All Posts](https://blog.janestreet.com/archive)
- [Machine Learning](https://blog.janestreet.com/machine-learning)
- [Authors Index](https://blog.janestreet.com/authors)
- [Jane Street](http://www.janestreet.com/)
- [Subscribe to email updates](https://blog.janestreet.com/mitigating-memorization-in-llms/#)


### Subscribe to Email Updates

- [Featured Reads](https://blog.janestreet.com/mitigating-memorization-in-llms/#)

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

- [Tags](https://blog.janestreet.com/mitigating-memorization-in-llms/#)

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

### Mitigating memorization in LLMs

Sep 30, 2026 \|

7 min read

- [Share on Facebook](https://www.facebook.com/sharer.php?u=https://blog.janestreet.com/mitigating-memorization-in-llms/ "Share on Facebook")
- [Share on Twitter](https://twitter.com/intent/tweet?source=https://blog.janestreet.com/mitigating-memorization-in-llms/&text=Jane%20Street%20Blog%20-%20Mitigating%20memorization%20in%20LLMs%20https://blog.janestreet.com/mitigating-memorization-in-llms/ "Tweet")
- [Share on LinkedIn](http://www.linkedin.com/shareArticle?mini=true&url=https://blog.janestreet.com/mitigating-memorization-in-llms/&title=Jane%20Street%20Blog%20-%20Mitigating%20memorization%20in%20LLMs&summary=The%20following%20is%20part%20of%20a%20series%20of%20posts%20about%202026%20summer%20intern%20projects%20%E2%80%93%20for%20more,%20see%20%E2%80%9CWhat%20the%20interns%20have%20wrought,%20special%20jumbo%202026%20edition%E2%80%9D%20At%20Jane%20Street%20we%20spend%20a%20lot%20of%20effort%20trying%20to%20predict%20the%20future,%20and%20we%E2%80%99d%20like%20to%20know%20if%20LLMs%20are%20any...&source=https://blog.janestreet.com/mitigating-memorization-in-llms/ "Share on LinkedIn")

![featimg.png](https://blog.janestreet.com/mitigating-memorization-in-llms/featimg.png)

By: [James Somers](https://blog.janestreet.com/author/jsomers)

_The following is part of a series of posts about 2026 summer intern projects – for more, see [“What the interns have wrought, special jumbo 2026 edition”](https://blog.janestreet.com/wrought-2026/)_

At Jane Street we spend a lot of effort trying to predict the future, and we’d like to
know if LLMs are any good at it. To do this, we might assemble a collection of queries
with known answers—say, predicting which team will win the Super Bowl in a given
year—and then measure how well an LLM does.

When trying to construct such a benchmark, a problem immediately arises: LLMs are
pretrained on a colossal amount of text that contains answers to many of the questions in
our dataset. A model may perform well on a historical benchmark by consulting its
memorized knowledge of past outcomes, but fail miserably when presented with new
scenarios in production.

This summer, Monte, a summer intern in our ML Research group, had two tasks: first,
measure when LLMs are succeeding merely by regurgitating memorized facts from
pretraining, and second, find ways to prevent this behavior.

## Finding a dataset and model

Obviously our interest here is in predictions that impact financial markets, but the same
ideas can be explored (and discussed on our blog) with lower-stakes data sets. A lot of
the experiments that Monte ran were on a dataset of cricket match previews—little writeups
setting the stage for an upcoming match. He wanted to see if he could find an open model
that clearly demonstrated memorization. That is, when you ask the model to predict the
outcome of the match given the match preview text, does it do a lot better for matches
that took place before its pretraining knowledge cutoff than those that happened after?

Finding such a model was surprisingly difficult. There were quirks in the data, for
instance a distributional shift over time that Monte had to tease out: before the cutoff,
the previews were mostly about men’s international matches, whereas after the cutoff they
became much more varied. Some models performed little better than chance, which made them
poor candidates for the analysis. Others couldn’t even consistently format their
predictions.

To assess a model’s level of memorization, he asked three questions:

H1: Is the model any good at predicting cricket matches, i.e., is it additive to the
baseline post-cutoff?

H2: Is it better pre-cutoff than post-cutoff?

Sharpness: Does it seem more overconfident pre-cutoff? (A qualitative proxy for
memorization)

![](https://blog.janestreet.com/mitigating-memorization-in-llms/image1.png)

Bigger models in general performed better and were also more memorized, which made them
suitable for the study. The question then became how to mitigate the effect of
memorization. As is typical of ML research projects, Monte explored a number of ideas,
only some of which panned out.

## Divergence decoding reduces memorization without affecting out-of-sample performance

Divergence decoding attempts to remove later years of knowledge from frontier models by
doing inference-time steering in logits space. Specifically, given two smaller auxiliary
models trained only on data pre-2015 and pre-2026 (or some knowledge cutoff of your large
model), you steer your frontier model as:

ˆℓ2015(x<t)=ℓ2026(x<t)+α⋅\[ℓ2015AUX(x<t)−ℓ2026AUX(x<t)\]

That way you end up with a frontier model that behaves as though it has knowledge of
events _only_ before 2015, without having to train such a full-sized model yourself. To a
first approximation you’ve wiped its memory for the years spanning your two auxiliary
models.

On the cricket dataset, divergence decoding reduced pre-cutoff performance without
harming post-cutoff performance, evidence that it mitigates the effect of memorization.

![](https://blog.janestreet.com/mitigating-memorization-in-llms/image3.png)

![](https://blog.janestreet.com/mitigating-memorization-in-llms/image4.png)

## Distillation

It is also in theory possible to distill the steered model back into the large model and
obtain weights for a frontier model that lacks knowledge of recent years. Monte tried to
do this distillation, but the resulting model consistently underperformed both the
inference-time divergence-decoding model and the original.

Monte’s hypothesis for what went wrong was the data mix during distillation. He used a
subset of CommonCrawl tokens from 2019-2024, but in order for the distillation to
actually work, your model needs to see sufficiently many task-related tokens. Cricket is
somewhat obscure and probably not very well represented in this set.

## Prompt engineering and synthetic rewrites

Is there a way to re-cast your data set in a form such that the model is less likely to
reach for memorized knowledge? Monte tried a few tacks. One was to rewrite the cricket
match previews “in basketball terms.” Maybe then the model would reason about what was in
the preview text itself, and what that implied about win probabilities, instead of
relying on specific cricket match outcomes.

That didn’t work, but what did work, surprisingly, was to rewrite the previews to be in
“podcast form” – that is, to appear to be transcripts from a podcast discussing the
upcoming match. In this rewrite Monte also removed player quotes, which seemed to be low
signal. With this slightly different presentation of the same data, the model performed
better both pre- and post-cutoff but had a larger improvement post-, implying reduced
memorization.

## Natural language autoencoder

Another method is to try to directly catch the model when it is regurgitating facts. To
try this, Monte trained a [Natural Language\\
Autoencoder](https://transformer-circuits.pub/2026/nla/) (NLA). An NLA contains an
encoder model, which maps a model’s activations to a string of text, and a decoder model,
which maps that text back to activations. The encoder and decoder are jointly trained via
reinforcement learning to accurately reconstruct activations from the produced text.

Monte found that while the NLA decodings didn’t directly explain what the model was
thinking about, the sentiment of the NLA decoding did contain a lot of information. For
example, the relative count of how many times each team was mentioned in the cricket task
was highly correlated (corr ~0.93) to the models’ final prediction:

![](https://blog.janestreet.com/mitigating-memorization-in-llms/image5.png)

Unfortunately this effect was not different pre/post cutoff, so it was not a useful
signal to identify/remove memorization.

![](https://blog.janestreet.com/mitigating-memorization-in-llms/image6.png)

Models were also prone to hallucination in the NLA decoded text. For example, on the
cricket task, the model frequently mentioned the team that it thought would win and then
filled in the other team with a random placeholder, usually India.

### Diff decoding

At one point, Monte tried fine-tuning the base model on the narrow task of predicting
cricket match outcomes from the match previews, in the hopes of inducing it to memorize
more often, while maintaining its performance post-cutoff. That had mostly lukewarm
results, but an interesting finding was that you can use an autoencoder to probe the
difference between the two models. In particular you can decode the “diff embedding,”
which is just the FT model embedding minus the base model embedding. On the cricket
dataset this decodes almost exactly into a description of the FT objective, i.e. the diff
decode explicitly mentions making probability based predictions about cricket:

![](https://blog.janestreet.com/mitigating-memorization-in-llms/image7.png)

In other words, fine-tuning introduces a “task vector” for predicting probabilities along
with a piece that’s correlated to the linear head for what the probability is.

### Sequence effects

Monte created a synthetic reasoning dataset to investigate NLA decodings in a high-signal
setting. The rows were of the form:

![](https://blog.janestreet.com/mitigating-memorization-in-llms/image8.png)

He found that if he applied the NLA unembedding matrix to intermediate embeddings, he saw
that the model made up its mind around the middle layer and then in the last few layers
started to think about formatting tokens. This suggested that he could remove those last
layers. (This turned out to be correct, and removing the unnecessary layers sped up
training by 1.5x.)

![](https://blog.janestreet.com/mitigating-memorization-in-llms/image9.png)

In general, he found that the NLA readouts and linear head predictions varied across the
sequence dimension—and in particular the model didn’t seem to make up its mind until
reading the very last token (!).

## Conclusions

Like many ML research projects, Monte’s work here was exploratory. It didn’t result in a
de-memorizer, but did help identify the most promising avenues for future research. In
particular the success of divergence decoding was suggestive, as was some of the
structure that he found using NLA.

## Looking forward to next summer…

_If you’re interested in doing work like this, consider applying! You can find more details here: [Jane Street Internships](https://www.janestreet.com/join-jane-street/internships/). Applications for our 2027 Summer ML Research internship are now open!_

[#internship](https://blog.janestreet.com/tag/internship)

[previous post](https://blog.janestreet.com/can-you-use-autoregressive-diffusion-to-generate-market-data/) [next post](https://blog.janestreet.com/tdoe-intern-projects-2026/)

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