menu

[Skip to\\
\\
content](https://www.kaggle.com/c/jane-street-real-time-market-data-forecasting/writeups/evgeniia-grigoreva-private-lb-8th-solution#site-content)

[![](https://www.kaggle.com/static/images/new-site-logo-light.svg)](https://www.kaggle.com/)

Create

​

- [Home](https://www.kaggle.com/)

- [Competitions](https://www.kaggle.com/competitions)

- [Benchmarks](https://www.kaggle.com/benchmarks)

- [Arenas](https://www.kaggle.com/arenas)

- [Game Arena](https://www.kaggle.com/game-arena)


- [Data Hub](https://www.kaggle.com/c/jane-street-real-time-market-data-forecasting/writeups/evgeniia-grigoreva-private-lb-8th-solution#)


- [More](https://www.kaggle.com/c/jane-street-real-time-market-data-forecasting/writeups/evgeniia-grigoreva-private-lb-8th-solution#)


menu

[Skip to\\
\\
content](https://www.kaggle.com/c/jane-street-real-time-market-data-forecasting/writeups/evgeniia-grigoreva-private-lb-8th-solution#site-content)

[![](https://www.kaggle.com/static/images/new-site-logo-light.svg)](https://www.kaggle.com/)

[Login](https://www.kaggle.com/account/login?phase=startSignInTab&returnUrl=%2Fc%2Fjane-street-real-time-market-data-forecasting%2Fwriteups%2Fevgeniia-grigoreva-private-lb-8th-solution) [Sign Up](https://www.kaggle.com/account/login?phase=startRegisterTab&returnUrl=%2Fc%2Fjane-street-real-time-market-data-forecasting%2Fwriteups%2Fevgeniia-grigoreva-private-lb-8th-solution)

\[Private LB 8th\] solution — Jane Street Real-Time Market Data Forecasting

# \[Private LB 8th\] solution

[![](https://www.kaggle.com/competitions/84493/images/thumbnail)\\
\\
Jane Street Real-Time Market Data Forecasting](https://www.kaggle.com/competitions/jane-street-real-time-market-data-forecasting)

Solution Writeup · 8th place · Jul 14, 2025

First of all, thanks to the host for this amazing competition! It was a rare and exciting opportunity to apply deep learning to tabular data and test how well models can adapt to new data in real-time, simulating real-world conditions. I really enjoyed participating and learning throughout the process. Thanks also to all the participants who contributed to public discussions - I learned a lot from you! [@victorshlepov](https://www.kaggle.com/victorshlepov), [@lihaorocky](https://www.kaggle.com/lihaorocky), [@johnpayne0](https://www.kaggle.com/johnpayne0), [@shiyili](https://www.kaggle.com/shiyili)

Link to the code [https://github.com/evgeniavolkova/kagglejanestreet](https://github.com/evgeniavolkova/kagglejanestreet)

Link to the submission notebook [https://www.kaggle.com/code/eivolkova/public-6th-place?scriptVersionId=217330222](https://www.kaggle.com/code/eivolkova/public-6th-place?scriptVersionId=217330222)

## 1\. Cross-validation

I used a time-series CV with two folds. The validation size was set to 200 dates, as in the public dataset. It correlated well with the public LB scores. Additionally, the model from the first fold was tested on the last 200 dates with a 200-day gap to simulate the private dataset scenario.

## 2\. Feature engineering and data preparation

## 2.1 Sample

I used data starting from `date_id = 700`, as this is when the number of `time_id`s stabilizes at 968. I experimented with using the entire dataset, but it did not result in any score improvement.

## 2.2 Data preparation

Simple standardization and NaN imputation with zero were applied. Other methods didn't provide any improvement.

## 2.3 Feature engeneering

I used all original features except for three categorical ones (features 09–11). I also selected 16 features that showed a high correlation with the target and created two groups of additional features:

- Market averages: Averages per `date_id` and `time_id`.
- Rolling statistics: Rolling averages and standard deviations over the last 1000 `time_id`s for each symbol.

Besides that, I added `time_id` as a feature.

Adding these features resulted in an improvement of about +0.002 on CV.

## 3\. Model architecture

## 3.1 Base model

Time-series GRU with sequence equal to one day. I ended up with two slightly different architectures:

- 3-layer GRU
- 1-layer GRU followed by 2 linear layers with ReLU activation and dropout.

The second model worked better than the first model on CV (+0.001), but the first model still contributed to the ensemble, so I kept it.

MLP, time-series transformers, cross-symbol attention and embeddings didn't work for me.

### 3.2 Responders

I used 4 responders as auxiliary targets: `responder_7` and `responder_8`, and two calculated ones:

```dns
df = df.with_columns(
    (
        pl.col("responder_8")
        + pl.col("responder_8").shift(-4).over("symbol_id")
    ).fill_null(0.0).alias("responder_9"),
    (
        pl.col("responder_6")
        + pl.col("responder_6").shift(-20).over("symbol_id")
        + pl.col("responder_6").shift(-40).over("symbol_id")
    ).fill_null(0.0).alias("responder_10"),
)
content_copy
```

These are approximate rolling averages of the base target over 8 and 60 days, respectively. As described in detail in [this discussion](https://www.kaggle.com/competitions/jane-street-real-time-market-data-forecasting/discussion/555562) by [@johnpayne0](https://www.kaggle.com/johnpayne0), `responder_6` is a 20-day rolling average of some variable, while `responder_7` and `responder_8` are 120-day and 4-day rolling averages of the same variable, with some added noise. Given an N-day rolling average, we can easily calculate N\*K-day rolling averages.

A separate base model was used for each auxiliary target. The predictions from these models were then passed through a linear layer to produce the final target output, `responder_6`.

The sum of losses (weighted zero-mean R²) for each responder was used to train the model.

Adding auxiliary targets improved both CV and LB scores by about +0.001.

Models were trained using a batch size of one day, with a learning rate of 0.0005.

For submission, I trained models on data up to the last date\_id, using the number of epochs equal to the average optimal number of epochs on CV.

### 3.3 Ensemble

I ran both models on 3 seeds and took a simple unweighted average of predictions from those 6 models. This resulted in an LB score of 0.0112 (vs best single model LB 0.0105).

## 4\. Online Learning

During inference, when new data with targets becomes available, I perform one forward pass to update the model weights with a learning rate of 0.0003. This approach significantly improved the model’s performance on CV (+0.008). Interestingly, for an MLP model, the score without online learning was higher than for the GRU, but lower with online learning.

Updates are performed only with the `responder_6` loss, without auxiliary targets.

Updates are applied for the entire dataset provided during submission, including rows with is\_scored = False.

I also considered performing a full online retraining on the data up to the start of the private dataset. This would make sense because there is a significant gap between the training data and the private dataset. However, retraining the model would require distributing the training process across multiple inference steps, as the one-minute time limit between dates would not be sufficient. I believe this would have been feasible but I decided not to spend time on it, although my tests suggested that it could provide a +0.001 improvement in the score. Still, I find it amazing that, instead of a full model retraining, performing one-day updates for almost a year is enough, and the model continues to perform well.

## 5\. Technical details

### 5.1 Inference Speed

Inference speed was critically important, so I spent a significant amount of time optimizing my code, particularly data processing and calculation of rolling features.

For my final submission, it takes 0.06 seconds to run one inference step (`time_id`), 0.02 of which are spent on data processing. Updating model weights once per `date_id` takes 3.6 seconds.

I used PyTorch, but since TensorFlow is said to be faster, I tried switching to it. However, after a few days of experimenting, I couldn't achieve better performance, so I decided to stick with PyTorch.

### 5.2 Technical stack

Due to RAM requirements, I switched from Google Colab to vast.ai and was extremely happy with the decision. I wrote code locally, enjoying all the perks of VSCode, and then ran a script to push the code to github, pull it on the server and execute scripts remotely.

I also used WandB to monitor experiments, which helped me keep track of scores and easily revert to an older version of the code if something went wrong.

To debug my submission notebook and estimate submission time I used [synthetic dataset](https://www.kaggle.com/code/shiyili/js24-rmf-submission-api-debug-with-synthetic-test) by [@shiyili](https://www.kaggle.com/shiyili).

### 6\. Scores

|  | CV fold 0 | CV fold 1v | Fold 1 with 200 days gap | CV avg |
| --- | --- | --- | --- | --- |
| GRU 1 without both auxiliary targets and online learning | 0.0161 | 0.0062 | 0.0011 | 0.0112 |
| GRU 1 without auxiliary targets | 0.0235 | 0.0148 | 0.0136 | 0.0190 |
| GRU 1 | 0.0249 | 0.0153 | 0.0147 | 0.0201 |
| GRU 2 | 0.0262 | 0.0166 | 0.0161 | 0.0214 |
| GRU 1 + GRU 2 | 0.0268 | 0.0169 | 0.0163 | 0.0218 |
| GRU 1 3 seeds | 0.0258 | 0.0164 | 0.0152 | 0.0211 |
| GRU 2 3 seeds | 0.0267 | 0.0175 | 0.0163 | 0.0221 |
| GRU 1 + GRU 2 3 seeds | 0.0270 | 0.0175 | 0.0162 | 0.0222 |

Fold 0: `date_id`s from 1298 to 1498.

Fold 1: `date_id`s from 1499 to 1698.

Author

[Evgeniia Grigoreva's profile](https://www.kaggle.com/eivolkova)

[Evgeniia Grigoreva](https://www.kaggle.com/eivolkova)

eivolkova

arrow\_drop\_up297

Sharemore\_horiz

## Citation

Evgeniia Grigoreva. \[Private LB 8th\] solution. https://www.kaggle.com/competitions/jane-street-real-time-market-data-forecasting/writeups/evgeniia-grigoreva-private-lb-8th-solution. 2025. Kaggle

![thankYou](https://www.kaggle.com/static/images/community/reactions/thank_you.svg)52

![yay](https://www.kaggle.com/static/images/community/reactions/yay.svg)16

![love](https://www.kaggle.com/static/images/community/reactions/love.svg)12

![kaggle](https://www.kaggle.com/static/images/logos/kaggle-k-gradient.png)1

comment

## 52 Comments

[6 appreciation comments](https://www.kaggle.com/c/jane-street-real-time-market-data-forecasting/writeups/evgeniia-grigoreva-private-lb-8th-solution#appreciation)

Hotness

[Maciej Zawadzki's profile](https://www.kaggle.com/maciejzawadzki)

[**Maciej Zawadzki**](https://www.kaggle.com/maciejzawadzki)

Posted 2 years ago

· 14th in this Competition

arrow\_drop\_up4

more\_vert

Congratulations Evgeniia! Nice solution and a great outcome.

I noticed that many people were stuck around 0.96 for a while before jumping to 1.06. I believe that this happened to you; and I know it happened to many others in the top 10. Anyhow, do you remember what it was that caused the jump? Was it the adoption of recurrent models? Asking for a friend stuck at 0.96 :) It seems that a more sophisticated incorporation of time into the model became important at this point.

replyReply

This comment has been deleted.

[Evgeniia Grigoreva's profile](https://www.kaggle.com/eivolkova)

[**Evgeniia Grigoreva**](https://www.kaggle.com/eivolkova)

Topic Author

Posted 2 years ago

· 8th in this Competition

arrow\_drop\_up3

more\_vert

Thanks, Maciej!

I tried to remember, but I couldn’t :) I think at that point I was tuning model parameters and online learning. My latest jumps were due to ensembling and introduction of auxiliary targets.

replyReply

[Sumen Zhang's profile](https://www.kaggle.com/sumenzhang)

[**Sumen Zhang**](https://www.kaggle.com/sumenzhang)

Posted 2 years ago

· 171st in this Competition

arrow\_drop\_up1

more\_vert

Thanks for sharing your impressive work! Quick question: Is your sequence length 968? Also, what device did you use for training? I'm using an RTX 4090, but setting seq\_len to 968 for one day's data causes an OOM error.

replyReply

[Maciej Zawadzki's profile](https://www.kaggle.com/maciejzawadzki)

[**Maciej Zawadzki**](https://www.kaggle.com/maciejzawadzki)

Posted 2 years ago

· 14th in this Competition

arrow\_drop\_up1

more\_vert

[@sumenzhang](https://www.kaggle.com/sumenzhang) evgeniia precomputes the features outside of torch. She also uses data with date\_id >= 700. So that helps with memory. And, I haven’t tested this, but I think her DataSource loads each batch into CUDA individually. Also, it is my understanding that she trains on cloud based as opposed to local hardware. My statements are based on my understanding of Evgeniia’s code in her git repo, that she linked to above.

From my personal experience with a 4090 card, you can just load all the data into memory, but you’d then have to calculate any derived features in torch (or whatever framework you’re using) one batch at a time as you’re using that batch. Or, you can switch for bfloat16, which uses half the memory.

replyReply

[Sergei Fironov's profile](https://www.kaggle.com/sergeifironov)

[**Sergei Fironov**](https://www.kaggle.com/sergeifironov)

Posted 2 years ago

arrow\_drop\_up1

more\_vert

Thank you so much for the great report! Very cool! Congratulations on the excellent result!

Interestingly, 3,700 teams participated in this competition. Surely many people have tried GRU. And I'm one of them. But I have a much worse results on LB for pure 3-layers RNN with the same feature enginering. Even though online learning provided about the same boost for me. I still haven't figured out what the secret is.

replyReply

[emoji\_people](https://www.kaggle.com/zoutain)

[**ZT**](https://www.kaggle.com/zoutain)

Posted 2 years ago

· 974th in this Competition

arrow\_drop\_up1

more\_vert

Thanks for sharing!

Did you normalize per symbol or was it gloable normalization for the entire column?

replyReply

[Evgeniia Grigoreva's profile](https://www.kaggle.com/eivolkova)

[**Evgeniia Grigoreva**](https://www.kaggle.com/eivolkova)

Topic Author

Posted 2 years ago

· 8th in this Competition

arrow\_drop\_up0

more\_vert

Global standardization

replyReply

![thankYou](https://www.kaggle.com/static/images/community/reactions/thank_you.svg)2

This comment has been deleted.

[鸽鸽257's profile](https://www.kaggle.com/vincentvvv)

[**鸽鸽257**](https://www.kaggle.com/vincentvvv)

Posted 2 years ago

· 17th in this Competition

arrow\_drop\_up1

more\_vert

Thank you for sharing! Great Job !

> A separate base model was used for each auxiliary target. The predictions from these models were then passed through a linear layer to produce the final target output, responder\_6.

may I ask why you chose to use separate models to predict auxiliary targets, instead of using a single model with multiple outputs ?

replyReply

[Evgeniia Grigoreva's profile](https://www.kaggle.com/eivolkova)

[**Evgeniia Grigoreva**](https://www.kaggle.com/eivolkova)

Topic Author

Posted 2 years ago

· 8th in this Competition

arrow\_drop\_up1

more\_vert

Because it worked better:) I suppose one model is not enough to fully capture different patterns associated with different responders

replyReply

![love](https://www.kaggle.com/static/images/community/reactions/love.svg)1

[linux.do's profile](https://www.kaggle.com/shiyili)

[**linux.do**](https://www.kaggle.com/shiyili)

Posted 2 years ago

· 18th in this Competition

arrow\_drop\_up1

more\_vert

Big congrats and great solution! Thx for sharing! I find my solution is very much alike yours (model choice, training strategy, online learning, etc), but I wish I could have paid more attention to the details as you have done.

replyReply

[Haoze Hou's profile](https://www.kaggle.com/test02934)

[**Haoze Hou**](https://www.kaggle.com/test02934)

Posted 2 years ago

· 4th in this Competition

arrow\_drop\_up1

more\_vert

Thanks for sharing! Will the engineered features improve the performance in LB? I have tried to do some feature engineering, it has slightly improved the CV but no boost on LB.

replyReply

[Evgeniia Grigoreva's profile](https://www.kaggle.com/eivolkova)

[**Evgeniia Grigoreva**](https://www.kaggle.com/eivolkova)

Topic Author

Posted 2 years ago

· 8th in this Competition

arrow\_drop\_up0

more\_vert

Yes, they improved both LB and CV scores significantly

replyReply

[Thomas Dueholm Hansen's profile](https://www.kaggle.com/thomasdueholmhansen)

[**Thomas Dueholm Hansen**](https://www.kaggle.com/thomasdueholmhansen)

Posted 2 years ago

· 6th in this Competition

arrow\_drop\_up1

more\_vert

Thanks for sharing! I did not even consider using GRU, so that was a bit of a blind spot for me. I briefly tried LSTM, but transformers worked much better for me.

replyReply

[Evgeniia Grigoreva's profile](https://www.kaggle.com/eivolkova)

[**Evgeniia Grigoreva**](https://www.kaggle.com/eivolkova)

Topic Author

Posted 2 years ago

· 8th in this Competition

arrow\_drop\_up1

more\_vert

I did exactly the opposite :) I hope to see your solution with transformers!

replyReply

[Thomas Dueholm Hansen's profile](https://www.kaggle.com/thomasdueholmhansen)

[**Thomas Dueholm Hansen**](https://www.kaggle.com/thomasdueholmhansen)

Posted 2 years ago

· 6th in this Competition

arrow\_drop\_up2

more\_vert

I am not currently planning to make a post about my solution, but I may change my mind if enough information becomes public knowledge.

replyReply

9 more repliesarrow\_drop\_down

![Profile picture for leo](https://storage.googleapis.com/kaggle-avatars/thumbnails/4133373-kg.png)

![Profile picture for ponythewhite](https://storage.googleapis.com/kaggle-avatars/thumbnails/4358-kg.jpeg?t=2024-10-26-22-08-41)

![Profile picture for Thomas Dueholm Hansen](https://storage.googleapis.com/kaggle-avatars/thumbnails/11013868-kg.jpg?t=2024-12-07-21-25-16)

![Profile picture for Evgeniia Grigoreva](https://storage.googleapis.com/kaggle-avatars/thumbnails/479243-kg.jpg)

[snehal's profile](https://www.kaggle.com/snehalverma10)

[**snehal**](https://www.kaggle.com/snehalverma10)

Posted 2 years ago

· 15th in this Competition

arrow\_drop\_up1

more\_vert

Wow amazing solution! I didn't think to use the lagged responder as another target that's so smart.

replyReply

[Marília Prata's profile](https://www.kaggle.com/mpwolke)

[**Marília Prata**](https://www.kaggle.com/mpwolke)

Posted 2 years ago

arrow\_drop\_up0

more\_vert

Congratulations Grigoreva and thanks for sharing your 6th place Solution.

It's a huge achievement.

replyReply

[Wang Xiaokang's profile](https://www.kaggle.com/wangxk15)

[**Wang Xiaokang**](https://www.kaggle.com/wangxk15)

Posted a year ago

· 1538th in this Competition

arrow\_drop\_up0

more\_vert

Thanks a lot. Would you explain how do you add the time\_id as a feature? Since GRU needs a 3-dimensional data including a lookback window. If time\_id itself is a feature, what would the structure of this feature? Like (0,1,2,…,T), (1,2,3,…,T+1) for each sample? And did you do a normalization like you did on others features?

replyReply

[shanzhong8's profile](https://www.kaggle.com/shanzhong8)

[**shanzhong8**](https://www.kaggle.com/shanzhong8)

Posted a year ago

· 21st in this Competition

arrow\_drop\_up0

more\_vert

Congratulations on your solo gold! Cheers!

replyReply

[Mohamed Gamal's profile](https://www.kaggle.com/mhmdgamal)

[**Mohamed Gamal**](https://www.kaggle.com/mhmdgamal)

Posted a year ago

arrow\_drop\_up0

more\_vert

Incredible work and congratulations, your approach is a masterclass in adapting deep learning to tabular data under real-time constraints. I especially appreciate the clarity in how you handled time-series CV, engineered features with rolling stats, and used auxiliary responders for signal smoothing

replyReply

[Henry's profile](https://www.kaggle.com/lichenwang)

[**Henry**](https://www.kaggle.com/lichenwang)

Posted 2 years ago

arrow\_drop\_up0

more\_vert

fresh new codes, very useful!

replyReply

['s profile](https://www.kaggle.com/)

Posted 2 years ago

arrow\_drop\_up0

more\_vert

Thanks for sharing and congratulations for the results!!

replyReply

[Gizachew Alemu's profile](https://www.kaggle.com/gizachewalemu)

[**Gizachew Alemu**](https://www.kaggle.com/gizachewalemu)

Posted 2 years ago

arrow\_drop\_up0

more\_vert

Thank you very much for the report andCongrats on the excellent result!

replyReply

[Mehdi Chardoli's profile](https://www.kaggle.com/mehdichardoli)

[**Mehdi Chardoli**](https://www.kaggle.com/mehdichardoli)

Posted 2 years ago

arrow\_drop\_up0

more\_vert

Thank you so much for the great report! Very cool! Congratulations on the excellent result!

replyReply

[cue xie's profile](https://www.kaggle.com/cuexie)

[**cue xie**](https://www.kaggle.com/cuexie)

Posted 2 years ago

arrow\_drop\_up0

more\_vert

> I also selected 16 features that showed a high correlation with the target and created two groups of additional features

Thanks for sharing. Really great solution! I'm curious how these sixteen features were selected.

replyReply

[emoji\_people](https://www.kaggle.com/zhangyue199)

[**MJeremy**](https://www.kaggle.com/zhangyue199)

Posted 2 years ago

· 135th in this Competition

arrow\_drop\_up0

more\_vert

Hi [@eivolkova](https://www.kaggle.com/eivolkova) thanks for sharing. Want to understand the reason behind using auxiliary target, while we know `responder_6` is a 20 day rolling averages, but why setting a target of additions of (-20) and (-40) would help? want to understand the logic, :thanks!

replyReply

[doggysmallnose's profile](https://www.kaggle.com/doggysmallnose)

[**doggysmallnose**](https://www.kaggle.com/doggysmallnose)

Posted 2 years ago

arrow\_drop\_up0

more\_vert

nice read!

replyReply

[Natan Labarrère's profile](https://www.kaggle.com/natanlabarrere)

[**Natan Labarrère**](https://www.kaggle.com/natanlabarrere)

Posted 2 years ago

· 184th in this Competition

arrow\_drop\_up0

more\_vert

Congratulations, Evgeniia. Impressive modeling and results.

Could I ask, how do you set the input for the GRU? Given (as I understand) you have to pass previous time\_id instances of the same symbol\_id, but not all symbols are present at each time\_id?

replyReply

[Lily K's profile](https://www.kaggle.com/swilli)

[**Lily K**](https://www.kaggle.com/swilli)

Posted 2 years ago

· 876th in this Competition

arrow\_drop\_up0

more\_vert

Hi, I just wanted to say thank you for sharing this, that's something very helpful and inspiring, especially for those who are just beginners like me!

replyReply

[Akshat_Sharma_work's profile](https://www.kaggle.com/akshatsharmawork)

[**Akshat\_Sharma\_work**](https://www.kaggle.com/akshatsharmawork)

Posted 2 years ago

arrow\_drop\_up0

more\_vert

Only if I have gotten a gpu to work with, my submission wouldn't be late

replyReply

[Octavi Grau's profile](https://www.kaggle.com/octaviograu)

[**Octavi Grau**](https://www.kaggle.com/octaviograu)

Posted 2 years ago

· 408th in this Competition

arrow\_drop\_up0

more\_vert

Thank you very much for your post [@eivolkova](https://www.kaggle.com/eivolkova) ! I've learned tons of new things around this topic

replyReply

[YMJA's profile](https://www.kaggle.com/yashmaurya2025)

[**YMJA**](https://www.kaggle.com/yashmaurya2025)

Posted 2 years ago

· 180th in this Competition

arrow\_drop\_up0

more\_vert

Thanks for sharing your take on the competition.

replyReply

[Sinan Calisir's profile](https://www.kaggle.com/snnclsr)

[**Sinan Calisir**](https://www.kaggle.com/snnclsr)

Posted 2 years ago

arrow\_drop\_up0

more\_vert

Amazing write-up, congratulations, and best of luck in the next phase! Also thank you for the code!

replyReply

[Alessandro Cappellacci's profile](https://www.kaggle.com/alessandro6c)

[**Alessandro Cappellacci**](https://www.kaggle.com/alessandro6c)

Posted 2 years ago

arrow\_drop\_up0

more\_vert

Insightful solution! I noticed the decision not to use categorical variables (9-11)—was this primarily due to the dataset's structure, or were there additional considerations influencing this choice?

replyReply

[Greg's profile](https://www.kaggle.com/gregled)

[**Greg**](https://www.kaggle.com/gregled)

Posted 2 years ago

· 946th in this Competition

arrow\_drop\_up0

more\_vert

Super helpful that you shared all these details about your model which achieved one of the best scores. I've never managed to make GRU work well so I'm curious to review your repo and see what I missed. Thank you!

replyReply

[leo's profile](https://www.kaggle.com/calibrator)

[**leo**](https://www.kaggle.com/calibrator)

Posted 2 years ago

· 7th in this Competition

arrow\_drop\_up0

more\_vert

Congrats on the final results! Our approaches are very similar in general, but you have much more interesting ideas :)

> best single model LB 0.0105

Out of curiosity, by single model, do you mean one model with one seed?

replyReply

[Evgeniia Grigoreva's profile](https://www.kaggle.com/eivolkova)

[**Evgeniia Grigoreva**](https://www.kaggle.com/eivolkova)

Topic Author

Posted 2 years ago

· 8th in this Competition

arrow\_drop\_up0

more\_vert

Thanks! Yes, one model with auxiliary targets trained on one seed

replyReply

[leo's profile](https://www.kaggle.com/calibrator)

[**leo**](https://www.kaggle.com/calibrator)

Posted 2 years ago

· 7th in this Competition

arrow\_drop\_up0

more\_vert

Impressive!

replyReply

[GodGod3's profile](https://www.kaggle.com/godgod3)

[**GodGod3**](https://www.kaggle.com/godgod3)

Posted 2 years ago

· 841st in this Competition

arrow\_drop\_up0

more\_vert

Nice! But any idea your CVfold 1 is higher then fold0?

replyReply

[Michael Timbs's profile](https://www.kaggle.com/michaeltimbs)

[**Michael Timbs**](https://www.kaggle.com/michaeltimbs)

Posted 2 years ago

· 149th in this Competition

arrow\_drop\_up0

more\_vert

Thank you for this. I tried the auxiliary approach with Catbost early and it showed promise on CV but when I finally submitted to LB I got negative R2 so abandoned the approach and didn’t get a chance to revisit when I moved to an online NN setup. Was a pain spending basically 6 days of 24/7 training the auxiliary model and then main one only to find it didn’t work

The GRU on a whole day is an approach I abandoned but may have to revisit seeing you had success with it.

replyReply

[Lu Bin Liu's profile](https://www.kaggle.com/redfoongus)

[**Lu Bin Liu**](https://www.kaggle.com/redfoongus)

Posted 2 years ago

· 141st in this Competition

arrow\_drop\_up0

more\_vert

Thanks for sharing!

> Interestingly, for an MLP model, the score without online learning was higher than for the GRU, but lower with online learning.

Could you elaborate more on the architecture of this MLP model? Was everything else the same (input features, auxillary targets, OL strategy etc.)?

replyReply

[Evgeniia Grigoreva's profile](https://www.kaggle.com/eivolkova)

[**Evgeniia Grigoreva**](https://www.kaggle.com/eivolkova)

Topic Author

Posted 2 years ago

· 8th in this Competition

arrow\_drop\_up1

more\_vert

I didn’t test it with auxiliary targets, but everything else was the same. I spent time tuning it, of course, and tried a few different architectures (densenet, resnet, different activation functions, etc.).

replyReply

[Yimin Hu's profile](https://www.kaggle.com/yimin218)

[**Yimin Hu**](https://www.kaggle.com/yimin218)

Posted 2 years ago

arrow\_drop\_up0

more\_vert

Thanks for sharing your solution detals! My solution used a MLP with several hidden layers. Tuning number of neurons in the hidden layers, and finding best epoch took me most of time (too many epoch cause overfitting?). Did you face a similar situation earlier, any suggestions to overcome it. Thanks!

replyReply

[gezi's profile](https://www.kaggle.com/goldenlock)

[**gezi**](https://www.kaggle.com/goldenlock)

Posted 2 years ago

· 28th in this Competition

arrow\_drop\_up1

more\_vert

I used mlp model, it get best result with epoch 2. And from what I learned after the game end, it seems mlp model could not get much boost using online learning, for me is only about 0.0001-2 .

replyReply

[petrol_bloo's profile](https://www.kaggle.com/petrolbloo)

[**petrol\_bloo**](https://www.kaggle.com/petrolbloo)

Posted 2 years ago

· 1619th in this Competition

arrow\_drop\_up0

more\_vert

I've tried GRU too, but never get this good scores. great work!

replyReply

This comment has been deleted.

This comment has been deleted.

![](https://www.kaggle.com/static/images/discussion/appreciation-light.svg)

## Appreciation (6)

[Rakeshjj142's profile](https://www.kaggle.com/rakeshjj142)

[**Rakeshjj142**](https://www.kaggle.com/rakeshjj142)

Posted 2 years ago

arrow\_drop\_up0

more\_vert

Thanks for Sharing

[Usama Tufail's profile](https://www.kaggle.com/usamatufail)

[**Usama Tufail**](https://www.kaggle.com/usamatufail)

Posted 2 years ago

arrow\_drop\_up0

more\_vert

Good work!

[Tanishk Patil's profile](https://www.kaggle.com/tanishkpatil)

[**Tanishk Patil**](https://www.kaggle.com/tanishkpatil)

Posted 2 years ago

arrow\_drop\_up0

more\_vert

Thanks for sharing! Congratulation!

[Thomas lee's profile](https://www.kaggle.com/booksloving)

[**Thomas lee**](https://www.kaggle.com/booksloving)

Posted 2 years ago

arrow\_drop\_up0

more\_vert

Thanks for sharing!

[Muhammad Ramzan's profile](https://www.kaggle.com/iamramzanai)

[**Muhammad Ramzan**](https://www.kaggle.com/iamramzanai)

Posted 2 years ago

arrow\_drop\_up0

more\_vert

Thank you so much for the sharing

[fqch123's profile](https://www.kaggle.com/fqch123)

[**fqch123**](https://www.kaggle.com/fqch123)

Posted 2 years ago

arrow\_drop\_up0

more\_vert

Thanks for sharing!

This comment has been deleted.

This comment has been deleted.

reCAPTCHA

Recaptcha requires verification.

protected by **reCAPTCHA**