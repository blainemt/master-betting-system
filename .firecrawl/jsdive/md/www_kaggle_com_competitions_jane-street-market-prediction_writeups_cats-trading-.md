menu

[Skip to\\
\\
content](https://www.kaggle.com/competitions/jane-street-market-prediction/writeups/cats-trading-yirun-s-solution-1st-place-training-s#site-content)

[![](https://www.kaggle.com/static/images/new-site-logo-light.svg)](https://www.kaggle.com/)

Create

​

- [Home](https://www.kaggle.com/)

- [Competitions](https://www.kaggle.com/competitions)

- [Benchmarks](https://www.kaggle.com/benchmarks)

- [Arenas](https://www.kaggle.com/arenas)

- [Game Arena](https://www.kaggle.com/game-arena)


- [Data Hub](https://www.kaggle.com/competitions/jane-street-market-prediction/writeups/cats-trading-yirun-s-solution-1st-place-training-s#)


- [More](https://www.kaggle.com/competitions/jane-street-market-prediction/writeups/cats-trading-yirun-s-solution-1st-place-training-s#)


menu

[Skip to\\
\\
content](https://www.kaggle.com/competitions/jane-street-market-prediction/writeups/cats-trading-yirun-s-solution-1st-place-training-s#site-content)

[![](https://www.kaggle.com/static/images/new-site-logo-light.svg)](https://www.kaggle.com/)

[Login](https://www.kaggle.com/account/login?phase=startSignInTab&returnUrl=%2Fcompetitions%2Fjane-street-market-prediction%2Fwriteups%2Fcats-trading-yirun-s-solution-1st-place-training-s) [Sign Up](https://www.kaggle.com/account/login?phase=startRegisterTab&returnUrl=%2Fcompetitions%2Fjane-street-market-prediction%2Fwriteups%2Fcats-trading-yirun-s-solution-1st-place-training-s)

Yirun's Solution (1st place): Training Supervised Autoencoder with MLP — Jane Street Market Prediction

# Yirun's Solution (1st place): Training Supervised Autoencoder with MLP

[![](https://www.kaggle.com/competitions/23304/images/thumbnail)\\
\\
Jane Street Market Prediction](https://www.kaggle.com/competitions/jane-street-market-prediction)

Solution Writeup · 1st place · Oct 18, 2021

**Update:** The single-model AE-MLP scores 6022.202 on the private leaderboard, which is still 1st place!

**Notebook (Training):** [Jane Street: Supervised Autoencoder MLP](https://www.kaggle.com/gogo827jz/jane-street-supervised-autoencoder-mlp?scriptVersionId=73762661)

In this competition, I have used a supervised autoencoder MLP approach and my teammates use XGBoost. Our final submission is a simple blend of these two models. Here, I would like to explain my approach in detail.

The supervised autoencoder approach was initially proposed in [Bottleneck encoder + MLP + Keras Tuner 8601c5](https://www.kaggle.com/aimind/bottleneck-encoder-mlp-keras-tuner-8601c5), where one supervised autoencoder is trained separately before cross-validation (CV) split. I have realised that this training may cause label leakage because the autoencoder has seen part of the data in the validation set in each CV split and it can generate label-leakage features to overfit. So, my approach is to train the supervised autoencoder along with MLP in one model in each CV split. The training processes and explanations are given in the notebook and the following statements.

**Cross-Validation (CV) Strategy and Feature Engineering:**

- 5-fold 31-gap purged group time-series split
- Remove first 85 days for training since they have different feature variance
- Forward-fill the missing values
- Transfer all resp targets (resp, resp\_1, resp\_2, resp\_3, resp\_4) to action for multi-label classification
- Use the mean of the absolute values of all resp targets as sample weights for training so that the model can focus on capturing samples with large absolute resp.
- During inference, the mean of all predicted actions is taken as the final probability

**Deep Learning Model:**

- Use autoencoder to create new features, concatenating with the original features as the input to the downstream MLP model
- Train autoencoder and MLP together in each CV split to prevent data leakage
- Add target information to autoencoder (supervised learning) to force it to generate more relevant features, and to create a shortcut for backpropagation of gradient
- Add Gaussian noise layer before encoder for data augmentation and to prevent overfitting
- Use swish activation function instead of ReLU to prevent ‘dead neuron’ and smooth the gradient
- Batch Normalisation and Dropout are used for MLP
- Train the model with 3 different random seeds and take the average to reduce prediction variance
- Only use the models (with different seeds) trained in the last two CV splits since they have seen more data
- Only monitor the BCE loss of MLP instead of the overall loss for early stopping
- Use Hyperopt to find the optimal hyperparameter set

Tagged

[Deep Learning](https://www.kaggle.com/search?q=deep+learning+tag%3A%22deep+learning%22) [Neural Networks](https://www.kaggle.com/search?q=neural+networks+tag%3A%22neural+networks%22)

Authors

[VECTOR's profile](https://www.kaggle.com/vikazrajpurohit)

[VECTOR](https://www.kaggle.com/vikazrajpurohit)

vikazrajpurohit

[Yirun Zhang's profile](https://www.kaggle.com/gogo827jz)

[Yirun Zhang](https://www.kaggle.com/gogo827jz)

gogo827jz

[Mingjie Wang's profile](https://www.kaggle.com/xiaowangiiiii)

[Mingjie Wang](https://www.kaggle.com/xiaowangiiiii)

xiaowangiiiii

[Colton Smith's profile](https://www.kaggle.com/coltonfsmith)

[Colton Smith](https://www.kaggle.com/coltonfsmith)

coltonfsmith

[yuanzhe zhou's profile](https://www.kaggle.com/yuanzhezhou)

[yuanzhe zhou](https://www.kaggle.com/yuanzhezhou)

yuanzhezhou

arrow\_drop\_up356

Sharemore\_horiz

## Citation

VECTOR, Yirun Zhang, Mingjie Wang, Colton Smith, yuanzhe zhou. Yirun's Solution (1st place): Training Supervised Autoencoder with MLP. https://www.kaggle.com/competitions/jane-street-market-prediction/writeups/cats-trading-yirun-s-solution-1st-place-training-s. 2021. Kaggle

![love](https://www.kaggle.com/static/images/community/reactions/love.svg)38

comment

## 48 Comments

[5 appreciation comments](https://www.kaggle.com/competitions/jane-street-market-prediction/writeups/cats-trading-yirun-s-solution-1st-place-training-s#appreciation)

Hotness

[朴大福's profile](https://www.kaggle.com/southsakura)

[**朴大福**](https://www.kaggle.com/southsakura)

Posted 5 years ago

arrow\_drop\_up7

more\_vert

🐂

replyReply

[Jiajun Huang's profile](https://www.kaggle.com/jiajunhuang43)

[**Jiajun Huang**](https://www.kaggle.com/jiajunhuang43)

Posted 2 years ago

arrow\_drop\_up1

more\_vert

🖊️

replyReply

[Andy's profile](https://www.kaggle.com/andy1010)

[**Andy**](https://www.kaggle.com/andy1010)

Posted 6 years ago

· 15th in this Competition

arrow\_drop\_up6

more\_vert

Wow, did not expect your solution was this simple. In my case, a swap noise DAE gave me a better result and added varieties to my ensemble. Hope you stay on top in the future reruns!

replyReply

[Yirun Zhang's profile](https://www.kaggle.com/gogo827jz)

[**Yirun Zhang**](https://www.kaggle.com/gogo827jz)

Topic Author

Posted 6 years ago

· 1st in this Competition

arrow\_drop\_up11

more\_vert

I have various more complex solutions but not submitted. Not sure how they perform.

replyReply

[Carl McBride Ellis's profile](https://www.kaggle.com/carlmcbrideellis)

[**Carl McBride Ellis**](https://www.kaggle.com/carlmcbrideellis)

Posted 6 years ago

· 240th in this Competition

arrow\_drop\_up6

more\_vert

Usually we see the Private score for _all_ of our submissions, selected or not. Given the computational overhead in this competition I understand that it is totally impractical. However I too would really like to have seen how our many different and varied experiments performed on the Private data…

All the best

replyReply

[Tensor Girl's profile](https://www.kaggle.com/usharengaraju)

[**Tensor Girl**](https://www.kaggle.com/usharengaraju)

Posted 6 years ago

· 1312th in this Competition

arrow\_drop\_up6

more\_vert

[@carlmcbrideellis](https://www.kaggle.com/carlmcbrideellis) Even I am curious to know how all of my team solutions performed . I had a gut feeling that simplest solution will win Gold in this competition from the beginning .

replyReply

[Shuhao Cao's profile](https://www.kaggle.com/scaomath)

[**Shuhao Cao**](https://www.kaggle.com/scaomath)

Posted 6 years ago

· 240th in this Competition

arrow\_drop\_up5

more\_vert

😂 Coincidentally, we are writing an academic paper that uses this idea (supervised training for an encoder) to do operator learning between infinite dimensional Banach spaces (different network structure though).

replyReply

[Yirun Zhang's profile](https://www.kaggle.com/gogo827jz)

[**Yirun Zhang**](https://www.kaggle.com/gogo827jz)

Topic Author

Posted 6 years ago

· 1st in this Competition

arrow\_drop\_up4

more\_vert

Sounds very interesting. Please let me know if it is published someday. 👍

replyReply

[Mingjie Wang's profile](https://www.kaggle.com/xiaowangiiiii)

[**Mingjie Wang**](https://www.kaggle.com/xiaowangiiiii)

Posted 6 years ago

· 1st in this Competition

arrow\_drop\_up4

more\_vert

shake shake！🙈🙈🙈

replyReply

[marketneutral's profile](https://www.kaggle.com/marketneutral)

[**marketneutral**](https://www.kaggle.com/marketneutral)

Posted 6 years ago

· 2239th in this Competition

arrow\_drop\_up3

more\_vert

Can you share some details on the XGBoost model, e.g., max tree depth, number of trees? Also how you weighted/blended these two models?

replyReply

[Yirun Zhang's profile](https://www.kaggle.com/gogo827jz)

[**Yirun Zhang**](https://www.kaggle.com/gogo827jz)

Topic Author

Posted 6 years ago

· 1st in this Competition

arrow\_drop\_up3

more\_vert

Please see more details in

[https://www.kaggle.com/c/jane-street-market-prediction/discussion/229623](https://www.kaggle.com/c/jane-street-market-prediction/discussion/229623)

[https://www.kaggle.com/xiaowangiiiii/current-1th-jane-street-ae-mlp-xgb](https://www.kaggle.com/xiaowangiiiii/current-1th-jane-street-ae-mlp-xgb)

replyReply

[Pratik Poudel's profile](https://www.kaggle.com/ptrikp)

[**Pratik Poudel**](https://www.kaggle.com/ptrikp)

Posted 6 years ago

· 1304th in this Competition

arrow\_drop\_up2

more\_vert

I believe doing regression and then feeding the predictions to a good classification model would do good. Besides that some feature engineering using combinations of features would do a great job that i was unable to do. I did try some combinations but the code exceeded time limit. I did submit 1 overfit classification model and 1 regression-classification model. I got the results classification = 3718.025(6842.609 Previous Leaderboard) and regression-classification=4678.781(6109.097 previous)

replyReply

[Yirun Zhang's profile](https://www.kaggle.com/gogo827jz)

[**Yirun Zhang**](https://www.kaggle.com/gogo827jz)

Topic Author

Posted 6 years ago

· 1st in this Competition

arrow\_drop\_up1

more\_vert

`classification = 3718.025(6842.609 Previous Leaderboard)`

Is this one your overfitting classification model? Its score looks not that 'overfitting' because lots of overfitting models score 10000+ in the previous LB.

replyReply

3 more repliesarrow\_drop\_down

![Profile picture for Carl McBride Ellis](https://storage.googleapis.com/kaggle-avatars/thumbnails/4051350-kg.png?t=2023-10-24-16-57-21)

![Profile picture for Yirun Zhang](https://storage.googleapis.com/kaggle-avatars/thumbnails/3177784-kg.jpg)

![Profile picture for Pratik Poudel](https://storage.googleapis.com/kaggle-avatars/thumbnails/default-thumb.png)

[daforge's profile](https://www.kaggle.com/dafo99)

[**daforge**](https://www.kaggle.com/dafo99)

Posted 5 years ago

· 226th in this Competition

arrow\_drop\_up1

more\_vert

Good stuff thanks for sharing and congrats!

replyReply

[François BOYER's profile](https://www.kaggle.com/franoisboyer)

[**François BOYER**](https://www.kaggle.com/franoisboyer)

Posted 6 years ago

· 561st in this Competition

arrow\_drop\_up1

more\_vert

Thanks for sharing

What do you mean by "Add target information to autoencoder (supervised learning) "

Where do you add this target information ?

I guess not as an input, since you don't have the target at inference time.

Also when you say you trained autoencoder and MLP together in the same model : did you also train them on exactly the same data ? And using the autoencoder embedding as input.

I was afraid to train them on the same data because I didn't want the autoencoder to provide too "optimistic" / overfitted embedding during training

replyReply

[Yirun Zhang's profile](https://www.kaggle.com/gogo827jz)

[**Yirun Zhang**](https://www.kaggle.com/gogo827jz)

Topic Author

Posted 6 years ago

· 1st in this Competition

arrow\_drop\_up0

more\_vert

Please check the summary figure in my notebook, which should answer your question about target information.

replyReply

[NoMalady's profile](https://www.kaggle.com/behlarjun)

[**NoMalady**](https://www.kaggle.com/behlarjun)

Posted 6 years ago

· 3085th in this Competition

arrow\_drop\_up1

more\_vert

Great Work [@gogo827jz](https://www.kaggle.com/gogo827jz)

replyReply

[ilovepotatoes's profile](https://www.kaggle.com/thakurudit)

[**ilovepotatoes**](https://www.kaggle.com/thakurudit)

Posted 6 years ago

· 1363rd in this Competition

arrow\_drop\_up1

more\_vert

Keep up the good work!. This time cat isn't shaking down ;)

replyReply

[Olusesi Adebisi's profile](https://www.kaggle.com/olusesiadebisi)

[**Olusesi Adebisi**](https://www.kaggle.com/olusesiadebisi)

Posted 6 years ago

arrow\_drop\_up0

more\_vert

Thank you [@gogo827jz](https://www.kaggle.com/gogo827jz) for sharing.Congratulation on your leadership position. Even in front of criticism you showed high humility and learned. You see criticism as feedback for improvement. I like your strategy and cannot help but try to follow it. Congratulations once again.

replyReply

[Bs004's profile](https://www.kaggle.com/bharatsahu)

[**Bs004**](https://www.kaggle.com/bharatsahu)

Posted 6 years ago

· 676th in this Competition

arrow\_drop\_up1

more\_vert

I'm confused on how you will use autoencoder while prediction on unseen data as you won't have target variable there?

replyReply

[Yirun Zhang's profile](https://www.kaggle.com/gogo827jz)

[**Yirun Zhang**](https://www.kaggle.com/gogo827jz)

Topic Author

Posted 6 years ago

· 1st in this Competition

arrow\_drop\_up0

more\_vert

You only need the encoder part of the autoencoder when predicting.

replyReply

[Kaggoo's profile](https://www.kaggle.com/lpachuong)

[**Kaggoo**](https://www.kaggle.com/lpachuong)

Posted 2 years ago

· 447th in this Competition

arrow\_drop\_up0

more\_vert

Thanks [@gogo827jz](https://www.kaggle.com/gogo827jz) for the notebook. Can you explain the part where you said "autoencoder when predicting"? Can you please share the inference notebook?

replyReply

[MXK's profile](https://www.kaggle.com/mouafekmk)

[**MXK**](https://www.kaggle.com/mouafekmk)

Posted 6 years ago

· 1088th in this Competition

arrow\_drop\_up1

more\_vert

[@gogo827jz](https://www.kaggle.com/gogo827jz) I have followed most of your work and discussions, and it's actually your Linkedin post that brought me here, so once again I'm gonna say, congrats and well deserved as well as thank you for sharing these insights with us =)

replyReply

[marketneutral's profile](https://www.kaggle.com/marketneutral)

[**marketneutral**](https://www.kaggle.com/marketneutral)

Posted 6 years ago

· 2239th in this Competition

arrow\_drop\_up1

more\_vert

Thanks very much for sharing. I'm excited to see you so high in the LB as you have been so helpful in sharing ideas and notebooks along the way.

I'm not trolling here -- this is an honestly curious question -- what happened to the guy who so aggressive with you in the forums saying a deep learning approach was nonsense overfitting and a rules-based approach was the way to go? Where is he on the leaderboard thus far?

replyReply

[Yirun Zhang's profile](https://www.kaggle.com/gogo827jz)

[**Yirun Zhang**](https://www.kaggle.com/gogo827jz)

Topic Author

Posted 6 years ago

· 1st in this Competition

arrow\_drop\_up4

more\_vert

I only remember that I was criticised for publishing the neural network starter notebook which uses the vanilla group CV split (not purged time-series CV) and it potentially contains time-leakage and overfitting problems. Actually, he was right on this, so I added some explanation later.

replyReply

[DSs404's profile](https://www.kaggle.com/dss404)

[**DSs404**](https://www.kaggle.com/dss404)

Posted 6 years ago

arrow\_drop\_up1

more\_vert

nice sharing！

replyReply

[Thrinesh Duvvuru's profile](https://www.kaggle.com/thrineshduvvuru)

[**Thrinesh Duvvuru**](https://www.kaggle.com/thrineshduvvuru)

Posted 6 years ago

arrow\_drop\_up1

more\_vert

Awesome [@gogo827jz](https://www.kaggle.com/gogo827jz) .keep rocking

replyReply

[Olusesi Adebisi's profile](https://www.kaggle.com/olusesiadebisi)

[**Olusesi Adebisi**](https://www.kaggle.com/olusesiadebisi)

Posted 6 years ago

arrow\_drop\_up1

more\_vert

The detail about the submission is quite intuitive but I need insight into the coding orientation. I think the stated label leakages may be prevented if the constituent units of the code are put into respective functions. What do you think? My own contribution of function training:

[https://www.kaggle.com/olusesiadebisi/jane-street-market-function-trained](https://www.kaggle.com/olusesiadebisi/jane-street-market-function-trained)

provided an 80% accuracy. Please advise am still learning.

replyReply

[Lucas Morin's profile](https://www.kaggle.com/lucasmorin)

[**Lucas Morin**](https://www.kaggle.com/lucasmorin)

Posted 6 years ago

· 626th in this Competition

arrow\_drop\_up1

more\_vert

Thanks for sharing. This one hurts a bit as it doesn't really seems too far from my NN solution taht completely broke down.

Mind to elaborate a bit on how you choose your architecture ? What was your hyperoptimisation strategy (finding optimal parameters globally / on each fold) ?

replyReply

[Yirun Zhang's profile](https://www.kaggle.com/gogo827jz)

[**Yirun Zhang**](https://www.kaggle.com/gogo827jz)

Topic Author

Posted 6 years ago

· 1st in this Competition

arrow\_drop\_up7

more\_vert

I use hyperopt to search the global hyperparameter set. It improves the score a lot.

replyReply

[Alif Sathar's profile](https://www.kaggle.com/alifsathar)

[**Alif Sathar**](https://www.kaggle.com/alifsathar)

Posted 6 months ago

arrow\_drop\_up0

more\_vert

bravo……….

replyReply

[nanpolend's profile](https://www.kaggle.com/nanpolend)

[**nanpolend**](https://www.kaggle.com/nanpolend)

Posted 2 years ago

arrow\_drop\_up0

more\_vert

讚非常好的模型我自己找時間跑看看

replyReply

[Ali_Haider_Ahmad's profile](https://www.kaggle.com/alihaiderahmad)

[**Ali\_Haider\_Ahmad**](https://www.kaggle.com/alihaiderahmad)

Posted 2 years ago

arrow\_drop\_up0

more\_vert

A lot to learn from you 😁

replyReply

[Qian Pan's profile](https://www.kaggle.com/harrisonpan)

[**Qian Pan**](https://www.kaggle.com/harrisonpan)

Posted 2 years ago

arrow\_drop\_up0

more\_vert

this solution is awesome!

replyReply

[devil_monarch's profile](https://www.kaggle.com/devilmonarch)

[**devil\_monarch**](https://www.kaggle.com/devilmonarch)

Posted 2 years ago

arrow\_drop\_up0

more\_vert

goated

replyReply

[Abhishek Kumar's profile](https://www.kaggle.com/abhishekkumarphysics)

[**Abhishek Kumar**](https://www.kaggle.com/abhishekkumarphysics)

Posted 2 years ago

arrow\_drop\_up0

more\_vert

Wow excellent

replyReply

[C4rl05/V's profile](https://www.kaggle.com/cv13j0)

[**C4rl05/V**](https://www.kaggle.com/cv13j0)

Posted 5 years ago

arrow\_drop\_up0

more\_vert

Hello [@gogo827jz](https://www.kaggle.com/gogo827jz), how do you find these strategies? Super interesting reading

replyReply

[Hao Chen's profile](https://www.kaggle.com/calvchen)

[**Hao Chen**](https://www.kaggle.com/calvchen)

Posted 5 years ago

arrow\_drop\_up0

more\_vert

Simple but unexpectedly effective method. Thanks!

replyReply

This comment has been deleted.

[Yirun Zhang's profile](https://www.kaggle.com/gogo827jz)

[**Yirun Zhang**](https://www.kaggle.com/gogo827jz)

Topic Author

Posted 5 years ago

· 1st in this Competition

arrow\_drop\_up0

more\_vert

No domain knowledge is needed.

replyReply

This comment has been deleted.

![](https://www.kaggle.com/static/images/discussion/appreciation-light.svg)

## Appreciation (5)

[Dr. PS's profile](https://www.kaggle.com/preetisingla)

[**Dr. PS**](https://www.kaggle.com/preetisingla)

Posted 5 years ago

arrow\_drop\_up2

more\_vert

Great work, Thanks for sharing.

[Qianye's profile](https://www.kaggle.com/qianyetang)

[**Qianye**](https://www.kaggle.com/qianyetang)

Posted 5 years ago

arrow\_drop\_up1

more\_vert

Thanks for sharing!

[Ashvinee's profile](https://www.kaggle.com/sparten)

[**Ashvinee**](https://www.kaggle.com/sparten)

Posted 5 years ago

arrow\_drop\_up1

more\_vert

Thanks for sharing.

[Shantelle's profile](https://www.kaggle.com/shantelle)

[**Shantelle**](https://www.kaggle.com/shantelle)

Posted 5 years ago

arrow\_drop\_up1

more\_vert

Thanks for sharing.

[GIClaire's profile](https://www.kaggle.com/giclaire)

[**GIClaire**](https://www.kaggle.com/giclaire)

Posted 2 years ago

arrow\_drop\_up0

more\_vert

Learned a lot! Thank u!

reCAPTCHA

Recaptcha requires verification.

protected by **reCAPTCHA**