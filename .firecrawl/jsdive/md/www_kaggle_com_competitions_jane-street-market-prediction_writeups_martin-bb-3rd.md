menu

[Skip to\\
\\
content](https://www.kaggle.com/competitions/jane-street-market-prediction/writeups/martin-bb-3rd-place-solution-ensembles-of-deep-49-#site-content)

[![](https://www.kaggle.com/static/images/new-site-logo-light.svg)](https://www.kaggle.com/)

Create

​

- [Home](https://www.kaggle.com/)

- [Competitions](https://www.kaggle.com/competitions)

- [Benchmarks](https://www.kaggle.com/benchmarks)

- [Arenas](https://www.kaggle.com/arenas)

- [Game Arena](https://www.kaggle.com/game-arena)


- [Data Hub](https://www.kaggle.com/competitions/jane-street-market-prediction/writeups/martin-bb-3rd-place-solution-ensembles-of-deep-49-#)


- [More](https://www.kaggle.com/competitions/jane-street-market-prediction/writeups/martin-bb-3rd-place-solution-ensembles-of-deep-49-#)


menu

[Skip to\\
\\
content](https://www.kaggle.com/competitions/jane-street-market-prediction/writeups/martin-bb-3rd-place-solution-ensembles-of-deep-49-#site-content)

[![](https://www.kaggle.com/static/images/new-site-logo-light.svg)](https://www.kaggle.com/)

[Login](https://www.kaggle.com/account/login?phase=startSignInTab&returnUrl=%2Fcompetitions%2Fjane-street-market-prediction%2Fwriteups%2Fmartin-bb-3rd-place-solution-ensembles-of-deep-49-) [Sign Up](https://www.kaggle.com/account/login?phase=startRegisterTab&returnUrl=%2Fcompetitions%2Fjane-street-market-prediction%2Fwriteups%2Fmartin-bb-3rd-place-solution-ensembles-of-deep-49-)

3rd place solution: Ensembles of deep (49 layer) MLPs — Jane Street Market Prediction

# 3rd place solution: Ensembles of deep (49 layer) MLPs

[![](https://www.kaggle.com/competitions/23304/images/thumbnail)\\
\\
Jane Street Market Prediction](https://www.kaggle.com/competitions/jane-street-market-prediction)

Solution Writeup · 3rd place · Oct 14, 2021

After many initial experiments with more or less „complicated“ approaches I ended up with almost no feature engineering, no CV, but an esemble of 15 deep MLPs, each of them consisting of 49 layers.

**Data:**

- Remove first 85 days
- Rows with weight=0 were included
- NaN filling: median conditioned on f0 (I think this was actually my best idea throughout this competition :D )

**Model:**

- input block: batchnorm + logarithmic feature extension (→ 130 std features, 130 log features)
- block 0: 3 dense layers with 100 units, batchnorm, dropout (0.35) and mish activation
- block 1-23: 2 dense layers with 100 units, batchnorm, dropout (0.35) and mish activation
- skip connections between Block 0 and Block i (i=\[1,..,23\]
- output: Dense layer with 5 units (all 5 ‚resps‘) - sigmoid activation
- 15 ensembles of these deep models
- action: mean over all 15x5 outputs; threshold = 0.5

**Training:**

- batch size = 30k
- Adam with lr = 1e-3
- 200 epochs
- loss: mixture of BCE (label smoothing = 0.1) and a „utility-like“ loss

**Inference:**

The models are converted to tf-lite interpreters. This really speeds up submission. Otherwise it never would have been possible to evaluate so many deep models.

**Validation:**

The basic model shape and the hyperparameters where chosen from a simple train/ validation split on my local machine. In between I also used a GKF CV but I wasnt really happy about it, so I went back to this very simple train / validation split (train: 85-300, val: 350-500).

To reduce the impact of different seeds, I rerun my tests up to 8 times. This gave me quite a good estimate of how new implementations really perform.

For the final model, the number of epochs for training were found by retrain the models and submit them. So one could say I used the public LB data for early stopping. As we have 1 million rows in the public set, this seems legit to me.

**Ensembles:**

It is often said that ensembles only improve the performance if the models learn something different, i.e. if they are trained with different data. I think this is true in general, but here the situation is a little different. We saw an extreme dependence of seeds for different public models. I also found this for my single models. Using many models trained from different seeds kinda solves this issue. Like fighting fire with fire, fight randomness with randomness.

Author

[Martin BB's profile](https://www.kaggle.com/maschwa)

[Martin BB](https://www.kaggle.com/maschwa)

maschwa

arrow\_drop\_up41

Sharemore\_horiz

## Citation

Martin BB. 3rd place solution: Ensembles of deep (49 layer) MLPs. https://www.kaggle.com/competitions/jane-street-market-prediction/writeups/martin-bb-3rd-place-solution-ensembles-of-deep-49-. 2021. Kaggle

comment

## 10 Comments

[1 appreciation comment](https://www.kaggle.com/competitions/jane-street-market-prediction/writeups/martin-bb-3rd-place-solution-ensembles-of-deep-49-#appreciation)

Hotness

[walter's profile](https://www.kaggle.com/hwu001)

[**walter**](https://www.kaggle.com/hwu001)

Posted 6 years ago

· 1135th in this Competition

arrow\_drop\_up2

more\_vert

Thanks for your reply!

But I am wondering, if you skip the connect between Block 0 and Block 1-23, how does Block 1-23 connect to the input layer?

replyReply

[Martin BB's profile](https://www.kaggle.com/maschwa)

[**Martin BB**](https://www.kaggle.com/maschwa)

Topic Author

Posted 6 years ago

· 3rd in this Competition

arrow\_drop\_up0

more\_vert

No problem. Block 0 is connected directly to the input block, block x fox x={1,..,23} is connected to residual of block x-1 and block 0. I hope its clear, if not, I will plot the model :)

replyReply

[walter's profile](https://www.kaggle.com/hwu001)

[**walter**](https://www.kaggle.com/hwu001)

Posted 6 years ago

· 1135th in this Competition

arrow\_drop\_up2

more\_vert

Thanks for sharing!

For the following layers, did you just stack them together so we get 49 layers in total? I wonder why you skip the connections between Block 0 and Block i? So each of them are connected to the input layer directly?

- block 0: 3 dense layers with 100 units, batchnorm, dropout (0.35) and mish activation
- block 1-23: 2 dense layers with 100 units, batchnorm, dropout (0.35) and mish activation
- skip connections between Block 0 and Block i (i=\[1,..,23\]

replyReply

[Martin BB's profile](https://www.kaggle.com/maschwa)

[**Martin BB**](https://www.kaggle.com/maschwa)

Topic Author

Posted 6 years ago

· 3rd in this Competition

arrow\_drop\_up2

more\_vert

Yes, correct. Each block is connected to the previous block, so there are 49 layers in total per model.

Regarding the skip connections, I was wondering when somebody would ask this question . Actually, it was by accident, but I only realized it after I run the training and I found it does a quite OK job. I think this kind of skip connections, where the residual between layer output and low level features is used, can serve as additional regulariziation, assuming the low level features are still noisy.

Unfortunatelly, there was no time left to check how standard skip connections perform.

replyReply

[Paul Fornia's profile](https://www.kaggle.com/paulfornia)

[**Paul Fornia**](https://www.kaggle.com/paulfornia)

Posted 6 years ago

· 23rd in this Competition

arrow\_drop\_up2

more\_vert

Interesting stuff! I'm extremely fascinated by the diversity of approaches that seemed to do well. E.g., I was shocked to hear that some high-ranking teams used some non-DL approaches. And it's interesting to hear that you got the very deep networks to work, I could not. Did you do anything fancy like pre-training layers? I notice you used many epochs (I usually early-stopped after ~10), maybe that's what I was missing.

I also used a very similar, simple Train/Validate set, which I was nervous about (I split at day 400, but essentially the same). I didn't like that k-fold CV looked backwards in time, and I didn't like that the purged, out-of-time thing required significantly smaller time windows. I felt the simple approach, which could get a full 400 days into training, and a bigger validation window, was the closest thing to what was getting deployed. There really were no perfect options for cross validation.

I agree that the fillnas by feat\_0 was a good idea. It's basically a very simple version of training an auxiliary model to fillnas based on other columns. I tried a bunch of stuff with feat\_0, like two entirely separate models for each feat\_0, and flipping signs of some features for short trades, but none of that panned out.

Nice work!

replyReply

[Martin BB's profile](https://www.kaggle.com/maschwa)

[**Martin BB**](https://www.kaggle.com/maschwa)

Topic Author

Posted 6 years ago

· 3rd in this Competition

arrow\_drop\_up3

more\_vert

No, I didn't used pretrained layers, just random init. The number of epochs is quite dependent on the batchsize. When I used ~5k samples per batch, then 10-20 epochs yield the best results. But then I found this nice notebook [notebook](https://www.kaggle.com/aimind/1dcnn-search-resnet), which motivated me to test larger batchsizes.

I totally felt the same about the k-fold and purged CV. And actually I was also quite "nervous" about using such a simple approach, but I am happy that I am not the only who did so.

Well, I also tried many different things for feat\_0, but nothing really worked out. Even the models that did not use f0 worked pretty well. I am curious if anybody find some way to make real advantage of feat\_0.

Thanks :)

replyReply

[vvm's profile](https://www.kaggle.com/vadimmarchenko)

[**vvm**](https://www.kaggle.com/vadimmarchenko)

Posted 6 years ago

· 2829th in this Competition

arrow\_drop\_up0

more\_vert

Really interesting. What were your train utility scores if I may ask?

replyReply

[Martin BB's profile](https://www.kaggle.com/maschwa)

[**Martin BB**](https://www.kaggle.com/maschwa)

Topic Author

Posted 6 years ago

· 3rd in this Competition

arrow\_drop\_up1

more\_vert

between 13k and 14.5k

replyReply

[vvm's profile](https://www.kaggle.com/vadimmarchenko)

[**vvm**](https://www.kaggle.com/vadimmarchenko)

Posted 6 years ago

· 2829th in this Competition

arrow\_drop\_up0

more\_vert

Thank you. With 170<200 epocs and ensemble of 12-14 models. I got 42% of the total training utility score on a 60/40 CV split. Albeit the 40% part had only 20% of the total score. It wasn't a contiguous split. Didn't use that model for the final submission thinking it was an overfit. It had 4400+ on a public lb. I would be curious to see how that model would do against the final data set though. I hope they will make it public after the competition is over. For the final submission, I used the models that had a 19%-20% (~44K) in train utility score and had higher lb scores. They took between 50-90 epocs to train (different folds and seeds).

replyReply

![](https://www.kaggle.com/static/images/discussion/appreciation-light.svg)

## Appreciation (1)

[walter's profile](https://www.kaggle.com/hwu001)

[**walter**](https://www.kaggle.com/hwu001)

Posted 6 years ago

· 1135th in this Competition

arrow\_drop\_up0

more\_vert

oh I understand, thank you!

reCAPTCHA

Recaptcha requires verification.

protected by **reCAPTCHA**