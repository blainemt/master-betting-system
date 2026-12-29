# Scribd extraction batch 02 (140 chunks)

Extract implementable formulas, distributions, pricing rules, features and validation designs for the Kalshi alt-leg parlay / prop system. Mark each as NEW vs already in MASTER_FINDINGS.md.

## [830789239#22] Algorithmic Trading: Finance vs. Sports
url: https://www.scribd.com/document/830789239/ssrn-4910378 | bucket: betting_pricing | score: 69.0 | formula_density: 0.0 | master_overlap: 0.476

Statistical models in sports betting primarily take two orms: pre-game and in-play. Pre-game models ocus on valuebetting, identiying bets where the odds ofered by the exchange exceed the true probability o the outcome. Thesemodels rely on pre-game data such as aggregate player and team statistics, line-ups, and other metrics availablebeore the match begins. In contrast, in-play models utilise live data streams, including real-time game updates andorder book data rom betting exchanges.Early statistical models in sports betting ocused on modelling price behaviour. Dixon and Coles \[15\] began withusing a Poisson arrival process, which demonstrated predictable price drits as time passed without a goal. Thisapproach exploited potential ineciencies in the betting market, yielding positive returns. Karlis and Ntzouras \[31\]advanced this research with a dynamic double Poisson model, proposing a bivariate Poisson distribution to capturethe correlation between the attack and deence parameters o the competing teams. Recent research in ootball bet-ting explores eature engineering and supervised learning. Constantinou et al. \[11\] introduced the pi-ootball model,which uses a Bayesian network to build and update team ratings. In tennis, Newton and Aslam \[41\] used Markovchains based on the probability o each server winning their point on serve. For predicting ordering probabilities inmulti-entry competitions like horse races, Harville \[23\] developed a method based on winning probabilities, assumingrunning times ollowed an independent exponential distribution. Henery \[27\] and Stern \[52\] later proposed usingnormal and gamma distributions, respectively.Moving towards in-play betting, Divos \[13\] was one o the rst to provide a comprehensive view o the in-play ootballbetting market. Divos demonstrated the applicability o nancial mathematics concepts to betting. Notably, heintroduced the Constant Intensity Model, a risk-neutral ramework or pricing and hedging in-play bets, similar tothe Black-Scholes model. Additionally, by recognising the presence o an implied intensity smile in ootball betting,Divos introduced the Local Intensity model, inspired by the local volatility model rom nance. He then comparedthe efectiveness o K-Nearest Neighbour, Linear, and Neural Network models in predicting ull-time scores rom hal-time in-play statistics. While all three models perormed comparably in terms o log-likelihood, the Neural Networkwas deemed the least preerable due to its large number o parameters. For tennis, Øvreg˚ard \[44\] investigatedthe application o Neural Networks within the in-play tennis market. He employed a Multilayer Perceptron (MLP)architecture, aiming to identiy protable trading opportunities rather than making direct price predictions. Treatingin-play betting as a regression problem rather than a classication problem allowed the MLP to efectively captureboth the magnitude o price swings and the level o condence in these predictions.18

4.4 Cutting-edge Machine Learning in Sports

This section introduces some o the more advanced machine learning models across sports including HMMs, LSTMsand Reinorcement Learning. It covers their typical applications and potential uses across the sports betting markets.

## [958691993#1] UEFA Champions League 2025/26 Predictions
url: https://www.scribd.com/document/958691993/ML-project | bucket: ml_models | score: 65.0 | formula_density: 0.0 | master_overlap: 0.647

Ensemble Methods (RF, Gradient Boosting) Multiples Leagues Accuracy, ROC  AUC Highly accurate (approximately 77%) Strong predictive power, but complex implementation for real time  A predictive analytics framework for forecasting soccer match outcomes using machine learning models

\[5\]

Regression Models General Football Data MAE, RMSE Robust results across different leagues Excellent for score prediction but less direct for discrete outcome (W/D/L) EPL Points Prediction Using Machine Learning

\[6\]

Feature Selection & ML EPL Data Accuracy Good long-term prediction High dependence on specific league structure.  A Bayesian approach to predict performance in football: a case study

\[7\]

Bayesian Modelling Single Team focus Probability estimation Provides uncertainty quantifications Excellent for probability needs but complex hierarchical setup for all teams From Players to Champions: A Generalizable Machine Learning  Approach for Match Outcome Prediction with Insights from the FIFA World Cup

\[8\]

Deep Learning/XG boost FIFA World Cup Accuracy Focus on international tournaments Generalizable features but less data density than club level football Calculating FC Barcelona's Probability of Winning the 2025 UEFA Champions League: A Holistic Statistical  Approach

\[9\]

Statistical Modeling Single Club Data Probability High focus on one team Lacks scalability for a full tournament simulation Predicting Qualification Thresholds in UEFA’s Incomplete Round-Robin Tournaments

\[10\]

Optimization Techniques UEFA tournament data Error Rate Group stage scenarios Does not fully simulate knockout stage

Research Gap

While numerous ML applications exist for football prediction, the specific requirements of forecasting the new-format UEFA Champions League (UCL) table expose several gaps: 1\. Inter-League Variance: Most existing models focus on single domestic leagues (e.g., EPL), failing to account for the high variance, unique tactics, and heterogeneous opponent strength present in inter-league competitions like the UCL. 2\. Dynamic Form Tracking: Few models adequately and dynamically update a team's strength and form between matchdays within the short, intense UCL schedule, which is crucial for accurate knockout predictions. 3\. Holistic Tournament Simulation: Existing methods often stop at match outcome prediction. There is a lack of a cohesive, single system that integrates match probabilities into a Monte Carlo simulation to provide the required final league table ranking and overall tournament win probabilities. 4\. Feature Richness: Simpler models often rely only on basic scorelines. A gap exists in integrating advanced, modern features like Expected Goals (xG), Expected Points (xPTS), and travel fatigue metrics to improve the predictive power for a premium competition like the UCL.

Proposed Model

Dataset Details

Category Features Included Source Type Purpose Team Strength (Static)

UEFA Club Coefficient, Market Value, Manager Experience. Historical Data Baseline assessment for team quality

Historical Performance

Last 5 years UCL results, Head-to-head records Public Match data by UEFA Identify historical dominance/weakness against high-tier opposition

Current Form

## [1098830831#12] Hierarchical\_Bayesian\_Modeling\_of\_Cross-League\_Per.pdf
url: https://www.scribd.com/document/1098830831/Hierarchical-Bayesian-Modeling-of-Cross-League-Per-pdf | bucket: advanced_stats | score: 60.2 | formula_density: 0.8 | master_overlap: 0.566

The ramework demonstrates useul calibration or attacking metrics, where empirical cov-erage tracks the nominal 90% target closely. Deensive metrics show greater variability incalibration. TklW is well-calibrated; Int is notably under-covered.Diagnostic analysis reveals that the Int under-coverage reects a genuine distributionalmismatch between training and test sets rather than a modelling aw: the test-set Int log-ratio standard deviation exceeds that o the training bridge, meaning the model’s predictiveintervals (estimated rom training-set variance) are too narrow or the more variable test24

Millions of documents at your fingertips, ad-free Subscribe with a free trial

distribution. This is an inherent limitation o any model trained on one time window andevaluated on another when distributional shit occurs. Clr coverage (0.800) is similarly a-ected by within-position role heterogeneity: the DEF bridge aggregates centre backs and ullbacks whose clearance rates difer systematically, inating residual variance beyond what themodel captures. Future iterations could address this by introducing position-specic hyper-priors within the deensive model, allowing the covariance structure to automatically sepa-rate width-based deenders (ull backs) rom central-area deenders (centre backs) withoutrequiring explicit position labels.The ramework’s point-prediction MAE is broadly comparable across HBFLT, Univariate,Ridge, and GBM on this test set. This is not surprising: with

n

= 45 ATT+MID and

n

= 35 DEF test observations, the statistical power to distinguish models on MAE is limited,and heavy regularisation in Ridge is optimal or small, noisy training sets. The primarydiferentiator o the Bayesian ramework is its calibrated uncertainty representation andinterpretable posterior decomposition, not a claim o superior point accuracy.

6.5 Boundaries o Multivariate Joint Architectures and Point-Prediction Trade-ofs

While the ramework demonstrates robust out-o-sample interval coverage or attacking met-rics, two structural boundaries merit explicit acknowledgment.First, the hierarchical architecture intentionally prioritises uncertainty calibration overpoint-prediction minimisation. By employing regularising hyper-priors and Student-

t

heavytails, the model applies shrinkage that pulls extreme individual predictions toward leagueand team means. This sacrices marginal point accuracy to guard against overtting tohistorical transer anomalies (an appropriate trade-of given that ootball transers are subjectto large, unobservable human and environmental shocks such as managerial changes, of-pitchdisruption, and sot-tissue injuries that no model can anticipate). The consequence is thata well-regularised ML baseline such as Ridge at

α

= 100 can match or marginally exceed25

Millions of documents at your fingertips, ad-free Subscribe with a free trial

## [1078985102#8] What if They Took the Shot - A Hierarchical Bayesian Framework for Counterfactual Expected Goals
url: https://www.scribd.com/document/1078985102/What-if-They-Took-the-Shot-A-Hierarchical-Bayesian-Framework-for-Counterfactual-Expected-Goals | bucket: advanced_stats | score: 58.7 | formula_density: 5.11 | master_overlap: 0.451

ij

))

∂



,

(8)9

and regularisation stabilises tree growth. Hyperparameters tuned by cross-validation (e.g.,

n

=

591, depth

=

4, learning rate

=

0

.

014) yield predictive perormance o

R

2

=

0

.

833, validating ea-ture quality. However, XGBoost lacks interpretability and the uncertainty quantifcation essentialor causal reasoning and transer decisions.

3.2.3. Computational Implementation

We implement all Bayesian models in

PyMC

, which supports automatic di

f

erentiation and e-fcient sampling o complex hierarchical structures. The hierarchical model estimates 148 sets o 17-dimensional player e

f

ects (approximately 2,500 parameters), requiring robust MCMC meth-ods.Inerence uses the No-U-Turn Sampler (NUTS), a Hamiltonian Monte Carlo variant. Eacho our parallel chains perorms 2,000 warmup and 2,000 sampling iterations (8,000 posteriorsamples). A target acceptance rate o 0.95 and maximum tree depth o 10 improve posteriorexploration.Maximum a posteriori (MAP) initialisation stabilises sampling in this high-dimensional space.Posterior diagnostics (



R

<

1

.

1, e

f

ective sample size

>

100 or all parameters, clean trace plots)indicate successul convergence.

3.3. Counteractual Analysis Framework

The hierarchical model enables counteractual reasoning by decomposing goal probability intocontextual e

f

ects (

x

i

) and individual fnishing ability (

γ

). This allows us to ask:

What would theexpected goals be i player B had taken player A’s shots?Shot-Level Counteractuals.

For original shooter

A

, predicted scoring probability on shot

i

is:

η

i

,

A

=

α

+

(

β

+

γ

A

)

⊤

x

i

,

(9)

p

i

,

A

=

σ

(

η

i

,

A

)

.

(10)For counteractual shooter

B

:

η

i

,

B

\|

A

=

α

+

(

β

+

γ

B

)

⊤

x

i

,

(11)

p

i

,

B

\|

A

=

σ

(

η

i

,

B

\|

A

)

,

(12)where

p

i

,

B

\|

A

denotes the probability that

player B

scores given

player A’s

shot context.10

Aggregating Counteractual xG.

I player A attempted

N

shots, the total counteractual xG orplayer B is:

xG

B

(

A

)

=

N



i

=

1

σ



α

+

(

β

+

γ

B

)

⊤

x

i



,

(13)with the observed counterpart

xG

A

(

A

)

=

N



i

=

1

σ



α

+

(

β

+

γ

A

)

⊤

x

i



.

(14)The counteractual improvement is:

∆

xG

B

←

A

=

xG

B

(

A

)

−

xG

A

(

A

)

,

(15)estimated via posterior predictive sampling.

Posterior Predictive Procedure.

For each posterior draw

s

=

1

,...,

S

:

∆

xG

s

=

xG

B

,

s

(

A

)

−

xG

A

,

s

(

A

## [371664882#4] Bayesian Model Averaging Explained
url: https://www.scribd.com/document/371664882/statsci-1 | bucket: advanced_stats | score: 56.3 | formula_density: 0.89 | master_overlap: 0.471

M

l



D



pr



M

k



D



>

1



(5)and (1) is replaced bypr







D

 =



M

k

∈



pr







M

k

D



pr



M

k



D





(6)

BAYESIAN MODEL AVERAGING

385

where



=





\



and all probabilities are implic-itly conditional on the set of models in



.This greatly reduces the number of models inthe sum in (1) and now all that is required isa search strategy to identify the models in



.Madigan and Raftery (1994) proposed one possi-ble search strategy, based on two main ideas. First,when the algorithm compares two nested mod-els and decisively rejects the simpler model, thenall submodels of the simpler model are rejected.The second idea, “Occam’s window,” concerns theinterpretation of the ratio of posterior model proba-bilities pr



M

0



D



/

pr



M

1



D



. Here

M

0

is “smaller”than

M

1

. The essential idea is shown in Figure 1:If there is evidence for

M

0

then

M

1

is rejected, butrejecting

M

0

requires strong evidence

for

the largermodel,

M

1

. If the evidence is inconclusive (falling inOccam’s window), neither model is rejected. Madi-gan and Raftery (1994) adopted 1

/

20 and 1 for

O

L

and

O

R

, respectively (see Figure 1). Raftery,Madigan and Volinsky (1996) show that adopting 1

/

20 and 20 for

O

L

and

O

R

, respectively, may pro-vide improved predictive performance; this speciﬁes

O

L

=

O

−

1

R

which amounts to using only the ﬁrstOccam’s window principle and not the second one.These principles fully deﬁne the strategy. In mostmodel classes the number of terms in (1) is typi-cally reduced to fewer than 100 models and often tofewer than 10; a reduction to one or two models isnot unusual. Madigan and Raftery (1994) provide adetailed description of the algorithm. Another way to search for the models in



is sug-gested by Volinsky, Madigan, Raftery and Kronmal(1997). They use the “leaps and bounds” algorithm(Furnival and Wilson, 1974) to rapidly identify mod-els to be used in the summation of (1).The second approach, Markov chain Monte Carlomodel composition (MC

3

), uses a Markov chainMonte Carlo method to directly approximate (1)(Madigan and York, 1995). Speciﬁcally, let



de-note the space of models under consideration. Onecan construct a Markov chain



M



t



 t

=

1



2



with state space



and equilibrium distributionpr



M

i



D



and simulate this Markov chain to ob-tain observations

M



1



M



N



. Then for any

## [1099528925#5] ML\_Mini\_Project report
url: https://www.scribd.com/document/1099528925/ML-Mini-Project-report | bucket: ml_models | score: 55.8 | formula_density: 2.51 | master_overlap: 0.497

Dataframe manipulation, median imputation, and numerical array calculations

Scikit-learn

Classification estimators, Pipelines, StandardScaler, and CalibratedClassifierCV

Matplotlib & Seaborn

Generation of reliability diagrams, correlation heatmaps, and metric bar charts

python-docx

Automated synthesis of the publication-grade mini project report

3.3 Dataset Characteristics and Clinical Attributes

The study uses the UCI Cleveland Heart Disease dataset collected by Dr. Robert Detrano at the Cleveland Clinic Foundation. It comprises 303 patient instances, 13 clinical predictors, and 1 binary diagnostic outcome as detailed in Table 3.2.

Table 3.2: Cleveland Clinical Attributes and Schema Definitions

Feature

Type / Range

Clinical Significance

age

Continuous (29–77)

Age in years; non-modifiable risk factor

sex

Binary (1=Male, 0=Female)

Biological sex; 68% male, 32% female

cp

Nominal (1, 2, 3, 4)

Chest pain type: typical, atypical, non-anginal, asymptomatic

trestbps

Continuous (94–200)

Resting blood pressure in mm Hg upon clinical triage

chol

Continuous (126–564)

Serum cholestoral in mg/dl

fbs

Binary (1=True, 0=False)

Fasting blood sugar > 120 mg/dl (diabetic indicator)

restecg

Nominal (0, 1, 2)

Resting ECG: normal, ST-T wave abnormality, LV hypertrophy

thalach

Continuous (71–202)

Maximum heart rate achieved during treadmill exercise

exang

Binary (1=Yes, 0=No)

Exercise induced angina (myocardial ischemia indicator)

oldpeak

Continuous (0.0–6.2)

ST depression induced by exercise relative to rest

slope

Nominal (1, 2, 3)

Slope of peak exercise ST segment: upsloping, flat, downsloping

ca

Integer (0–3)

Major vessels colored by cardiac fluoroscopy (4 missing values)

thal

Nominal (3, 6, 7)

Thallium scintigraphy: normal, fixed defect, reversible defect (2 missing)

target

Binary (0=No, 1=Yes)

Angiographic heart disease status: 164 absent (54%), 139 present (46%)

Millions of documents at your fingertips, ad-free Subscribe with a free trial

Department of AI&DS \| Mini Project

8

3.4 Data Cleaning and Preprocessing Pipeline

Six missing values represented as '?' (4 in 'ca', 2 in 'thal') are imputed using SimpleImputer(strategy='median'). Features are standardized via StandardScaler (z = (x - mu)/sigma). The dataset is split into 80% training (242 samples) and 20% test (61 samples) with stratification to preserve class balance.

Millions of documents at your fingertips, ad-free Subscribe with a free trial

Department of AI&DS \| Mini Project

9

Chapter 3: Proposed Methodology (Continued)

3.5 Classification Algorithms

●

1\.

Logistic Regression: Parametric linear model optimizing cross-entropy loss, producing uncalibrated linear log-odds.

●

2\.

Random Forest: Bagging ensemble of 100 decision trees. Probability estimates are computed as the empirical vote fraction across trees, resulting in strong variance reduction and severe compression toward 0.5.

●

3\.

Support Vector Machine: Maximum-margin classifier with an RBF kernel. It optimizes geometric separation rather than log-likelihood, producing uncalibrated decision distances.

3.6 Post-Hoc Calibration Techniques

3.6.1 Platt Scaling (Sigmoid Model)

Platt scaling fits a logistic transformation over decision values f(x):

## [1078985102#18] What if They Took the Shot - A Hierarchical Bayesian Framework for Counterfactual Expected Goals
url: https://www.scribd.com/document/1078985102/What-if-They-Took-the-Shot-A-Hierarchical-Bayesian-Framework-for-Counterfactual-Expected-Goals | bucket: advanced_stats | score: 54.5 | formula_density: 3.0 | master_overlap: 0.434

T and FATSestimates across all player-pair case studies analysed in this work, providing a consolidated reer-ence or the bidirectional substitution e

f

ects reported throughout this section.

4.4.1. Case Study 1: Jamie Vardy vs Olivier Giroud (Premier League 2015–16)

The bidirectional C

3

T evaluation o

Jamie Vardy

and

Olivier Giroud

provides a clear illus-tration o asymmetry in system–player compatibility. Substituting Giroud into Vardy’s 2015–16Leicester City shot contexts results in a posterior mean change o

E

\[

∆

xG\]

=

−

7

.

25 with Pr(

∆

xG

>

0)

=

0

.

07 and FATS

=

0

.

10\. Conversely, when Vardy replaces Giroud in Arsenal’s context, theestimated change is

E

\[

∆

xG\]

=

−

0

.

75, Pr(

∆

xG

>

0)

=

0

.

41, and FATS

=

0

.

42.Theseposteriordi

f

erencesrevealthatLeicester’stransitional, high-tempostylepenalisesGiroud’slow-mobility profle, especially in open-play sequences (-5.8 xG, 7.2% posterior upgrade proba-bility). By contrast, Arsenal’s possession-oriented buildup is less punitive or Vardy, whose paceadvantage compensates in pressure contexts (

E

\[

∆

xG\]

pressure

= +

1

.

11). The FATS disparity (0

.

1025

vs. 0

.

42) quantifes stylistic misalignment: Vardy’s fnishing is moderately transerable, whileGiroud’s e



ciency collapses outside aerially structured systems.Bayesian posterior densities support this conclusion, Vardy’s counteractual posterior showsbroad tails but credible overlap with Giroud’s actual perormance, whereas Giroud’s posteriorremains tightly centred ar below Leicester’s baseline, implying a strong negative transport e

f

ect.

4.4.2. Case Study 2: Pierre-Emerick Aubameyang vs Robert Lewandowski (Bundesliga 2015–16)

The Dortmund–Bayern comparison extends C

3

T to a contrasting tactical ecology. Substituting

Robert Lewandowski

into

Pierre-Emerick Aubameyang

’s shot contexts yields a positive transporte

f

ect:

E

\[

∆

xG\]

= +

6

.

49, Pr(

∆

xG

>

0)

=

0

.

92, FATS

=

0

.

85\. The inverse experiment, insertingAubameyang into Bayern’s system, produces the opposite pattern:

E

\[

∆

xG\]

=

−

5

.

32, Pr(

∆

xG

>

0)

=

0

.

14, FATS

=

0

.

21.These fndings demonstrate that Lewandowski’s shot selection and fnishing distribution aretactically robust, high posterior mean and a narrow HDI, while Aubameyang’s explosiveness de-pends on the spatial reedom o Dortmund’s transition play. From a Bayesian standpoint, thebroader posterior uncertainty in Aubameyang’s counteractual distribution reects greater contextsensitivity: under possession-dominant regimes, his expected output collapses. The C

3

T–FATSpair thus captures the model’s confdence in the

direction and reliability

o transer potential.

4.4.3. Case Study 3: Pogba vs. Bruno Fernandes (Serie A 2015–16)

To evaluate the ramework’s applicability beyond orwards, we extend the counteractual anal-ysis to creative midfelders by examining

Paul Pogba

(Juventus) and

Bruno Fernandes

## [441673635#6] Copulas in Financial Data Analysis
url: https://www.scribd.com/document/441673635/05-WBL-SAoFD-Lecture5-pdf | bucket: advanced_stats | score: 52.6 | formula_density: 13.09 | master_overlap: 0.609

But now the diagonal elements of may not be equal to 1

–

Hence, a easy fix yields the final solution: multiply the

i

th row and the

i

th column of The final result is called

A. Ruckstuhl -- WBL 2017, Lecture 5 of SAoFD \-\- Page 29

8.6.2 Example: Bivariate data set of returns on IBM and the CRSP index

library(Ecdat)data(CRSPday, package="Ecdat")IBM <- as.numeric(CRSPday\[,5\])CRSP <- as.numeric(CRSPday\[,7\])

\## Fitting marginal t-distributions using package QRM

\> library(QRM)\> IBM.tfit <- fit.st(IBM) \## fit a "scale-location" t-distribution\> (IBM.est <- IBM.tfit$par.ests)nu mu sigma 4.1533842239 0.0002873347 0.0125834588 \> CRSP.tfit <- fit.st(CRSP)>(CRSP.est <- CRSP.tfit$par.ests)nu mu sigma 3.4706229974 0.0009034934 0.0052143529

\## Transformation of the data to uniform margins pstd <- function (q, mean=0, sigma=1, nu = 5) { \# X U\## sd=sigma\*s with s=sqrt(nu/(nu \- 2))z <\- (q – mean)/sigma \## i.e., sd(z) = sqrt(nu/(nu - 2))pt(q = z, df = nu)}

UD <- cbind(pstd(IBM, IBM.est\["mu"\], IBM.est\["sigma"\], IBM.est\["nu"\]),  pstd(CRSP, CRSP.est\["mu"\], CRSP.est\["sigma"\], CRSP.est\["nu"\]))

A. Ruckstuhl -- WBL 2017, Lecture 5 of SAoFD \-\- Page 30

\## Are the marginal distribution uniformly distributed?\> h.n1 <- length(IBM)/10\> h.t <- h.n1 + 2\*c(1,-1)\*sqrt(h.n1) \## "confidence band" for height\## of bars in histogram \> hist(IBM, col=gray(0.9))\> hist(CRSP, col=gray(0.9))\> hist(UD\[,1\], col=gray(0.9))\> abline(h=h.t, col="gray")\> hist(UD\[,2\], col=gray(0.9))\> abline(h=h.t, col="gray")

A. Ruckstuhl -- WBL 2017, Lecture 5 of SAoFD \-\- Page 31

\## Fitting t copula in several steps\## from Kendall’s tau to an estimation of Omega

\> (rhoTau <- cor(IBM, CRSP, method="kendall"))\[1\] 0.3308049\> (omega <- sin(pi/2\*rhoTau))\[1\] 0.4965565

\## Define the t-copula using Omega as correlation parameter

\> require(copula)\> tc2 <-tCopula(omega, dim=2)

\## fit by "maximum pseudo-likelihood"

\> (UD.tc2 <- fitCopula(tc2, data=UD, method="mpl",start=c(omega,8), \+ optim.method="L-BFGS-B", lower=c(0.1, 5.5), upper=c(0.7, 15)))fitCopula() estimation based on 'maximum pseudo-likelihood'and a sample of size 2528.Estimate Std. Error z value Pr(>\|z\|) rho.1 0.49324 0.02458 20.07 <2e-16 \\*\\*\\*df 9.80896 NA NA NA \-\-\-The maximized loglikelihood is 362.2 Optimization converged

A. Ruckstuhl -- WBL 2017, Lecture 5 of SAoFD \-\- Page 32

\## Fitting Gumbel, Frank and Clayton copulas

\> (UD.gc2 <- fitCopula(copula=gumbelCopula(3,dim=2), data=UD, \+ method="mpl", optim.method="BFGS"))fitCopula() estimation based on 'maximum pseudo-likelihood'and a sample of size 2528.Estimate Std. Error z value Pr(>\|z\|)  param 1.43005 0.02205 64.85 <2e-16 \*\*\*\-\-\-The maximized loglikelihood is 313.8 Optimization converged

\## Fitting Frank and Clayton copulas without R output

(UD.fc2 <- fitCopula(copula=frankCopula(3,dim=2), data=UD,\+ method="mpl", optim.method="BFGS"))(UD.cc2 <- fitCopula(copula=claytonCopula(3,dim=2), data=UD,\+ method="mpl", optim.method="BFGS"))

A. Ruckstuhl -- WBL 2017, Lecture 5 of SAoFD \-\- Page 33

\## Compare the empirical copula with the estimated ones\## using simulations\> n <- nrow(UD)

\## define the 4 copulas

\> ht <- tCopula(

param=UD.tc2@estimate\[1\], df=round(UD.tc2@estimate\[2\])

)\> hg <- gumbelCopula(UD.gc2@estimate, dim=2)\> hf <- frankCopula(UD.fc2@estimate, dim=2)\> hc <- claytonCopula(UD.cc2@estimate, dim=2)\> par(mfrow=c(2,3))

\## display data

\> plot(UD, main="Data")

\## simulate from the fitted copulas

## [1024776405#16] Thesiis
url: https://www.scribd.com/document/1024776405/Thesiis | bucket: ml_models | score: 51.7 | formula_density: 0.47 | master_overlap: 0.602

A comprehensive dataset was compiled from publicly available football databases and APIs, such as FIFA,StatsBomb, Kaggle football datasets, and Opta data (if accessible). The dataset includes player-level and team-level statistics across multiple seasons and leagues. The data features include:



Player Attributes

: age, height, position, goals, assists, passing accuracy, dribbles, tackles, etc.



Team Statistics

: possession %, total shots, goals scored, goals conceded, passing accuracy, etc.



Match Context

: home/away, opponent strength, match result, competition type, etc.



Data Preprocessing

To ensure data quality and model robustness, several preprocessing steps were performed:



Data Cleaning

: Handling of missing values via imputation or removal, outlier detection using IQR and z-score methods.



Normalization/Standardization

: Features were scaled using StandardScaler to normalize numerical attributes, ensuring fair treatment across models.



Categorical Encoding

: Categorical variables (e.g., position, team) were encoded using one-hot encoding or label encoding depending on the model requirements.



Target Variable Definition

: For classification tasks, performance was categorized into binary or multi-class labels (e.g., good/average/poor performer) based on statistical thresholds.



Feature Engineering

Feature engineering was performed to enhance the predictive capability of the models:



Derived Metrics

: Creation of performance indices (e.g., goal contribution per 90 minutes, expected goals ratio, defensive efficiency).



Temporal Features

: Form-based metrics considering the last N matches.



Interaction Features

: Combining multiple features to capture player impact (e.g., goal involvement = goals + assists).Feature selection techniques such as Recursive Feature Elimination (RFE) and correlation analysis were used to reduce dimensionality and select the most informative features.



Model Development

Three machine learning models were employed for performance classification and prediction:



Linear Support Vector Machine (Linear SVM)



Used for classification of player/team performance.



Suitable for linearly separable data and robust against high-dimensional features.



Hyperparameters like regularization strength C were optimized using GridSearchCV.



Logistic Regression



Applied as a baseline model for binary and multi-class classification.



Useful for interpreting the influence of each feature on prediction due to model coefficients.



Regularization (L1/L2) was used to control overfitting.



Gradient Boosting Classifier



Implemented using XGBoost or sklearn’s GradientBoostingClassifier.



Captures complex nonlinear relationships and interactions between features.



Hyperparameter tuning involved learning rate, number of estimators, max depth, and subsampling rate.All models were trained using a supervised learning framework with stratified 5-fold cross-validation to ensure generalization and avoid data leakage.



Model Evaluation

Each model’s performance was assessed using classification metrics:



Accuracy

: Proportion of correctly predicted labels.



Precision, Recall, and F1-Score

## [629678973#10] Machine Learning in Sports Outcome Prediction
url: https://www.scribd.com/document/629678973/The-Application-of-Machine-Learning-for-Sport-Result-Prediction-A-Review | bucket: ml_models | score: 50.0 | formula_density: 0.0 | master_overlap: 0.403

Buursma (2010) used data from 15 years of Dutch Soccer to predict re-sults. Buursma was speciﬁcally interested in: which variables were importantwhen predicting match outcomes, how the probabilities for the match out-comes can be predicted from these variables, and what bets should be placedto maximize proﬁt. The author experimented with the following models im-plemented in WEKA: Classiﬁcation via Regression, a Multi-class Classiﬁer,Rotation Forest, Logit Boost, Bayesian Network, Naive Bayes, and ZeroR.There were three match outcomes to be predicted: home win, draw, andaway win. The feature set consisted of 11 features, and all features wereeither aggregated or averaged across a team’s past 20 matches (20 was foundby experimentation to be the best number of matches in which to averageacross). It was determined that Classiﬁcation via Regression and the Multi-class Classiﬁer had the best prediction accuracy of 55%. For future workthe author considered including more features such as: yellow/red cards, thenumber of players each team has, their managers, their player budget andtheir home ground capacity. Buursma was also interested in applying such amodel to other similar sports such as basketball, baseball and ice hockey inthe future.Huang & Chang (2010) used an ANN with BP to predict match resultsin the 2006 Soccer World Cup. A total of 64 matches were played in thetournament. The output of the ANN was the relative ratio between twoteams for each game, which could then be converted into an odds ratio. Ac-curacy of 76.9% accuracy was achieved; however, it should be noted thatthis is higher than some other Soccer studies because their model did not in-clude prediction of draws. Feature selection was performed based on domainknowledge of the authors. Eight features were used in the model, obtainedfrom the match statistics of the FIFA World Cup website. These were: goalsfor, shots, shots on goal, corner kicks, direct free kicks on goal, indirect freekicks on goal, possession, and fouls conceded. The authors remarked thatthe ANN generally had diﬃculty predicting a draw, which was a frequentoutcome in the group stages of the tournament.Ivanković et al. (2010) utilized an ANN with BP for predicting the resultsof the Serbian First B Basketball League using ﬁve seasons of data from13

Paper Competition Models used No. of featuresNo. of MatchesAccuracyof bestmodel

O’Donoghue & Williams (2004) 2003 RugbyWorld CupMultiple linearregression, LogisticRegression, ANN,Simulation model\*3 48 93%Reed & O’Donoghue (2005) EnglishPremiershipRugbyMultiple linearregression, ANN\*,discriminant functionanalysis7 498 46.1%McCabe & Trevathan (2008) Super Rugby ANN trained withBP\* and CGD19 unknown 74.3%O’Donoghue et al. (2016) 2015 RugbyWorld CupLinear regression\*,Simulation1 280 74.4%

Table 4:

Rugby Union Studies (\*denotes the best performing model).

## [916539766#13] NFL Match Outcome Prediction with ML
url: https://www.scribd.com/document/916539766/f-Machine-Learning-Classifiers | bucket: ml_models | score: 49.0 | formula_density: 0.0 | master_overlap: 0.587

For example, prior results in games between the opponents and more  player specific data in each team. We also discussed in Experiment 3 how the bookmakers are able to be consistent in predicting outcomes accurately. Therefore, by using their pre-match odds as features in our models may help improve the accuracy.

Further Work

It would be of interest to compare and contrast which features are best to use for match outcome prediction. This could help to reduce noise in the models if there are features that are not needed. This could be done by using feature selection techniques such as Pearson's Correlation or ANOVA (Dash & Liu, 1997). We would also want to test the pre-match odds as features to see how this affects the model accuracy. We also would aim to provide a comprehensive test of ensemble learning methods and the different approaches that we could use on this. This paper would provide good comparison to any ensemble methods and it would be interesting to see if they can help improve accuracy and consistency. Part of this would involve learning the weighting we assign to each model that we use. We would also like explore further work on points spread regression and a comparison of

results to the bookmaker’s odds for the spread in games.

Finally, one element that is overlooked in match outcome predictions across all sports is the human element. There are many human factors that can change what is likely to have an impact on a match outcome. These include but are not limited to: team morale, new signings, new coaches, form, weather and other external factors. If these could be incorporated into a model by looking at match reports or human opinion through the use of natural language  processing (NLP) then this again may help improve model accuracy.

Conclusion

In this paper we have implemented, tested and discussed a comparison of nine machine learning algorithms for predicting the match outcome of games in the NFL over a 5-season  period. We find that the Naive Bayes method is the best preforming over the tested period, showing an accuracy of 67.53%. We also see that Random Forest and AdaBoost methods also  perform very well with accuracies of 64.31% and 66.35% respectively. This would be able to  better the leading published work and over some of the seasons we tested compete with the

bookmaker’s average. When testing these on a season by season basis though we find that the

best performing switches between Naive Bayes and AdaBoost, which leads us to conclude that an ensemble learning approach with the best performing algorithms would being more consistency over a longer period of time.

11

## [679590561#6] Bayesian Models for Soccer Performance Prediction
url: https://www.scribd.com/document/679590561/Bayesian-hierarchical-models-for-predicting-individual-performance-in-soccer | bucket: advanced_stats | score: 48.3 | formula_density: 4.89 | master_overlap: 0.303

,

. . .

,

K  β

k

∼

Normal

(0

,

σ

β

)

,

k

=

1

,

. . .

,

K  ρ

j

∼

Normal

(0

,

σ

ρ

)

,

j

=

1

,

. . .

,

J

(4)withweaklyinormativepriordistributionsortheremain-ing parameters and hyperparameters,

α

0

∼

Normal

(0

,

5)

θ

∼

Normal

(0

,

5)

δ

j

iid

∼

Normal

(0

,

5)

,

j

=

1

,

. . .

,

J  λ

j

iid

∼

Normal

(0

,

1)

,

j

=

1

,

. . .

,

J

(

σ

θ

,

σ

α

,

σ

γ

,

σ

β

,

σ

ρ

)

iid

∼

Normal

+

(0

,

2

.

5)

,

σ

y

∼

Cauchy

+

(0

,

5)

,

where

Normal

+

and

Cauchy

+

denote the hal-Normal andhal-Cauchy distributions. See Gelman et al.(2006) andGelman (2016) or a discussion related to the choice o these priors or the scale parameters. Note that center-ing the individual-level, the team-cluster-level, and theposition-level parameters in(4) at

µ

α

,

µ

γ

,

µ

β

, and

µ

ρ

would make the model nonidentiable, because a con-stant could be added to each o these hyperparameterswithout changing the predictions o the model. This is themotivation or centering these prior distributions at zeroand including the global intercept.Aprevioussensitivityanalysiswithdiferentinputval-ues or these hyperparameters suggested no variation intheposteriorestimates.However,otherresearchersand/orsports experts may have a particular instinct about thesepriors, and be more subjective in their elicitation. A deepillustration on subjective priors in sports analytics is pro- vided by Silva and Swartz (2016), where the prior elicita-tion is driven by the instincts o the experts and o thegambling websites in a logistic regression ramework.

3.2

Mixture model (MIX)

Even i we ound that some players have a tendency tobe ejected rom matches due to red cards, or instance, ortend to sufer injuries at a high rate, it would still be verychallenging to arrive at suciently inormative probabil-itydistributionsortheseevents.Evenwithdetailedplayerhistories over many seasons, it would be hard to predictthenumberomissingmatchesinthecurrentseason.Nev-ertheless,wecantrytoincorporatethe

missingness

behav-ior intrinsic to the game into our models. Assuming thatit is very rare or a player to play in every match during aseason,wecantrytomodeltheoverallpropensityormiss-ingness. A general way o doing this entails introducing alatent variable, which we denote

V

it

and dene as

V

it

=

{

1

,

i player

i

participates in match

t

,

0

,

otherwise

.

I or each player

i

we let

π

it

=

Pr

(

V

it

=

1)

, then wecan speciy a mixture o a Gaussian distribution and apoint mass at 0 (Gottardo and Ratery 2008)

p

(

y

it

\|

η

it

,

σ

y

)

=

π

it

Normal

(

y

it

\|

η

it

## [882364534#8] Bayesian Athlete Rating Model for Scores
url: https://www.scribd.com/document/882364534/2205-10746v3 | bucket: advanced_stats | score: 47.7 | formula_density: 7.16 | master_overlap: 0.308

. In practice, we nd that using a weaklyregularizing unconstrained prior or

λ

(Kowal and Canale, 2020) oten resultsin better perormance:

p

(

λ

b

) =

N

+

(

λ

b

\|

α

b

,s

2

λ

) or

b

= 1

,...,B,

where

N

+

indicates a normal distribution truncated below at 0. Theoretically,the shape o the monotone spline transormation is unidentiable without a con-straint on



Bb

=1

λ

b

; empirically, the mild regularization induced by the truncatednormal priors efectively addresses this issue. For this unconstrained model, weset

α

equal to the

λ

parameters corresponding to the identity transormationand control shrinkage toward the identity transormation using

s

2

λ

. To allowmaximum exibility, we set

s

2

λ

to a large value.Figure 1 displays the graphical model representing the relationships betweenthe model parameters

{

θ

t

}

t

=1

,...,T

,

σ

2

,

w

, and

λ

and the transormed data

{

ψ

t

}

t

=1

,...,T

. Figure 1 displays the conditional independences implied by Equa-tions 4 and 5, which allow us to actor the joint distribution o our untransormed

/

8

θ

1

θ

2

θ

3

...

ψ

1

ψ

2

ψ

3

...w

λ

σ

2

Fig 1

. Graphical model or DLM with transormations

data and model parameters as:

p

(

y

1:

T

,

θ

1:

T

,σ

2

,w,

λ

) =

J

(

ψ

1:

T

→

y

1:

T

)

×

p

(

σ

2

)

p

(

w

)

p

(

λ

)

×

T



t

=1

p

(

ψ

t

\|

θ

t

,σ

2

,

λ

)

×

T



t

=1

p

(

θ

t

\|

θ

t

−

1

,σ

2

,w

)

,

where

J

(

ψ

1:

T

→

y

1:

T

) is the Jacobian o the inverse transormation,

τ

−

1

λ

(

·

).The Jacobian term is vital to appropriately account or how the transormationrescales the data. For example, the Jacobian o the inverse monotone splinetransormation is:

J

MS

(

ψ

→

y

) =

B



b

=1

λ

b

M

b

(

y

\|

d,

k

)

.

The I-spline basis unctions used or the monotone spline are constructed byintegrating M-spline basis unctions; here,

M

b

(

·

) are the M-spline basis unctionscorresponding to their respective I-splines. Figure2 displays the seven splinebasis unctions constructed or the biathlon relay training dataset we study inSection 4. Figure 2 shows how each I-spline basis unction is constructed as theintegral o an M-spline basis unction.

2.5. Head-to-head games

## [830789239#24] Algorithmic Trading: Finance vs. Sports
url: https://www.scribd.com/document/830789239/ssrn-4910378 | bucket: betting_pricing | score: 47.0 | formula_density: 0.0 | master_overlap: 0.459

LSTM networks \[29\] are a type o recurrent neural network (RNN) capable o learning order dependence in sequenceprediction problems by retaining inormation about past inputs or a variable amount o time and capable o extract-ing non-linear relationships between eatures. This retention period is not xed but depends on their weights, thenumber o stacked layers, and the input data. LSTMs were a solution introduced to expand recurrent neural net-works where learning to store pertinent inormation over extended time intervals through recurrent backpropagationcan be problematic, primarily due to problems with error gradients over long sequences. LSTMs ofer an ecientgradient-based method which learns when to orget previous hidden states and when to update hidden states givennew inormation. Incorporating memory units enables LSTM architectures to learn complex long term temporaldynamics that a standard RNN is not capable o.

Applications in capital markets:

Chong, Han, and Park \[9\] examined the role o time series analysis in al-gorithmic trading. They proposed a deep eature learning-based stock market prediction model, and constructedthree-layer deep neural networks (DNN) to predict uture stock returns. Heaton et al. \[26\] explore deep learninghierarchical models or nancial prediction and classication, such as asset return movements. Later used or trading,Zhang et al \[61\] built strategies or continuous utures contracts, particularly coupling it with Reinorcement Learningmethods. Fischer and Krauss \[17\] applied LSTMs to predict out-o-sample directional movement or the constituentstocks o the S&P 500, benchmarking it against deep nets, random orests, and logistic regression. Dixon et al. \[14\]deployed stacked LSTM networks to predict mid-price movements in limit order books, showing greater accuracyand perormance over other models. LSTMs have also been used or NLP; Hiew et al. \[28\] combined BERT withLSTMs to build a Financial Sentiment Index; RNNs have also been used to read nancial news articles.

Applications in sports betting:

Neural networks have shown good perormance in predicting problems. Rahman\[48\] proposed a ootball game prediction ramework based on LSTM architecture, achieving a 63.3% accuracy.19

Johnson et al. \[30\] used tactical eature engineering to compress space-time and promote the ne-tuning o threepre-trained CNNs. Zhang et al. \[60\] introduced the AS LSTM model, integrating an attention mechanism withLSTM to capture the team’s short-term state and better explore the team’s potential characteristics, enhancing theprediction o result outcomes. Beyond ootball, Yu et al. \[62\] proposed a method combining deep Bi-LSTM withMixture Density Network (MDN) to real-world basketball trajectory data to help players decide when and where toshoot. Oytun \[45\] used a backpropagation neural network and LSTM to predict the perormance o emale handballplayers.

4.4.3 Reinorcement Learning (RL)

## [916539766#7] NFL Match Outcome Prediction with ML
url: https://www.scribd.com/document/916539766/f-Machine-Learning-Classifiers | bucket: ml_models | score: 46.7 | formula_density: 0.45 | master_overlap: 0.573

A Gaussian process (Bonilla, Chai, & Williams, 2008) is a non-parametric classification method based on a Bayesian methods. It assumes some a distribution on the underlying  probabilities and the classification is then determined as the one that provides a good fit for the observed features, while at the same time guaranteeing smoothness. In a Gaussian process, any  point

  

is assigned a random variable f(x) where the joint distribution of these is Gaussian. This gives the equation below.

    

(4) Where,

  









,

  









(m is the mean fucntion and m(x)=0) and





 









. Therefore, a Gaussian process is a distribution over functions whose shape is defined by K and if features









are similar then their prediction output







and







is also similar.

Decision Tree

The decision tree classifier (Breiman, Stone, & Olshen, 1984) uses a series of nodes and edges to determine a number of questions that lead to a given class (in our case match outcome) at a leaf node. This can therefore make a model easy to interpret and be used in a white box model to better understand what is happening. To select the order that attributes are in the tree certain criteria are calculated. Examples of these include entropy, information gain, gain ration and the Gini Index (shown below).

4

Other kernels were tested in Section 6 and RBF gave the highest accuracy.

IJCSS

–

Volume 19/2020/Issue 2 www.iacss.org

43

  







(5) where





is the proportion of samples that belongs to class C for a given node.

Random Forest

A random forest model from (Breiman L. , 2001) is formed with a collection of different tree  predictors where x is the feature set for a given game,



is the individual tree's output and



is a random vector generated, independent of the past random vectors but with the same distribution.

   









(6) The outcome prediction f(x) is given by taking an average of the collection of tree predictor outputs. In the equation, F is the number of trees in the forest.

AdaBoost

Adaptive Boosting aka AdaBoost (Freund, Schapire, & Abe, 1999) helps to combine multiple weaker classifiers into a single stronger classifier. AdaBoost works by putting more weight on difficult to classify instances and less on those already handled well. The final equation for classification can be represented as below.

   











## [839907722#8] Ensemble Learning Model Techniques
url: https://www.scribd.com/document/839907722/UNIT-5-ML-notes | bucket: ml_models | score: 46.0 | formula_density: 0.0 | master_overlap: 0.548

Features of Bayesian learning methods: • Each observed training example can incrementally decrease or increase the estimated probability that ahypothesis is correct.  – This provides a more flexible approach to learning than algorithms that completely eliminate ahypothesis if it is found to be inconsistent with any single example. • Prior knowledge can be combined with observed data to determine the final probability of a hypothesis.In Bayesian learning, prior knowledge is provided by asserting  – a prior probability for each candidate hypothesis, and – a probability distribution over observed data for each possible hypothesis. • Bayesian methods can accommodate hypotheses that make probabilistic predictions • New instances can be classified by combining the predictions of multiple hypotheses, weighted by theirprobabilities. • Even in cases where Bayesian methods prove computationally intractable, they can provide a standardof optimal decision making against which other practical methods can be measured.

BAYES OPTIMAL CLASSIFIER

The Bayes Optimal Classifier is a probabilistic model that makes the most probable prediction for a new example.It is described using the Bayes Theorem that provides a principled way for calculating a conditional probability. It is also closely related to the Maximum a Posteriori: a probabilistic framework referred to asMAP that finds the most probable hypothesis for a training dataset.In practice, the Bayes Optimal Classifier is computationally expensive, if not intractable to calculate, and instead, simplifications such as the Gibbs algorithm and Naive Bayes can be used to approximate the outcome.

In this post, you will discover Bayes Optimal Classifier for making the most accurate predictions for new instances of data.you will know:



Bayes Theorem provides a principled way for calculating conditional probabilities, called a posterior probability.



Maximum a Posteriori is a probabilistic framework that finds the most probable hypothesis that describes the training dataset.



Bayes Optimal Classifier is a probabilistic model that finds the most probable prediction using the training data and space of hypotheses to make a prediction for a new data instance.



NAÏVE BAYES CLASSIFIER

Naïve Bayes Classifier Algorithm

o

Naïve Bayes algorithm is a supervised learning algorithm, which is based on

Bayes theorem

andused for solving classification problems.

o

It is mainly used in

text classification

that includes a high-dimensional training dataset.

o

Naïve Bayes Classifier is one of the simple and most effective Classification algorithms whichhelps in building the fast machine learning models that can make quick predictions.

o

It is a probabilistic classifier, which means it predicts on the basis of the probability of anobject

.

o

Some popular examples of Naïve Bayes Algorithm are

spam filtration, Sentimental analysis,and classifying articles

## [1070509000#8] 2405.10247v3
url: https://www.scribd.com/document/1070509000/2405-10247v3 | bucket: advanced_stats | score: 45.3 | formula_density: 0.22 | master_overlap: 0.467

, the prior distributions or the attack and deense

abilities are dened as ollowsatt

,

∼

N



att

,

−

1

,

2att



de

,

∼

N



de

,

−

1

,

2de



.

For the initial season



=

1, the prior distributions are initialized asatt

,

1

∼

N





att

,

2att



de

,

1

∼

N





de

,

2de



,

where



att

and



de

arethemeanortheinitialattackanddeenseabilities,and



att

and



de

aretheircorresponding

variances. As with the static models, the dynamic extension also imposes a sum-to-zero constraint on these

random efects within each season or identiability.

3.2 Result-based algorithms

Random orests (Breiman, 2001) are ensemble learning algorithms that combine the predictions o a large number

o decision trees. These methods are typically constructed rom a large number o classication trees grown

on bootstrap samples drawn rom the original dataset. Notably, the aggregation o multiple trees ofers several

advantages. The resulting predictions inherit the unbiasedness o individual trees while exhibiting reduced

variance. Additionally, the trees within a random orest are grown independently. This independence helps to

reduce the overall variance o the ensemble compared to a single tree. To achieve this goal, random orests

typically incorporate two key randomization steps during the tree building process. Furthermore, several studies

have demonstrated the ecacy o random orests in predicting international ootball match outcomes. These

contributions consistently report better perormance compared to regression approaches (Schauberger and Groll,

2018; Groll et al., 2019, 2021, among others).

Articial neural networks (ANNs) represent a class o complex computational models inspired by theinterconnected structure o neurons in the human brain. These models excel at processing inormation and

learning rom data through a layered architecture. Each layer comprises interconnected nodes that apply weights

and biases to process inputs. The learning process involves adjusting these weights and biases to optimizethe network’s perormance. Specically, ANNs proved successul in predicting ootball match outcomes by

considering historical data that include a wide range o inormation, such as team perormance metrics, matchresults, and even individual player statistics (Huang and Chang, 2010; Hucaljuk and Rakipovic, 2011; Danisik

et al., 2018, among others).

Multivariate Adaptive Regression Splines (MARS) was rst proposed by Friedman (1991) as an algorithm

to model non-linear relationships, particularly those that are nearly additive or involve low-order interactionsbetween variables. Essentially, the algorithmic procedure involves a piecewise linear regression model. Thisallows the slope o the regression line to change rom one interval to the other as the two knots are crossed.The selection o variables and knot locations is determined through a computationally ecient but intensive

orward-backward search procedure. Notably, Abreu et al. (2013) applied a MARS algorithm to investigate the

## [660503935#7] Understanding Bayesian Inference
url: https://www.scribd.com/document/660503935/Bayesian-inference | bucket: advanced_stats | score: 45.0 | formula_density: 0.0 | master_overlap: 0.404

The degree of belief in the continuous variable (century) is to be calculated, with the discrete set ofevents as evidence. Assuming linear variation of glaze and decoration with time,and that these variables are independent,Assume a uniform prior of , and that trials are independent and identically distributed. When anew fragment of type is discovered, Bayes' theorem is applied to update the degree of belief for each :A computer simulation of the changing belief as 50 fragments are unearthed is shown on the graph. In thesimulation, the site was inhabited around 1420, or . By calculating the area under the relevantportion of the graph for 50 trials, the archaeologist can say that there is practically no chance the site wasinhabited in the 11th and 12th centuries, about 1% chance that it was inhabited during the 13th century,63% chance during the 14th century and 36% during the 15th century. The Bernstein-von Mises theoremasserts here the asymptotic convergence to the "true" distribution because the probability spacecorresponding to the discrete set of events is finite (see above section onasymptotic behaviour of the posterior).A decision-theoretic justification of the use of Bayesian inference was given by Abraham Wald, whoproved that every unique Bayesian procedure is admissible. Conversely, every admissible statisticalprocedure is either a Bayesian procedure or a limit of Bayesian procedures.

\[15\]

Wald characterized admissible procedures as Bayesian procedures (and limits of Bayesian procedures),making the Bayesian formalism a central technique in such areas of frequentist inference as parameterestimation, hypothesis testing, and computing confidence intervals.

\[16\]\[17\]\[18\]

For example:

"Under some conditions, all admissible procedures are either Bayes procedures or limits ofBayes procedures (in various senses). These remarkable results, at least in their originalform, are due essentially to Wald. They are useful because the property of being Bayes iseasier to analyze than admissibility."

\[15\]

In frequentist statistics and decision theory

"In decision theory, a quite general method for proving admissibility consists in exhibiting aprocedure as a unique Bayes solution."

\[19\]

"In the first chapters of this work, prior distributions with finite support and the correspondingBayes procedures were used to establish some of the main theorems relating to thecomparison of experiments. Bayes procedures with respect to more general priordistributions have played a very important role in the development of statistics, including itsasymptotic theory." "There are many problems where a glance at posterior distributions, forsuitable priors, yields immediately interesting information. Also, this technique can hardly beavoided in sequential analysis."

\[20\]

"A useful fact is that any Bayes decision rule obtained by taking a proper prior over the whole parameter space must be admissible"

\[21\]

"An important area of investigation in the development of admissibility ideas has been that ofconventional sampling-theory procedures, and many interesting results have beenobtained."

\[22\]

## [998810553#1] Copula-Based Methods For Multivariate Time Series
url: https://www.scribd.com/document/998810553/Copula-Based-Methods-for-Multivariate-Time-Series | bucket: advanced_stats | score: 44.6 | formula_density: 8.43 | master_overlap: 0.648

θ

1(

e

−1

−

θ

(

e

−1)(

e

−1)

−

θu

1

−

θu

2

)

θ  X

1

X

2

X

1

X

2

0.7

C

(

u

,

u

)=

12

Φ

(Φ(

u

),Φ(

u

))

Σ−11−12

explain example

Example of Copula-Based Multivariate Time Series

Scenario

:A researcher wants to analyze the relationship between

rainfall

() and

temperature

() for two

X

1

X

2

cities over time. Both variables behave differently (rainfall follows an exponential distribution, whiletemperature follows a normal distribution).

Step 1: Data Collection

Time (Days)Rainfall () in mmTemperature () in °C

Day 11530Day 21028Day 32535Day 42032

Step 2: Fit Marginal Distributions

1\.

Rainfall ()

:Fits an

exponential distribution

with parameter estimated as .

CDF for rainfall

: .2\.

Temperature ()

:Fits a

normal distribution

with mean and standard deviation .

CDF for temperature

: , where is the standard normal CDF.

Step 3: Construct the Copula

Choose the

Gaussian Copula

to capture the relationship.Correlation coefficient between rainfall and temperature is .Copula Equation:Here:: CDF of rainfall.: CDF of temperature.

Step 4: Apply Copula

1\. Convert each data point into the uniform scale () using the respective marginal CDFs.For Day 1:Rainfall ():.Temperature ():.2\. Use the Gaussian copula to link them:Compute and .Using the correlation matrix with , calculate the joint probability .

X

1

X

2

X

1

λ

1/mean rainfall=1/17.5

F

(

x

)=

X

1−

e

−

λx

X

2

μ

=31.25

σ

=2.87

F

(

t

)=

T

Φ

(

σ t

−

μ

)Φ

ρ

=0.7

C

(

u

,

u

)=

12

Φ

Φ(

u

),Φ(

u

)

Σ

(

−11−12

)

u

=

1

F

(

x

)

X

1

u

=

2

F

(

t

)

T

2

u

,

u

12

X

=

1

15

u

=

1

F

(15)=

X

1−

e

=

−0.057

⋅

15

0.55

X

=

2

30

u

=

2

F

(30)=

T

Φ

=(

2.8730−31.25

)Φ(−0.435)=0.33

C

(

u

,

u

)=

12

Φ

Φ(0.55),Φ(0.33)

Σ

(

−1−1

)Φ(0.55)=

−1

0.1257Φ(0.33)=

−1

−0.4399Σ

ρ

=0.7

C

(

u

,

u

)

12

Step 5: Simulate and Predict

Using the copula-based relationship, the model can predict future scenarios:For given rainfall probabilities, derive the corresponding temperature probabilities using thecopula and vice versa.Example: Predict the temperature when (Rainfall).1\. Compute .2\. Using the copula relationship, determine , then back-transform using the temperature'sinverse CDF:

X

=

1

20

u

=

1

F

(20)=

X

1−

e

=

−0.057

⋅

20

0.7

u

2

X

=

2

F

(

u

)

T

−12

## [1098835149#33] A Bayesian Approach for Determining Player Abilities in Football.pdf
url: https://www.scribd.com/document/1098835149/A-Bayesian-Approach-for-Determining-Player-Abilities-in-Football-pdf | bucket: advanced_stats | score: 44.0 | formula_density: 0.0 | master_overlap: 0.496

football analysts and it is possible that using different analysts would lead to different event types. However, we believe with the analysts suggestions we have managed to capture the composition of a football game reasonably well. In terms of approach, we believe this to be a good starting point and a sensible route as all combinations of events would be too large a space to consider. The exact combi-nation of these event types is an open question and one for further research. An independence is also assumed between event types when they are grouped. The groupings of the events come from expert football analysts, so we have made the assumption that they truly reflect the final ‘grouped event’, for example, AntiPass. The interactions between all these events is incredibly nuanced and unknown. To our knowledge no one has explored this problem of how all events on a football pitch interact. It is this aspect that makes football hard to fully predict, given its variability. If you could define all the interac-tions, you would be able to fully predict a match. The question of how to fully define all interactions is an interesting one, and one that would likely lead to years of interesting research.If a player is injured (or transfers to a different team during the year), they retain the same latent player abilities. We believe this to be a reasonable assumption but acknowledge some change in per-formance is likely if a player gets injured or moves team. We believe a change of performance would be quickly picked up by the model, as evidenced when we learn about new players, or players who start playing after being on the bench, see for example, Figure 11. An interesting extension may be to use a random walk on the variational parameters of a player when they change teams or return from injury.When making predictions we use a predicted starting line-up from expert football analysts. This obviously will not be available to all, and a possible future option to be explored is to use a predicted starting line-up based on an average line-up from a predetermined number of past games. Also, we have not removed penalties as we are interested in goals scored by a player (by any means), an exten-sion to the model may be to model penalty goals separately from other goals. We felt this would be an over complication to the model in this scenario, given its relative complexity already. It is interesting to note that the top three players for Goal did not score one penalty between them, so it is possible that the penalty goals do not affect the result too greatly.Finally, we have included home effects for all event types. In the future, when considering a larger number of event types we may find that some home effects for certain events are negligible, and as such may not be required within the model, leading to situations where the model can be made more parsimonious. Whilst it has not been explored within this paper, an interesting application going for-ward would be to consider adding a player from one team into another, creating the effect of transfer-ring in a player. Team performance could then be predicted incorporating the added player’s ability to see how a potential transfer target could affect results (or style of play). This of course could be done with multiple players, or entire fantasy squads, to help develop a better footballing strategy for the future.In addition to addressing the above assumptions we plan three major ways of extending the current work. First, we intend to extend the variational approximation to allow for dependency among the latent abilities in the posterior. Allowing for correlations in

## [1070509000#7] 2405.10247v3
url: https://www.scribd.com/document/1070509000/2405-10247v3 | bucket: advanced_stats | score: 43.7 | formula_density: 1.79 | master_overlap: 0.549

between goal outcomes is likely due to on-eld interactions. This correlation could reect changes in playing style

by one or both teams throughout the match. To address this limitation and account or the positive dependence

between goal counts, a bivariate Poisson model (Karlis and Ntzouras, 2003) or each pair o counts can be

considered







,



\|



1



,

2



,

3





∼

BivPoisson

(



1



,

2



,

3



)

log

(



3



)

=



0

,

(6)

where



1



and



2



are dened as in

(5)

, whereas the coecient



3



describes the dependence between the two

random counts. Furthermore, all the other parameters have the same interpretation as in

(5)

. Notably, when



3



=

0

, the two components are independent, then the bivariate Poisson model reduces to a double Poisson

model. We note that in

(6)

we let the covariance



3



to not depend on other predictors, thus we assume it is equalor each match



: However, one could assume an extended linear predictor with match-dependent covariates, as

specied in Karlis and Ntzouras (2003).

Poisson goal-based models may sufer rom an underestimation o the number o draws, represented by theoutcomes in the diagonal o the probability table. To address this issue, Karlis and Ntzouras (2009) introduced azero-inated model or avoring the draw outcome. The diagonal-inated bivariate Poisson model is dened as

ollows

P

(





=





,



=





)

=



(

1

−



)

BP

(



1



,

2



,

3



)

i





≠





(

1

−



)

BP

(



1



,

2



,

3



) +



(





,

)

i





=





,

(7)where



(





,

)

is a discrete distribution with parameter vector



.

Following Owen (2011) and Egidi et al. (2018), we introduce a dynamic assumption regarding team-specic

efects or the models presented in equations

(5)

,

(6)

and

(7)

. A rst-order autoregressive model is adopted bycentering the efect o seasonal time



on the lagged efect in



−

1

, plus a xed efect. This allows attack and

deense parameters to vary across seasons, where a season corresponds to a year. Thereore, or each team



,

6

Alternative ranking measures to predict international ootball results Preprint

where



=

1

,.. ., 



, and each year



, where



=

2

,.. .,

T

## [1091193039#2] Conference Paper Examples 2
url: https://www.scribd.com/document/1091193039/Conference-Paper-Examples-2 | bucket: ml_models | score: 43.0 | formula_density: 0.68 | master_overlap: 0.551

et al.

\[3\] used artificial intelligence and machine learning algorithms. Petterson and Nyquist \[4\] used the deep learning method Recurrent Neural Networks (RNNs) to predict the results of football matches. Torres \[5\] used to machine learning methods to predict NBA games result. Main purpose is to achieve good prediction rate and this model predicts only winning team, regardless of score. Joseph

et al

. \[6\] looked at the performance of an expert constructed Bayesian networks with other machine learning techniques to predict the match results (win, draw, or lose) played by Tottenham Hotspur Football Club. Huang and Chang \[7\] used a neural network method to predict the 2006 Fifa World Cup games winning rate of two teams

according to their previous matches’ official statistical data. This model is based on multi

-layer perceptron with back propagation learning rule. Model achieved 76.9% prediction accuracy if the draw games are excluded. Kampakis and Adamides \[8\] built a set of predictive models for the results of football games of the English Premier League for a three months period based on tweets. Furthermore, combined model is established using both twitter and historical data. This study demonstrated that Twitter provide useful information for the football outcomes prediction. To predict the outcome of a college football games, Delen

et al.

\[9\] used three popular data mining techniques (namely artificial neural networks, decision trees and support vector machines) and have constructed both classification and regression model using eight years of data. Decision trees produced best accuracy rate with better than 85% on the 10-fold holdout sample.

3.

Methodology

Logistic regression models probability that

Y

(responses) belongs to a particular category. Prediction value can be maximum 1 and minimum 0 in this method \[10\]. Linear Discriminant Analysis (LDA) models the distribution of the predictors

X

separately in each of the response classes,

and then use Bayes’ theorem to flip these around into

estimates for

Pr(Y = k\|X = x)

\[10\]. The Quadratic Discriminat Analysis (QDA) results from assuming that the observations from each class are drawn from a Gaussian distribution, and plugging estimates for the parameters

into Bayes’ theorem in order to perform prediction. However, unlike LDA, QDA assumes that each class h

as its own covariance matrix \[10\]. Tree-based methods are simple methods that are useful for interpretation. However, they typically are not competitive with the best supervised learning approaches, in terms of prediction accuracy \[11\]. In random forest, decision trees are grown on bootstrapped training samples. Yet, when building these decision trees, each time a split in a tree is considered, a random sample of

m

predictors is chosen as split candidates from the full set of

p

## [58307386#29] Profitable Football Betting Strategies
url: https://www.scribd.com/doc/58307386/Creating-a-Profitable-Betting-Strategy-for-Football-by-Using-Statistical-Modelling | bucket: betting_pricing | score: 43.0 | formula_density: 0.0 | master_overlap: 0.531

\\*\\*\\* Correlations \\*\\*\\* Goals.for Goals.allowed Points .att .def Goals.for 1.0000000 -0.4751649 0.8517034 0.9872455 -0.3705375 Goals.allowed -0.4751649 1.0000000 -0.8056237 -0.5107841 0.9844414 Points 0.8517034 -0.8056237 1.0000000 0.8545026 -0.7387740 .att 0.9872455 -0.5107841 0.8545026 1.0000000 -0.3991579 .def -0.3705375 0.9844414 -0.7387740 -0.3991579 1.0000000

Table 3.5

Correlation matrix of the data in Table 3.4.

League points vs. Attack/Defence-0.8-0.6-0.4-0.200.20.40.60.81020406080100League points

P  a  r  a  m  e   t  e  r  e  s   t   i  m  a   t  e

AttackDefence

Figure 3.3

Scatter plot of attack and defence parameters vs. league points.

Our interest was to model goals and therefore we need to see how well we were able to do that. If we sum up the lambdas derived using the model and compare that to actual number of goals both home and away, we get the estimates below: Home goals Away goals Model 633 433 Actual 635 425 This table was constructed for the full 1999-2000 season dataset. It demonstrates that the Poisson model reasonably reflects some basic features of the data. That is

45encouraging especially for correct score and spread betting purposes. In the fixed odds surroundings, we need to see how the outcome probabilities reflect the actual ones. If we calculate the average of these model probabilities over three seasons we get the following numbers: Model Actual 1 X 2 1 X 2 99-00 .49 .23 .28 .49 .24 .27 98-99 .46 .25 .29 .45 .30 .25 97-98 .47 .24 .29 .48 .25 .27 When we compare the model to the actual values we get quite satisfactory results. In reality we do not have the whole season data available when placing the bet. We examine that problem in later sections. With the basic model we just want to  prove the usefulness of the model. The model validation in regression is normally done by observing the fitted values and the residuals from the model. For the basic model, the residual analysis done  by Minitab gives the following results:

46

Figure 3.4

Minitab output of the residual analysis.

The graphs indicate that response residuals are reasonable normally distributed with few outliers. There is a risk that these few outliers may overestimate certain teams’ attacking power and underestimate the opponents’ defensive ability. This happens in a match where unusually many goals are scored. For instance, Sunderland achieved few heavy away victories on the first half of the season. They beat Derby 0-5 and Bradford 0-4. Those victories weighted quite heavily also later in the season. They are not significant outliers though. If the team gets  beaten, let’s say 10-0, we need to consider some modifications to the analysis. We now consider alternative models in order to choose the best available model for our prediction process.

6543210-1-2-3-4100500

Residual

## [839907722#10] Ensemble Learning Model Techniques
url: https://www.scribd.com/document/839907722/UNIT-5-ML-notes | bucket: ml_models | score: 42.7 | formula_density: 0.44 | master_overlap: 0.495

Frequency and Likelihood tables of ‘Type’Frequency and Likelihood tables of ‘Origin’So in our example, we have 3 predictors

X

.

As per the equations discussed above, we can calculate the posterior probability P(Yes \| X) as :and, P( No \| X ):Since 0.144 > 0.048, Which means given the features RED SUV and Domestic, our example gets classified as ’NO’ the car is not stolen.

BAYESIAN BELIEF NETWORKS

Bayesian belief network is key computer technology for dealing with probabilistic events and to solve aproblem which has uncertainty. We can define a Bayesian network as:"A Bayesian network is a probabilistic graphical model which represents a set of variables and theirconditional dependencies using a directed acyclic graph."It is also called a

Bayes network, belief network, decision network

, or

Bayesian model

.

Bayesian networks are probabilistic, because these networks are built from a

probability distribution

,and also use probability theory for prediction and anomaly detection.Real world applications are probabilistic in nature, and to represent the relationship between multipleevents, we need a Bayesian network. It can also be used in various tasks including

prediction, anomalydetection, diagnostics, automated insight, reasoning, time series prediction

, and

decision makingunder uncertainty

.Bayesian Network can be used for building models from data and experts opinions, and it consists of twoparts:

o

Directed Acyclic Graph

o

Table of conditional probabilities.

The generalized form of Bayesian network that represents and solve decision problems under uncertainknowledge is known as an

Influence diagram

.

A Bayesian network graph is made up of nodes and Arcs (directed links), where:

o

Each

node

corresponds to the random variables, and a variable can be

continuous

or

discrete

.

o

Arc or directed arrows

represent the causal relationship or conditional probabilities betweenrandom variables. These directed links or arrows connect the pair of nodes in the graph.These links represent that one node directly influence the other node, and if there is no directedlink that means that nodes are independent with each other

o

In the above diagram, A, B, C, and D are random variables represented by thenodes of the network graph.

o

If we are considering node B, which is connected with node A by a directed arrow,then node A is called the parent of Node B.

o

Node C is independent of node A.

The Bayesian network has mainly two components:

o

Causal Component

o

Actual numbers

Each node in the Bayesian network has condition probability distribution

P(X

i

\|Parent(X

i

) )

, whichdetermines the effect of the parent on that node.Bayesian network is based on Joint probability distribution and conditional probability. In general for each variable Xi, we can write the equation as:P(X

i

\|X

i-1

,........., X

1

) = P(X

i

## [738727874#2] FPL Performance Prediction Using XGBoost
url: https://www.scribd.com/document/738727874/IOEGC-12-247-12361-fpl-Copy | bucket: ml_models | score: 42.0 | formula_density: 0.0 | master_overlap: 0.409

\]. His model was one o the very earlyFPL predictor models, but had shortcomings. His

model dealt with a class imbalance problem, with the

class having less than 6 points as the majority class.As ar as FPL is concerned, we are interested in the

minority class- the players with 6 or more points. So,

86 percent accuracy was not a true reector o theperormance o his model. Apart rom that, injuries

were also not considered into the fnal model.

Bonomo

et al.

developed a mathematical optimization

model using integer linear programming to predictideal line ups every game-week in Argentinian

Football League. They used historical data combined

with inormation rom manager’s press conerencebeore matches were played. They used their modelon posteriori stats to determine actors that could

possibly help in building predictive models \[4\].

Matthews presented a more sophisticated antasyootball predictor that consisted o belie-stateMarkov Decision Process algorithms combined withBayesian Q-learning to train on the past fve years o ootball data. He combined expert knowledge alongwith statistical player data and was able to achieve a

rank o 113,921 out o 8 million participants \[5\].

Bonello incorporated human eeedbacks intopredictions by combining standard statisticalmeasures along with betting market data, posts romsocial media, web articles, twitter, reddit, etc. Whiletesting on 2018/19 season, his team generated a rank o 20,000 out o 7.5 million participants that season

\[6\].

Godin used historical data with tweets to predictootball match results or beating bookmaker

accuracies, showing that combination o multi-stream

data was useul to predict match outcomes. Heconsidered various actors including sentiment

analysis and produced 62 percent correct prediction o

results o upcoming matches by using data rom

previous 5 games \[7\].1863

Fantasy Premier League - Performance Prediction

3\. Methodology

The block diagram o the system is depicted in the

fgure 2.

Figure 2:

System Block Diagram

3.1 Dataset Description

A publicly available dataset o FPL statistics romseason 2016/17 to 2021/22 was used or training and

testing o the proposed model. The dataset consists o statistics related to over 1000 players \[

8

\]. For eedback data o other tournaments, data or the detailed fxture

lists o each o the 20 clubs playing in the premierleague in the season 2021-22, which includes UEFAcompetitions, FA cup and English League cup wascollected. The collected data ranges rom the start o

the 2018-19 season to March 2022.

3.2 Exploratory Data Analysis

Some preliminary EDA was perormed on 2019-20

season data to test out some o the hypothesis. One o

it was whether players belonging to the teams in the

top hal o the table had more points than rom players

belonging to the bottom hal teams. The hypothesis

## [1024776405#15] Thesiis
url: https://www.scribd.com/document/1024776405/Thesiis | bucket: ml_models | score: 41.7 | formula_density: 2.45 | master_overlap: 0.503

Interpretable model — coefficients provide insight into feature importance.



Assumes a linear relationship between input variables and the log-odds of the outcome.



Regularization (L1 or L2) is often applied to prevent overfitting.In this thesis, Logistic Regression serves as a baseline for performance classification due to its simplicity and interpretability.

4\. Linear Support Vector Machine (Linear SVM)Support Vector Machine (SVM)

is a powerful classifier that seeks the optimal hyperplane that maximizes the margin between different classes. A

Linear SVM

is used when the data is assumed to be linearly separable. The decision function for SVM is:f(x)=wTx+bf(x) = w^T x + bf(x)=wTx+b Where www is the weight vector and bbb is the bias term. The objective is to minimize:12

∥

w

∥

2subject toyi(wTxi+b)≥1\\frac{1}{2} \\\|w\\\|^2 \\quad \\text{subject to} \\quad y\_i(w^T x\_i + b) \\geq 121

∥

w

∥

2subject toyi(wTxi+b)≥1 Key characteristics:



Effective in high-dimensional spaces.



Robust to overfitting, especially when regularization is applied.



Can handle imbalanced data through class weighting.Linear SVM was chosen for this research to compare performance with Logistic Regression  while leveraging its strength in classification tasks with sparse or high-dimensional feature spaces.

5\. Gradient BoostingGradient Boosting

is an ensemble learning technique that builds a strong classifier by combining multiple weak learners, typically decision trees. It works in a stage-wise fashion, fitting each new model to the residuals (errors) of the previous models. The optimization is guided by the gradient of a loss function.The general form of the model is:Fm(x)=Fm−1(x)+γmhm(x)F\_m(x) = F\_{m-1}(x) + \\gamma\_m h\_m(x)Fm(x)=Fm−1(x)+γmhm(x) Where:



Fm(x)F\_m(x)Fm(x) is the ensemble model at iteration mmm,



hm(x)h\_m(x)hm(x) is the new weak learner,



γm\\gamma\_mγm is the learning rate.Key characteristics:



Handles nonlinear interactions and complex feature relationships.



Highly accurate and effective in real-world applications.



Requires careful tuning of hyperparameters to avoid overfitting.In this thesis, Gradient Boosting (via XGBoost or similar frameworks) was used as the primary model due to its superior predictive power and ability to model intricate relationships between football performance variables.

6\. Model Comparison Justification

The three models selected for this study offer a spectrum of complexity and interpretability:

ModelComplexityInterpretabilityNon-linearityPerformance(expected)

Logistic RegressionLow High No ModerateLinear SVM Medium Moderate No GoodGradient Boosting HighMedium (via SHAP)Yes HighThis diversity allows for a comprehensive evaluation of how different algorithms respond to the structure of football performance data and enables identification of the optimal trade-off between accuracy and interpretability for practical use in sports analytics.

Methodology

This section outlines the structured approach employed in analyzing and predicting the performance of football players and teams using a data-driven methodology integrated with machine learning. The overall methodology is divided into five main phases: data collection, preprocessing, feature engineering, model development, and performance evaluation.



Data Collection

## [1098835149#1] A Bayesian Approach for Determining Player Abilities in Football.pdf
url: https://www.scribd.com/document/1098835149/A-Bayesian-Approach-for-Determining-Player-Abilities-in-Football-pdf | bucket: advanced_stats | score: 41.0 | formula_density: 0.0 | master_overlap: 0.503

Our goal is to infer the ability of those players who play in the English Premier League. The Premier League is an annual football league established in 1992 and is the most watched football league in the world (Curley & Roeder, 2016; Yueh, 2014). It is made up of 20 teams, who over the course of a sea-son play every other team twice (both home and away), giving a total of 380 games each year. It is the top division of English football, and every year the bottom three teams are relegated to be replaced by three teams from the next division down (the Championship). In recent times the Premier League has also become known as the richest league in the world (Deloitte, 2016) through both foreign investment and a lucrative deal for television rights (BBC Business, 2016; Cave & Miller, 2016; Rumsby, 2016). Whilst there is growing financial competition from China, the Premier league arguably still attracts some of the best players in the world. Staying in the Premier league (by avoiding relegation) is worth a large amount of money, therefore, teams are looking for any advantage when assessing a player’s abil-ity to ensure they sign the best players. With large sums of money spent to buy/transfer these players it is natural to ask, ‘How good are they at a specific skill, for example, passing a ball, scoring a goal or making a tackle?’ Here we present a method to assess such ability, whilst quantifying the uncertainty about it for any given player.The statistical modelling of sports has become a topic of increasing interest in recent times, as more data are collected through automation, coupled with a heightened interest in the outcome of these sports manifested by events such as the continuous rise of online betting. Football is providing an area of rich research, with the ability to capture the goals scored in a match being of particular interest. Reep et al. (1971) used a negative binomial distribution to model the aggregate goal counts, before Maher (1982) used independent Poisson distributions to capture the goals scored by competing teams on a game by game basis. Dixon and Coles (1997) also used the Poisson distribution to model scores, however, they departed from the assumption of independence; the model is extended in Dixon and Robinson (1998). The model of Dixon and Coles (1997) is also built upon in Karlis and Ntzoufras (2000, 2003) who inflate the probability of a draw. Baio and Blangiardo (2010) consider this model in the Bayesian paradigm, implementing a Bayesian hierarchical model for goals scored by each team in a match. A Weibull count model for scores is explored by Boshnakov et al. (2017). Groll et al. (2018) use a bivariate Poisson model for goals scored by national teams competing in the 2016 UEFA European football championship. Other works to investigate the modelling of football scores include Lee (1997), Joseph et al. (2006) and Karlis and Ntzoufras (2009).A player performance rating system (the EA Sports Player Performance Index) was developed by McHale et al. (2012). The rating system was developed in conjunction with the English Premier League, the English Football League, Football DataCo and the Press Association, and aims to repre-sent a player’s worth in a single number. There is some debate within the football community on the weightings derived in the paper, and as McHale et al. (2012) point out, the players who play for the best teams lead the index. There is also some questions raised as to whether reducing the rating to a single number (whilst easy to understand) masks a player’s ability in a certain skill, whether good or bad. Finally, as mentioned by the authors, the rating system does not handle those players who sustain injuries (and therefore have little playing time) well.

## [367144371#8] Empirical Bayes in Baseball Statistics
url: https://www.scribd.com/document/367144371/IntroductionToEmpiricalBayes-DavidRobinson | bucket: advanced_stats | score: 40.7 | formula_density: 2.44 | master_overlap: 0.421

.Notice in Figure 2.3 that the new curve (in blue) is now both thin-ner and shifted to the right (higher batting average) than it used tobe- we have a better sense of what the player’s batting average is.

2.2.1 Posterior mean

One of the most interesting outputs of this formula is the expectedvalue of the resulting beta distribution, which we can use as our newestimate. The expected value (mean) of the beta distribution is

αα

+

β

Thus, after 100 hits of 300 at-bats, the expected value of the newbeta distribution is

82 + 10082 + 100 + 219 + 200=

.

303

16

david robinson

Notice that it is lower than the raw estimate of

100100+200

=

.

333

, buthigher than the estimate you started the season with

8181+219

=

.

270

:it is a combination of our prior expectations and our estimates. Youmight notice that this formula is equivalent to adding a “head start”to the number of hits and non-hits of a player: you’re saying “starteach player o in the season with 81 hits and 219 non hits on hisrecord”).

2.3 Conjugate prior

Why is it so easy to update the beta distribution from

β

(

α

0

,β

0

)

to

β

(

α

0

+

H,β

0

)

? Because the beta distribution is the

conjugate prior

of the binomial: that just means that it’s a particularly convenientdistribution. The math for proving this is all available. But how canwe get a feel for it?Imagine you were a talent scout trying to estimate the “true battingaverage”- the probability of a hit- for a player with a 100/300 record.It would be nice to say “of all the players I’ve ever seen that batted100/300, how good did they turn out to be?” This is unrealistic- wehaven’t seen very many players historically with that exact record.But when we have our

prior distribution

, we can build our owndataset of players, and look at the ones with 100/300.Let’s say we simulated ten million players. According to our priorexpectations, they will be distributed according to a

β

(81

,

219)

distri-bution (generated with the

rbeta

function in R). From each of them,we’ll give them 300 chances at-bat, just like our 100/300 player.

3

3

Note that we keep the two vec-tors,

true\_average

and

hits

, in a

data\_frame

. This is a useful habit for“tidy” simulation since it can then beused with the dplyr and tidyr pack-ages, and a practice we’ll generallycontinue throughout the book.

library

(dplyr)num\_trials <- 10e6simulations <-

data\_frame

(true\_average =

rbeta

(num\_trials,81,219),hits =

rbinom

(num\_trials,300, true\_average))simulations\## \# A tibble: 10,000,000 × 2\## true\_average hits#\# <dbl\> <int>#\# 1 0.2740295 89#\# 2 0.3106993 106#\# 3 0.2502260 77#\# 4 0.2606805 73

## [1042100496#9] Analysis of The Effectiveness of Different Play Ty
url: https://www.scribd.com/document/1042100496/Analysis-of-the-Effectiveness-of-Different-Play-Ty | bucket: analytics_coaching_injury | score: 40.0 | formula_density: 0.0 | master_overlap: 0.517

The present study is, to the best of our knowledge, the first study to analyse the possessions play type at the end of a close EuroLeague game. A similar study analysed the possession play types in NBA close games (Christmann et al., 2018). The objective of this research was to analyse the effectiveness of the different possession play types in the last two minutes of the last quarters and overtime in games with a final score equal to or less than 5 points in EuroLeague games and identify differences between the winning and defeated teams. The results indicated that there were no significant differences between the winning and defeated teams in the comparison of the frequency and the structure of the possession play types. Hence, we can conclude that the winning and defeated teams applied almost identical structures and frequencies of finishing actions to score. The most frequent play type was ISO possessions (23.5%). These results are similar to those acquired by other studies (Zukolo et al., 2019, Christmann et al., 2018, Karipidis et al., 2010). Regarding the Pick and Roll (PnR), PnRBH (15.9%) and PnRSC play types (6.07%) combined for 22% of the total possessions. The researchers specify that ball screens are the most frequently performed play type (Lamas et al., 2011, Gomez et al., 2015, Marmarinos et al., 2016, Remmert, 2003, Vaquera et al. 2013, Vaquera et al. 2016). Although PnR actions were not the most frequent play type in this study, the findings correspond to Nunes et al. (2016) argument that 25.3% of total possessions end with a PnR. On the other hand, Christmann et al. (2018) findings indicated that PnR play type represented 29.1% of the total possessions in the last two minutes of NBA close games, a percentage that is significantly higher in NBA games. SUP (17.8%) possessions were also frequently performed at the end of the game. In modern basketball, the most common finishing offensive actions without screens are SUP (Zukolo et al., 2019, Selmanovic et al., 2015) and the results of this study confirm this argument. The share of TR offense play type followed with 12.36% of the total possessions. This result is similar to other studies (Christmann et al., 2018, Selmanovic et al., 2015, Fotinakis et al., 2002). Regarding the efficacy of each play type, CUT appeared to be the most effective way to score (1.58 PPP, 82.4% of the possessions' successful outcome). The results of this study confirm the findings of previous studies (Zukolo et al., 2019, Matulaitis and Bietkis, 2021, Vaquera et al., 2016). CUT in basketball involves players making quick and tactical movements without the ball on the strong or weak side of the defence, creating scoring opportunities close to the basket or in open areas on the court that can lead to high-percentage scoring. Especially, backdoor cuts involve offensive players moving behind defenders toward the basket, catching the defence off guard, and creating easy scoring opportunities. Incorporating CUT into offensive tactical patterns requires communication, teamwork, and a good knowledge of the fundamentals. Coaches often emphasize the importance of off-ball movement to create dynamic and effective ways to score. PB play type possessions, also known as offensive rebounds, followed by a quick shot, were, as expected, very efficient in this research, producing 1.33 PPP and a successful outcome at 69% of the possessions. Teams that excel at PB can significantly impact the game by converting missed shots into second-chance

## [1024776405#19] Thesiis
url: https://www.scribd.com/document/1024776405/Thesiis | bucket: ml_models | score: 40.0 | formula_density: 0.0 | master_overlap: 0.581

— the learned coefficients offer direct insights into how each feature influences the probability of a player being classified into a performance category.However, Logistic Regression also revealed its limitations. Its

assumption of linearity

between input variables and the log-odds of the target class restricts its capacity to capture complex patterns or interactions inherent in football performance data. For instance, the interplay between offensive and defensive contributions or contextual elements (like game pressure or weather conditions) often involves nonlinear relationships, which this model cannot effectively model. Despite regularization techniques like L2 (Ridge), Logistic Regression showed signs of

underfitting

, particularly when predicting edge cases such as midfielders who contribute defensively and offensively.

2.2 Linear Support Vector Machine (Linear SVM)

Linear SVM outperformed Logistic Regression marginally, achieving an average accuracy of approximately 76%. This can be attributed to its

margin-maximizing property

, which helps reduce classification errors by increasing the distance between decision boundaries and data points. Unlike Logistic Regression, SVM does not estimate probabilities but focuses on

optimal separation

between classes, which proved beneficial in cases of overlapping features or imbalanced class distribution.Nevertheless, the use of a linear kernel again imposed a

restriction on model flexibility

. While SVM handles high-dimensional data better and is less prone to overfitting due to its regularization properties, its performance plateaued when dealing with more complex decision boundaries that required nonlinear separation. It demonstrated improved

generalization

and robustness on noisy features but was still outperformed by Gradient Boosting in both precision and recall.

2.3 Gradient Boosting

Among the three models, Gradient Boosting consistently outperformed the others across all evaluation metrics, achieving an accuracy of around

84%

, along with the highest F1-score and ROC-AUC. This reflects its

capacity to capture nonlinear relationships

, feature interactions, and intricate data patterns that are typical in football analytics.Gradient Boosting's strength stems from its

ensemble nature

, where multiple weak learners(typically decision trees) are sequentially trained, each correcting the errors of the previous one. It adapts effectively to heterogeneous data and learns localized patterns — for example, how a player's passing accuracy influences performance in some positions but not others, or how playing time combined with opposition strength impacts match ratings.Additionally, by integrating SHAP (SHapley Additive Explanations) values into the analysis, Gradient Boosting’s

black-box nature

was addressed, making its decisions more transparent. SHAP allowed the identification of

feature importance and contribution

at both global and individual levels, empowering analysts and decision-makers to trust the model’s outputs.

3\. Key Features and Domain Alignment

Across all models, several features emerged as consistent and influential predictors of performance:



Goal Contributions per 90 Minutes

: A key offensive metric highly indicative of attacking player performance.



Passing Accuracy

## [822083518#3] Hierarchical Models in Bayesian Analysis
url: https://www.scribd.com/document/822083518/Hierarchical-Models | bucket: advanced_stats | score: 39.3 | formula_density: 4.89 | master_overlap: 0.483

σ

2

)

·

k

Y

i

=1

N

(

θ

i

\|

µ,

θ

)

·

1

12/23

Approximate the posterior

It is NOT easy to derive the multi-dimensional posterior.But again, we can approximate the posterior numerically byfactorizing the joint posterior as we did previously:

p

(

θ

, µ,

τ

2

\|

y

) =

p

(

θ

\|

y

, µ,

τ

2

)

p

(

µ,

τ

2

\|

y

)=

k

Y

i

=1

p

(

θ

i

\|

y

i

, µ,

τ

2

)

p

(

µ,

τ

2

\|

y

)The last step is due to the conditional independence of

θ

i

given

µ

and

τ

2

.Now, we only need two components

–

p

(

θ

i

\|

y

i

, µ,

τ

2

): the conditional posterior of

θ

i

given the data andhyperpamaeters–

p

(

µ,

τ

2

\|

y

): the marginal posterior of the hyperparameters

Each is a univariate or bivariate distribution.

13/23

Conditional posterior of

θ

i

The conditional posterior of

θ

i

conditional on other parameters is

p

(

θ

i

\|

y

i

, µ,

τ

2

)

∝

f

(

y

i

\|

θ

i

, µ,

τ

2

)

π

(

θ

i

\|

µ,

τ

2

)=

N

(

y

i

\|

θ

i

,

σ

2

)

N

(

θ

i

\|

µ,

τ

2

)The derivation does not involve the hyperprior because it is constantwith respect to

θ

i

.Again, we have a conjugate normal-normal model for each

θ

i

conditional on the hyperparameters.Therefore, the conditional posterior for each

θ

i

is:

θ

i

\|

y

i

, µ,

τ

2

∼

N



σ

2

µ

+

τ

2

y

i

σ

2

+

τ

2

,

σ

2

τ

2

σ

2

+

τ

2



14/23

Marginal posterior of the hyperparameters

The marginal posterior of hyperparameters is

p

(

µ,

τ

2

\|

y

)

∝

m

(

y

\|

µ,

τ

2

)

·

π

(

µ,

τ

2

)=

k

Y

i

=1

m

(

y

i

\|

µ,

τ

2

)

·

π

(

µ,

τ

2

)=

k

Y

i

=1

Z

N

(

y

i

\|

θ

i

,

σ

2

)

N

(

θ

i

\|

µ,

τ

2

)

d

θ

i

·

π

(

µ,

τ

2

)=

k

Y

i

=1

N

(

y

i

\|

µ,

σ

2

+

τ

2

)

·

1

⇒

This is equivalent to the posterior from a Bayesian model with

k

iidobservations from

N

(

µ,

σ

2

+

τ

2

) and a ﬂat prior

π

(

µ,

τ

## [1061740086#4] Project - 2
url: https://www.scribd.com/document/1061740086/Project-2 | bucket: ml_models | score: 39.0 | formula_density: 0.0 | master_overlap: 0.503

XGBoost indicate more consistent performance, reinforcing the statistical results. Thesefindings collectively demonstrate that XGBoost is a significantly more accurate and reliablemodel than Random Forest in the context of this study.

DISCUSSION:

The comparison between the Random Forest (RF) and XGBoost classifiers showed asignificant difference in their prediction accuracy, with XGBoost clearly outperforming RF.According to the group statistics, the mean accuracy of the XGBoost model was 85.73%,whereas the RF model achieved a considerably lower mean accuracy of 64.69%. Thisconsiderable gap highlights the superior performance of XGBoost in handling the datasetused in this study. One of the key factors contributing to XGBoost's effectiveness is itsgradient boosting framework, which builds models sequentially and corrects errors made byprevious iterations, making it more robust and efficient in learning complex patternscompared to RF’s ensemble of independent decision trees.The statistical analysis further reinforced these findings. An independent samples t-test wasconducted, and the results showed a t-value of -16.019 with a p-value of less than 0.001,confirming that the observed difference in accuracy between the two models is highlystatistically significant. Levene’s test for equality of variances produced a p-value of 0.762,validating the assumption of equal variances and justifying the use of the standard t-test. Themean difference in accuracy was -21.04%, with a 95% confidence interval ranging from -23.80% to -18.28%, emphasizing both the magnitude and reliability of XGBoost’s superiorperformance. The low standard errors associated with both models suggest consistentperformance across repeated runs, adding further credibility to the results.Figure 1 visually supports these statistical results, showing a bar chart where XGBoostdemonstrates visibly higher mean accuracy than RF. The error bars representing the 95%confidence intervals and ±2 standard deviations do not overlap, reinforcing the significanceof the difference between the models. XGBoost not only shows higher accuracy but alsoexhibits lower variability, which suggests that it produces more stable results. Although thesefindings strongly favor XGBoost, it is recommended that further studies be conducted usinglarger and more diverse datasets and additional evaluation metrics such as precision, recall,and F1-score. This would provide a more comprehensive assessment of model performanceand ensure broader applicability across various machine learning tasks.

CONCLUSION:

In conclusion, the study demonstrates that XGBoost significantly outperforms RandomForest in prediction accuracy. With a higher mean accuracy and lower variability, XGBoostproved to be more reliable and consistent. Statistical tests confirmed this difference to behighly significant, with a p-value less than 0.001. The bar chart also visually supported theseresults with non-overlapping error bars. XGBoost’s gradient boosting technique gives it anedge in handling complex data patterns effectively. Hence, XGBoost is recommended fortasks requiring high accuracy and model stability.

DECLARATIONS:

Conflicts of Interest:

## [1069618256#35] ssrn-4633451
url: https://www.scribd.com/document/1069618256/ssrn-4633451 | bucket: quant_trading | score: 38.8 | formula_density: 4.55 | master_overlap: 0.535

) 20% 15% 30%Relative Cost (

ε

) 1 bps 0.2 bps 10 bpsPosition Size (

N

, contracts) 100 100 1,000Multiplier (

M

) $90.91 100 100Underlying Notional ($m) $15.5m $60m $5.0mTime Until Hedging

E

\[

τ

\]

4.58 hr 0.96 hr 26.2 hr

Consider a market maker holding 100 at-the-money option contracts with two weeks to expira-tion (

T

−

t

=

14

/

365) when the index stands at

S

pts

=

1700 and implied volatility is

σ

=

20%. TheUSD multiplier is

M

$

=

KRW 100

,

000

/

1100

=

$90

.

91, so the dollar “price” o the underlying is

S

=

S

pts

×

M

$

≈

$154

,

545\. Forapositiono100optioncontracts, theunderlyingnotionalisapprox-imately $15.5 million, and the eective underlying units are

N

e

=

N

×

M

$

≈

100

×

90

.

91

≈

9

,

091.The key cost parameter derives rom utures market liquidity. The proportional trading cost is

ε

=

1 bp

=

10

−

4

per dollar traded to match our sample average. Using Black–Scholes, the per-option gamma is

Γ

≈

φ

(

d

1

)

/

(

S

pts

σ

√

T

)

≈

0

.

00598, and the portolio gamma is

\|

y

∗

S

\|

=

N

e

\|

Γ

\|≈

9

,

091

×

0

.

00598

≈

54

.

34.SubstitutingtheseparametersintoEq.(A.3)yieldstheexpectedtimeuntilhedging:

E

\[

τ

\]

≈

4

.

58hours. This estimate could explain why ew option market makers in our sample delta hedge. Withinventory typically turning over within 5–10 minutes through options order ow, the 4.58-houroptimal hedging horizon implies that delta hedging is generally not cost-eective or KOSPI 200market makers. Rapid inventory rebalancing through options trading dominates costly hedging inthe underlying utures market.

A.3.2 S&P 500 Index Options

We next consider S&P 500 index options hedged with E-mini S&P utures. Suppose the indexstands at

S

=

5000 and a market maker holds 100 at-the-money option contracts with two weeks toexpiration (

T

−

t

=

14

/

365). With a 100

×

index multiplier per SPX option, this position rep-resents approximately $60 million in underlying notional, giving eective underlying units o

N

e

=

10

,

000\. We use volatility

σ

=

15%, risk-ree rate

r

=

5%, and dividend yield

q

=

1

.

2%,which match historical averages or this market.The critical dierence rom KOSPI 200 lies in hedging costs. E-mini S&P 500 utures are ex-35

ceptionally liquid, with a hal-spread o about 0.125 index points (the tick size is typically bound-ing). This translates to a relative cost o

ε

=

0

.

125

/

5000

≈

2

.

5

×

10

−

5

## [58307386#17] Profitable Football Betting Strategies
url: https://www.scribd.com/doc/58307386/Creating-a-Profitable-Betting-Strategy-for-Football-by-Using-Statistical-Modelling | bucket: betting_pricing | score: 38.3 | formula_density: 6.19 | master_overlap: 0.544

Eq. 2.3 h = home score a = away score h,a ~ Poisson(

λ

HOME,

λ

AWAY

) P(Home win) = total the combination of score probabilities where h>a P(Draw) = total the combination of score probabilities where h = a P(Away win) = total the combination of score probabilities where h<a Table 2.1 shows how these probabilities are derived in a match Arsenal against Liverpool at Highbury.

Probabilities for Liverpool with = 0.95

0 1 2 3 4 5 6 7 8 0.387 0.3670.1750.0550.0130.0020.000 0.000 0.0000 0.223 0.086 0.0820.0390.0120.0030.0010.000 0.000 0.0001 0.335 0.129 0.1230.0580.0180.0040.0010.000 0.000 0.0002 0.251 0.097 0.0920.0440.0140.0030.0010.000 0.000 0.0003 0.126 0.049 0.0460.0220.0070.0000.0000.000 0.000 0.0004 0.047 0.018 0.0170.0080.0030.0010.0000.000 0.000 0.0005 0.014 0.005 0.0050.0020.0010.0000.0000.000 0.000 0.0006 0.004 0.001 0.0010.0010.0000.0000.0000.000 0.000 0.0007 0.000 0.000 0.0000.0000.0000.0000.0000.000 0.000 0.000

P  r  o   b  a   b   i   l   i   t   i  e  s   f  o  r   A  r  s  e  n  a   l  w   i   t   h

=   1 .   5

8 0.000 0.000 0.0000.0000.0000.0000.0000.000 0.000 0.000

Table 2.1

Joint and marginal Poisson probabilities for all score combinations in a match Arsenal versus Liverpool at Highbury with

λ

ARSENAL

= 1.5 and

λ

LIVERPOOL

= 0.95.

P(Arsenal win) = 0.497 P(Draw) = 0.261 P(Liverpool) = 0.236

26Dixon and Coles reported that the model they were using enabled them to establish a profitable betting strategy. In the other article “A birth process model for association football matches” (1998), Dixon together with Robinson focused on the spread betting market where the bets made “in running” were possible. They observed that the rate of scoring goals varies over the course of a match and concluded that inaccuracies exist in the spread betting market as well. Rue and Salvesen (1997) continued Dixon’s footsteps by introducing the Poisson approach in the Bayesian content. They applied Markov Chain Monte Carlo in order to estimate the skills of all teams simultaneously. Application of the Poisson distribution is also mentioned in Jackson’s (1994) article where he investigates the similarities between the stock market and spread betting.

2.2 Alternative Prediction Schemes

## [973136565#2] Cricket Score Prediction with ML Techniques
url: https://www.scribd.com/document/973136565/Reserch-Paper | bucket: ml_models | score: 38.0 | formula_density: 0.0 | master_overlap: 0.31

performer, boasting an impressiveprediction accuracy rate of84.06%. To assess the real-worldapplicability of our predictiveframework, a post-case study isconducted, focusing on the high-stakes World Cup T20 matches of2022, where England emerges asthe triumphant team. The datasetunderpinning this study ismeticulously curated from ESPNCricInfo, ensuring the robustnessof our analysis. Moreover, thispaper extends its contribution byoffering a comprehensivecomparative analysis, scrutinizingperformance metrics such asaccuracy, precision, recall, and theF1-score across benchmarkmachine learning models forcricket match prediction. This in-depth evaluation not onlyvalidates the efficacy of ourmodels but also sheds light ontheir superior execution time andstatistical robustness, furtherbolstering their utility in the realmof cricket outcome forecasting.III.

P

ROPOSEDMETHODOLODY

Fig. 1. Workflow of the Cricket ScorePrediction System

The cricket score predictionsystem uses a structured methodto get precise and useful results.The flow starts at the User Inputstage - here, users offer necessaryinformation about the match. Thisdata contains details like theBatting Team, Bowling Team,Match Venue, Current Score,Overs Completed, Wickets Fallennext to Runs in the Last 5 Overs.These features help document theexisting dynamics of the match.After data entry the user sends itfor prediction.After that the system goes toProcessing. The input becomesready plus changes to match whatthe model needs. Either RandomForest or XGBoost, the MachineLearning Model starts to examinethe data. It creates a predictedscore. This score comes up on theinterface and it tells users aboutpossible results. Because detailedinput features connect to astructured prediction pipeline, thissimple workflow makes theprediction system more accurate.The modular design promises thatthe system adapts to laterimprovements besides featureadditions.

A.

Data Collection and  Preprocessing

The initial step gathers ball-by-ball cricket match data throughvarious available sourcesincluding Kaggle and officialcricket APIs. A total of 300 T20matches in YAML format wereprocessed through automaticparsing for conversion intostructured CSV and PandasDataFrame structures. A two-stepdata cleaning process followedthe collection phase: 1) Level 1 Cleaning implementedtwo stages which normalized databy removing null values andduplicate entries and irrelevantcolumns and performing datanormalization. 2) Level 2 Cleaning stageemployed feature engineering todevelop meaningful metricswhich included runs\_last\_5 andwickets\_last\_5 and strike\_ratevariables. The cleaned datasetwas saved underdataset\_level1.pkl anddataset\_level2.pkl to enablefuture utilization.

B.

Feature Engineering

The target prediction (finalscore) mainly depends on threeextracted significant features. Themodel uses Batting team, bowlingteam, venue and match type ascontextual features. A set of gamefeatures includes the current scorecombined with the number ofcompleted overs alongside thewickets taken while alsorevealing runs and wickets fromthe past five overs and striker andnon-striker status. The modelincorporates a set of time-basedfeatures which include overprogression alongside powerplayindicator and innings phase. Theimplementation maintainedproper encoding techniques onthe input characteristics includingcategorical data encoding via one-hot and numerical data scaling formachine learning modelconsumption.

C.

Model Selection and Training

## [786622242#14] Bayesian Analysis of Test Cricket Batsmen
url: https://www.scribd.com/document/786622242/1609-04078v2-1 | bucket: advanced_stats | score: 37.3 | formula_density: 0.89 | master_overlap: 0.43

(

25

,

0

.

75

2

)

prior that was actually used to calculate the posterior for each individual

player. The expectation (i.e., each term inside the product) can be approximated by averaging

over the posterior samples for that player.

5.2 Data

The data used with the hierarchical model again come from Statsguru on the Cricinfo website. We

decided the results of the model would be particularly useful when applied to opening batsmen,

as it can pinpoint players who are susceptible at the beginning of their innings.

Given the authors’ nationality and country of residence respectively, the hierarchical modelwas used to make generalized inference about opening batsman who have represented NewZealand. As opening has been a position of concern for the national team for some time, allopening batsman to play for New Zealand since 1990 (who have since retired) were included inthe study. Any player who opened the batting for New Zealand for at least 50% of their innings

was deemed an opening batsman, and included in the hierarchical analysis.

In most conditions, the ﬁrst overs of a team’s innings are considered the most difﬁcult to face,as the ball is new and batsmen are not used to the pace and bounce of the pitch. For the purposes

of this discussion, in order to counter these difﬁcult batting conditions, we would hope that anopening batsman begins their innings batting closer to their peak ability than a middle or lower

order batsman. That is, we might want opening batsmen to be more ‘robust’ in the sense that the

difference between their abilities when fresh and when set is smaller. As such, these results canhelp coaches and selectors compare and identify players who are more or less suited to opening

the batting.

5.3 Results

New Zealand opening batsmen were analyzed separately using the individual player model fromSection 4. Posterior summaries were generated for each player and are presented in order of Testdebut in Table 4 (see Appendix A). Due to several players appearing in just a handful of matches,

some uncertainties are fairly large.

The posterior samples for each player were then combined, allowing us to make posteriorinferences regarding hyperparameters

ν

and

σ

, using the result from Equation23. The joint

posterior distribution for

ν

and

σ

is shown in Figure 5 and represents just a small proportion of thearea covered by the uniform prior distributions, suggesting the data contained a lot of information

about the hyperparameters.13

The marginal posterior distribution for

ν

is also shown in Figure 5, with the posterior predictive

distribution for

µ

2

overlaid. Our inference regarding

ν

can be summarised as:

ν

=

27

.

85

+

3

.

74

−

3

.

55

,while

σ

## [661327621#10] Goal Scoring Probability Model in Soccer
url: https://www.scribd.com/document/661327621/Scoring-Probability | bucket: ml_models | score: 37.0 | formula_density: 0.0 | master_overlap: 0.393

, row 6) achieves a goodbalance between precision and recall. While this relatively simplemodel already achieves a somewhat satisfactory RPS of 0.170,the human-made classiﬁcations are possibly biased by the shotoutcomes. This label is therefore not used as a feature for theremaining prediction models. For the event data based model,the extremely low recall can be interpreted as follows: Themodel predicts xG value below 50% for most of the shots thatactually end up as goals. However, the AUC shows that theevent-based model yields more granular predictions than thechance evaluation model. In the direct freekick submodel, no xGprediction exceeds 50%, and therefore its precision is undeﬁned.Shots are non-deterministic, at the time of the shot, meaningthat no model can have a 100% accuracy predicting whetherany given shot will score. But what we can expect from ourmodel predictions is that they converge over a large sample.To verify this, we looked at the ﬁrst 54 matches (matchday onethrough three) of the 2020

/

2021 season in Bundesliga and 2ndBundesliga. Out of the 1,357 shots, 150 found the back of the netand our model predicted an aggregated xG value of 151.6.

FIGURE 4 \|

Correlation between a team’s future goal ratio after a certainmatchday and an aggregated metric before said matchday (average of allseasons 2013

/

2014–2019

/

2020).

Estimating a team’s true strength or its future performancesis a crucial unsolved problem in football with many potentialuse cases (Goes et al., 2019). Both shots on target, two well-established metrics in the literature, have been used for thiscontext (Lamas et al., 2014).

Figure 4

displays in which scenariosour xG values fulﬁlls this task better than traditional approaches.It looks at how well you can predict a team’s future rest of the season goal ratio (deﬁned as the diﬀerence between goalsscored and goals conceded) after a certain matchday, by only taking into account one aggregated metric before said matchday.On the

y

-axis, the correlation between the future goal ratioand the respective metrics (see legend) before that matchday (

x

-axis) is shown. Consistently, over all considered seasons ateam’s historic xG values are able to predict future results betterthan traditional metrics, especially between matchday 10 and 20.Additionally, we found that in 73.3% of all matches (excludingdraws), the winner had a higher xG value

21

, while only in56.2% of these games, the winning team had more shots, thanits opponent.Next, we analyze the features’ inﬂuence on the predictedgoal scoring probability. In the following, we discuss the overallfeature importance of our gradient-boosting model trained onall shots with the subcategories as features (

Table 2

, row 1).

Figure 5

## [346927681#1] EPL Match Outcome Prediction Insights
url: https://www.scribd.com/document/346927681/TimmarajuPalnitkarKhanna-GameON-PredictionOfEPLMatchOutcomes | bucket: advanced_stats | score: 36.7 | formula_density: 0.47 | master_overlap: 0.473

3

,p

2

= 1

/

3

,p

3

= 1

/

3

).So, considering this, a random prediction would give an expected accuracy of 33.33%. Anothernaive, but a marginally better approach would be to predict a home win always, which would deliver1

44-45% accuracy (about the average fraction of home wins in EPL). These are however, not verygood numbers.

1.2 Prior Work

In \[1\], a Bayesian dynamic model is built, but there are many parameters and the authors do not justify the choice of their values, which may not work well with other testing sets. Also, out of the 48 EPL games they bet on, they won on only 15 games \[1\]. Their primary focus is towardscomputing pseudo-likelihood values for betting on match outcomes. In \[2\], the authors speciﬁcallychoose to focus on predicting match outcomes of a single team - Tottenham Hotspur. Also, theirmodel is dependent on the presence of particular players and is thus, by their own admission, notscalable. Thereisno standardwayofreportingresultsforthisproblem. Mostauthorsdonot mentionprediction accuracy directly, some specify precision/recall and some others specify geometric meanof predicted probabilities of correct classes, called Pseudo-likelihood Statistic (PLS). We reportthe accuracy of predictions, precision/recall as well as PLS. We compare the performance of ouralgorithms on all these fronts and show a marked improvement.The remainder of the report is organized as follows. Section 2 discusses the choice of features,which we feel is a key step. In Section 3, we give a description of the approaches we have takentowards addressing the problem. Section 4 describes our results. In the remainder of the report, weuse the words

match

and

game

interchangeably. By convention, in “A vs. B”, A is the home teamand B is the away team.

2 Selection of Features

We ﬁrst identify the most relevant performance metrics: Goals, Corners and Shots on Target. Goalsareanobviouschoiceastheydeterminewhichteamwins. Asforcorners, ahighernumberofcornersindicate a team playing well, and thus enforcing a corner kick from the opponent. Shots on Targetconvey the number of times a shot taken was on target (including those stopped by the keeper). Weconsciously did not pick possession percentage, because some teams just have a more possessivestyle of play than others, and moreover, higher possession percentage does not necessarily implybetter performance. So, our performance metric vector for a game is a 3-element vector of the form(Goals scored, Corners, Shots on Target).We recognize three important characteristics for a feature. It should:

•

Incorporate a notion of the competing nature (between teams) of the problem

•

Be reﬂective of the recent form of a particular team

•

Manifest the home advantage factor

•

## [904711810#5] Machine Learning in Soccer Betting Review
url: https://www.scribd.com/document/904711810/preprints202501-2060-v1 | bucket: ml_models | score: 36.0 | formula_density: 0.0 | master_overlap: 0.424

models to identiy proftable betting opportunities.

Outcome prediction.

A substantial portion o the literature ocuses on the development o predictive models to accurately orecast the results o sporting events. Bunker and Thabtah

\[18\]

proposedamachinelearningrameworkorthepredictionosportsresults,evaluatingtheperormanceo several algorithms, including support vector machines (SVMs), decision trees and neural networks,

on various sports datasets. Their fndings suggest that advanced eature engineering, incorporatingactors such as team orm, head-to-head records, and home advantage, can improve predictive

perormance compared to using basic box-score statistics.

Miljkovi´c et al.

\[19\]

explored the use o data mining techniques, such as decision trees and neural

networks, to predict the outcomes o basketball matches. Their results demonstrated the potential o

these methods to outperorm traditional statistical models, particularly when incorporating diverseeatures such as team rankings, player statistics, and betting odds. Horvat and Job

\[7\]

conducted an

initial review o machine learning techniques in the literature on sports betting, examining more than100 studies on predicting outcomes. They identifed neural networks and SVMs as the most common

models and highlighted the importance o eature extraction and selection to enhance predictionaccuracy. The review also pointed out the lack o standardized datasets and the need to include

contextual actors such as player injuries and psychological states.

Kollár

\[20\]

discussed the use o Artifcial Neural Networks (ANN), Markov chains, and SVMsto handle complex patterns and enormous data sets to orecast sports results. They emphasized the

Preprints.org

(www.preprints.org) \| NOT PEER-REVIEWED \| Posted: 28 January 2025[doi:10.20944/preprints202501.2060.v1](https://doi.org/10.20944/preprints202501.2060.v1)

Millions of documents at your fingertips, ad-free Subscribe with a free trial

6 o 18

dynamic nature o sports events, which poses challenges such as inconsistent data and the need orrequent model retraining. Feature selection and extraction were ound to be crucial in improving

model perormance and accuracy.

Odds estimation and value betting.

Another line o research investigates the use o machine

learning models to estimate the true probability o outcomes, which can then be compared to bookmak-ers’ odds to identiy value bets–examples where the model’s predicted probability diers signifcantly

rom the implied odds. Franck et al.

\[21\]

examined inter-market arbitrage opportunities in bettingmarkets, highlighting the potential to exploit inefciencies and biases in bookmakers’ odds-setting

processes.

Betting strategies and risk management.

Walsh and Joshi

\[10\]

conducted a comprehensive study

on the importance o model calibration in sports betting. They showed that optimizing predictivemodels or calibration, rather than accuracy, leads to signifcantly higher betting profts, with acalibration-optimized model generating 69.86% higher average returns compared to an accuracy-optimized model. Building on this idea o model optimization in the sports betting market, Arscott

\[22\]

showed that illegal bookmakers engage in risk management activities 6.5 times more requently

than legal bookmakers. Oshore bookmakers employ pricing policies to balance their books, reducing

## [959293313#16] Cricket Match Outcome Prediction with XGBoost
url: https://www.scribd.com/document/959293313/UNIQUE-APPROACH-FOR-CRICKET-MATCH-OUTCOME-PREDICTION-USING-XGBOOST-ALGORITHMS | bucket: ml_models | score: 36.0 | formula_density: 0.0 | master_overlap: 0.333

Gradient Boosting Machines \[Internet\]. Gradient Boosting Machines ꞏ UC Business Analytics R Programming Guide. \[cited 2020Apr6\]. Available from: http://uc-r.github.io/gbm\_regression

\[25\]

Chen T, Guestrin C. Xgboost: A scalable tree  boosting system. InProceedings of the 22nd acm sigkdd international conference on knowledge discovery and data mining 2016 Aug 13 (pp. 785-

Millions of documents at your fingertips, ad-free Subscribe with a free trial

Journal of Theoretical and Applied Information Technology

15

th

May 2021. Vol.99. No 9 © 2021 Little Lion Scientific

ISSN:

1992-8645

www.jatit.org E-ISSN:

1817-3195

2173

794).

\[26\]

Brownlee J. A Gentle Introduction to XGBoost for Applied Machine Learning \[Internet\]. Machine Learning Mastery. 2019 \[cited 2020Apr6\]. Available from: https://machinelearningmastery.com/gentle-introduction-xgboost-applied-machine-learning/

\[27\]

Feature selection \[Available at: https://en.wikipedia.org/wiki/Feature\_selection\]

\[28\]

Feature selection with real and categorical data \[Available at: https://machinelearningmastery.com/feature-selection-with-real-and-categorical-data/\]

\[29\]

Morde V. XGBoost Algorithm: Long May She Reign! \[Internet\]. Medium. Towards Data Science; 2019 \[cited 2020Apr6\]. Available from: https://towardsdatascience.com/https-medium-com-vishalmorde-xgboost-algorithm-long-she-may-rein-edd9f99be63d

\[30\]

Scikit-learn: Machine Learning in Python, Pedregosa et al., JMLR 12, pp. 2825-2830, 2011.

\[31\]

API design for machine learning software: experiences from the scikit-learn project, Buitinck et al., 2013.

\[32\]

Frost J, Ronnel, Akanksha, Lyla, B G, K. SS, et al. How F-tests work in Analysis of Variance (ANOVA) \[Internet\]. Statistics By Jim. 2020 \[cited 2020Apr6\]. Available from: https://statisticsbyjim.com/anova/f-tests-anova/

\[33\]

Study.com. Study.com; \[cited 2020Apr6\]. Available from: https://study.com/academy/lesson/pearson-correlation-coefficient-formula-example-significance.html

## [62075409#0] Introduction to Copulas and Their Functions
url: https://www.scribd.com/doc/62075409/Copulas | bucket: advanced_stats | score: 35.7 | formula_density: 4.44 | master_overlap: 0.584

# Introduction to Copulas and Their Functions

5\. An Introduction to CopulasDependence between random variables is in-dicated by the joint distributions.Traditional assumption for stock returns isthe they are time independent and follow mul-tivariate normal distribution (i.i.d

MVN

(

µ

,

Σ)).In such a case the dependence structure re-duces to correlations available from the co-variance matrixΣ.

1

Correlations measure linear dependencies.Thus, correlations do not work with non-linear dependencies.Need of knowledge of the complete joint dis-tribution.

2

Deriving joint distributions are generally nextto impossible without heavy assumptions.At best one can hope to approximate marginaldistributions.Copulas are functions for ’coupling’ the marginaldistributions to joint distributions.Traditional multivariate analysis: Dependenceand joint distribution combined.Copulas: Separate dependence and marginaldistributions.

3

Let

F

1

(

x

) =

P

\[

X

≤

x

\]and

F

2

(

y

) =

P

\[

Y

≤

y

\]be cumulative distribution functions (CDFs)of the random variables

X

and

Y

and let

F

(

x,y

) =

P

\[

X

≤

x,Y

≤

y

\] is their joint distri-bution.

4

Then mathematical theory says that underfairly general conditions there is a unique func-tion

C

, such that

F

(

x,y

) =

C

(

F

1

(

x

)

,F

2

(

y

))

.

(1)

C

is called a

copula

function.Thus if one knows

C

the joint distribution

F

(

x,y

) can be derived from the marginal dis-tributions

F

1

(

x

)and

F

2

(

x

)

5

Denoting the probabilities

u

=

F

1

(

x

)and

v

=

F

2

(

y

),we can (usually) take

x

=

F

−

11

(

u

) and

y

=

F

−

12

(

v

).Then

F

(

x,y

) =

F

(

F

−

11

(

u

)

,F

−

12

(

v

)) =

C

(

u,v

)(2)is a copula (Sklar’s theorem).

6

Gaussian copula:

C

(

u,v

) = Φ

ρ



Φ

−

1

(

u

)

,

Φ

−

1

(

v

)



,

(3)Φ

ρ

is the bivariate standard normal distri-bution function with correlation

ρ

,Φ is thestandard univariate normal distribution.If the probabilities

u

and

v

are generated fromnormal distribution, the resulting joint distri-bution is normal, otherwise not.

7

Example 5.1: Density and contour plots for bivariatenormal (normal margins)

ρ

= 0

.

2 and normal copula(

ρ

= 0

.

2) with

t

(

ν

),

ν

= 3 margins:

x

y

d       e     n     s     i       t        y

Bivariate Normal,



= 0.2

0.01

0.02

0.03

0. 0 4

0. 0 5

0 .0 6

0  .0  7

0 .   0   8

0 .   0   9

0.

1

0 .11

0  .1 2

0 .  1  3

0 .     1     4

-3-2-10123

## [1042100496#13] Analysis of The Effectiveness of Different Play Ty
url: https://www.scribd.com/document/1042100496/Analysis-of-the-Effectiveness-of-Different-Play-Ty | bucket: analytics_coaching_injury | score: 35.0 | formula_density: 0.0 | master_overlap: 0.556

plays (Uhlmann et al., 2014) it seems that it is not effective at the end of the EuroLeague games. Christmann et al. (2018) found similar results in the last 2 minutes of close NBA games (0.9 PPP, 42.4% of the possessions offense scored). ISO actions are characterized by a decreased number of cooperative actions, making it difficult for the offensive player to score. The low effectiveness of the ISO play type possessions was observed in other studies (Zukolo et al., 2019, Matulaitis et al., 2021). Concerning the comparison between the winning and defeated teams, the winning teams were more efficient than the defeated (54 vs. 42% successful possessions). Possessions that ended with a SUP action were also less effective compared to other play types. SUP actions produced 0.93 PPP and were successful only at 35.3%. The findings of this study are very close to those of Zukolo et al. (2019), who found that the efficiency of SUP actions was 37% in the 2013 European Championship of Slovenia. Matulaitis and Bietkis (2021) stated also that the ends of the ball possession from SUP more often ended up inefficiently rather than efficiently. PUP end-of-game possessions were also characterized by low efficacy (48.8% successful possessions, 0.78 PPP). The average efficacy of the different play types in this study was 51.1%, slightly above the findings recorded by Lehto et al. (2010) in the Olympic Games of Beijing (49%), and significantly higher than the efficiency of finishing actions studied by Zukolo et al. (2019), which was 42.6%. Regarding the PPP, the average of the different play types in this study was 1.06 PPP, slightly below Christmann et al. (2018) findings for NBA games (1.2 PPP). Regarding the duration of the play types, the results of the study showed that the quicker play types (TR, IN, and PB, mean duration <6 seconds) produced 1.22 PPP combined with 61.1% of the possessions ending with a successful outcome, while longer-lasting possession play types (ISO, PUP, mean duration >14.5 seconds) produced 0.88 PPP as an average, with 48.2% of the possessions ending successfully. Pick-and-roll possessions had a mean duration of 14.4 seconds, while CUT, which requires more players to cooperate, had a duration of 14 seconds. Prieto-Lage et al. (2022) observed in their study that Pick and Roll was more effective when executed between 9

–

## [1049575288#15] SSRN 4558733
url: https://www.scribd.com/document/1049575288/ssrn-4558733 | bucket: advanced_stats | score: 34.7 | formula_density: 0.45 | master_overlap: 0.564

injury risk. It can also be used as a recruitment tool to build personalized physical profiles on signing targets to assess if they fit the playing style of the interested club. The grouped bar chart in fig 18 features external load measurements extracted from the sample game provided by Metrica.  This study focused primarily on attacking-strategy models, but there is potential for defensive-strategy models built using deep learning algorithms such as a graph convolutional neural network \[34\]. The model would be trained using images to study player positioning and defensive alignments within a formation to find the optimal location for players to position themselves that maximizes defensive efficiency. This can also be used as an exploitation tool by establishing defensive set-ups of each opposition team that aids the formulation of an attacking game plan. It would prove particularly useful during static phases of play such as set-piece situations as teams tend to set up in familiar defensive strategy which creates an opportunity to exploit. VII.

C

ONCLUSION

The study aimed to investigate how machine learning algorithms can be used to create models that produce advanced metrics to facilitate improvement by assessing performance in key areas of football clubs. The dataset

examined included every game of the 2018 season in Europe’s

top five ranked leagues. The data were analyzed using established data science methods i.e, logistic regression, random forest, and extreme gradient boosting. to ensure that the insights extracted were verifiable. The models were evaluated through a combination of performance metrics and data calibration techniques, and XGB was chosen as the most appropriate model for use in the analysis. The results demonstrate that mathematical modeling of football is a powerful tool to complement traditional methods, and can positively impact performance, on-field strategy, and player recruitment. The study also demonstrates the implementation of player performance evaluation variables to extract information on the effectiveness of current players as well as potential rising star-player that will help the team to improve their chances of winning the game. Future work can include

Fig. 18.

External load breakdowns by movement states of home team in sample game 2 of tracking data

Fig. 16.

This allows player 19 to make a higher probability pass to player 23, who squares it across the box to player 24 for a goal

Fig. 17.

EPV model highlighting the high value passes available

This preprint research paper has not been peer reviewed. Electronic copy available at: https://ssrn.com/abstract=4558733

Artificial Neural Network (ANN) to explore its suitability for an efficient model design for fair play. VIII.

R

EFERENCES

\[1\]

K. GRIER and TYLER COWEN, “The Economics of Moneyball,”

The Economics of Moneyball

, 2011\. \[Online\]. Available: https://grantland.com/features/the-economics-moneyball. \[2\]

## [795327897#0] Ensemble Learning and Random Forests Guide
url: https://www.scribd.com/document/795327897/ML-unit-3 | bucket: ml_models | score: 34.0 | formula_density: 0.68 | master_overlap: 0.639

# Ensemble Learning and Random Forests Guide

Unit -3

Ensemble Learning and Random Forests:

Introduction, Voting Classifiers, Bagging and Pasting, Random Forests, Boosting, Stacking.

Support Vector Machine:

Linear SVM Classification, Nonlinear SVM Classification SVM Regression, Naïve Bayes Classifiers. VOTING CLASSIFIERS A Voting Classifier is a machine learning model that trains on an ensemble of numerous models and predicts an output (class) based on their highest probability of chosen class as the output. It simply aggregates the findings of each classifier passed into Voting Classifier and predicts the output class based on the highest majority of voting. The idea is instead of creating separate dedicated models and finding the accuracy for each them, we create a single model which trains by these models and predicts output based on their combined majority of voting for each output class. Voting Classifier supports two types of votings. 1.

Hard Voting:

In hard voting, the predicted output class is a class with the highest majority of votes i.e the class which had the highest probability of being predicted by each of the classifiers. Suppose three classifiers predicted the output class(A, A, B), so here the majority predicted A as output. Hence A will be the final prediction . 2.

Soft Voting

: In soft voting, the output class is the prediction based on the average of probability given to that class. Suppose given some input to three models, the prediction probability for class A =(0.30, 0.47, 0.53) and B =(0.20, 0.32, 0.40). So the average for class A is 0.4333 and B is 0.3067, the winner is clearly class A because it had the highest probability averaged by each classifier. Random Forest Algorithm Random Forest is a popular machine learning algorithm that belongs to the supervised learning technique. It can be used for both Classification and Regression problems in ML. It is based on the concept of

ensemble learning,

which is a process of

combining multiple classifiers to solve a complex  problem and to improve the performance of the model.

As the name suggests,

"Random Forest is a classifier that contains a number of decision trees on various subsets of the given dataset and takes the average to improve the  predictive accuracy of that dataset."

Instead of relying on one decision tree, the random forest takes the prediction from each tree and based on the majority votes of predictions, and it predicts the final output.  The below diagram explains the working of the Random Forest algorithm:

USES OF RANDOM FOREST :

o

It takes less training time as compared to other algorithms.

o

It predicts output with high accuracy, even for the large dataset it runs efficiently.

o

## [601578937#34] Expected Goals in Soccer
url: https://www.scribd.com/document/601578937/Expected-goals-in-soccer | bucket: analytics_coaching_injury | score: 34.0 | formula_density: 0.0 | master_overlap: 0.367

The attacker gains possession by taking the ball from a defender or thegoalkeeper.To extract these features from the ORTEC data, the last 10 events before the goal scoringopportunity are investigated. The ﬁrst from the above events which occurred before the goalscoring opportunity is selected and the corresponding feature is extracted.

Current Score

Another feature which can be extracted from the ORTEC data is the current score line. Thecurrent score line could eventually represent the defensiveness of the oppositional team. Theeﬀect of this feature is best explained by some scenarios. Teams, who are behind, for example, aremore likely to attack which means that more of their players are attacking. This automaticallyresults in fewer players defending their own goal. Which leads to fewer defenders and thus morespace for the opposition. Furthermore, more attackers leads to more passing options and thusmore choices for both attacker and defender to choose from which could aﬀect the quality of goalscoring opportunities.

Degree of Diﬃculty

Even when all the above features are included in the model, the quality of goal scoring opportunitiescan still not be deﬁned properly. Lets take, for example, a cross from open-play where the teamof the attacker is 1-0 behind. Intuitively, the quality of the goal scoring opportunity is not thesame if the ball is above the ground compared to the same situation in which the ball is on theground. Since there is no

z

value of the ball of the moment on which the attacker shoots, thebest we can do is to select the high attribute as encoded by ORTEC. This results in a categoricalvariable where the ball is high or not.Furthermore, the quality of the same goal scoring opportunity depends on with which partof the body the attacker attempts to score. If the attacker, for example, attempts to score withhis head aiming the ball is more diﬃcult than when the attacker attempts to score with his foot.Besides the increase in accuracy, attempting to score with the foot also results in higher powerand thus less time for a goalkeeper to respond to the attempt.Expected Goals in Soccer: Explaining Match Results using Predictive Analytics 25

CHAPTER 4. MODELING

4.1.2 Player Quality Features

## [1061740086#3] Project - 2
url: https://www.scribd.com/document/1061740086/Project-2 | bucket: ml_models | score: 33.7 | formula_density: 0.46 | master_overlap: 0.496

The statistical analysis focused on comparing the prediction accuracy of two machinelearning algorithms: Random Forest (RF) and Extreme Gradient Boosting (XGBoost). Groupstatistics revealed that the mean accuracy for the XGBoost model was significantly higher(85.73%) than that of the Random Forest model (64.69%). The standard deviations wererelatively low for both models, with RF at 2.99 and XGBoost at 2.88, indicating consistentperformance within each group. An independent samples t-test was conducted to assesswhether the observed difference in means was statistically significant. Levene’s Test forEquality of Variances yielded a p-value of 0.762, indicating that the assumption of equalvariances could be upheld. The t-test results showed a highly significant difference betweenthe two models, with a t-value of -16.019 (df = 18) and a p-value less than 0.001. The meandifference in accuracy between the two models was -21.04%, with a standard error of 1.31.The 95% confidence interval for the difference ranged from -23.80% to -18.28%, confirmingthat XGBoost significantly outperformed Random Forest in terms of accuracy. These resultswere further supported by a bar chart showing the mean accuracy of each algorithm. Thechart displayed visibly higher average accuracy for XGBoost compared to RF, with non-overlapping 95% confidence intervals, visually reinforcing the statistical significance of thefindings. The narrow error bars indicated low variability and high consistency in the modeloutputs. Overall, the statistical analysis suggests that XGBoost is a significantly moreaccurate and reliable model than Random Forest for the given dataset and problem context.

RESULT:

Table 1 presents the group statistics comparing the prediction accuracy of the Random Forest(RF) and XGBoost models. The RF model recorded a mean accuracy of 64.6900 with astandard deviation of 2.99004 and a standard error of 0.94566, indicating moderateconsistency in its predictions. In contrast, the XGBoost model achieved a significantly highermean accuracy of 85.7300 with a slightly lower standard deviation of 2.88296 and a standarderror of 0.91159, suggesting more precise and stable performance. Table 2 displays theresults of the independent samples t-test used to assess the statistical significance of thisdifference. Levene’s Test for Equality of Variances showed a p-value of 0.762, confirmingthat equal variances could be assumed. Under this assumption, the t-test yielded a t-value of -16.019 with 18 degrees of freedom and a p-value of less than 0.001, indicating a highlysignificant difference between the models. The mean difference in accuracy was -21.04000,favoring XGBoost, with a standard error of 1.31343 and a 95% confidence interval rangingfrom -23.79677 to -18.28323. Figure 1 illustrates these findings through a bar chart thatvisually compares the mean accuracies of both models. The chart shows that XGBoostoutperforms RF, with visibly higher average accuracy and non-overlapping error barsrepresenting 95% confidence intervals and ±2 standard deviations. The shorter error bars for

## [376696761#1] Beating Bookies with Their Odds
url: https://www.scribd.com/document/376696761/Beating-the-Bookies-With-Their-Own-Numbers-And-How-the-Online-Sports-Betting-Market-is-Rigged | bucket: betting_pricing | score: 33.0 | formula_density: 0.0 | master_overlap: 0.403

(Forrest, Goddard, and Simmons 2005), probability models based on Power scores,Elo ratings and/or Maher-Poisson approaches

(Dixon and Coles 1997; Maher 1982; Vlastakis,Dotsis, and Markellos 2008) and prediction markets

(Spann and Skiera 2009) to arbitragestrategies and odds bias exploitation

(Franck, Verbeek, and Nüesch 2009; Ashiya 2015; A.Constantinou and Fenton 2013; A. C. Constantinou, Fenton, and Neil 2013), to our knowledgethere is no precedent in the scientific literature that they consistently outperform the market andshow sustained profit over years and across football leagues around the world

(Deschamps andGergaud 2012; A. Constantinou and Fenton 2013; Kain and Logan 2014; Spann and Skiera 2009; Vlastakis,

Dotsis,

and Markellos

2009,

2008).

2

www.statista.com

2

Millions of documents at your fingertips, ad-free Subscribe with a free trial

Can a betting strategy outperform the sports betting market? Although bookmakers’ profitablebusiness (along with their modelling advantage and control of odds pricing) seems to suggest theopposite, we aimed to demonstrate that bookmakers can be beaten with their own numbers. Wedeveloped a betting strategy for the football market that exploited the implicit informationcontained in the bookmakers’ aggregate odds

(Kuypers 2000; Cortis 2016; Cortis, Hales, andBezzina 2013) to systematically take advantage of mispriced events. Our betting system differedfrom previous betting strategies in that, instead of trying to build a model to compete withbookmakers’ forecasting expertise, we used their publicly available odds as a proxy of the trueprobability of a game outcome. With these proxies we searched for mispricing opportunities, i.e.,games with odds offered above the estimated fair value (see glossary in Box 1). Our strategy returned sustained profits over years of simulated betting with historical data, and months of paper trading and betting with actual money. These results suggest that the football betting market is inefficient. Bookmakers, however, deploy a special set of practical rules to compensatefor these inefficiencies. A few weeks after we started trading with actual money somebookmakers began to severely limit our accounts, forcing us to stop our betting strategy. Wethus demonstrate that (i) bookmakers can be beaten consistently over months/years of betting  with a single strategy, in both simulated environments and in real-life betting situations and (ii)the online sports betting system is rigged against successful bettors through discriminatory practices.

3

Millions of documents at your fingertips, ad-free Subscribe with a free trial

Methods

“Who wishes

to

fight must

first

count the

cost.”

―

Sun

Tzu

,

The Art

of

War

Betting strategy

## [1092279732#1] sports\_analytics\_masterclass.pdf
url: https://www.scribd.com/document/1092279732/sports-analytics-masterclass-pdf | bucket: betting_pricing | score: 32.9 | formula_density: 5.28 | master_overlap: 0.488

Finding +EV bets is only half the battle. Staking too much leads to catastrophic drawdown, while staking too littleslows growth.

The Kelly Criterion Formula

f\* = (b · p − q) / b

Where:

b

= Net Decimal Odds (Odds − 1),

p

= Model Win Prob,

q

= Loss Prob (1 − p).

Full Kelly vs. Fractional Kelly

In real-world applications, model estimation errors exist. Professional quants use

Quarter Kelly (1/4)

to minimizevolatility while capturing optimal growth.

StrategyMultiplierRecommended Stake ($1,000 Bankroll)Risk ProleFull Kelly

1.00 × f\*$130.00 (13.0%)Aggressive / High Volatility

• • •

Millions of documents at your fingertips, ad-free Subscribe with a free trial

StrategyMultiplierRecommended Stake ($1,000 Bankroll)Risk ProleHalf Kelly

0.50 × f\*$65.00 (6.5%)Moderate Growth

Quarter Kelly

0.25 × f\*

$32.50 (3.25%)Industry Standard / Low Risk

Module 5: Accumulator (Parlay) Master Strategy

Accumulators compound odds, but they also compound risk exponentialy. To keep parlays protable:

The 3-to-4 Leg Rule:

Never exceed 3 or 4 legs. The joint probability drops exponentially:

P\_total = P\_1 × P\_2 × P\_3 × ... × P\_n

A 10-leg parlay with 70% individual win chances leaves you with under 3% joint win chance.

Avoid Correlated Markets:

Do not add dependent outcomes unless using an integrated same-game builderthat accounts for covariance.

Fractional Staking:

Reduce accumulator stakes to

1/8th Kelly (1.0% - 1.5% max of bankroll)

.

Module 6: Automation & Scripts

Below is a production-ready Python script to evaluate bets and calculate Quarter Kelly stakes automatically:

import pandas as pdbets = \[{"match": "Arsenal vs Aston Villa", "pick": "Arsenal Win", "odds": 2.00, "model\_prob": 0.565},{"match": "Real Madrid vs Girona", "pick": "Over 2.5 Goals", "odds": 1.75, "model\_prob": 0.620},{"match": "Bayern vs Dortmund", "pick": "Dortmund Win", "odds": 3.40, "model\_prob": 0.250},\]def calculate\_kelly(df, bankroll=1000, kelly\_fraction=0.25):df\["b"\] = df\["odds"\] \- 1.0df\["p"\] = df\["model\_prob"\]df\["q"\] = 1.0 \- df\["p"\]df\["ev"\] = (df\["p"\] \\* df\["odds"\]) \- 1.0df\["full\_kelly"\] = (df\["b"\] \\* df\["p"\] \- df\["q"\]) / df\["b"\]df\["quarter\_kelly"\] = df\["full\_kelly"\].apply(lambda x: max(0.0, x \\* kelly\_fraction))df\["stake\_dollars"\] = df\["quarter\_kelly"\] \\* bankrollreturn dfprint(calculate\_kelly(pd.DataFrame(bets)))

1\. 2\. 3\.

## [1072784408#0] ML Project Abstract (2)
url: https://www.scribd.com/document/1072784408/ML-Project-Abstract-2 | bucket: ml_models | score: 32.0 | formula_density: 0.0 | master_overlap: 0.487

# ML Project Abstract (2)

PROJECT

TITLE

Player

Performance

Prediction

Using Regression

and

Gradient

Name

SALMAN

AHMED

oEMED

TO

BE

UNIVERSITY)

ON

Boosting

BACHELOR

OF

TECHNOLOGY

in

A.Y.:

2026-27

Name

P

VENKATA HARSHA

VARDHAN

by

LEA

Under

the

Esteemed

guidance

of

AI DS

IV

SAI

LAKSHMI HARITHA

PROFESSOR,

CS IT

UN

gERSITY

roll roll

S LITY

2520089071 2520089070

Koneru

Lakshmaiah

Education

Foundation

Deemed

to

be

University

estd. u/s.

3

of

the

UGC

Act,

1956) Off-Campus:

Bachupally-Gandimaisamma

Road,

Bowrampet,

Hyderabad,

Telangana

500

043\.

Phone

No:

7815926816,

www.klh.edu.in

KLA

oEHEO

TO E

UNIVERSITY

1. Abstract:

\|Koneru

Lakshmaiah

ducation

Foundation

Deemed

to

be

University

estd. u/s.

3

of

the

UGC

Act,

1956)

OffCampus:

Bachupally-Gandimaisamma

Road,

Bowrampet,

Hyderabad, Telangana

500

043\.

Phone

No:

7815926816,

www.klh.edu.in

DEPARTMENT

OF

ARTIFICAL

INTELLIGENCE

DATA

SCIENCE

Name

of

Title:

Player

Performance

Prediction

Using Regression

and

Gradient Boosting

Cricket

has

evolved

into

a

data-rich

sport,

with detailed

ball-by-ball

records

now

available

for

nearly

every

professional

match.

This

project

explores

how

such

granular

event

data can

be

leveraged

to predict

individual

player

performance

using

machine

learning.

The

Indian

Premier

League

IPL),

spanning

2008-2023,

was

chosen

as

the

dataset

domain

due

to

its

consistent

formatting, high

match

volume,

and

rich

contextual

detail

including

venue,

innings

phase,

and

dismissal information

at

the

delivery

level.

The raw

data,

structured

as

one row

per

ball,

was

transformed

through a

feature

engineering

pipeline

nto

a

player-match-level

dataset. Batting

metrics

runs

scored,

strike

rate,

boundary

counts)

and

bowling

metrics

wickets,

economy

rate)

were

aggregated

per

player

per match.

To make

the

dataset

suitable

for

predictive

modeling,

career-to-date

rolling statistics

were

computed

for

each

player,

calculated

exclusively

from

matches

preceding the

one

being

predicted.

This

time-aware

construction

was

essential to

prevent

data

leakage,

ensuring

that

no

feature

relied

on

information unavailable

at actual prediction

time-a

critical

consideration

for

any

sequential,

real-world forecasting

problem.

A

Gradient Boosting

Regressor

was

selected as

the

predictive

model,

given

its

strength

in

handling

structured,

tabular

data

with nonlinear

relationships

and

mixed-scale

features.

The

dataset

was

split

chronologically

rather

than randomly,

training

on

earlier

matches and

evaluating

on

more

recent ones,

to

simulate

a

realistic

forecasting

scenario.

The

baseline

model,

using career-average

runs,

strike

rate,

and match

experience

as

inputs,

achieved

a

Mean

Absolute

Error of

approximately 15.5

runs

and

a

Root

Mean

Squared

Error

of

approximately 20.7

runs,

with

career

average

runs

emerging

as

the

dominant

predictive

feature.

This baseline establishes

a

functional

foundation

for

player

performance

prediction

and

highlights

clear directions

for

improvement,

including

the

incorporation

of

recent-form

indicators,

opponent-specific

statistics,

and venue

effects.

The

project

demonstrates

an

end

to-end

machine

learning

workflow:

data

acquisition,

feature

engineering

with

leakage

prevention,

model

training,

and

perfornmance

evaluation applicable

broadly

to

sports

analytics

and

other

## [857073081#4] IPL Score Prediction with ML Techniques
url: https://www.scribd.com/document/857073081/Ipl-Score-Prediction | bucket: ml_models | score: 32.0 | formula_density: 0.0 | master_overlap: 0.449

The goal of this is to use machine learning techniques to forecast the scores of IPL matches. it gives a prediction model with encouraging outcomes by carefully preprocessing the data, creating features, and choosing the model. The examination showed that a number of important variables, including individual statistics, past data, venue, team performance, and the result of the toss, greatly affect match scores. further improve forecast accuracy, future works could look into adding features like player injuries, match dynamics, and weather in real-time. Advanced machine learning methods like XGB regressor, gradient boosting regressor, extra tree regressor, logistic regression, decision tree, random forest, and linear regression are used. As the model shows how machine learning may be used to forecast IPL match scores, from the all algorithms here used extra tree regressor which gave the best accuracy of 90%.

7\.

FUTURE SCOPE

There are many opportunities for research and development in the broad and exciting field of IPL score prediction using machine learning. One area of interest is improving current models to include more variables and data sources, like team dynamics, player tiredness, and even sentiment analysis from social media sites for fans.  Through the integration of these parameters, models are able to provide more accurate and forecasts, better reflecting the awareness of cricket matches. Additionally, there's a chance to create ensemble models that mix many methods and algorithms to improve the robustness and dependability of predictions. By combining the advantages of several models, ensemble approaches can mitigate the shortcomings of individual models and offer more thorough insights on match results.

8\. REFERENCE

\[1\] S. M, E. R. G, G. P, J. M, K. K and S. sk. V, "A Novel Approach to Predicting IPL Player Value and Score Using XGB Boost and Ridge Regression,"

2023 6th  International Conference on Recent Trends in Advance Computing (ICRTAC)

, Chennai, India, 2023, pp. 343-348, Doi: 10.1109/ICRTAC59277.2023.10480773

\[2\] K. Suresh, B. Vikas, Kanishka and K. Vikas, "Design and Analysis of a Chatbot with IPL First Inning Score Prediction,"

2021 International Conference on Advancements in Electrical,  Electronics, Communication, Computing and Automation (ICAECA)

, Coimbatore, India, 2021, pp. 1-4, Doi: 10.1109/ICAECA52838.2021.9675645.

\[3\] E. Mundhe, I. Jain and S. Shah, "Live Cricket Score Prediction Web Application using Machine Learning,"

2021  International Conference on Smart Generation Computing, Communication and Networking (SMART GENCON)

, Pune, India, 2021, pp. 1-6, Doi: 10.1109/SMARTGENCON51891.2021.9645855.

\[4\]T. Bhalerao, S. Vijayalakshmi and G. J, "A Comparative Analysis On Machine Learning Algorithm for Score Prediction and Proposal of Enhanced Naïve Bayes,"

2022 4th International Conference on Advances in Computing, Communication Control and Networking (ICAC3N)

, Greater Noida, India, 2022, pp.

180

© 2024, IRJEdT Volume: 06 Issue: 05 \| May -2024

618-621, Doi: 10.1109/ICAC3N56670.2022.10074063.

## [719598315#4] Investor Sentiment in Football Betting
url: https://www.scribd.com/document/719598315/1997-Identifying-Investor-Sentiment | bucket: betting_pricing | score: 31.0 | formula_density: 0.0 | master_overlap: 0.381

Requirement 1 simply states that sentiment is in favor of buying orselling so that it could affect the average asset price without a responsefrom informed traders to offset sentiment. Requirement 2 simply guar-antees that the entry of new traders in response to pricing inefficienciesonly produces limited demand from arbitrageurs. Requirements 3 and4 combine to limit the response of informed traders to sentiment. Ifthe asset value is known with certainty after trading or if informedtraders are risk neutral, then the informed traders will buy as manyshares as possible for any price less than the expected asset value. Analtemative version of requirement 4, which would also produce thesame result, is that informed traders are risk neutral but strategic. Afinite set of risk-neutral informed traders who consider the effect oftheir trades on the price will not trade sufficiently to completely offsetthe effect of sentiment in the price.It is important to note that many models of trading fail to satisfy therequirements for sentimental investors to affect the equihbrium price.For example, Glosten and Milgrom (1985) study a market in whichprices are set by competitive and risk-neutral market makers. In theirmodel, the price equals the expected value of the asset conditional onpublic information and the current trade; sentiment cannot distort theexpected trading price. Viewing Glosten and Milgrom's market makersas additional traders, it is clear that sentiment cannot affect prices be-cause requirements 2 and 4 above do not hold. As risk-neutral traders,the market makers in the Glosten and Milgrom model offset any tradingimbalance due to sentiment without affecting the price.' Further, freeentry into the market-making sector is inconsistent with requirement

2,

that there are transactions costs to entering the market. The existenceof a limited number of risk-averse market makers is required for senti-ment to affect equilibrium prices. Thus, for unanticipated sentiment toaffect the path of prices in football betting markets, it would have tobe the case that both bettors and market makers (casinos) face transac-tions costs to enter the market, and that both bettors and casinos arerisk averse, or behave as if they are risk averse. The regulatory hurdlesrequired to start a sports book insure that there is not free entry in thelegal sports book market. As discussed in Section in, casinos (appearto) behave as if they are risk averse, though this behavior may stemfrom factors other than literal risk aversion on the part of the casinos.

B.

Anticipated Sentiment

While unanticipated sentiment alters the path of prices in a wide varietyof situations, we find that more specialized conditions are necessary

5.

In contrast, one implication of the Diamond and Verrecchia (1991) study of disclosureand liquidity is that risk-averse market makers will adjust the price on average to accountfor sentiment.

498 Journal of Business

## [810026486#0] Profit vs. Prediction in Betting Markets
url: https://www.scribd.com/document/810026486/Betting-Markets-2024 | bucket: betting_pricing | score: 31.0 | formula_density: 0.0 | master_overlap: 0.312

# Profit vs. Prediction in Betting Markets

Online Learning in Betting Markets: Proft versus Prediction

Haiqing Zhu

1

Alexander Soen

1 2

Yun Kuen Cheung

1

Lexing Xie

1

Abstract

We examine two types o binary betting markets,

whose primary goal is or proft (such as sports

gambling) or to gain inormation (such as predic-tion markets). We articulate the interplay between

belie and price-setting to analyse both types o markets, and show that the goals o maximisingbookmaker proft and eliciting inormation areundamentally incompatible. A key insight isthat proft hinges on the deviation between (thedistribution o) bettor and true belies, and thatheavier tails in bettor belie distribution implyhigher proft. Our algorithmic contribution isto introduce online learning methods or price-setting. Traditionally bookmakers update theirprices rather inrequently, we present two algo-

rithms that guide price updates upon seeing each

bet, assuming very little o bettor belie distri-butions. The online pricing algorithm achievesstochastic regret o

O

(

√

T

)

against the worst lo-cal maximum, or

O

(

√

T

log

T

)

with high prob-ability against the global maximum under airodds. More broadly, the inherent trade-o be-tween proft and inormation-seeking in binary

betting may inspire new understandings o large-

scale multi-agent behaviour.

1\. Introduction

Betting on uture events is interesting or at least two rea-

sons: to elicit and aggregate belie as done in online predic-

tion markets, or to proft rom correct orecasts as done intraditional betting market. There is a vast (albeit separate)literature about prediction and betting markets. A closerexamination prompts us to ask three questions. Can onedescribe prediction market and traditional betting marketusing a shared mathematical model? Given the many em-

1

School o Computing, The Australian National University,Canberra, Australia

2

RIKEN Center or Advanced IntelligenceProject, Tokyo, Japan. Correspondence to:

<

{

haiqing.zhu,

alexander.soen, yunkuen.cheung, lexing.xie

}

@anu.edu.au

>

.

Proceedings o the

41

st

International Conerence on Machine

Learning

, Vienna, Austria. PMLR 235, 2024\. Copyright 2024 by

the author(s).

pirical studies on bettor and bookmaker strategies in betting

markets, what is a theoretical model or setting the book?Also, can prediction-market-style online algorithms help

proft-oriented bookmakers?

Related work.

Prediction markets (Wolers & Zitzewitz,

2006) have had great algorithmic success as inormation ag-gregators. Early development ocused on how market maker

used

proper scoring rule

to reward orecasters and encour-

age honest predictions (Brier, 1950; Good, 1952; McCarthy,1956; Savage, 1971; Gneiting & Ratery, 2007). A landmark result is the automated market maker (Hanson, 2007) using

the

logarithmic market scoring rule

(LMSR). The inherent

connection o LMSR to online optimisation led to various

generalisations o LMSR in algorithms and market struc-

tures (Chen & Pennock , 2007; Chen et al., 2008; Agrawal

## [640749253#6] Predicting Soccer Game Outcomes
url: https://www.scribd.com/document/640749253/Untitled | bucket: ml_models | score: 30.7 | formula_density: 0.5 | master_overlap: 0.545

The technique recursively separates observations into branches in order to construct a tree to achieve the highest possible prediction accuracy. In recursive separation, the technique may use different mathematical splitting criteria such as Information Gain, GINI index, or Chi-square statistics. We choose to use classification and regression trees (CART) which were initially developed by Breiman, Friedman, Olshen, and Stone \[29\]. This specific decision tree algorithm is capable of modeling both classification and regression-type problems and also performs well even with missing values.

Ensemble Methods

We used two ensemble methods, Gradient Boosting Trees \[30\] and Random Forest \[29\]. Both of these methods rely on a decision trees algorithm, CART in their standard setups. They handle missing data internally and automatically learn the best imputation value for missing values based on training loss. They also almost consistently outperform decision trees. While Gradient Boosted Trees uses very shallow regression trees and boosting to create ensemble, Random Forest creates a number of decision trees where each tree model is learned on different records and different columns recursively.

3.4. Evaluation criteria

A common way of evaluation is to split the data into two subsets for training, and testing (sometimes a third subset may be used as in the case of Neural Networks or Genetic Algorithms). Typically two-thirds of the dataset is used for model building and one third is left for testing. However such single splits often yield results that are prone to sampling bias regardless of the sampling technique. In order to minimize the bias many data scientists opt for cross-validation. In k-fold cross-validation, the dataset is split into k randomly split and mutually exclusive subsets of roughly the same size. Each model is trained and tested k times. Each time all (k-1) folds are used for learning and the last fold is used for testing. The cross-validation estimate of the accuracy is calculated by taking the average of the k individual accuracy measures. This usually increases total running times however the result is often less prone to overfitting and randomness. The overall accuracy (CV) of the cross-validation is calculated by taking the average accuracies of each fold (





)

as in (1):



1

∑ 

=1

(1)

As cross-validation accuracy is influenced by the randomness in assigning records to folds, a common

practice is to stratify the folds so that the folds don’t

suffer from class imbalance problem. In our study, we set

k

## [1098601551#18] ()HierarchicalBayesian.pdf
url: https://www.scribd.com/document/1098601551/HierarchicalBayesian-pdf | bucket: advanced_stats | score: 30.3 | formula_density: 1.56 | master_overlap: 0.557

(a)(b) Pearson correlation matrices of the working memory test scores and the strength parameters

α

and decay parameters

λ

of the HCRP model, respectively. Correlations that met the significancecriterion of

p < .

05 are marked with black boxes. (c)(d) Scatter plots of the correlations that thatmet the significance criterion of

p < .

05\. Bands represent the 95% CI.

2.3 Correlation of the sequence model hyperparameters and

409

working memory test scores

410

α

and

λ

capture how

sequence

memory is used. We conducted an exploratory analysis

411

(Figure 5a and b) in order to relate the values of the HCRP hyperparameters that were

412

inferred on the sequence learning task to participants’ performance on independent

413

memory tests. Three tests were conducted prior to the sequence learning experiment:

414

the digit span test to measure verbal working memory (WM); the Corsi blocks test to

415

measure visuo-spatial WM; and the counting span test to measure complex WM. The

416

former two, ’simple’ WM tasks require the storage of items, while the latter complex

417

WM task requires storage

and

processing at the same time.

418

We found that the complex WM score was negatively correlated with

α

3

(

r

=

−

.

50,

419

p

=

.

01) such that higher complex WM was related to more reliance on longer contexts

420

for prediction (Figure 5c). The spatial WM score was related to

λ

3

(

r

=

−

.

47,

p

=

.

02),

421

reflecting that a higher spatial WM capacity allowed for better retention of previous

422

responses in longer contexts (Figure 5d). Verbal WM was not related to any of the

423

hyperparameters (all

p

s

\> .

05), probably due to the fact that the sequence learning task

424

itself was in the visuo-spatial and not the verbal domain.

425

2.4 Trial-by-trial prediction of response times

426

Using the fitted HCRP parameter values HCRP for each participant and session or

427

epoch, we generated predicted RTs and evaluated the goodness of fit of our model by

428

computing the coefficient of determination (

r

2

) between the predicted and measured

429

RTs on held-out test segments. Figure 6a and b show how the predictions from the

430

internal sequence model, as well as other, low-level effects jointly determine the

431

predicted RTs on the first and the seventh training sessions of an example participant,

432

respectively. In the first session (Figure 6a, Top), the predicted RTs (red line) were only

433

determined by a slight effect of spatial distance between subsequent events and errors

434

(pale green and purple bars). The internal sequence model was insufficiently mature to

435

## [108665754#27] EMG Methods For Evaluating Muscle and Nerve Function
url: https://www.scribd.com/document/108665754/EMG-Methods-for-Evaluating-Muscle-and-Nerve-Function | bucket: advanced_stats | score: 30.0 | formula_density: 0.0 | master_overlap: 0.552

Fig. 3. Theoretical EMG signal from action potentials propagated along muscle fibers. The action potentials propagated along muscle fibers are attenuated according to the distance between the muscle fibers and the surface electrodes and are superimposed in surface EMG (Nishihara et al., 2003). Fig. 4. Example of raw EMG signals detected by multichannel surface array electrodes. The propagations are estimated by detecting the continuous time shifts across several channels (rectangular boxes).

Location of Electrodes in Surface EMG

21

2.3 Cross-correlation method to estimate the propagation of action potentials

The cross-correlation method has been widely applied to estimate action potential propagation by multichannel surface EMGs using automated computer programs (Yaar & Niles, 1991). The correlation coefficient (

R



) used to calculate the time shift is calculated from the reference EMG (

X

) and comparison EMG (

Y

) using the following equation (1):

,0,220

()()()()

NN ijijiNN ijiji

XXYY RXXYY

      



    

    

 

(1) where

R



is a normalized value ranging from

−

1 to +1. The peak value of

R



displaced from time 0 is the time shift reflecting the conduction time between the two EMG signals (Fig. 5). A time shift could be assumed to occur according to the muscle fiber conduction. If the surface electrodes were attached in the proper direction, the peak value of

R



would be close to 1, which is relatively high. Fig. 5. Sample records of raw EMG signals (a) and the time shift estimated by the cross-correlation method (b). The time shift estimated using the cross-correlation method by calculating the time between zero and the peak of the cross-correlogram of an EMG signal (Nishihara et al., 2003).

2.4 Peak averaging method to estimate the propagation of action potentials

The propagation pattern from a raw surface EMG signal can be observed by detecting the peaks in a surface EMG and averaging them using computer programs (Nishihara et al., 2003; Isho et al., 2011).

EMG Methods for Evaluating Muscle and Nerve Function

22

## [480840567#7] Football Match Results Modeling and Betting Insights
url: https://www.scribd.com/document/480840567/MLITT-THESIS-pdf | bucket: betting_pricing | score: 30.0 | formula_density: 0.0 | master_overlap: 0.574

a particular opponent is of great importance. It is possible that some teams may struggle against a particular opponent. Football experts often analyse past encounters between opponents in an effort to predict match outcomes. These factors should be incorporated into a model of football outcomes. There have been two distinct approaches used in the modelling of match results: the direct and indirect methods. The direct method uses ordinal regression models such as the probit and logit, to predict the ordered response outcome, win/draw/loss. The indirect method examines the exact scores of games. It models the distributions of goals scored by each team, either independently or dependently. It assigns probabilities to particular scores and inferences are made to the most likely outcome. Moroney (1956) and Reep et al., (1971) were among the first to model the outcomes of football games. They used an indirect method of modelling match results using the negative binomial and Poisson distributions to model the number of goals scored in matches. If the model predicts home team

i

to score 1 goal and away team

j

to score 1 goal with greatest probability, the model predicts a draw indirectly. However, their analysis failed to account for varying team abilities and recent form. Maher (1982) incorporated team specific form using strength indicators to model the outcomes of individual matches. He created a model in which the home and away goals scored follow independent Poisson distributions; their means reflected the attacking and defensive strengths of the two teams. The mean of the Poisson varied according to the quality of each team. Unfortunately, there was a problem of interdependence since the goal scoring/conceding distributions of each team follow independent distributions. Interdependence refers to the number of goals scored by the home team being dependent on the number of goals that the away team scores. There is a correlation between the home and away team scores. The match is akin to 2 separate games in opposite ends of the pitch, but to the teams concerned, the result is all that is important.

11

Maher (1982) compared observed and expected frequencies of goals scored and stated that the independent Poisson model gave a reasonably accurate description of football scores. However, he concluded that a Bivariate Poisson model with correlation of about 0.2 would give an improved description. One drawback to the model discussed is that, although team strength is allowed to vary for each team, it is held constant throughout a particular season. It is not allowed to vary over time and it is unlikely that team strength would remain constant throughout a season. As discussed, a team

’

## [346927681#5] EPL Match Outcome Prediction Insights
url: https://www.scribd.com/document/346927681/TimmarajuPalnitkarKhanna-GameON-PredictionOfEPLMatchOutcomes | bucket: advanced_stats | score: 29.6 | formula_density: 1.07 | master_overlap: 0.451

Table 3: Precision and Recall with RBF-SVM (TGKPP and k=7)Home win Away win Drawn gamePrecision 71.43 50.00 54.10Recall 86.21 66.67 23.08Table 4: Confusion Matrix (TGKPP and k=7)Predicted Home wins Predicted Home losses Predicted drawsActual Home wins 25 3 1Actual Home losses 3 6 0Actual draws 7 3 3In \[1\], the authors propose a metric which is computed as the geometric mean of the predictedprobabilites of actual outcomes, they call it “PLS” (Pseudo-likelihood Statistic). They obtain a PLSof 0.357 for EPL. In \[3\], the best value of PLS obtained is 0.36007. In comparison, our average PLSvalue is 0.4015, with a maximum of 0.4613 with k=4 using MLR and TGKPP. In \[4\], the authorsreport their results in the form of a confusion matrix. But they do not predict drawn games at all.Our method offer superior performance than \[4\] too. We also considerably outdo the accuracy of theprobabilistic model in \[5\], which reaches an accuracy of 52.1% for 2011-12 and 48.15% 2012-11.In comparison to our best accuracy of 66.67%, the accuracy of expert pundits like Mark Lawrensonof BBC is 52.6% \[6\]. Also, we outperformed the accuracy of betting markets which averaged 55.3%last season \[6\], suggesting possible avenues for making money!The results we obtained, while interesting and signiﬁcant in their own right, also offered interestinginsightsintothematchdataweanalysed. Thoughourresultsusingapproach3werenotencouraging,we found a striking trend. Since we have two models, we are faced with a choice: If A & B are theteams competing, should we use

θ

A

or

θ

B

for prediction? Or should we always use the home team’sparameters? We observed that using

θ

away

for prediction always does better as compared to using

θ

home

. In hindsight, we may be tempted to interpret that using

θ

away

does better because there ismore variability in an away teams performance, and so that gives us more information. But

a priori

,we might as well have thought that home performances are more consistent and so a better predictorwould use

θ

home

.

5 References

\[1\] Rue, Havard, and Oyvind Salvesen, “Prediction and retrospective analysis of soccer matches in a league”Journal of the Royal Statistical Society: Series D (The Statistician) 49.3 (2000): 399-418.\[2\] Joseph, A., Norman E. Fenton, & Martin Neil, “Predicting football results using Bayesian nets and othermachine learning techniques.”

Knowledge-Based Systems

## [792237452#7] Football Match Prediction with ML
url: https://www.scribd.com/document/792237452/Comparison-of-Football-Results-Using-Machine-Learning-Algorithms | bucket: ml_models | score: 29.1 | formula_density: 6.76 | master_overlap: 0.527

Similarly, past goal difference alone is unreliable but if combines with another metric like past form, it can give pretty accurate results.

Authorized licensed use limited to: VIT University- Chennai Campus. Downloaded on October 11,2024 at 05:34:51 UTC from IEEE Xplore. Restrictions apply.

5

3.4 Difference in Points and League Position

The third feature that was considered is the difference in points and league position between the two sides heading into the game. This saw calculation of three four values. Home team points, away team points, difference in form points and difference in league position. This almost gives away the favourite heading into the game. The steps taken to determine the difference in points were as follows: a)

A dictionary with every team as key was created.  b)

Wins were substituted with 3 points, draw with 1 and loss with 0. c)

Following the conversion, the points for each team was calculated cumulatively and stored as the value in the dictionary. d)

This was done for very season of the team. e)

Points summed up gave the overall points for  both the sides and their difference was used. f)

Difference in every year‟s league position was

also calculated. Pseudo Code: Input : Dataset of the following season (playing\_stat) Output : Difference in points (DiffPts) Procedure to find out difference in points:

matchres = get\_matchres(playing\_stat) - to calculate results

cum\_pts = get\_cuml\_points(matchres)

–

to calculate cumulative points

HTP = \[\]

ATP = \[\]

j = 0

while i<380

ht = playing\_stat\[i\].HomeTeam

at = playing\_stat\[i\].AwayTeam

HTP.append(cum\_pts\[ht\]\[j\])

ATP.append(cum\_pts\[at\]\[j\])

if ((i + 1)% 10) == 0:

j = j + 1

playing\_stat\['HTP'\] = HTP

playing\_stat\['ATP'\] = ATP

end loop

playing\_stat\['DiffPts'\] = playing\_stat\['HTP'\] \-  playing\_stat\['ATP'\] Conclusions from the chosen feature : 1.

Comparing the two sides difference in points and League positions can give a fair estimate of

how their respective season‟s have panned out

and what to expect from the game. 2.

Though it can clearly point out one favorite from the match, confusions do arise when the difference is very negligible. Thus other factors need to be considered along with this for a better  prediction.

3.5 Prediction Engine

## [831818697#32] Football Analytics: Current Trends
url: https://www.scribd.com/document/831818697/Football-Analytics-Now-and-Beyond | bucket: analytics_coaching_injury | score: 29.0 | formula_density: 0.0 | master_overlap: 0.561

How can the expected-goals model be learned from the data?

FOOTBALL ANALYTICS: NOW AND BEYOND

A DEEP DIVE INTO THE CURRENT STATE OF ADVANCED DATA ANALYTICS

CHAPTER 3

41

following a dribble past the keeper, headed shots assisted by crosses, headed shots not assisted by crosses, non-headed shots assisted by crosses, and non-headed shots not assisted by crosses. In contrast, Ijtsma (2015) considers ten diﬀerent shot types: open-play shots, open-play headers, penalties, shots from direct free kicks, shots following an indirect free kick, shots arising from a corner, shots arising from a throw-in, shots following a rebound from a save, shots following a rebound from the woodwork, and shots during counters.Deﬁning features about the shot that are indicative of its quality is the key step in building an expected-goals model. Moreover, this step is where domain-knowledge about football comes into play. One category of features captures characteristics of the shot itself such as the location on the ﬁeld, the distance to the goal, and the shot angle. Another category of features is based on considering the actions that preceded the shot. One such feature is whether the previous action was a completed dribble. By deﬁnition, this entails removing the on-the-ball defender from the play, which should make the shot easier. Similarly, whether the previous action was a through-ball also increases the quality of the shot. A huge number of features have been considered; both Caley’s and Ijtsma’s blogposts provide detailed descriptions of possible features.

Ultimately, an expected-goals model needs to assign a real-valued number between zero and one to each goal scoring opportunity. Typically, this is done by applying a data-driven machine learning technique to a large historical data set of goal scoring opportunities that contains the observed features for each one, as well as the true result (i.e., goal or no goal). In a nutshell, machine learning techniques analyze historical data in order to learn the predictive relationship between different observed values for the features and the observed outcome of the goal-scoring opportunity. From a technical perspective, any model that returns a probability is suitable, but typically either a logistic regression model or a gradient boosted tree model is used in practice. The key difference between a logistic regression model and a gradient boosted tree model is that the latter model can represent more fine-grained differences between goal scoring opportunities (Decroos, 2019). The positive examples are the shots that resulted in a goal and the negative examples are those that were missed (e.g., off target, blocked, saved).

FOOTBALL ANALYTICS: NOW AND BEYOND

A DEEP DIVE INTO THE CURRENT STATE OF ADVANCED DATA ANALYTICS

CHAPTER 3

42

## [796755667#2] Bivariate Copula Models in Actuarial Science
url: https://www.scribd.com/document/796755667/Copulas-Exercises | bucket: advanced_stats | score: 29.0 | formula_density: 1.33 | master_overlap: 0.446

α

, o 0.5. It was also determined that the probability o making a loss smaller than 1 million in the next calendar year in each o the three lines o businessis 95%, 90% and 85%, respectively.Page 2 o 4

i) Calculate the joint probability that each o the three lines o business have losses smaller than 1

\[??\]

million over the next calendar year.ii) Calculate the joint probability that each o the three lines o business have losses higher than 1

\[??\]

million over the next calendar year,

assuming now

that each o the markets were

independent

.Compare the result with the pervious case.

8.

Let

X

and

Y

be the losses on two lines o business, per year, in a given monetary unit. It is known romexperience that the joint distribution o the losses in these two lines o business can be described by theollowing copula:

C

α

(

u

,

v

)

=

u

+

v

−

1

+

(1

−

u

)(1

−

v

)

e

−

2ln(1

−

u

)ln(1

−

v

)

, 0

<

u

,

v

<

1(a) Show that this copula has no upper nor lower asymptotic dependence.

\[??\]

(b) Consider now that

X

is exponentially distributed with mean 5 and

Y

is Weibull distributed with

θ

=

5

\[??\]

and

τ

=

2\. What is the joint probability that the losses in each line o business do not exceed 10?

9.

Let the random variables (

X

,

Y

) have joint probability density unction given by:

f

X

,

Y

(

x

,

y

)

=

4

e

−

2(

x

+

y

)

,

x

>

0,

y

>

0.(a) Derive the marginal probability density unctions o

X

and

Y

, and hence determine (giving reasons)

\[??\]

whether or not the two random variables are independent.(b) Derive the joint cumulative distribution unction

F

X

,

Y

(

x

,

y

) and express it by means o a copula.

\[??\]

(c) Is the copula linking

X

and

Y

Archimedean? Justiy.

\[??\]

10.

Let

X

and

Y

represent the losses, in a certain monetary unit, in two lines o business o a given company.Thecompanymodels, aterestimationusinghistoricaldata, thejointcumulativedistributiono

X

and

Y

as

G

(

x

,

y

)

=

e

−



4

x

2

+

9

y

2

,

x

>

0,

y

>

0.(a) Obtain the marginal distributions o

X

and

Y

and explain, justiying, whether the distributions o

X

\[??\]

and

Y

are extreme value distributions.(b) Show that the copula linking

X

and

Y

is given by

C

(

u

1

,

u

2

)

=

exp\[

−

((

−

ln

u

1

)

α

+

(

−

## [900689279#12] Order Imbalance and Stock Returns Analysis
url: https://www.scribd.com/document/900689279/Bachelor-Majorin-Justus-2022 | bucket: quant_trading | score: 28.5 | formula_density: 0.98 | master_overlap: 0.567

denotes the unconditional relation. Also, both the unconditional and unconditional regressions are run separately for different size terciles, such that



,,

 

,=



,−,





 



 

,,

(5)

12

and



,,

 

,=



,−,





 



 

,,

,(6)

where, in addition to the definitions above, subscript

∈1,2,3}

refers to the size tercile (1 = smallest, 3 = largest) of the company calculated from its market capitalization at the end of the previous month. The market capitalizations are from Refinitiv Datastream.

4

Order imbalance and stock returns

In this section, I examine whether order imbalance affects the cross-section of daily stock returns in the Finnish stock market. First in Section4.1, I analyze the results based on regressions without controlling for size. Second, in Section4.2, I expand the analysis to subgroups of different size terciles. Third, Section4.3 provides robustness to my results by analyzing regressions with different levels of order imbalances. Finally, Section 4.4analyzes results from regressions in which order imbalance is calculated from imbalance reports published at the closing auction at the end of each day.

4.1

Regression results

In Table4, the results from the conditional and unconditional regressions are reported. Column 2 shows the conditional regression results (Equation 3), and column 3 shows the unconditional regression results (Equation4). In both columns, lags up to the fifth lag are included. In column 2 of Table 4, the current order imbalance exhibits a significant positive relation with contemporaneous returns, which is consistent with previous empirical findings discussed in Section2.2.Moreover, the conditional lagged order imbalances exhibit a negative relation with current returns, in line with previous empirical results. These results could be explained by autocorrelation in order imbalances caused by splitting trades (Kyle (1984)) or

Stoll’s (1978) model related to the market maker’s inventory

. The results imply that order imbalance causes a temporary contemporaneous price pressure, which then reverses during the following days. The reversal effect is most pronounced in the first lag and diminishes with lags up to the fifth lag. Previous theories indicate that unconditional lagged order imbalances should exhibit a positive relation with current stock returns, which is due to autocorrelation in order imbalances causing continuing price pressures (Chordia and Subrahmanyam (2004)). Even though I find the effects not statistically significant, the coefficients in my regressions results (column 3 of Table4) for the first and second lags are positive. In

13

## [1091193039#5] Conference Paper Examples 2
url: https://www.scribd.com/document/1091193039/Conference-Paper-Examples-2 | bucket: ml_models | score: 28.1 | formula_density: 0.71 | master_overlap: 0.649

Number of audience is other variables that effects to match results. Number of audience is generally makes positive effect on home team. So these variables were added to dataset as number of audience. Other variables are match history, league season week, home, away, and stadium. Finally, scores of the following five independent variables are normalized: EMA8, Power, PointDiff, Home-Away and Aud.

5.

Findings

R programming language and the following packages were used to estimate the models: caTools, ISLR, MASS, Car, and e1071\. Subset selection is applied in order to determine the importance of the variables and to obtain the variables that can explain the model in the most appropriate way. Afterwards, models were established using different classification methods with appropriate variables. These Methods: LDA, QDA, KNN, Logistic Regression (LR), Decision Tree, Bagging, Support Vector Machine (SVM). Moreover, ensemble model was created. The 10 models obtained by 7 different machine learning methods were compared. The most predicted result for each observation by 10 models was considered as an ensemble model estimation result. A section of ensemble model predictions is shown below.

Table 1

.

Dataset of Ensemble Model LR\_A LR\_3 LDA\_A LDA\_3 QDA KNN\_10 SVM\_pr SVM\_r Tree\_5 Bagging A D H Max Prediction of Ensemble A A A A A A A A A A 10 0 0 10 A H H H H H H H H H D 0 1 9 9 H H H H H H H H H H H 0 0 10 10 H D D A A A H A H H A 5 2 3 5 A A A A A A H A A A A 9 0 1 9 A

Millions of documents at your fingertips, ad-free Subscribe with a free trial

Table 2.

Test set performance of the ensemble model: Confusion matrix

The success rate of our ensemble model in the test set =(41 +0 +75) / 187 =62.03% Models were created with 7 different machine learning methods. Models provide different prediction results. Different prediction success rates are obtained. The draw success in the models is very low. The reason for this is that it is very difficult to predict the draw. For match prediction, ensemble model has the best success rate with 62.03%. LDA predicts with a 61% prediction accuracy. There is a SVM model with a success rate of 59.4% following LDA.

Table 3.

Comparison of ML methods table-1 Method LR LDA QDA KNN SVM  TREE-BASED

BAGGİNG

ENSEMBLE General End of  The Match Prediction 57.8% 61.0% 57.8% 44.9% 59.4% 58.8% 50.3% 62.03%

## [108665754#7] EMG Methods For Evaluating Muscle and Nerve Function
url: https://www.scribd.com/document/108665754/EMG-Methods-for-Evaluating-Muscle-and-Nerve-Function | bucket: advanced_stats | score: 28.0 | formula_density: 0.0 | master_overlap: 0.393

), in children with Class II malocclusion who received Twin-Block appliances. Power spectral density (PSD) methods were used to evaluate changes in muscle activity following 6 months of treatment. Finally, Fiorucci discusses new measurement techniques for surface EMG signals of resting eye position in the ophthalmological field. The author reviews the importance of signal detection during rest, and challenges inherent in filtering noise from the signal without removing the signal of interest. The authors describe a new type of measurement equipment and various precautions taken during signal processing. The authors conclude with import discussions about the potential of SEMG to be used as a tool to evaluate the effects of the graduation of eyeglasses and contact lenses on the eye muscles. The study provides an interesting conclusion to this first volume and provides a bridge to the second volume on clinical applications of electromyography.

Mark Schwartz, Director

Learn From the Best Program Biofeedback Foundation of Europe

Part 1

Principles & Methods

1

A Critical Review and Proposed Improvement in the Assessment of Muscle Interactions Using Surface EMG

James W. Fee, Jr. and Freeman Miller

Alfred I. DuPont Hospital for Children USA

1\. Introduction

The purpose of this chapter is to propose a mathematical relationship between EMG excitation recorded from muscles in opposition to, or in coordination with each other. The concept of correlating co-activation between muscles with EMG parameters is not new. Cowan et al. (1998) investigated the use of the Pearson Product-Moment correlation coefficient to quantify muscle co-activation using electromyography. They concluded that this method shows promise for describing side differences in diplegics and for assessing the effects of physical therapy and other interventions. Careful reading of this work shows that only "select" intervals of the EMG data were compared. These intervals were selected on the basis of "burst activity" of one muscle. This selection is done by hand and for large quantities of data, typical of a gait laboratory, would be labor intensive. In our laboratory the authors have found the Pearson Product-Moment unable to distinguish between two noisy signals from inactive muscles and two that are fully active. Using insights from the literature review, presented below, this chapter will propose an alternative, continuous function for describing muscle interaction over any and all portions of a gait cycle.

2\. Background

## [734800879#0] Analyzing Shot Decisions in Football
url: https://www.scribd.com/document/734800879/2019-Statsbomb-conference | bucket: analytics_coaching_injury | score: 28.0 | formula_density: 0.0 | master_overlap: 0.206

# Analyzing Shot Decisions in Football

Improving decision making for shots

Benjamin Larrousse benj.larrousse@gmail.com

Abstract

Theideabehindthispaperistoanalyzedecisionmakingregardingshotsinfootballgames.As

Statsbomb

releasednewdataregardingshots,itisnowpossibletoknowindetailsconditionsinwhichshotsaretaken.Fornow,thisphotoofshotsisnotusedinmanyapplicationsdespiteitsgreatpotential.Inthefollowingwewilluseitinordertounderstandifshootingwasthebestoption,consideringallplayersposition.Quantifyingthiscanhavearangeofapplications,frommacroanalysisofshotstomorespecificplayerbyplayerintuition.Wewillgivesomeapplicationshere,after modeling “better options” regarding shots.

1.Introduction

Datausageinsportshasbeenpopularizedbythebook(andthemovie)“

Moneyball:TheArt

ofWinninganUnfairGame

”\[Ref1\]byMichaelLewis(2003),whichtalksabouthowBillyBeaneused

statisticsinBaseballtofindanewwayofevaluatingplayers,leadingtobetterdecisionsregardingthedraft.ItisnowfindingitswayinFootball(soccer),withclubsmoreandmoreeagertofindwinning edge through statistical analysis \[Ref 6\]. AttheheartofthedatarevolutioninFootballliesastatisticcalled

ExpectedGoals

\[Ref2\].It’sameasureofthequalityofchancescreatedandconcededinafootballgame.Morespecifically,it’stheprobabilityo[fscoringbasedonseveralcha](http://mailto:benj.larrousse@gmail.com/)racteristicsofashot.It’sbasedonhistoricalshots,andsomefactorstakenintoaccountare:distancefromgoal,angleoftheshot,bodypart,typeof assist, etc. See Figure 1 for an illustration of the concept. 1

Fig. 1. Illustration of

Expected goals

(

xG

). Source: https://statsbomb.com/2016/04/explaining-and-training-shot-quality/

This metric, despite its usefulness, has some limitations:

1

●

it’s not taking into account defensive pressure which we know influence shot quality a lot,

●

it does not consider the goalkeeper’s position. Thisiswhyin2018

Statsbomb

releasednewdata:

freezeframe

.Thisdataincludespositionofeveryplayer around the ball for every shot taken, goalkeeper included. See an example in Fig 2.

1

For a full description, see: https://statsbomb.com/2018/05/statsbomb-data-launch-beyond-naive-xg/

2

Fig 2: Data visualization of a freeze frame object (from

Statsbomb

data).

Thisallowstoanalyzeshotsinamoreaccurateway,andinparticularitgivesusanenhancedexpectedgoalsmodel.ItwillhelpforanumberofusecasesinFootball,likeanalyzingdefensiveorganisation or goalkeepers evaluation. Whateverthegoal(scouting,teamanalysis,playeranalysis,etc.),attheendtheknowledgeacquiredfromthedatawillserveonepurpose:makingsmarterdecisions.Itcouldbefindingundervaluedplayers to buy, setting up tactics for the next game, or improving the general level of each player. Asfreezeframeisrelativelynew,thereisstillverylittleuseofit.Onerelatedpaperis“

Beyondexpectedgoals

”\[Ref3\].Thegeneralideaofthepaperistogobeyondshotsandevaluate

theprobabilitythataplayerwithouttheballwillscore,evenincaseswheretheballneverreacheshim.Authorscreateamodelthatgivesthisprobability,basedonlyontheinstantaneousgamestate.Thedatausedistrackingdata,whichgivesthemtheopportunitytohavevelocityandaccelerationof players.Aninformationthatwedon’thavewiththefreezeframe.Their

opportunity

modelhasmanyapplications:post-matchanalysis,player-specificopportunitymaptoidentifywhereplayersarethemost dangerous, or scouting. 3

TheaimofthispaperistoexplorehowwecanmakesmarterdecisionsinFootball,specificallyregardingonekeyevent:shots.The

freezeframe

dataallowsustoanalyseindetailthecontextinwhichshotsaretaken.Wenowknowwhereplayerswerewhentheshotwastaken,thusit’spossibletoexploreotheroptionsratherthanshooting.Wasthereabetteroption?Wewilldefinebelowwhatwemeanby“better”andhowwecanmeasureit.Whenaframeworkisfixedfortheanalysis,itwillhavearangeofapplications:itwillbepossibletoanalyzebroadlyhowoftenshootingwastherightdecision.Itcouldalsobeappliedtomakingplayersbetterregardingshots,orforscouting. Applications will be discussed in Section Results and applications.

2.Data

Forthisanalysisweusefootballgamedataprovidedby

Statsbomb

specificallyfortheResearchcompetitionoftheirfirstconferenceonInnovationinFootball.GamesarefromtheFrench

2

Ligue1,2017-2018and2018-2019seasons.It’s760matches,2588566events,19328shots,and19070 freeze frames. Eachgameisajsonfilecontainingmatchevents.Eventshavealotofcharacteristics:ID,period,type,team,player,location,etc.Foracompletedescription,see:https://github.com/statsbomb/open-data.Asthedataisnormalized,preprocessingisnotahugeproblemhere.Dataisprocessedwith

Python

andstoredinaPandasdataframe.Thiswaywecaneasilyfiltershoteventsanditscharacteristics(location,endlocation,outcome,type,technique,expected goal value, freeze frame, etc.). Freezeframescontainlocation,name,andpositionofeveryplayeraroundtheballwhenashotistaken(Fig.2).Itisusedby

Statsbomb

tomodelxG,thuscreatingamodelwithmoreinformation taken into account. It will be the central data of our analysis.

3.Methodology

Asexplainedbefore,wewanttofindifaplayerhadotheroptions(betterones)ratherthantakingashot.Bybetter,wemeanmakingapasstoateammatewithahigherprobabilityofscoring,ahigherxGvalue.Itcanbemeasuredbycalculatingtheexpectedgoalofashotfromthisparticularteammate. Tor this, we need to be able to do two things:

●

Calculate if a pass is possible from the shooter to a teammate,

●

Forteammateswithapossiblepass,calculatethexGafterthispass,iftheplayertakesashotfromhislocation.Ofcourse,it'snotmandatorythatthisparticularplayerwillshotdirectly,

2

https://statsbomb.com/conference/

4

orshotatall.Maybehewilldribble,passtheballtosomeoneelse,orloseit.Buttostartsimple, we can assume options are evaluated based on a shot from the teammate's location. Itisthetwomainchallengesthatwehavetoface.Inthefollowingsections,wegivemoredetailsabout how we tackle them.

3.1 Expected goal calculation

Inordertobeabletocomparetheactualshotwithanhypotheticalshotfromateammate,weneedtoapproximatethexGvalueforeachteammate,dependingonhislocation.Thethingis,at

Statsbomb

,thefreezeframeinformationistakenintoaccountforthecalculationofxGasitgivesamoreprecisemodel.Andofcourse,wedon’thavethefreezeframeforanhypotheticalshot,soit’snot possible to calculate an xG value in the same way. Nevertheless,it’spossibletoapproximateanxGvaluebasedonlocation,bythemeanorthemedianfromsimilarshots.Wechoosetocutthefieldintozonesandtocalculatethemeanandmedianineachzone.Weonlyhavetwoseasonsdatasoitcouldbemoreprecise(astheamountofdataisrelatively small) but it’s a good starting point. Thesizeofzoneswechooseis5by5.Fromthedatawehave,it’sagoodtradeoffbetweensufficientnumberofshotsineachzoneandsmallenoughzones.YoucanseethedistributioninFig.3.Smaller

3

zones could lead to better precision if we have (much) more data.

Fig. 3: xG value approximation based on statsbomb xG, cut by zones.

3

Note that we’re only looking at zones in which shots are generally taken

5

Itshouldbenotedthatwe’reonlyusingshotsfromopenplay(thusremovingpenaltiesandfree-kicks). Inthefollowingwechoosetousethemedianandnotthemean.They’renotsofarawayfromeachothersoitdoesnotmakeahugedifference,butasmedianismostrobusttooutlierswethinkit’sthebestchoicehere.Toillustratefurther,weplot

statsbomb\_xg

distributiontogetherwiththedistribution of the median depending on zones (Fig 4 and Fig 5).

Fig. 4:

Statsbomb

xG value distribution (Open play shots only) Fig. 5: median xG value by zones distribution (Open play shots only)

6

With the xG approximation, the next problem is to characterise possible passes.

3.2 Passing possibilities

Weexploretwowaysofknowingifapassispossiblefromthefreezeframe.Inanycase,wewill not consider off-target teammates, as a pass is not legally possible. Thefirstideaistouse

Voronoidiagrams

\[Ref4\]\[Ref5\]topartitionthepitchbasedondistancesbetweenplayers.AcellisassociatedtoeachplayerasillustratedinFig.6.Wecanknowwhichteammateisconnectedtotheshooterthroughhiscell.Wecouldsayapassispossibleifateammate’scellisconnectedtotheshooter’scellbecausethereisspacetomakeapass.Butit’snotenough,becausewecouldmisssomepossiblepasseswherecellsarenotconnectedbutapassisstillpossible. WecanseeinFig.6thatateammateisfreeontheleftsideofthebox,buthisVoronoicellisnot connected to the shooter so a pass to this particular teammate would be ignored by the model.

Fig. 6: Visualization of Voronoi cells on a freeze frame object Teammates are in blue, opponents in red.

7

## [728733679#18] SSRN Id4747461
url: https://www.scribd.com/document/728733679/SSRN-id4747461 | bucket: quant_trading | score: 27.1 | formula_density: 1.38 | master_overlap: 0.336

/n

portolios and other basic portolio rules.

To implement MVO in practice, portolio managers need an admissible

covariance matrix and reasonable estimates o expected returns. Interestingly,Markowitz himsel did not address this issue. In his seminal article, Markowitz

(1952) begins with the declaration

“The process o selecting a portolio may be divided into two

stages. The rst stage starts with observation and experience

and ends with belies about the uture perormances o available

securities. The second stage starts with the relevant belies

about uture perormances and ends with the choice o portolio.

This paper is concerned with the second stage.”

However, on page 91 o the same article, Markowitz writes

“...we must have procedures or fnding reasonable

µ

i

and

σ

ij

.

These procedures, I believe, should combine statistical tech-

niques and the judgment o practical men.”

“One suggestion as to tentative

µ

i

,σ

ij

is to use the observed

µ

i

,σ

ij

or some period o the past. I believe that better meth-

ods, which take into account more inormation, can be ound.”

Markowitz advice is clear: construct orecasts that incorporate inormation

beyond historical samples o returns. When queried about how to construct

these, requently his retort was:

“That’s your job, not mine.”

(Sexauer et al.,

2024) However, in his oreword to Jacobs et al., 2000, he recounts how heand his colleagues developed the Daiwa Portolio Optimization System in

1990, leveraging expected return estimation techniques based on Jacobs et al.,

1988.

5

Beyond their simplicity and explainability,

1

/n

portolios present several

practical issues. First, they employ a “one-size-ts-all” approach, ignoring

investors’ risk tolerances. Second, rebalancing such portolios involves sellingwinners and buying losers, a strategy that may yield prots in mean-reverting

markets but can lead to losses in trending environments. Third, a

1

/n

portolio ails to account or liquidity and trading rictions, such as price

impact and cost to borrow.

5

The model’s inputs are drawn rom the anomalies literature o its time (see, Jacobset al. (1988) or a comprehensive overview), using cross-sectional characteristics such as

earnings-to-price and book-to-price (Fama et al., 1992). We reer the reader to Guerard Jr.

et al. (1991), Miller et al. (1992), and Bloch et al. (1993) for details.

21

Under what circumstances would a

1

/n

portolio actually be optimal?We mention two situations. From equation

(5)

, it is evident that when theexpected returns are given by

µ

1

/n

:=

λn

Σe

, where

e

:= (1

,...,

1)

′

∈

R

n

,the

1

/n

portolio is optimal. This is quite a special case that is unlikelyin practice. Another case where the

1

/n

## [671622909#1] 04 - Betting Odds and Theory EN
url: https://www.scribd.com/document/671622909/04-betting-odds-and-theory-EN | bucket: betting_pricing | score: 27.0 | formula_density: 0.0 | master_overlap: 0.385

thus the bigger the bookmaker’s overall margin. Shin’s empirical analysisestimates the extent of inside information without using the outcome of races to conﬁrm the accuracy of that information.Motivated by the diﬀerences between market outcomes in Irelandand Britain, this paper develops a more general model of determinationof bookmaker betting odds, based on Shin’s model, incorporating (a) in-ﬁnite risk-aversion on the part of the bookmakers, (b) the possibility of anti-competitive behaviour among the bookmakers and (c) (as Shin does)diﬀerent degrees of inside information on the part of the punters.Shin’s theoretical analysis is based on perfectly competitive, risk-neutral bookmakers. It ignores operating costs and assumes that anyproﬁts are competed away. In practice, bookmakers are often seen bal-ancing their books so as to have identical liabilities across all horses. Thiswould represent inﬁnitely risk-averse behaviour and would not be proﬁtmaximising: a bookmaker can increase proﬁts by setting slightly longerodds. While the level of risk-aversion among bookmakers alters the opti-mal prices, it does not aﬀect the existence of either the favourite-longshotbias or the relationship between margins and the number of runners. Be-cause optimal prices diﬀer, we are able to test whether bookmakers arerisk-neutral or inﬁnitely risk-averse. We are interested in whether thehigher bookmaker margins in the Irish market can be explained by greaterrisk aversion or greater levels of anti-competitive behaviour by bookmak-ers or by greater levels of inside information on the part of punters.We use the results of 1,696 races in Ireland in 1993 to estimate jointly the extent of inside information, the operating proﬁts earned and

2

the degree of risk-aversion exhibited by bookmakers. Our methodology,using the closed form solution of Jullien and Salani´e (1994) rather thanthe approximations of Shin (1993) and Paton and Williams (1997), per-mits the estimation of ”true” probabilities, which we ﬁnd, for suitableparameter values, accurately reﬂect the subsequent outcomes.Our conclusion suggests that bookmakers in Ireland are inﬁnitelyrisk-averse and balance their books. We cannot distinguish between insideinformation and operating costs, merely concluding that combined theyaccount for up to 3.7 per cent of turnover.

3

Section I: Introduction

A recent series of papers by Shin (Shin 1991, Shin 1992, Shin1993) addresses, both theoretically and empirically, the determination of the prices of state contingent claims in a market (the horserace bettingmarket) in which the presence of insider traders with superior informationprevents the frictionless, symmetric-information, competitive equilibriumoutcome of Arrow (1964) and Debreu (1959) from being attained. Shin,however, retains the traditional assumptions that there is perfect competi-tion between risk-neutral bookmakers in this market and that transactionscosts are negligible.This paper, on the other hand, analyses the optimal determi-nation of the prices (

i.e.

## [1092820728#23] Betting\_Decoded\_Guide.pdf
url: https://www.scribd.com/document/1092820728/Betting-Decoded-Guide-pdf | bucket: betting_pricing | score: 27.0 | formula_density: 0.0 | master_overlap: 0.439

KEY IDEA: cash out is a second bet

Cashing out means you are effectively betting again at a price with margin. Doing it often gives the bookmakera second slice. It is a tool, not free money.

8.4 Typical live-betting traps

•

Overreacting

to the last five minutes (recency bias, Chapter 13).

•

Chasing

a lost pre-match bet with bigger live bets.

•

Speed:

many more bets per hour means the margin bites more often.

•

Boredom betting

on matches you have no opinion about.

Millions of documents at your fingertips, ad-free Subscribe with a free trial

Betting, Decoded: a guided handbook to odds, markets and every term that confuses beginnersPage 24

PART 2 \| USING THE PLATFORM

9\. Rules and settlement gotchas

Most beginner disputes come from not knowing how a market is settled. These are thesituations that surprise people. Always read the rules of the market you are betting, as theyvary by operator.

SituationTypical treatment (check the operator's rules)Regular time

Football match markets settle on 90 minutes plus stoppage time. Extra time and penaltyshootouts are excluded unless the market says otherwise

Void bet

Stake refunded. In a multiple, the void leg is removed and the rest continues at reducedcombined odds

Postponed match

Bets often stand for a set period (for example a few days) and are voided if the match isnot played within it

Abandoned match

Bets on markets already decided are usually settled; the rest are voided. Detailed rulesvary

Dead heat

If two finishers tie for a paying position, your

stake is divided

by the number tied, thenpriced at full odds. Return is reduced

Player did not play

Player-specific markets (goalscorer, props) are typically void if the player does not start orplay. Some operators differ

Tennis retirement / walkover

If a player retires mid-match, the match winner bet may stand or be void depending on howfar the match has progressed

Non-runner (racing)

Stake refunded on that horse; Rule 4 deductions may reduce payouts on other winners

Own goals

Count toward team goal totals; often do

not

count for the goalscorer market

VAR and corrections

Bets are normally settled on the official result at the time; later corrections are generallyignored, but the rules vary

Over/Under exactly on a wholeline

Result equals the line (for example exactly 2 goals on 2.0): stake refunded

WATCH OUT: "I thought it would win"

Settlement is done by rules, not by common sense. A team that "won" on penalties did not win the MatchResult market. A striker who played the last 2 minutes may not count for a market that needs him to start.Spend a minute reading before you bet.

TIP: habit

## [900689279#21] Order Imbalance and Stock Returns Analysis
url: https://www.scribd.com/document/900689279/Bachelor-Majorin-Justus-2022 | bucket: quant_trading | score: 26.7 | formula_density: 0.46 | master_overlap: 0.644

Table10reports the results from the order imbalance report regressions as defined in Equation8.Contrary to the insignificant unconditional regression results in Tables4and5, and consistent with  previous empirical findings in the literature, the first lag in column 2 of Table10is positive and statistically significant. The significant and positive first lag is in line with the theory by Chordia and Subrahmanyam (2004), which states that informed traders cause autocorrelated price pressures, which in turn cause order imbalances to affect future returns positively. On the other hand, the significant first lag might also be institutional trading demands spilling over into the next trading day or the market incorporating the information revealed by the closing auction to stock prices.

Table 10

Results from imbalance report regressions

This table reports the results of a fixed-effects panel regression. In column 2, the unconditional relation is examined. Dependent variable is daily return and independent variables are imbalances with lags up to three. Imbalance is calculated as indicated in Equation 7. Standard errors are two-way clustered by stock and day following Cameron et al. (2011).



statistics are reported in parentheses and (\*\*\*\*), (\*\*\*), (\*\*), (\*) denote significance at the 0.1%, 1%, 5% and 10% level, respectively. Coefficients are multiplied by 10 000.

Variable Unconditional (Eq. 8)

\_

t=0

\_

t-1

0.0109 \*\*\*

(12.00)

\_

t-2

0.0002 abs(0.245)

\_

t-3

-0.0010 abs(-1.33)

Fixed effects

Day

yes

Stock

yes

Observations

43069

Adjusted R

2

(%)

18.55

5

Order imbalance and information asymmetry

As an extension to my previous results, in this section, I first evaluate whether a measure of asymmetric information, proposed by Lof and van Bommel (2022), measures order imbalance. Second, I try to shed light on whether order imbalance is a proxy for asymmetric information by comparing the longer-term returns of stocks after extreme order imbalances in both directions. Finally, following Chordia et al. (2019), I examine the returns caused by different levels of volatilities of order imbalance.

23

5.1

Order imbalance and VCV

In their paper, Lof and van Bommel (2022) derive the Volume Coefficient of Variation (



) ratio to measure asymmetric information, under the assumption that order flow imbalance measures informed trading. Their model is based on the distinguished Kyle (1985) model, and their intuition is based on the correlation of orders. If liquidity demands are uncorrelated (correlated) and thus traders are uninformed (informed), trading volume should follow a normal-like (skewed and dispersed) distribution. If liquidity demands are correlated, the distribution changes, since the standard deviation increases at a more rapid rate compared to the mean, assuming that both increase linearly. In their empirical results, they find that



## [1055615193#12] Efficiency of Online Football Betting Markets
url: https://www.scribd.com/document/1055615193/Efficiency-of-online-football-betting-markets | bucket: betting_pricing | score: 26.3 | formula_density: 0.89 | master_overlap: 0.43

where the condition

CI

∗

j

>

0 is satisﬁed. Hence, following steps 3and 4 of our betting strategy we compute the proﬁtable probability range,

P

∗

j

, and the

9

Note that in our approach the proﬁtable odds range is estimated and not arbitrarily chosen as in previousanalyses (see e.g. Direr, 2013).

10

In this out-of-sample forecasting exercise, we have extended the sample period which now incorporatesalso the end of season 2016/17, i.e. the matches played from March to June 2017.

10

Electronic copy available at: https://ssrn.com/abstract=3070329

corresponding proﬁtable odds range,

O

∗

j

(cf. middle panel of Table3). In particular, weobserve that the proﬁt opportunities for bettors can be pursued in Italian Serie A and GreekSuper League when wagering on match outcomes with odds inferior to 1.41 and 2.17 or,equivalently, implied probability larger than 0.7092 and 0.4608, respectively. For SpanishLiga the proﬁtable range is limited to

O

∗

= \[1

.

41

,

2

.

56\], i.e.

P

∗

= \[0

.

3906

,

0

.

7092\]. Theresults reported in the middle panel of Table3 show that the mean returns are positivefor all the three championships. In particular, in the out-of-sample period from 2014/15 to2016/17 seasons the betting strategy delivers mean returns of 4.68%, 1.24% and 1.58% forItaly, Spain and Greece, respectively.

4 Conclusions

Online betting markets have developed, evolved and thrived over the last decades and schol-ars have increased their interest in investigating the characteristics of these markets. In thispaper, we focus on the degree of eﬃciency of the online betting market for European footballusing a large data set. Considering the mean market odds, we provide evidence that onlinebetting markets are moderately (weak-form) eﬃcient and that, when ineﬃciencies are de-tected, these provide extra proﬁts for bookmakers. However, thanks to a highly competitivemarket, bettors can choose between many bookmakers and pick the best odds oﬀered bythe market. Repeating the analysis using maximum odds, we ﬁnd that the majority of theonline betting markets are eﬃcient but we also ﬁnd evidence of ineﬃciencies that can beexploited to deﬁne proﬁtable betting strategies. In particular, our analysis shows that oneof the most popular ineﬃciency in betting markets, the favourite-longshot bias, is indeedpresent in four European football markets. We show that a simple betting strategy whichexploits this bias leads to abnormal positive returns for bettors, after considering bookmakercommissions. Moreover, our results show that the commissions of online bookmakers havenot signiﬁcantly changed over time in the period from 2006 to 2017 but appear to be diﬀerentacross championships.

References

Angelini, G., & De Angelis, L. (2017). PARX model for football matches predictions.

Journal of Forecasting

, forthcoming.Boshnakov, G., Kharrat, T., & McHale, I.G. (2017). A bivariate Weibull count modelfor forecasting association football scores.

## [724884614#3] Messi Performance Analysis and Replacement
url: https://www.scribd.com/presentation/724884614/Mini-project-Analysis-on-Messi | bucket: advanced_stats | score: 26.0 | formula_density: 0.0 | master_overlap: 0.592

FIFA Player Data Insights Analysis

- Data Mining for Soccer Scouting Insights

No ratings yet

Data Mining for Soccer Scouting Insights

- Analyzing Shot Decisions in Football

No ratings yet

Analyzing Shot Decisions in Football

- PLS-SEM for Football Performance Indicators

No ratings yet

PLS-SEM for Football Performance Indicators

- Spatial Similarity Index for Scouting in Football

No ratings yet

Spatial Similarity Index for Scouting in Football

- Football Passing Structure Analysis

No ratings yet

Football Passing Structure Analysis

- Power BI Analysis of FIFA Player Data

100%

Power BI Analysis of FIFA Player Data

- Baio & Blangiardo (2010) - Bayesian Hierarchical Model For The Prediction of Football Results

No ratings yet

Baio & Blangiardo (2010) - Bayesian Hierarchical Model For The Prediction of Football Results

- Driblab: Enhancing Football Scouting

No ratings yet

Driblab: Enhancing Football Scouting

- A Goal Scoring Probability Model For Shots Based On Synchronized Positional and Event Data in Football (Soccer)

No ratings yet

A Goal Scoring Probability Model For Shots Based On Synchronized Positional and Event Data in Football (Soccer)

- A Goal Scoring Probability Model For Shots Based On Synchronized Positional and Event Data in Football (Soccer)

No ratings yet

A Goal Scoring Probability Model For Shots Based On Synchronized Positional and Event Data in Football (Soccer)

- Spearman's Rank Correlation Explained

No ratings yet

Spearman's Rank Correlation Explained

- OBV Moving Average Indicator Code

No ratings yet

OBV Moving Average Indicator Code

- Cross-Sectional Factor Modeling Benefits

No ratings yet

Cross-Sectional Factor Modeling Benefits

- K-Means Clustering and PCA Explained

No ratings yet

K-Means Clustering and PCA Explained

- Supervised Learning Overview

No ratings yet

Supervised Learning Overview

- MBA Starting Salary Probability Analysis

No ratings yet

MBA Starting Salary Probability Analysis

- One-Stage Cluster Sampling Overview

0%

One-Stage Cluster Sampling Overview

- Common Hypothesis Tests Explained

No ratings yet

Common Hypothesis Tests Explained

- Understanding ARIMA Model Basics

No ratings yet

Understanding ARIMA Model Basics

- Key Questions in Business Research Methods

No ratings yet

Key Questions in Business Research Methods

- Lecture 7-CM801 Spring 2025-26

No ratings yet

Lecture 7-CM801 Spring 2025-26

- Hướng Dẫn Hồi Quy Tuyến Tính SPSS

No ratings yet

Hướng Dẫn Hồi Quy Tuyến Tính SPSS

- Estimation Exercises in Statistics

No ratings yet

Estimation Exercises in Statistics

- Research Report Table Presentation Guide

No ratings yet

Research Report Table Presentation Guide

- L 8 Logistic and Softmax Regression - JAMEEL-Beamer Longer Version

No ratings yet

L 8 Logistic and Softmax Regression - JAMEEL-Beamer Longer Version

- Statistical Analysis of Untimed Scores

No ratings yet

Statistical Analysis of Untimed Scores

- Machine Learning Exam Questions Guide

No ratings yet

Machine Learning Exam Questions Guide

## [704994999#16] What Happened Next? Using Deep Learning To Value Defensive Actions in Football Event-Data
url: https://www.scribd.com/document/704994999/2106-01786 | bucket: analytics_coaching_injury | score: 26.0 | formula_density: 0.0 | master_overlap: 0.262

comparing it to other baseline models remains dicult due to the

lackosimilarwork.Oneanalogouspaperis\[

29

\],wheretheauthors

make use o tracking data to understand the deensive impact o

players.

In conclusion, we have presented a novel model or valuingdeensive actions by using deep learning to predict a uture eventthat a deensive action has stopped. We have introduced a new

metric DAxT by ocusing on the values o tackles and interceptions

made by deenders. This can help clubs to better understand thecontribution o deenders and identiy new talent or recruitment

in the over 100 leagues that event-data is collected or.

REFERENCES

\[1\]

Alvin Almazov. \[n.d.\].

Clearances

.[http://alvin-almazov.com/soccer-eng/](http://alvin-almazov.com/soccer-eng/clearance/)

[clearance/](http://alvin-almazov.com/soccer-eng/clearance/)\[2\]

Daniel Altman. 2015. Beyond Shots: A New Approach to Quantiying Scoring

Opportunities. In

OptaPro Analytics Forum

.\[3\]

Ryan Beal, Georgios Chalkiadakis, Timothy J Norman, and Sarvapali D Ram-

churn. 2020. Optimising Game Tactics or Football.

International Conerence on

Autonomous Agents and Multiagent Systems

(2020).\[4\]

Ryan Beal, Timothy J Norman, and Sarvapali D Ramchurn. 2019\. Artifcialintelligence or team sports: a survey.

The Knowledge Engineering Review

34

(2019).\[5\]

Benjamin Cronin. \[n.d.\].

An analysis o diferent expected goals mod- els

.[https://www.pinnacle.com/en/betting-articles/Soccer/expected-goals-](https://www.pinnacle.com/en/betting-articles/Soccer/expected-goals-model-analysis/MEP2N9VMG5CTW99D)

[model-analysis/MEP2N9VMG5CTW99D](https://www.pinnacle.com/en/betting-articles/Soccer/expected-goals-model-analysis/MEP2N9VMG5CTW99D)\[6\]

Tom Decroos, Lotte Bransen, Jan Van Haaren, and Jesse Davis. 2019. Actions

speaklouderthangoals:Valuingplayeractionsinsoccer.In

Proceedingsofthe25th

ACM SIGKDD International Conerence on Knowledge Discovery & Data Mining

.

1851–1861.\[7\]

Javier Fernández, Luke Bornn, and Dan Cervone. 2019. Decomposing the Immea-

surable Sport: A deep learning expected possession value ramework or soccer.

In

13 th Annual MIT Sloan Sports Analytics Conerence

.\[8\]

CIES Football and InStat. \[n.d.\].

CIES Football Observatory and InStat Performance

Index

.[https://ootball-observatory.com/IMG/sites/instatindex/](https://football-observatory.com/IMG/sites/instatindex/)\[9\]

Jens Grossklags, Nicolas Christin, and John Chuang. 2008. Secure or insure? A

game-theoretic analysis o inormation security games. In

Proceedings of the 17th

international conerence on World Wide Web

. 209–218.\[10\]

Christopher Kiekintveld, Manish Jain, Jason Tsai, James Pita, Fernando Ordóñez,

and Milind Tambe. 2009. Computing optimal randomized resource allocations

or massive security games. In

Proceedings of The 8th International Conference on

Autonomous Agents and Multiagent Systems-Volume 1

. 689–696.\[11\]

Gunjan Kumar. 2013. Machine learning or soccer analytics.

University of Leuven

(2013).\[12\]

Usha A Kumar. 2005. Comparison o neural networks and regression analysis: A

new insight.

Expert Systems with Applications

29, 2 (2005), 424–430.\[13\]

Steve Lawrence, C Lee Giles, and Ah Chung Tsoi. 1998.

What size neural network givesoptimalgeneralization?Convergencepropertiesofbackpropagation

. Technical

Report.\[14\]

Wen-Yau Liang, Chun-Che Huang, Tzu-Liang Bill Tseng, Yin-Chen Lin, and

Juotzu Tseng. 2012. The evaluation o intelligent agent perormance—an example

o B2C e-commerce negotiation.

Computer Standards & Interaces

34, 5 (2012),

439–446.\[15\]

Patrick Lucey, Alina Bialkowski, Mathew Monort, Peter Carr, and Iain Matthews.

2014\. quality vs quantity: Improved shot prediction in soccer using strategic

eatures rom spatiotemporal data. In

Proc. 8th annual mit sloan sports analytics

conerence

. 1–9.\[16\]

FrankJMasseyJr.1951. TheKolmogorov-Smirnovtestorgoodnessoft.

Journal

## [1037517202#4] Predicting IPL Match Outcomes Using Machine Learning Techniques
url: https://www.scribd.com/document/1037517202/Predicting-IPL-Match-Outcomes-Using-Machine-Learning-Techniques | bucket: ml_models | score: 26.0 | formula_density: 0.0 | master_overlap: 0.519

XgBoost stands or Extreme Gradient Boosting that uses decision tree algorithm to predict small tomedium structured or tabular data. Ensemble method is used which gives us predictive power o multiple iterations. UsingBagging or Boosting, highly similar behaviour is reduced, which in turn helps to increase the accuracy.

Parameters used or XGBoost algorithm are:

1\. n\_estimators2\. learning\_rate3\. max\_depth

5) Logistic Regression:

This algorithm is used in cases where the target variable is categorical. It is predicted usingindependent variables. It is used in the case o classifcation and not regression problems.

Parameters o Logistic Regression that were used are:

J. Comp. Algor. Inf. Tech.

2025

,

2(1)

, 18-24

231\. penalty2\. tol3\. solver4\. max\_iter5\. C

6) Naïve Bayes:

This algorithm is based on the Bayes Theorem o conditional probabilities. Classifcation problemscan be solved using this algorithm. In this, each eature is supposed to be independent o the other and it contributes tothe result independently.

Parameter used or Naïve Bayes algorithm are:

1\. var\_smoothing

3.6. Hyper Parameter Tuning

Hyper-parameters o algorithms are the parameters the values o which need to be set beore building the model andbeginning the Machine Learning process. Their values cannot be obtained rom training. Tuning a model or a certainproblem can be done using Random Search or Grid Search. By doing this, the most efcient prediction o the learningmodel can be obtained.

a) RandomizedSearchCV:

RandomizedSearchCV (Cross-Validation) is used to basically optimize thehyper-parameters. Random combinations are used to train the model. A sampling distribution is used or everyhyper-parameter to do random search which allows us to administer the attempted combinations.

b) GridSearchCV:

GridSearchCV (Cross-Validation) is used to optimize the hyper-parameters o a model. It usestraditional trial and error to get all the combinations. Ater this cross validation is done, it helps us to get the best accuracy.Cross Validation checks show how a model generalizes itsel to an unconstrained dataset.For tuning the algorithms, GridSearchCV was used in the case o AdaBoost and Naïve Bayes algorithm while theother algorithms were tuned using RandomizedSearchCV.

4\. Results and Conclusion

The conclusion that was obtained ater building the models o all the algorithms mentioned earlier is presented inTable II.It can be seen in Fig. 5 that the highest accuracy achieved by the current investigation is 89.04% provided byXGBoost algorithm and the highest accuracy achieved was 95.91% provided by Logistic Regression algorithm or theprevious investigation.

Table 2.

Results and Comparison o Various ML Techniques

Algorithm Maximum Accuracy

## [574479464#2] Value Betting Strategies Explained
url: https://www.scribd.com/document/574479464/BetValue-eBookv2-0 | bucket: betting_pricing | score: 25.1 | formula_density: 16.72 | master_overlap: 0.0

Lffs arn gnrniy a rnprnsnetatcle lj wmat tmn dllkgaknr baibuiatns tmn prldadcicty lj tmat lutblgn mappneceo. Lffs aef Xrldadcicty mavn ae cevnrsniy prlplrtcleai rniatclesmcp, tmcs gnaes tmat as tmn nxpnbtnf prldadcicty lj ae lutblgn cebrnasns tmn lffs fnbrnasn, aef as tmn prldadcicty fnbrnasns tmne tmn lffs cebrnasn. Jlr nxagpin; >8% prldadcicty 7 lffs lj 4.8 ::.:?% prldadcicty 7 lffs lj 1.> ?>% prldadcicty 7 lffs lj 1.22 As ylu bae snn jrlg tmn adlvn as tmn nxpnbtnf prldadcicty lj ae lutblgn mappneceo cebrnasns tmne tmn lffs fnbrnasn, aef vcbn vnrsa.

Lffs/Xrldadcicty tadin

Dnilw C mavn cebiufnf a tadin jlr rnjnrnebn wmne illkceo at garknts tmat blvnrs fnbcgai, jrabtcleai aef Agnrcbae lffs jlr aeytmceo dntwnne 1.6 aef 18.8 fnbcgai, C tmcek tmnrn cs icttin vaiun ce cebiufceo aeytmceo inss tmae 1.6 ce abbuguiatlrs dut tmat cs gy pnrsleai prnjnrnebn. Vmnrn bae dn vaiun ce 1.2 aef 1.4 smlts dut C avlcf tmng, ct's \`ust elt wlrtm tmnrnture wmne tmnrn cs ae upsnt.

Xrldadcicty%Fnbcgai LffsJrabtcleai LffsAgnrcbae Lffs

?1.61.684/>-4>8

Zaiun Dnttceo>Vmn Vcppceo Vcgns

?8.31.6161/188-466?8.61.6441/>8-42=:3.31.6262/188-422:3.61.6611/4>-44?:3.81.6>3/48-444:=.>1.6:42/>8-41?:=.81.6?6?/188-412:?.:1.6=14/4>-48=:?.11.6363/188-486::.?1.>81/4-488:>.=1.>412/4>-134:6.31.>64?/>8-1=>:6.11.>:16/4>-1?3:2.21.>=43/>8-1?4:4.>1.:82/>-1:?:1.?1.:421/>8-1:1:1.81.:61:/4>-1>::8.41.::22/>8-1>4>3.>1.:=1?/4>-16?>=.=1.?8?/18-162>=.11.?41=/4>-123>?.>1.?62?/>8-12>>:.=1.?:13/4>-124>:.41.?=23/>8-14=>>.:1.=86/>-14>>6.31.=461/>8-144>6.21.=641/4>-113>2.=1.=:62/>8-11:>2.41.==44/4>-116>4.:1.383/18-111>4.11.3442/4>-183>1.>1.366?/>8-18:>1.81.3:46/4>-186>8.>1.3=63/>8-184>8.84.881/118863.>4.84>1/>818463.84.864:/4>1866=.>4.8:>2/>818:6=.14.8=4?/4>18=6?.:4.1811/181186:.>4.1>42/4811>6>.>4.48:/>14866.64.4>>/614>62.>4.2812/1812864.:4.2>4?/4812>61.?4.6816/1816868.=4.6>43/4816>68.84.>82/41>8

Zaiun Dnttceo:Vmn Vcppceo Vcgns

2=.>4.:8=/>1:82?.84.?81?/181?82>.?4.=83/>1=826.>4.3813/1813822.22.884/148821.22.4811/>44843.62.6814/>4684?.=2.:812/>4:84:.22.=816/>4=84>.86.882/128842.=6.481:/>24844.?6.681?/>26841.?6.:81=/>2:848.=6.=813/>2=848.8>.886/168813.4>.4841/>6481=.>>.6844/>6681?.3>.:842/>6:81?.4>.=846/>6=81:.?:.88>/1>881:.1:.484:/>>481>.::.684?/>>681>.4:.:84=/>>:816.?:.=843/>>=816.2?.88:/1:8812.2?.>812/4:>814.>=.88?/1?8811.13.88=/1=8818.818.883/1388

Baibuiatceo Xrldadcicty

Letl tmn enxt stnp, mlw fl ylu fntnrgcen tmn prldadcicty lj ae lutblgn ce ae nvnet subm as a jlltdaii gatbm wmne tmnrn arn 4> cefcvcfuais (piaynrs aef ljjcbcais) tmat bae ajjnbt tmn lutblgn< Ce jlltdaii, lr glst tnag splrts tmnrn arn 2 plsscdin lutblgns le tmn rnsuit lj tmn gatbm, mlgn wce, away wce, lr fraw, ljtne rnjnrrnf tl as tmn 14\] garknts. Vl baibuiatn tmn prldadcicty lj ae lutblgn mappneceo ylu takn tmn eugdnr lj nvnets aef fcvcfn tmcs dy tmn eugdnr lj plsscdin lutblgns. Rl ce a jlltdaii gatbm wmnrn ylu arn tryceo tl baibuiatn tmn prldadcicty lj tmn rnsuit, ct wluif illk ickn;Xrldadcicty lj gatbm rnsuit 7 eugdnr lj nvnets/ eugdnr lj lutblgns

Zaiun Dnttceo?Vmn Vcppceo Vcgns

## [375761816#3] Leveraging Crowd Wisdom in Football Betting
url: https://www.scribd.com/document/375761816/The-Wisdom-of-the-Crowd-Updated | bucket: betting_pricing | score: 25.0 | formula_density: 0.0 | master_overlap: 0.424

l or to do differential calculus requires a narrow field of learning through repetition. But such activities are sufficiently predictable with clear relationships between cause and effect. In prediction markets under uncertainty, by contrast, learning through pattern recognition is limited because the patterns are largely random. What signal exists is deafened by noise, with good and bad luck dominating outcomes. In such environments having people acting independently helps to eliminate that noise,  because

it offers the best chance for keeping people’s errors from becoming correlated. When mistakes are

random they will cancel out.

An Invisible Hand

The final two pieces of the jigsaw that make the wisdom of the crowd such a powerful mechanism are decentral

isation and aggregation. A system is said to be decentralised if it’s not acting under the influence of a

top-down central authority. By definition, independence and diversity of thought and decision making will be encouraged where central regulation is not restricting outputs. Decentralisation ensures that a crowd of self-interested, independent people working without top-down interference will collectively find a better solution than anything else you could come up with. The process happens as if my magic

. It’s the mechanism behind bird

flocking, fish shoaling and insect swarming, the emergence of complex and seemingly coordinated behaviour out of a few simple rules followed by the self-interested individuals. In the case of birds there are just four: stay close to the middle; keep sufficient distance between neighbours; avoid collisions; and flee predatory attack. For human interactions, the 18

th

century economic Adam Smith labelled this magic the

‘invisible hand,’

describing the unintended social benefits resulting from individual actions.

Public Property

Decentralisation, however, will only be of benefit if there exists a way of coordinating or aggregating together all the information. In a betting market that aggregation process is explicit: the conversion of private information and expression of opinions into a piece of public property

–

the odds. The betting price for a football team publically aggregates all the private information that exists. It represents the current balance of opinions about the likelihood of a team winning as expressed by the amounts of money wagered for and against it.

Market Equilibrium

The magic lies in the emergence of wisdom without individuals having a complete understanding of what the

market is doing and without anyone knowing what the ‘true’ answer, if there is one, will be. People with only

partial knowledge and limited calculating abilities actually arrive collectively at the right answer. A wonderful

## [671622904#1] Sports Betting Arbitrage Insights
url: https://www.scribd.com/document/671622904/01-ARTICLE-Arbitrage-Opportunities-in-Sports-Betting-Markets | bucket: betting_pricing | score: 25.0 | formula_density: 0.0 | master_overlap: 0.527

On 3 February 2005, typing the key word “gambling” into the internet search engine Google returned 39,900,000 pages, compared to 23,700,000 for the word “investing”. 2.

Zero-risk-arbitrage.com

3 relatively quickly. The median duration is 41 minutes. This indicates that market efficiency prevails over the longer term. Arbitrage is one of the central tenets of financial economics, enforcing the law of one price and keeping markets efficient. In the traditional framework where there are no frictions, and agents are rational, any deviation of price from fundamental value creates an attractive investment opportunity. Arbitrageurs simultaneously purchase and sell the same, or essentially similar, securities for advantageously different prices and make a risk-free profit with no capital. In reality, arbitrage requires capital and there are risks involved so there are limits to arbitrage, and pervasive mispricing exists. Damon, Dunn, and Spatt (1993) document large and persistent errors in the market pricing of three bonds over a two-year period. Froot and Dabora (1999) show that the price of the same stock can vary across different trading locations. Lamont and Thaler (2003) find that internet carve-outs are often valued at more than the company they come from. Ofek, Richardson and Whitelaw (2004) provide evidence of violations of put-call parity in options markets. Stock and sports betting markets have numerous similarities. They both have many market participants, information on past performance is readily available, and future outcomes are uncertain. Important differences do, however, exist. Sports bets have a well defined termination point at which their value is known with certainty, and the return conditional on winning is known at the time the bet is placed. In contrast to stocks, which have prices quoted on one or a small number of trading environments (exchanges), odds for sporting fixtures are quoted simultaneously by many different market makers in their own trading environments (websites).

## [997083672#11] American Option Pricing
url: https://www.scribd.com/document/997083672/American-Option-Pricing | bucket: quant_trading | score: 24.8 | formula_density: 3.85 | master_overlap: 0.269

can be approximated.After discounting the payoffs, these values can be regressed on a set of basis functions of the state variables at time

t

N

−

2

. Such a basis may be constructed using weighted Laguerre,Hermite, Legendre, Chebyshev, Gegenbauer or Jacobi polynomials (2001). Thus, one canobtainanaccurateestimationofthecontinuationvalueattime

t

N

−

2

,andrepeatthisprocedureuntil the stopping rule for every exercise times over all paths are determined. Consequently,the value of an American option is then calculated by starting at time zero, throughout eachpath until the exercise time, discounting the indicated payoff to time zero.

2.5 Upper bounds on American options

In Monte Carlo methods, it is shown that a stopping time yields a lower bound for theprice;hence,extractingthestoppingtimefromtheLSMCmethodofLongstaffandSchwartzprovidesalowerboundforthevalueoftheAmericanoption.AnotherMonteCarlosimulationtechniquefortheAmericanoptionpricingistheso-called

dual-approach

proposedbyRogers(2002) and also by Haugh and Kogan (2004). Andersen and Broadie (2004) further used theidea in pricing multi-dimensional American options.In the dual approach, the price of an American option is obtained by minimizing themartingalesorsupermartingalessoastoobtainupperboundsfortheoptionvalues.Followingthe idea in Haugh and Kogan (2004) which uses supermartingales, it is proved in Wu (2012)inthecaseofmartingalesthatthepriceofanAmericanoption

V

0

(

S

0

)

satisﬁestheinequality

V

0

(

S

0

)

≤

inf

M

E



max

k

=

1

,...,

m

{



k

(

S

k

)

−

M

k

}



,

for any martingales

M

= {

M

k

:

k

=

1

,...,

m

}

satisfying

M

0

=

0, where



k

is the payoff function at time

t

=

t

k

; and, the equality holds for the optimal martingale

M

∗

for which

M

∗

0

=

0

,

and

M

∗

k

=

k



j

=

1



j

with



k

=

V

k

(

S

k

)

−

E

\[

V

k

(

S

k

)

\|

S

k

−

1

\]

for

k

=

1

,...,

m

. A martingale

ˆ

M

close to the optimal martingale

M

∗

is constructed byﬁndingthemartingalesbasedontheapproximatedvaluefunctions

ˆ

V

k

(

S

k

)

.Usingtheoptimalmartingale

M

∗

, approximated martingale

ˆ

M

is deﬁned by

ˆ

M

0

=

0 and

ˆ

M

k

=



k  j

=

1

ˆ



j

for

k

=

1

,...,

m

, where, in this case,

ˆ



k

=ˆ

V

k

(

S

k

)

−

E

\[ˆ

V

k

(

S

k

)

\|

S

k

−

1

\]

. Here,

ˆ

V

k

(

S

k

)

=

max





k

(

S

k

),

ˆ

F

(ω

;

t

k

−

1

)



for which

ˆ

F

(ω

;

t

k

−

1

)

is the estimation of the continuation valuegiven in (19).

1 3

Ann Oper Res

3 Comparison of existing methods

## [994119865#10] Theefficacyof High Pickand Rollinrelationtothedefencesreactionanditseffectontheresultofthegame
url: https://www.scribd.com/document/994119865/TheefficacyofHighPickandRollinrelationtothedefencesreactionanditseffectontheresultofthegame | bucket: analytics_coaching_injury | score: 24.0 | formula_density: 0.69 | master_overlap: 0.374

cantly a

ﬀ

ect the result of thegame (x

2

= 4.66,

p

= 0.324). The Cramer

’

s V coe

ﬃ

cient was .067 (

p

= .324).

4\. Discussion

The aim of this study was to examine the e

ﬀ

ectiveness of the High Pick and Roll inrelation with the reaction of the team in defence. The study also investigated the totalimpact of this o

ﬀ

ensive strategy on the

󿬁

nal result of the game. The processes and theanalysis of the data provide several useful conclusions. Pick and Roll is the main

15279100231431181279135175050100150200Drive Shoot Pass toRollPass toPopOtherEfficient Inefficient

Figure 6.

Attack

’

s result in relation to the e

ﬀ

ectiveness of the High Pick and Roll.

INTERNATIONAL JOURNAL OF PERFORMANCE ANALYSIS IN SPORT 9

instrument of partial tactic used in basketball (Suárez-Cadenas, Courel-Ibáñez, & Cárdenas-Vélez, 2017). Therefore, it would be important for coaches to have knowledgeof these conclusions. This knowledge also helps the organisation and planning of theteaching and training procedure (Hughes, 1996).The three defensive plays mostly used against the High Pick and Roll were Trail andSag, Switch and Hedge Out. Probably, because all the rest create empty spaces for theo

ﬀ

ensive players, mainly in the central zone, where High Pick and Roll is performed,which means a higher probability for the attacking team to score. Similar results wereobserved in Gómez et al. (2015) study. It was revealed that after the most Pick and Rollsituations the defender of the ball handler follows him and does not change.Furthermore, plays such as Deny and Trap are mostly selected to defend against theSide Pick and Roll and plays such as Slide Through and Push and Under are selected

Figure 7.

Growing method: CHAID tree describing frequency result of e

ﬀ

ectiveness (%) according tothe type of action and result.

10 C. KOUTSOURIDIS ET AL.

when the ball handler is not a competent shooter, something which is rare on the toplevel.Every time a Pick and Roll is performed the defence must decide which o

ﬀ

ensiveelement should stop and which to leave. The o

ﬀ

ence, on the other side, tries to exploitthe space created by the defence, to make a move. That is why in defence plays such asSlide Through and Push and Under the percentage of Shots is greater than that of theDrives. On the other hand, in Trail and Sag the percentage of the Drives is greater thanthat of the Shots. In Switch the attempts were more balanced because the o

ﬀ

ence triesto

󿬁

nd a mismatch for a better advantage. In defence plays by Deny, Trap and HedgeOut most o

ﬀ

## [667369573#14] Behavioral Finance in Betting Markets
url: https://www.scribd.com/document/667369573/Ates-Cagdas-Ozan-Behavioral-Finance-and-Sports-Betting-Markets-MSC-2004 | bucket: betting_pricing | score: 24.0 | formula_density: 0.0 | master_overlap: 0.4

14 by prior "winners" and "losers." They found empirical evidence that portfolios of losers experienced exceptionally large January returns as late as five years after portfolio formation. They stated that their data is consistent with the researches in experimental  psychology: Most people tend to overreact to unexpected dramatic news events. Fischer Black (1986) introduced the term noise trading in the markets. He stated that trading on noise as if it was information, must be a significant factor in the securities markets. “Noise, in the sense of a large number of small events, is often a casual factor much more powerful than a small number of large events can be. Noise causes markets to  be somewhat inefficient, but often prevents us from taking advantage of inefficiencies”. (Black, 1986) Trueman (1988) provided evidence that the incentive for a manager to engage in noise trading arises because of the positive signal that the level of manager’s trading provides about his or her ability to collect private information concerning current and potential investments. Thereby another irrational behavior was found. The efforts to adjust behavioral finance terms to decision making process have produced many interesting researches. Heath and Tversky (1991) modified ambiguity aversion

8

, a term introduced by Savage (1964). They argued that in the real world, ambiguity aversion has much to do with how competent an individual feels he is at assessing the relevant distribution. Andrew Lo (1999) tried implementing Behavioral Finance in Financial Risk Management.

9

Beginning with behavioral issues in risk management, Lo introduced his three P’s.: Prices (meaning the cost of reducing risk, by hedging for example), Probability (the chance of loss) and Preferences (how much risk to hedge). The analytic models in finance focus on the first two, and say little or nothing about the level of risk that is appropriate. The challenge for risk management is to integrate the three P’s into a single and complete risk management protocol. Lo concludes that in order to find this protocol, one has to combine different sciences: “Economics and Finance, Statistics, Biology and the brain and cognitive sciences, may be a manifestation of the notion of consilience.” Consilience was described by Wilson (1998) as “jumping together of knowledge by the

8

See Behavioral Finance terns, page 15

9

Lo, A., “The Three P's of Total Risk Management”,

Financial Analysts Journal

55(1999), 13-26.

15linking of facts and fact based theory across disciplines to create a common groundwork of explanation.” It is aimed that Behavioral Finance would be adjusted to betting markets in the same way in order to understand these markets fully. “Consilience” is a need in this field, as it will  be discussed further in this paper.

## [629115608#29] Brad Stevens' Defensive Philosophy Explained
url: https://www.scribd.com/document/629115608/defensive-philosophy | bucket: analytics_coaching_injury | score: 23.3 | formula_density: 1.55 | master_overlap: 0.408

Down 3 late in the game: Go for 3 or a quick 2 and foul (Time Permitting)?DEFENSIVE PHILOSOPHYMany of the details that pertain to your offense can also be upheld defensively. For example, if you love the VCU “HAVOC” style of play from Shaka Smart, you may not have the personnelon your team to maintain that pace of defense over an entire game. Also, hopefully by now youhave a philosophy around running man versus zone defense or a mixture of both and you canstart teaching this to your players. Here are some additional thoughts to consider:1.[How do you guard pick and rolls](http://tribe.betterbasketball.com/wp-admin/post.php?post=4258&action=edit)? (Hedge, Trap, Switch, Lift & Under, Chase, etc)2.How do you guard pin-downs and off-ball screens? (Downscreens, Flares, Staggers, etc)3.Where do you help and when? (Do you help from the corner on wing penetration? Are you ahelping or stunting team?)4.Are you a full-court pressing team, half-court man, or zone team?5.Have defensive terminology for your positions (On Ball, Gap, Help); this leads to enforcingcommunication6.Transition defense, stopping the ball first and closing out to help7.How do you guard the post? (Front, 1/2, 3/4, top side, bottom side)8.Do you want the ball forced middle or baseline/sideline?

## [307179033#19] Z-Code Sports Investing Strategies
url: https://www.scribd.com/doc/307179033/Sports-Investing-Bible | bucket: quant_trading | score: 23.0 | formula_density: 0.0 | master_overlap: 0.36

bed to drag myself to work. I now have to force myself to take time off! My only regret is that I was unable to stumble upon this fantastic place sooner. In my short time at Z-Code, I have accomplished so much and feel as though I am just beginning to scratch the surface. The naysayers will be quick to warn you that professional gamblers do not exist. They are correct! We are not a community of gamblers, we are a community of investors with a passion for what we do. It's hard not to love what you do when a long day at the office is the result of close west coast basketball games! So whether you are already a part of the family, or are considering joining, I challenge you to be happy and prosperous in life.  As we regularly say in the Z-Family,

LET'S WIN

!

Getting Started With Z-Code Bonus Tools

by El Andy

The following is a beginner’s guide to entry level interpretation of

data presented from the many bonus tools offered within the[Z-](http://zcodesystem.org/downloadbehrus)[Code System](http://zcodesystem.org/downloadbehrus)[.](http://zcodesystem.com/) As a full disclaimer, what you are reading is simply the jumping off point for each of these assets, and with time and practice, you will continue to advance in your ability to analyze charts and data and in turn, translate them to profit! This is an example of this surface level analysis utilized to make a winning pick ATS on a game between the Boston Celtics and Washington Wizards on January 22

st

2014\.

1\. Mission Control

Millions of documents at your fingertips, ad-free Subscribe with a free trial

Get access to The Z-Code system with special discount[here](http://zcodesystem.org/downloadbehrus)Or [http://zcodesystem.org/downloadbehrus](http://zcodesystem.org/downloadbehrus)

37

This is the unofficial captains chair of each event (NBA,NHL,NFL,MLB) inside[Zcode VIP Club](http://zcodesystem.org/downloadbehrus)[.](http://zcodesystem.org/downloadbehrus) The white text box contains a brief write up of the game along with any notable information relating to injuries or recent trends. On the top left, you will see the automated Z-Code pick (changing throughout the day until 3 hours prior to starting time). The system gives estimated percentages for the outright winner, chance of covering the spread, and over/under. Below, you will find various recommendations of plays for this particular event. In this example, we see that Washington Wizards are large favorites to win at home against a weaker foe. However, Z-Code also projects over a 60% chance for the Celtics to cover the spread of 9.5 points. Remember, the goal is to search for an edge on the spread. Placing a wager on steep[moneylines](http://zcodesystem.org/downloadbehrus)is ill

advised due to the significant “juice” or bookie commission and

will always result in long term losses. This is our first positive indicator for the Celtics.

## [534832538#0] Binary Options Pricing with Finite Difference
url: https://www.scribd.com/document/534832538/Mod-3-exam-Jun-2015 | bucket: quant_trading | score: 23.0 | formula_density: 0.67 | master_overlap: 0.12

Open navigation menu [](https://www.scribd.com/)

# Binary Options Pricing with Finite Difference

0% found this document useful (0 votes)

31 views1 page

This document provides instructions for a computational finance task to price binary options using two numerical methods:
1) The explicit finite difference method to solve the Black-Scholes …

## Uploaded by

PrathameshSagare

You are on page 1
1

Lbjume 7 Osskafleft

Oprkm\> 5

Zdks ks o Gblputotkbfom Ikfofge tosc bf tde use bi tde Expmkgkt Ikfkte Jk¤erefge Letdbj ofj Lbfte Gormbsgdele tb prkge Nkfory bptkbfs.

Xort ?

Gbfskjer tde prbnmel ibr tde prkge bi o jkaktom gomm bptkbf

Y

(

W3t

)

HY  Ht

+ ?>



>

W

>

H

>

Y  HW

>

+

rW HY  HW



rY

< 8

Y

(

W3Z

) <

D

(

W

Z



E

)<



?

W

Z

6 E

8

W

Z



E

(?)wdere

D

(



)

ks tde deovkskje iufgtkbf.

W

ks tde spbt prkge bi tde ufjermykfa …fofgkom osset,

t

ks tde tkle,

E 6

8

ks tde strkce prkge,

Z

tde expkry jote,

r



8

tde kfterest rote ofj



ks tde vbmotkmkty bi

W0

(?)

dos o gmbsej ibrl sbmutkbf akvef ny

Y

(

W3t

) <

e



r

(

Z



t

)

F

(

j

>

)

(>)Wbmve

(?)

ny tde

Expmkgkt …fkte jk¤erefge letdbj

uskfa o nogcworj lorgdkfa sgdele, k.e. bi tde ibrl

Y

l



?

f

<

I



Y

lf



?

3Y

lf

3Y

lf

+?



wdere

Y

(

W3t

)

gof ne expressej kf jksgrete ibrl os

Y

lf

0

Xort >

Fbw use tde expegtej vomue bi tde jksgbuftej poyb¤ ufjer tde rksc-feutrom jefskty

\_

Y

(

W3t

) <

E

\_



e



^

Z tr



j

Xoyb

(

W

Z

)



(7)tb bntokf of opprbxklotkbf tb tde Nmogc-Wgdbmes prkge akvef ny

(>)

3

wdere tde ufjermykfa sdbumj nesklumotej uskfa tde Lkmstekf sgdele.Ibr Xort ? ofj > gblpore ybur opprbxklotkbfs tb tde exogt sbmutkbf

(>)

0

Gbfskjer vorykfa step skzes ofjfulners bi solpme potds.\bu loy use Xoum‛s joto os kf tde progtkgom port bi tde Kftrbjugtkbf tb Fulerkgom Letdbjs megture.\[bu sdbumj sunlkt o nrkei repbrt (ofj gbje seporotemy) tb kfgmuje0



Butmkfe bi tde fulerkgom prbgejure usej



^esumts - opprbprkote tonmes ofj errbr aropds



Ofy kfterestkfa bnservotkbfs ofj prbnmels efgbufterej\_uerkes tb rkoz.odlojH…tgdmeorfkfa.gbl?

## Share this document

- [Share on Facebook, opens a new window
- Share on LinkedIn, opens a new window
- [Share with Email, opens mail client](mailto:?subject=Read%20Mod%203%20exam%20Jun%202015%20on%20Scribd&body=I%E2%80%99m%20reading%20Mod%203%20exam%20Jun%202015%20on%20Scribd:%20https%3A%2F%2Fwww.scribd.com%2Fdocument%2F534832538%2FMod-3-exam-Jun-2015)

Millions of documents at your fingertips, ad-freeSubscribe with a free trial

## You might also like

- Monte Carlo Call Options Project

30 views

## [1011476753#3] Copula
url: https://www.scribd.com/document/1011476753/Copula | bucket: advanced_stats | score: 23.0 | formula_density: 0.0 | master_overlap: 0.6

Binomial vs Poisson vs Gaussian Distributions

- Continuous Random Variables Explained

17 views

Continuous Random Variables Explained

- Theism: Arguments For and Against

220 views

Theism: Arguments For and Against

- Overview of Probability Distributions

504 views

Overview of Probability Distributions

- Reliability Engineering Course Overview

14 views

Reliability Engineering Course Overview

- Understanding OC Curves in Quality Control

40 views

Understanding OC Curves in Quality Control

- Continuous Random Variables & Distributions

Continuous Random Variables & Distributions

- Statistical Exercises with Solutions

102 views

Statistical Exercises with Solutions

- Bayesian Inference in Exponential Distribution

29 views

Bayesian Inference in Exponential Distribution

- Prepare Probability for SSC CGL Tier II

19 views

Prepare Probability for SSC CGL Tier II

- Probability Concepts and Definitions

81 views

Probability Concepts and Definitions

- Naive Bayes Classifier Overview and Applications

21 views

Naive Bayes Classifier Overview and Applications

- Business Analytics: Sampling & Estimation

26 views

Business Analytics: Sampling & Estimation

- Understanding Probability Concepts

39 views

Understanding Probability Concepts

- Japan Population Growth Analysis 1950

158 views

Japan Population Growth Analysis 1950

- Understanding Binomial Distributions

18 views

Understanding Binomial Distributions

- Machine Learning Lab Manual 2021-22

421 views

Machine Learning Lab Manual 2021-22

- Key Statistical Distributions in Insurance

24 views

Key Statistical Distributions in Insurance

- Probability and Statistics Tutorial Solutions

11 views

Probability and Statistics Tutorial Solutions

- Probability Mass Function Examples

35 views

Probability Mass Function Examples

- Loss Aversion in Investment Decisions

24 views

Loss Aversion in Investment Decisions

- Probability Distributions Worksheet

218 views

Probability Distributions Worksheet

- Simple Probability - 1

17 views

Simple Probability - 1

- Bayes' Theorem Explained and Applied

14 views

Bayes' Theorem Explained and Applied

- chap5\_Finish

chap5\_Finish

- Importance of Math in Everyday Life

35 views

Importance of Math in Everyday Life

- Understanding Risky Portfolios and Diversification

21 views

Understanding Risky Portfolios and Diversification

- Joint Probability Distributions Worksheet

34 views

Joint Probability Distributions Worksheet

- Q4 W6 Fundamental Counting Principles

18 views

Q4 W6 Fundamental Counting Principles

- Conditional Probabilities with Two-Way Tables

14 views

Conditional Probabilities with Two-Way Tables

## [690743551#2] Financial Market Microstructure Analysis
url: https://www.scribd.com/document/690743551/Financial-Market-Microstructure-Assignment | bucket: quant_trading | score: 22.4 | formula_density: 0.9 | master_overlap: 0.652

In this paper, the authors provide a three-way decomposition of the spread into order processing, inventory, and adverse information components. They show the underlying similarity of various models and provide two approaches to a three-way decomposition of the spread. They show that the existing trade indicator and covariance models fail to decompose the spread fully, for they lump order processing and inventory costs into one category even though these components are different. Inventory and adverse information components are difficult to distinguish because quotes react to trades in the same manner under both. To separate these effects, the authors propose and test two extensions of the basic trade indicator models. The first extension relies on the serial correlation in trade flows. Quote adjustments for inventory reasons tend to be reversed over time, while quote adjustments for adverse information are not. Trade prices also reverse (even if quotes do not), which is a measure of the order processing component. This behavior of quotes and trade

5

prices after a trade is used to model the inventory and order processing costs. The second extension relies on the cross-correlation in trade flows across stocks. This is because liquidity suppliers, such as market makers, hold portfolios of stocks, and they adjust quotes in a stock in response to trades in other stocks in order to hedge inventory. The reaction to trades in other stocks is used to infer the inventory component as distinct from the adverse selection and order processing components. The empirical results yield separate inventory and adverse information components that are sensitive to clustering of transactions and to trade size.

Model

The unobservable fundamental value of the stock in the absence of transaction costs,

V

t,

is modelled as follows:





 

−

+





−

+



,

(1)

where

S

is the constant spread,



is the percentage of the half-spread attributable to adverse selection,





is the

unobserved trade indicator for the bid/ask classification of the transaction price,

P

t

and





is the serially uncorrelated public information shock. Equation (1) decomposes the change in

V

t

into two components. First, the change in

V

t

reflects the private information revealed  by the last trade,







−

and

s

econd, the public information component captured by





.

The quote midpoint,

M

t

,

calculated from the bid-ask quotes that prevail just before a transaction, is adjusted relative to the fundamental value on the basis of accumulated inventory. It is modeled as follows:





 



+

−=

(2)

Where

β

is the proportion of the half-spread attributable to inventory holding costs,

∑

−=

## [953758863#7] Decision Trees and Ensemble Learning Guide
url: https://www.scribd.com/document/953758863/Unit-3-Ml-Material | bucket: ml_models | score: 22.0 | formula_density: 0.0 | master_overlap: 0.363

Now, let’s look at the key properties that make K-means clustering algorithm effective in creating meaningful groups:

•

Similarity Within a Cluster

One of the main things K Means aims for is that all the data points in a cluster should be pretty similar to each other. Imagine a bank that wants to group its customers based on income and debt. If customers within the same cluster have vastly different financial situations, then a one-size-fits-all approach to offers might not work. For example, a customer with high income and high debt might have different needs compared to someone with low income and low debt. By making sure the customers in each cluster are similar, the bank can create more tailored and effective strategies.

•

Differences Between Clusters

Another important aspect is that the clusters themselves should be as distinct from each other as possible. Going back to our bank example, if one cluster consists of high-income, high-debt customers and another cluster has high-income, low-debt customers, the differences between the clusters are clear. This separation helps the bank create different strategies for each group. If the clusters are too similar, it can be challenging to treat them as separate segments, which can make targeted marketing less effective.

14

Applications of K-Means Clustering

Here are some interesting ways K-means clustering is put to work across different fields:

•

Distance Measures

At the heart of K-Means clustering is the concept of distance. Euclidean distance, for example, is a simple straight-line measurement between points and is commonly used in many applications. Manhattan distance, however, follows a grid-like path, much like how you'd navigate city streets. Squared Euclidean distance makes calculations easier by squaring the values, while cosine distance is handy when working with text data because it measures the angle between data vectors. Picking the right distance measure really depends on what kind of  problem you’re solving and the nature of your data.

•

K-Means for Geyser Eruptions

K-Means clustering has even been applied to studying the eruptions of the Old Faithful geyser in Yellowstone. The data collected includes eruption duration and the waiting time between eruptions. By clustering this information, researchers can uncover patterns that help predict the geyser’s behavior. For instance, you might find clusters of similar eruption durations and intervals, which could improve predictions for future eruptions.

•

Customer Segmentation

One of the most popular uses of K-means clustering is for

[customer segmentation.](https://www.simplilearn.com/customer-segmentation-article) From banks to e-commerce, businesses use K-means clustering customer segmentation to group customers  based on their behaviors. For example, in telecom or sports industries, companies can create targeted marketing campaigns by understanding different customer segments better. This allows for personalized offers and communications, boosting customer engagement and satisfaction.

## [934946478#15] Dynamic Odds in Betting Strategy
url: https://www.scribd.com/document/934946478/Price-Equalisation-Method | bucket: betting_pricing | score: 22.0 | formula_density: 0.0 | master_overlap: 0.437

Thus ensuring all the agents get best price before the bookie has the chance to hammer the price down. A great read if you’re interested in betting coups and will certainly open your eyes is Patrick Veitchs’ book ‘Enemy Number One’ Publishing by Racing Post Books ISBN 978-1-905156-70-2 I’m always a bit wary of early morning ‘Gambles’ or ‘Steamers’ as they are known. Many of which are started as a result of form students spotting early value but have no real inside connection to the horse putting them at a great disadvantage. The Pricewise column in the Racing Post is a case in point, whereby everything he tips crashes in price, but is it a real gamble? Well yes and no. It’s a gamble in terms of the  price crashing, but not really an insider gamble. More like a form horse that’s over  priced, and by the time it comes to your attention the value has been eroded anyway.  Now, I’m not knocking this way of betting, but miss the big early price value and it’s doubtful you will ever make it pay long term. Many horses may look great value form wise but in reality who knows what’s going on  behind the scenes with connections and their plans for their horse going forward? I think I’d better stop there before I get into too much trouble! Without going into too much detail I think we all know where I’m coming from? I much prefer to follow the connections/stable of the horse, and following P.E.M is the closest way yet of finding out what horses have a ‘live’ chance of winning without actually having to ask the trainer himself. Just ask yourself one question, how do you think the smaller stables survive? Stable operations are not cheap vehicles to run, even for the top prize winning yards.

P.E.M – Starting Off

## [819141989#8] FBA Video Analysis in Football Course
url: https://www.scribd.com/document/819141989/ANALYST-COURSE-PART-1-1 | bucket: analytics_coaching_injury | score: 22.0 | formula_density: 0.0 | master_overlap: 0.351

This generates both statistical data like the total number of attempts of goal-and a log of categorised video clips, so that analysts can for example examine every attempt on goal to determine whether there are any unexpected patterns.

•

Several commercial companies offer purpose built software to enable this process.

•

Clubs can choose a system to suit their needs and budgets.

Some of the best know providers include:

3 -TELESTRATION

•

Telestrationistheprocessonaddinggraphicannotationstoanimageorvideo.Itswidelyusedbysportsbroadcastingcompaniestoillustratekeypointsofinteresttothetelevisionaudience.

•

Telestratedvideosareoftenincludedinpre-matchpresentationandpost-matchfeedbacktoaidplayer’sunderstandingoftheirresponsibilitiesonthepitch.

range of telestrationpackages are now commercially available. Some of the most widely used include:

4\. Commercial data provider

Inadditiontorecordingandcapturingtheirownperformancedata,analysisdepartmentsalsoobtaindatafromcommercialcompanies.

Here are the two widely used providers:

•

OPTA/STATSPERFORMOptasportsemploysalargeteamofanalyststocollect,storeanddistributedetailedeventdata.Thisdatanotonlyclassifieseacheventdatabytype,butassignseacheventatimestampandx/ycoordinatesidentifyingwhenandwhereonthepitchittookplace.Optaoffersfourtiersofdataservices,rangingfromcoretoadvanced,toprovideoptionstodifferentbudgets.

•

STAT

BOMBStatsbombareananalyticalcompanyspecialisinginfootball.Thecompanyoffersaproprietaryeventdatasetdesignedtoprovidespecificsupporttofootballanalysts,coachesandrecruitmentstaff.Thecompanyalsoprovidedatavisualisationandinsightservicestotheirclients.

5 -AN ANALYSIS DEPARTMENT

•

An analysis department is made up of a:1.Performance analyst2.Opposition analyst3.Set piece analyst4.Data analyst5.Recruitment analyst6.Video analyst

TOPIC 7 -OTHER TYPES OF ANALYSTS

1.

Video analyst

2.

Performance analyst

3.

Opposition analyst

4.

Set-Piece analyst

5.

Data analyst

6.

Recruitment analyst



All these analysts specialize in positions within the field of football analysis. Each role focuses on a specific aspect of the game and provides unique insights to help teams improve their performance. Here's an explanation of each role and how they differ from each other:

1\. Video analysts

Role, responsibilities and difference

•

Role

: Video analysts primarily focus on studying game footage and breaking down video clips to provide valuable insights to the coaching staff and players.

•

Responsibilities:

They analyze game footage to identify patterns, player movements, strategies, and weaknesses in both their own team and their opponents. They also help create video presentations to assist in team meetings and player development.

•

Difference

: While video analysts heavily rely on visual analysis, their main focus is on understanding the game through recorded footage.

2\. Performance analysts

Role, responsibilities and difference

•

Role

: Performance analysts are responsible for tracking and analyzing various performance metrics related to players and teams.

•

Responsibilities

: They gather data during games, practices, and training sessions to assess player and team performance. This includes metrics like player positioning, distance covered, speed, heart rate, and more. They use this data to provide recommendations for optimizing training programs and player performance.

•

Difference

: Performance analysts are concerned with numerical and physiological data to assess physical and physiological aspects of the game.

3\. Opposition analysts

Role, responsibilities and difference

•

Role

: Opposition analysts focus on studying the tactics, strategies, and tendencies of opposing teams.

•

Responsibilities

: They gather and analyze data on the playing style, formations, set plays, and individual player strengths and weaknesses of rival teams. This information helps the coaching staff develop game plans, make tactical adjustments, and exploit the opponent's weaknesses.

•

Difference

## [321520260#4] Digital Options Strategy Overview
url: https://www.scribd.com/document/321520260/Digital-Options | bucket: quant_trading | score: 21.1 | formula_density: 3.39 | master_overlap: 0.361

Digital options are probably one of the very ﬁrst exotics that a lot of banks step into. A bank sells a digitaland puts it on the books as a very aggressive bull spread, say as long 100 call options struck at $100 and short100 call options truck at $100.01. Since the bank already has the capability of pricing and hedging Europeanoptions, it can replicate the digital with them. The payout of the digital and the bull spread is similar, so is thepricing. Delta and all other Greeks are pretty much the same too. Thus it’s the most natural exotic to get intobecause the system can almost already handle it.

3

Besides the static hedging strategy outlined above, the dealer can also hedge his positiondynamically by trading in the underlying asset. With this approach, we need to evaluate thedelta and gamma of a digital (call) option. Assuming

Q

= 1, we have:∆ =

∂C ∂S

=

e

−

rτ

n

(

d

2

)

∂d

2

∂S

=

e

−

rτ

n

(

d

2

)

Sσ

√

τ ,

(2)Γ =

∂

∆

∂S

=

e

−

rτ

n



(

d

2

)(

Sσ

√

τ

)

2

−

e

−

rτ

n

(

d

2

)

S

2

σ

√

τ

=

−

e

−

rτ

d

1

n

(

d

2

)

S

2

σ

2

τ

with

d

1

=

d

2

+

σ

√

τ.

(3)Note that

n



(

x

) =

dn

(

x

)

/dx

=

−

xn

(

x

).The discontinuous nature of the digital option payoﬀ creates peculiar hedging diﬃculties.Digital options are diﬃcult to hedge near expiration because, around the strike, small moves inthe underlying asset price can have very large eﬀects on the value of the option. This reﬂectsthe fact that the absolute value of the delta can be large close to maturity. Additionally, thedigital option delta may exhibit violent changes as the underlying price changes when the optionis close to maturity (that is, the digital option is a high gamma instrument).

4

4 Variations

A number of other digital option structures exist:

•

Asset-or-nothing options, which pay the value of the underlying asset instead of paying apredetermined cash amount if exercised.

•

Digital-gap options, where the payout is the sum deﬁned by the underlying asset priceminus a constant.

•

Super shares (resp. step structures), which pay out the value of the underlying asset(resp. an agreed predetermined amount) only if at expiration the asset price falls in apredetermined range.

•

One-touch options, which pay the predetermined amount if the option goes above or belowduring the option’s life instead of at expiration.

•

## [891833573#27] Sports Betting Strategies Explained
url: https://www.scribd.com/document/891833573/Winning-Sports-Betting-Masaru-Kanemoto | bucket: betting_pricing | score: 21.0 | formula_density: 0.0 | master_overlap: 0.362

basis. Probably the best source of this is SBR (sbrodds.com) whichhas a fairly accurate history of line moves for each of the major books, going back at least 10 years in many sports. Most gamesdon’t see any significant action, meaning the line tends to stayaround where it opens, but pay close attention to games where therewas a substantial difference between the opening and closing lines.When do the initial line moves usually start? What books tend to bebet first – is it the typical Pinnacle/CRIS or some type of alternatebook? Is there typically a line move earlier in the day (often afake/setup line move) put in before the initial move in the correctdirection? How often does the first move tend to indicate acontinuous steam move further towards the closing price, and howbig does this move tend to be?With the answers to these questions in hand you can then decideon what time of day you are likely to want to bet steam. In mostsports this is going to be mid-morning EST on game day as this iswhen most of the major line moves occur, but there can beexceptions. For example, between 2016-2018, a prominent toutknown as Dr. H

\[2\]

released overnight baseball plays to hissubscribers around 15 minutes after the start of the last game on theschedule. Although he did not have a successful 2018, for severalyears prior these plays won big money and did very well against theclosing line. If you were a serious bettor you would have been bestoff just paying for the plays to get the number early but betting thesteam moves resulting from Dr. H releases would have been amassive winner, both in terms of profit and value versus the closingline. Legitimate winning touts are rare but do come up from time totime as we will discuss in Chapter 9, and if you find one that is solidit is often worth either following them or following the plays of thosewho do, which is usually just as good. As part of your betting plan, you also need to decide whatpercentage of your bankroll to bet. This will depend on how big of anadvantage you can expect to have, your risk tolerance, whether youcan replenish your bankroll, and several other factors. Bankroll

management is an important issue that we will discuss in Chapter 10, but for now, a good rule of thumb in steam betting is that at bestyour advantage will be around 2% of money wagered, and a goodstaking strategy is known as half-Kelly, meaning you wager half of the optimal amount that would cause your bankroll to increase asquickly as possible. Following these ideas, a solid bet size is the sizebet such that the

## [861948074#4] XGBoost Mathematical Foundations
url: https://www.scribd.com/document/861948074/XGBoost | bucket: ml_models | score: 21.0 | formula_density: 4.67 | master_overlap: 0.417

∂

2

L

(

y

i

,

log

(

odds

)

i

)

∂

2

log

(

odds

)

i

=

p

i

(

1

−

p

i

)

.

LE Thi KhuyenXGBoost (Extreme Gradient Boosting)Avril 2025 12/18

IntroductionCore ConceptsMathematical FoundationGeneral workﬂow Exercises

Classiﬁcation

Estimation of output at

j

th

-leaf is:

w

∗

j

=



i

∈

I

j

r

i



i

∈

I

j

p

−

i

(

1

−

p

i

) +

λ.

Similarity score in

j

th

-leaf:

Similarity

=



i

∈

I

j

g

i



2



i

∈

I

j

h

i

+

λ

=



i

∈

I

j

r

i



2



i

∈

I

j

p

i

(

1

−

p

i

) +

λ.

Gain of the split:

Gain

=

12



i

∈

I

L

r

i



2



i

∈

I

L

p

i

(

1

−

p

i

) +

λ

+



i

∈

I

R

r

i



2



i

∈

I

R

p

i

(

1

−

p

i

) +

λ

−



i

∈

I

r

i



2



i

∈

I

p

i

(

1

−

p

i

) +

λ



.

LE Thi KhuyenXGBoost (Extreme Gradient Boosting)Avril 2025 13/18

IntroductionCore ConceptsMathematical FoundationGeneral workﬂow Exercises1

Introduction

2

Core Concepts

3

Mathematical Foundation

4

General workﬂow

5

Exercises

LE Thi KhuyenXGBoost (Extreme Gradient Boosting)Avril 2025 14/18

IntroductionCore ConceptsMathematical FoundationGeneral workﬂow Exercises

Regression

1.

Initialize:

Set

ˆ

y

(

0

)

as mean of

y

.2.

For each tree

t

=

1

,

K

:

2.1Compute gradients

g

i

=

−

(

y

i

−

ˆ

y

(

t

−

1

)

i

)

and Hessian

h

i

=

1

for

i

∈

1

,

N

.2.2Build a tree by maximizing Gain value:

•

Evaluate splits using the Gain formula.

•

Assign leaf weights

w

∗

j

=

−



i

∈

I

j

g

i

\|

I

j

\|

+

λ

.2.3Update predictions:

ˆ

y

(

t

)

i

=ˆ

y

(

t

−

1

)

i

+

η

f

t

(

x

i

)

for

i

∈

1

,

N

.3

Stop criterion

: after training

K

trees or when loss function converges.

LE Thi KhuyenXGBoost (Extreme Gradient Boosting)Avril 2025 15/18

IntroductionCore ConceptsMathematical FoundationGeneral workﬂow Exercises

Classiﬁcation

1.

Initialize:

Set

p

(

0

)

i

=

0

.

5

for

i

∈

1

,

N

.2.

For each tree

t

=

1

,

K

:

•

Compute Gradients and Hessians:

g

i

=

p

(

t

−

1

)

i

−

y

i

and

h

i

=

p

(

t

−

## [963963906#6] Closed Form American Option Valuation
url: https://www.scribd.com/document/963963906/Bjerksund-Stensland-Closed-form-valuation-of-american-option | bucket: quant_trading | score: 20.7 | formula_density: 6.44 | master_overlap: 0.356

)

, respectively,where

X \> x

. Concavity of the exercise boundary translates into

(

t

¡

0)

>

(

T

¡

t

)

, which incombination with the ”golden rule”,

(

T

¡

t

)

=

(

t

¡

0) = (

t

¡

0)

=

(

T

¡

0)

, leads to Eq. (16).

CLOSED FORM VALUATION OF AMERICAN OPTIONS 7

(Please insert Table 1 about here.)In all tables, we …x the strike at

K

= 100

. In Table 1, the cost of carry

b

=

¡

0

:

04

.The maximum errors of the ‡at and two-step boundary approximations are 0.06and 0.03, respectively, which occurs for the call with the parameter values

r

= 0

:

08

,

¾

= 0

:

4

,

T

= 0

:

25

, and

S

= 120

. Using the ‡at and the two-step boundary resultsas control variates, the maximum error of the proxy corresponds to an overvaluationof the call by 0.02.(Please insert Table 2 about here.)In Table 2, we …x the cost of carry

b

= 0

:

04

. The maximum error for the ‡atboundary method is 0.07, which occurs for the put with parameter values

r

= 0

:

08

,

¾

= 0

:

20

,

T

= 0

:

5

, and

S

= 100

(i.e., at-the-money). The maximum error for thetwo-step boundary method is 0.04, which occurs for the put with parameter values

r

= 0

:

08

,

¾

= 0

:

40

,

T

= 0

:

25

, and

S

= 80

. This latter parameter case also leads tothe maximum error of the proxy corresponding to an undervaluation of the put by0.03.(Please insert Table 3 about here.)In Table 3, we let the the cost of carry

b

be equal to the interest rate

r

, corre-sponding to the case where the underlying is a non-dividend paying stock. In thiscase, it is well known that early exercise of the American call is non-optimal, henceonly the put is considered. The maximum error for the ‡at boundary method is0.09, which occurs for the parameter values

b

=

r

= 0

:

08

,

¾

= 0

:

40

,

T

= 0

:

25

,and

S

= 90

. The maximum error for the two-step boundary method is 0.04, whichoccurs for parameter values

b

=

r

= 0

:

08

,

¾

= 0

:

20

,

T

= 0

:

5

, and

S

= 100

(i.e.,at-the-money). The former parameter case also leads to the maximum error of theproxy corresponding to an overvaluation of the put by 0.03.(Please insert Table 4 about here.)In Table 4, we …x the parameter values

r

## [39261803#2] Pick and Roll Defense Strategies
url: https://www.scribd.com/document/39261803/Del-Harris-Pick-and-Roll-Defense | bucket: analytics_coaching_injury | score: 20.0 | formula_density: 0.0 | master_overlap: 0.391

Scouting will tell you whether it is worth the risk to go under specific ballhandlers. Obviously, it is safer to play an angle to contain on the picker and to go under when possible as this makes penetration difficult.

•

You must evaluate quickly the abilities of the ballhandler. Is he a shooter or a penetrator primarily? This will determine the over/under priority for his

defender. If he is a star and both, then trapping may be in order.

•

Evaluate quickly the ability of the picker. Is he a roller or a pop and shoot player primarily? If he is a pop/shoot, then the aggressive coverages on the ball favor him since it will generally call for a rotation by another player asthe aggressive defender can’t get back to prevent the shot.

•

If the picker is a roller, then the less aggressive angle coverage can allow hisdefender to plug the middle better and make it harder to get the roll pass.

•

Do they have a player in the low post as the pick/roll is set? If so, there ishelp behind the pick and roll and the aggressive coverage on the ball has a better safety valve.

•

If there is no player in the post and thus the offense is spread in an openattack, then it is difficult to use an aggressive show or trap because there islittle help at the basket to defend the roll.

•

When a team starts with a man in the low post and quickly rolls him up or outto the perimeter as the pick/roll is set, his defender must yell out a signal suchas “Lift” or “Clear” to alert the picker defender in the event he is supposed touse an aggressive coverage.

•

The picker defender must learn to be vocal. He has to call out Help Right or Help Left because many pickers will start to pick one side and then quicklychange angles.

•

The picker should call out the type of coverage as well when at all possible,even though the game plan should be clear.

•

Don’t allow the ballhandler to reject the screen and get to the open space awayfrom your help. Push to the help.

•

Keep coming

, especially when you get hit by the pick. It is your job to try to

catch up and square back up

on the ball.

•

Late Switching.

When it becomes obvious that the ball defender will not beable to catch up and is badly beaten, the picker defender can call for a lateswitch by calling “late”.

•

When you switch

## [1019141524#0] Digital Option
url: https://www.scribd.com/document/1019141524/Digital-Option | bucket: quant_trading | score: 20.0 | formula_density: 8.67 | master_overlap: 0.472

Open navigation menu [](https://www.scribd.com/)

# Digital Option

0% found this document useful (0 votes)

6 views2 pages

The document discusses solving the Black Scholes Partial Differential Equation (PDE) for pricing Digital/Binary Options, starting with a recap of the BS PDE. It outlines the transformation o…

## Uploaded by

Purnendu Maity

You are on page 1
2

Once you are able to solve the Black Scholes PDE for simple CALL and PUT options you can also solve for more complex derivatives. Today we will be looking at solving the Equation for pricing a

Digital/Binary Option. But let’s do a quick recap first:

\- W(x,0) =





Z(x,0) =





f(





),

-

∞ < x < ∞

Now here my Final Payoff is that of a Digital where I will be receiving $D if at time, t=T, spot S >Strike K, this can also be written as, D\*{H(S-K) =

,

}

H(.) is called the Heaviside Function. W(x,0) =





f(





),



D







{







=



D







{







Now we can use the generalized solution to the Diffusion Equation

W(x,t) =

√ 

∫









dy Let z = (y-x)/

√ 

, z

√ 

\+ x = y, dz

√ 

= dy W(x,t) =

√ 

∫√    









dz

√ 

=

√ 

∫√    









dz (The function W(x, 0) makes sense only when it is > 0







>0,







, x >0 )

W(x,t) =





√ 

∫



√   







dz Change of limits:- y->0, z-> - (x)/

√ 

BS PDE :-



\+









 







\+





–

rV = 0

Let S =





and t =T -







, -

∞ < x < ∞, 0 < τ <









V(S,t) =K

Z(x,τ) =

KZ(ln(S/K),

















) Let c =







Let Z(x,τ) =









W(x,τ),

a =-0.5(c-1) and b =-0.25











=









, -

∞ < x < ∞, 0 < τ <









W(x,t) =





√ 

∫



√    √ 







dz W(x,t) =









√ 

∫



√   √ 







dz =





## [1016072429#10] Information, Prices and Efficiency in An Online Betting Market
url: https://www.scribd.com/document/1016072429/Information-Prices-and-Efficiency-in-an-Online-Betting-Market | bucket: betting_pricing | score: 19.9 | formula_density: 5.94 | master_overlap: 0.621

ij

)

.

10

FIGURE 1: Betting market efﬁciency test

p

-values by division and season

Notes.- shows

p

-values of the

F

-test for restriction

H

0

:

β

h

=

β

a

=

β

z

=

0, for estimates of Equation (1) by divisionand season for the reduced sample of 13 bookmakers.

11

FIGURE 2: Estimated bookmaker commission rates on markets since the 2010/11 season

(a) Premier League(b) Championship(c) League 1 (d) League 2

Notes: dashed lines indicate 95% conﬁdence intervals of the differences from the 2010/11 season, estimated withstandard errors robust to clusters at the match level.

12

## [1100624028#3] substitution.pdf
url: https://www.scribd.com/document/1100624028/substitution-pdf | bucket: advanced_stats | score: 19.3 | formula_density: 12.89 | master_overlap: 0.0

00󰁡󰁮󰁤󰁓D(

λ

󰁼

󰁹

)=0

󰀮

05.󰁔󰁨󰁥  󰁰󰁯󰁳󰁴󰁥󰁲󰁩󰁯󰁲󰁤󰁥󰁮󰁳󰁩󰁴󰁹󰁯󰁦

λ

󰁩󰁳󰁰󰁲󰁯󰁶󰁩󰁤󰁥󰁤󰁩󰁮F󰁩󰁧󰁵󰁲󰁥2.󰁗󰁥󰁳󰁥󰁥󰁴󰁨󰁡󰁴󰁴󰁨󰁥󰁰󰁯󰁳󰁴󰁥󰁲󰁩󰁯󰁲󰁤󰁩󰁳󰁴󰁲󰁩󰁢󰁵󰁴󰁩󰁯󰁮󰁩󰁳  14

Millions of documents at your fingertips, ad-free Subscribe with a free trial

󰁲󰁯󰁵󰁧󰁨󰁬󰁹󰁳󰁹󰁭󰁭󰁥󰁴󰁲󰁩󰁣.I󰁮󰁣󰁯󰁭󰁰󰁡󰁲󰁩󰁳󰁯󰁮󰁴󰁯󰁴󰁨󰁥󰁳󰁵󰁢󰁪󰁥󰁣󰁴󰁩󰁶󰁥󰁰󰁲󰁩󰁯󰁲󰁤󰁩󰁳󰁴󰁲󰁩󰁢󰁵󰁴󰁩󰁯󰁮󰁦󰁯󰁲

λ

󰁷󰁨󰁩󰁣󰁨󰁨󰁡󰁤   󰁭󰁥󰁡󰁮E(

λ

)=0

󰀮

92,󰁴󰁨󰁥󰁰󰁯󰁳󰁴󰁥󰁲󰁩󰁯󰁲󰁤󰁩󰁳󰁴󰁲󰁩󰁢󰁵󰁴󰁩󰁯󰁮󰁩󰁳󰁭󰁯󰁲󰁥󰁣󰁯󰁮󰁣󰁥󰁮󰁴󰁲󰁡󰁴󰁥󰁤󰁡󰁮󰁤󰁳󰁨󰁩󰁦󰁴󰁥󰁤󰁦󰁵󰁲󰁴󰁨󰁥󰁲󰁴󰁯󰁴󰁨󰁥  󰁲󰁩󰁧󰁨󰁴.󰁔󰁨󰁥󰁭󰁡󰁩󰁮󰁭󰁥󰁳󰁳󰁡󰁧󰁥󰁩󰁮󰁶󰁯󰁬󰁶󰁩󰁮󰁧

λ

󰁩󰁳󰁡󰁳󰁥󰁸󰁰󰁥󰁣󰁴󰁥󰁤-󰁷󰁩󰁴󰁨󰁥󰁶󰁥󰁲󰁹󰁴󰁨󰁩󰁮󰁧󰁥󰁬󰁳󰁥󰁢󰁥󰁩󰁮󰁧󰁥󰁱󰁵󰁡󰁬(󰁩.󰁥.

β

󰀰

󰁴

=

β

󰀱

󰁴

=0),󰁴󰁨󰁥󰁳󰁴󰁲󰁯󰁮󰁧󰁥󰁲󰁴󰁥󰁡󰁭󰁩󰁳󰁭󰁯󰁲󰁥󰁬󰁩󰁫󰁥󰁬󰁹󰁴󰁯󰁳󰁣󰁯󰁲󰁥󰁴󰁨󰁥󰁮󰁥󰁸󰁴󰁧󰁯󰁡󰁬.󰁐󰁵󰁴󰁴󰁩󰁮󰁧󰁴󰁨󰁩󰁳󰁩󰁮󰁴󰁯   󰁧󰁲󰁥󰁡󰁴󰁥󰁲󰁣󰁯󰁮󰁴󰁥󰁸󰁴,󰁩󰁭󰁡󰁧󰁩󰁮󰁥󰁴󰁨󰁡󰁴󰁴󰁨󰁥󰁴󰁲󰁡󰁩󰁬󰁩󰁮󰁧󰁴󰁥󰁡󰁭󰁩󰁳󰁥󰁸󰁰󰁥󰁣󰁴󰁥󰁤󰁴󰁯󰁤󰁥󰁦󰁥󰁡󰁴󰁴󰁨󰁥󰁬󰁥󰁡󰁤󰁩󰁮󰁧󰁴󰁥󰁡󰁭󰁢󰁹   󰁯󰁮󰁥󰁧󰁯󰁡󰁬(󰁩.󰁥.

󰁺

=1).󰁔󰁨󰁥󰁮   󰋆

λ󰁺

=1

󰀮

00󰁡󰁮󰁤󰁴󰁨󰁥󰁰󰁲󰁯󰁢󰁡󰁢󰁩󰁬󰁩󰁴󰁹󰁴󰁨󰁡󰁴󰁴󰁨󰁥󰁮󰁥󰁸󰁴󰁧󰁯󰁡󰁬󰁩󰁳󰁳󰁣󰁯󰁲󰁥󰁤󰁢󰁹󰁴󰁨󰁥  󰁴󰁲󰁡󰁩󰁬󰁩󰁮󰁧󰁴󰁥󰁡󰁭󰁩󰁳

󰁰

=󰁥󰁸󰁰(1

󰀮

00)

󰀯

(1+󰁥󰁸󰁰(1

󰀮

00))=0

󰀮

73. F󰁩󰁧󰁵󰁲󰁥2:󰁔󰁨󰁥󰁰󰁯󰁳󰁴󰁥󰁲󰁩󰁯󰁲󰁤󰁥󰁮󰁳󰁩󰁴󰁹󰁯󰁦

λ

󰁢󰁡󰁳󰁥󰁤󰁯󰁮󰁴󰁨󰁥B󰁡󰁹󰁥󰁳󰁩󰁡󰁮󰁬󰁯󰁧󰁩󰁳󰁴󰁩󰁣󰁲󰁥󰁧󰁲󰁥󰁳󰁳󰁩󰁯󰁮󰁭󰁯󰁤󰁥󰁬(3). 󰁗󰁥󰁮󰁯󰁷󰁴󰁵󰁲󰁮󰁯󰁵󰁲󰁡󰁴󰁴󰁥󰁮󰁴󰁩󰁯󰁮󰁴󰁯󰁴󰁨󰁥󰁰󰁡󰁲󰁡󰁭󰁥󰁴󰁥󰁲

β

󰀰

󰁴

+

β

󰀱

󰁴

󰁳

󰁷󰁨󰁩󰁣󰁨󰁲󰁥󰁬󰁡󰁴󰁥󰁳󰁴󰁨󰁥󰁣󰁯󰁭󰁢󰁩󰁮󰁥󰁤󰁥󰁥󰁣󰁴  󰁯󰁦󰁴󰁨󰁥󰁴󰁩󰁭󰁥󰁯󰁦󰁴󰁨󰁥󰁭󰁡󰁴󰁣󰁨

󰁴

󰁡󰁮󰁤󰁴󰁨󰁥󰁳󰁵󰁢󰁳󰁴󰁩󰁴󰁵󰁴󰁩󰁯󰁮󰁡󰁤󰁶󰁡󰁮󰁴󰁡󰁧󰁥

󰁳

󰁴󰁯󰁴󰁨󰁥󰁰󰁲󰁯󰁢󰁡󰁢󰁩󰁬󰁩󰁴󰁹󰁴󰁨󰁡󰁴󰁴󰁨󰁥  󰁴󰁲󰁡󰁩󰁬󰁩󰁮󰁧󰁴󰁥󰁡󰁭󰁳󰁣󰁯󰁲󰁥󰁳󰁴󰁨󰁥󰁮󰁥󰁸󰁴󰁧󰁯󰁡󰁬󰁷󰁨󰁥󰁮󰁴󰁥󰁡󰁭󰁳󰁡󰁲󰁥󰁥󰁱󰁵󰁡󰁬󰁬󰁹󰁭󰁡󰁴󰁣󰁨󰁥󰁤(󰁩.󰁥.

󰁺

=0).F󰁩󰁧󰁵󰁲󰁥3   󰁰󰁲󰁯󰁶󰁩󰁤󰁥󰁳󰁰󰁯󰁳󰁴󰁥󰁲󰁩󰁯󰁲󰁭󰁥󰁡󰁮󰁳󰁯󰁦

β

󰀰

󰁴

+

β

󰀱

󰁴

󰁳

󰁩󰁮󰁴󰁨󰁥󰁳󰁥󰁣󰁯󰁮󰁤󰁨󰁡󰁬󰁦󰁦󰁯󰁲󰁥󰁡󰁣󰁨󰁯󰁦

󰁳

=

−

1

󰀬

0

󰀬

1.I󰁮󰁴󰁨󰁥  󰁰󰁬󰁯󰁴󰁣󰁯󰁲󰁲󰁥󰁳󰁰󰁯󰁮󰁤󰁩󰁮󰁧󰁴󰁯

󰁳

=0,󰁷󰁥󰁲󰁳󰁴󰁯󰁢󰁳󰁥󰁲󰁶󰁥󰁴󰁨󰁡󰁴󰁴󰁨󰁥󰁣󰁯󰁲󰁲󰁥󰁬󰁡󰁴󰁩󰁯󰁮󰁳󰁴󰁲󰁵󰁣󰁴󰁵󰁲󰁥󰁩󰁮󰁴󰁲󰁯󰁤󰁵󰁣󰁥󰁤󰁩󰁮   󰁴󰁨󰁥󰁰󰁲󰁩󰁯󰁲󰁳󰁰󰁥󰁣󰁩󰁣󰁡󰁴󰁩󰁯󰁮(4)󰁷󰁡󰁳󰁳󰁵󰁣󰁣󰁥󰁳󰁳󰁦󰁵󰁬󰁩󰁮󰁳󰁭󰁯󰁯󰁴󰁨󰁩󰁮󰁧󰁴󰁨󰁥

β

󰀰

󰁴

󰁥󰁳󰁴󰁩󰁭󰁡󰁴󰁥󰁳󰁷󰁨󰁥󰁮󰁣󰁯󰁭󰁰󰁡󰁲󰁥󰁤   󰁴󰁯󰁴󰁨󰁥󰁥󰁸󰁴󰁲󰁥󰁭󰁥󰁶󰁡󰁲󰁩󰁡󰁢󰁩󰁬󰁩󰁴󰁹󰁯󰁢󰁳󰁥󰁲󰁶󰁥󰁤󰁩󰁮F󰁩󰁧󰁵󰁲󰁥1.F󰁲󰁯󰁭󰁡󰁰󰁲󰁡󰁣󰁴󰁩󰁣󰁡󰁬󰁰󰁯󰁩󰁮󰁴󰁯󰁦󰁶󰁩󰁥󰁷,󰁴󰁨󰁥󰁰󰁬󰁯󰁴󰁳  󰁲󰁥󰁶󰁥󰁡󰁬󰁰󰁲󰁡󰁣󰁴󰁩󰁣󰁥󰁳󰁡󰁮󰁤󰁣󰁯󰁮󰁳󰁥󰁱󰁵󰁥󰁮󰁣󰁥󰁳󰁦󰁯󰁲󰁴󰁨󰁥󰁧󰁡󰁭󰁥󰁯󰁦󰁳󰁯󰁣󰁣󰁥󰁲.󰁔󰁨󰁥󰁰󰁯󰁳󰁩󰁴󰁩󰁶󰁥󰁥󰁳󰁴󰁩󰁭󰁡󰁴󰁥󰁳󰁩󰁮F󰁩󰁧󰁵󰁲󰁥3   󰁳󰁵󰁧󰁧󰁥󰁳󰁴󰁴󰁨󰁡󰁴󰁤󰁵󰁲󰁩󰁮󰁧󰁴󰁨󰁥󰁳󰁥󰁣󰁯󰁮󰁤󰁨󰁡󰁬󰁦󰁴󰁨󰁥󰁲󰁥󰁩󰁳󰁡󰁧󰁯󰁡󰁬󰁳󰁣󰁯󰁲󰁩󰁮󰁧󰁡󰁤󰁶󰁡󰁮󰁴󰁡󰁧󰁥󰁰󰁲󰁯󰁶󰁩󰁤󰁥󰁤󰁴󰁯󰁴󰁨󰁥󰁴󰁲󰁡󰁩󰁬󰁩󰁮󰁧   󰁴󰁥󰁡󰁭.󰁗󰁨󰁹󰁭󰁩󰁧󰁨󰁴󰁴󰁨󰁩󰁳󰁢󰁥?󰁏󰁮󰁥󰁥󰁸󰁰󰁬󰁡󰁮󰁡󰁴󰁩󰁯󰁮󰁩󰁳󰁴󰁡󰁣󰁴󰁩󰁣󰁡󰁬.󰁐󰁥󰁲󰁨󰁡󰁰󰁳󰁭󰁡󰁮󰁡󰁧󰁥󰁲󰁳󰁯󰁦󰁴󰁥󰁡󰁭󰁳󰁴󰁨󰁡󰁴󰁡󰁲󰁥  󰁬󰁥󰁡󰁤󰁩󰁮󰁧󰁩󰁮󰁳󰁴󰁲󰁵󰁣󰁴󰁰󰁬󰁡󰁹󰁥󰁲󰁳󰁴󰁯󰁰󰁬󰁡󰁹󰁣󰁡󰁵󰁴󰁩󰁯󰁵󰁳󰁬󰁹,󰁴󰁯󰁳󰁴󰁡󰁹󰁢󰁡󰁣󰁫,󰁡󰁮󰁤󰁣󰁯󰁮󰁳󰁥󰁱󰁵󰁥󰁮󰁴󰁬󰁹󰁴󰁨󰁥󰁬󰁥󰁡󰁤󰁩󰁮󰁧󰁴󰁥󰁡󰁭    15

Millions of documents at your fingertips, ad-free Subscribe with a free trial

󰁩󰁳󰁤󰁥󰁦󰁥󰁮󰁤󰁩󰁮󰁧󰁭󰁯󰁲󰁥󰁴󰁨󰁡󰁮󰁡󰁴󰁴󰁡󰁣󰁫󰁩󰁮󰁧.I󰁮󰁴󰁨󰁥󰁳󰁥󰁳󰁩󰁴󰁵󰁡󰁴󰁩󰁯󰁮󰁳,󰁴󰁨󰁥󰁴󰁲󰁡󰁩󰁬󰁩󰁮󰁧󰁴󰁥󰁡󰁭󰁩󰁳󰁭󰁯󰁲󰁥󰁬󰁩󰁫󰁥󰁬󰁹󰁴󰁯   󰁳󰁣󰁯󰁲󰁥󰁴󰁨󰁥󰁮󰁥󰁸󰁴󰁧󰁯󰁡󰁬.A󰁮󰁯󰁴󰁨󰁥󰁲󰁥󰁸󰁰󰁬󰁡󰁮󰁡󰁴󰁩󰁯󰁮󰁩󰁳󰁰󰁳󰁹󰁣󰁨󰁯󰁬󰁯󰁧󰁩󰁣󰁡󰁬.󰁐󰁥󰁲󰁨󰁡󰁰󰁳󰁴󰁥󰁡󰁭󰁳󰁴󰁨󰁡󰁴󰁡󰁲󰁥󰁬󰁥󰁡󰁤󰁩󰁮󰁧   󰁡󰁲󰁥󰁦󰁥󰁡󰁲󰁦󰁵󰁬󰁯󰁦󰁧󰁩󰁶󰁩󰁮󰁧󰁵󰁰󰁴󰁨󰁥󰁬󰁥󰁡󰁤,󰁡󰁮󰁤󰁨󰁥󰁮󰁣󰁥󰁰󰁬󰁡󰁹󰁷󰁩󰁴󰁨󰁴󰁨󰁥󰁣󰁡󰁵󰁴󰁩󰁯󰁵󰁳󰁣󰁨󰁡󰁲󰁡󰁣󰁴󰁥󰁲󰁩󰁳󰁴󰁩󰁣󰁳󰁤󰁥󰁳󰁣󰁲󰁩󰁢󰁥󰁤   󰁰󰁲󰁥󰁶󰁩󰁯󰁵󰁳󰁬󰁹.I󰁮󰁡󰁮󰁹󰁣󰁡󰁳󰁥,󰁴󰁨󰁥󰁭󰁥󰁳󰁳󰁡󰁧󰁥󰁩󰁳󰁣󰁬󰁥󰁡󰁲-󰁴󰁥󰁡󰁭󰁳󰁴󰁨󰁡󰁴󰁡󰁲󰁥󰁬󰁥󰁡󰁤󰁩󰁮󰁧󰁳󰁨󰁯󰁵󰁬󰁤󰁮󰁯󰁴󰁰󰁬󰁡󰁹󰁡󰁳  󰁴󰁨󰁯󰁵󰁧󰁨󰁴󰁨󰁥󰁹󰁡󰁲󰁥󰁬󰁥󰁡󰁤󰁩󰁮󰁧.G󰁥󰁮󰁥󰁲󰁡󰁬󰁬󰁹,󰁴󰁨󰁥󰁹󰁳󰁨󰁯󰁵󰁬󰁤󰁡󰁤󰁯󰁰󰁴󰁴󰁨󰁥󰁳󰁡󰁭󰁥󰁳󰁴󰁹󰁬󰁥󰁴󰁨󰁡󰁴󰁡󰁬󰁬󰁯󰁷󰁥󰁤󰁴󰁨󰁥󰁭󰁴󰁯   󰁯󰁢󰁴󰁡󰁩󰁮󰁴󰁨󰁥󰁬󰁥󰁡󰁤.󰁔󰁨󰁥󰁴󰁡󰁣󰁴󰁩󰁣󰁡󰁬󰁡󰁮󰁤󰁰󰁳󰁹󰁣󰁨󰁯󰁬󰁯󰁧󰁩󰁣󰁡󰁬󰁥󰁸󰁰󰁬󰁡󰁮󰁡󰁴󰁩󰁯󰁮󰁳󰁡󰁲󰁥󰁡󰁬󰁳󰁯󰁲󰁥󰁬󰁥󰁶󰁡󰁮󰁴󰁴󰁯󰁴󰁨󰁥󰁴󰁲󰁡󰁩󰁬󰁩󰁮󰁧   󰁴󰁥󰁡󰁭.󰁔󰁨󰁥󰁴󰁲󰁡󰁩󰁬󰁩󰁮󰁧󰁴󰁥󰁡󰁭󰁭󰁡󰁹󰁢󰁥󰁴󰁡󰁫󰁩󰁮󰁧󰁣󰁨󰁡󰁮󰁣󰁥󰁳,󰁰󰁬󰁡󰁹󰁩󰁮󰁧󰁦󰁥󰁡󰁲󰁬󰁥󰁳󰁳󰁡󰁮󰁤󰁡󰁴󰁴󰁡󰁣󰁫󰁩󰁮󰁧. F󰁩󰁧󰁵󰁲󰁥3:󰁐󰁯󰁳󰁴󰁥󰁲󰁩󰁯󰁲󰁭󰁥󰁡󰁮󰁳󰁯󰁦󰁴󰁨󰁥󰁰󰁡󰁲󰁡󰁭󰁥󰁴󰁥󰁲󰁳

β

󰀰

󰁴

+

β

󰀱

󰁴

󰁳

󰁢󰁡󰁳󰁥󰁤󰁯󰁮󰁴󰁨󰁥B󰁡󰁹󰁥󰁳󰁩󰁡󰁮󰁬󰁯󰁧󰁩󰁳󰁴󰁩󰁣󰁲󰁥󰁧󰁲󰁥󰁳-  󰁳󰁩󰁯󰁮󰁭󰁯󰁤󰁥󰁬(3)󰁦󰁯󰁲󰁴󰁨󰁥󰁳󰁥󰁣󰁯󰁮󰁤󰁨󰁡󰁬󰁦󰁯󰁦󰁰󰁬󰁡󰁹.󰁔󰁨󰁥󰁴󰁨󰁲󰁥󰁥󰁰󰁬󰁯󰁴󰁳󰁣󰁯󰁲󰁲󰁥󰁳󰁰󰁯󰁮󰁤󰁴󰁯󰁴󰁨󰁥󰁴󰁨󰁥󰁳󰁵󰁢󰁳󰁴󰁩󰁴󰁵󰁴󰁩󰁯󰁮   󰁣󰁯󰁶󰁡󰁲󰁩󰁡󰁴󰁥

󰁳

=

−

1

󰀬

0

󰀬

1.󰁔󰁨󰁥󰁬󰁩󰁮󰁥󰁳

β

󰀰

󰁴

+

β

󰀱

󰁴

󰁳

=0󰁡󰁲󰁥󰁳󰁵󰁰󰁥󰁲󰁩󰁭󰁰󰁯󰁳󰁥󰁤󰁡󰁳󰁷󰁥󰁬󰁬󰁡󰁳󰁴󰁨󰁥95󰁰󰁥󰁲󰁣󰁥󰁮󰁴  󰁰󰁯󰁳󰁴󰁥󰁲󰁩󰁯󰁲󰁩󰁮󰁴󰁥󰁲󰁶󰁡󰁬󰁳. F󰁲󰁯󰁭F󰁩󰁧󰁵󰁲󰁥3,󰁷󰁥󰁡󰁲󰁥󰁡󰁬󰁳󰁯󰁡󰁢󰁬󰁥󰁴󰁯󰁱󰁵󰁡󰁮󰁴󰁩󰁦󰁹󰁴󰁨󰁥󰁳󰁣󰁯󰁲󰁩󰁮󰁧󰁥󰁥󰁣󰁴󰁤󰁵󰁥󰁴󰁯󰁴󰁨󰁥󰁴󰁩󰁭󰁥󰁯󰁦󰁴󰁨󰁥  󰁭󰁡󰁴󰁣󰁨󰁡󰁮󰁤󰁴󰁨󰁥󰁳󰁵󰁢󰁳󰁴󰁩󰁴󰁵󰁴󰁩󰁯󰁮󰁣󰁯󰁶󰁡󰁲󰁩󰁡󰁴󰁥

󰁳

.󰁗󰁥󰁯󰁢󰁳󰁥󰁲󰁶󰁥󰁴󰁨󰁡󰁴

β

󰀰

󰁴

≈

0

󰀮

2󰁦󰁯󰁲󰁭󰁯󰁳󰁴󰁯󰁦󰁴󰁨󰁥󰁳󰁥󰁣󰁯󰁮󰁤   󰁨󰁡󰁬󰁦.󰁗󰁩󰁴󰁨

β

󰀰

󰁴

=0

󰀮

2,󰁴󰁨󰁥󰁰󰁲󰁯󰁢󰁡󰁢󰁩󰁬󰁩󰁴󰁹󰁴󰁨󰁡󰁴󰁴󰁨󰁥󰁴󰁲󰁡󰁩󰁬󰁩󰁮󰁧󰁴󰁥󰁡󰁭󰁴󰁥󰁡󰁭󰁳󰁣󰁯󰁲󰁥󰁳󰁴󰁨󰁥󰁮󰁥󰁸󰁴󰁧󰁯󰁡󰁬󰁩󰁳󰁡   󰁳󰁵󰁢󰁳󰁴󰁡󰁮󰁴󰁩󰁡󰁬

󰁰

=󰁥󰁸󰁰(0

󰀮

2)

󰀯

(1+󰁥󰁸󰁰(0

󰀮

2))=0

󰀮

55.A󰁬󰁳󰁯,󰁩󰁴󰁡󰁰󰁰󰁥󰁡󰁲󰁳󰁴󰁨󰁡󰁴󰁴󰁨󰁥󰁰󰁬󰁯󰁴󰁤󰁩󰁰󰁳󰁳󰁬󰁩󰁧󰁨󰁴󰁬󰁹   󰁦󰁲󰁯󰁭󰁲󰁯󰁵󰁧󰁨󰁬󰁹󰁴󰁨󰁥50-󰁭󰁩󰁮󰁵󰁴󰁥󰁭󰁡󰁲󰁫󰁡󰁮󰁤󰁤󰁩󰁰󰁳󰁡󰁧󰁡󰁩󰁮󰁦󰁲󰁯󰁭󰁲󰁯󰁵󰁧󰁨󰁬󰁹󰁴󰁨󰁥80-󰁭󰁩󰁮󰁵󰁴󰁥󰁭󰁡󰁲󰁫.A    󰁰󰁯󰁳󰁳󰁩󰁢󰁬󰁥󰁥󰁸󰁰󰁬󰁡󰁮󰁡󰁴󰁩󰁯󰁮󰁩󰁳󰁴󰁨󰁡󰁴󰁴󰁨󰁥󰁭󰁡󰁮󰁡󰁧󰁥󰁲󰁯󰁦󰁴󰁨󰁥󰁴󰁲󰁡󰁩󰁬󰁩󰁮󰁧󰁴󰁥󰁡󰁭󰁰󰁲󰁯󰁶󰁩󰁤󰁥󰁳󰁡󰁮󰁩󰁮󰁳󰁰󰁩󰁲󰁩󰁮󰁧󰁴󰁡󰁬󰁫󰁡󰁴  󰁨󰁡󰁬󰁦󰁴󰁩󰁭󰁥,󰁢󰁵󰁴󰁴󰁨󰁥󰁭󰁯󰁴󰁩󰁶󰁡󰁴󰁩󰁯󰁮󰁢󰁥󰁧󰁩󰁮󰁳󰁴󰁯󰁷󰁥󰁡󰁲󰁯󰁢󰁥󰁹󰁯󰁮󰁤

󰁴

=50.A󰁬󰁳󰁯,󰁢󰁥󰁹󰁯󰁮󰁤

󰁴

=80,󰁴󰁨󰁥  󰁡󰁧󰁧󰁲󰁥󰁳󰁳󰁩󰁶󰁥󰁡󰁴󰁴󰁡󰁣󰁫󰁩󰁮󰁧󰁳󰁴󰁹󰁬󰁥󰁡󰁤󰁯󰁰󰁴󰁥󰁤󰁢󰁹󰁴󰁨󰁥󰁴󰁲󰁡󰁩󰁬󰁩󰁮󰁧󰁴󰁥󰁡󰁭󰁢󰁥󰁣󰁯󰁭󰁥󰁳󰁯󰁶󰁥󰁲󰁬󰁹󰁡󰁧󰁧󰁲󰁥󰁳󰁳󰁩󰁶󰁥󰁴󰁯󰁴󰁨󰁥  󰁥󰁸󰁴󰁥󰁮󰁴󰁴󰁨󰁡󰁴󰁴󰁨󰁥󰁹󰁢󰁥󰁣󰁯󰁭󰁥󰁭󰁯󰁲󰁥󰁶󰁵󰁬󰁮󰁥󰁲󰁡󰁢󰁬󰁥󰁴󰁯󰁴󰁨󰁥󰁣󰁯󰁵󰁮󰁴󰁥󰁲-󰁡󰁴󰁴󰁡󰁣󰁫. 󰁗󰁥󰁮󰁯󰁷󰁣󰁯󰁮󰁳󰁩󰁤󰁥󰁲󰁴󰁨󰁥󰁰󰁡󰁲󰁡󰁭󰁥󰁴󰁥󰁲

β

󰀱

󰁴

󰁷󰁨󰁩󰁣󰁨󰁷󰁡󰁳󰁴󰁨󰁥󰁩󰁮󰁩󰁴󰁩󰁡󰁬󰁦󰁯󰁣󰁵󰁳󰁯󰁦󰁯󰁵󰁲󰁩󰁮󰁶󰁥󰁳󰁴󰁩󰁧󰁡󰁴󰁩󰁯󰁮.󰁗󰁥  󰁡󰁲󰁥󰁩󰁮󰁴󰁥󰁲󰁥󰁳󰁴󰁥󰁤󰁩󰁮󰁴󰁨󰁥󰁲󰁥󰁬󰁡󰁴󰁩󰁯󰁮󰁳󰁨󰁩󰁰󰁢󰁥󰁴󰁷󰁥󰁥󰁮󰁴󰁨󰁥󰁳󰁵󰁢󰁳󰁴󰁩󰁴󰁵󰁴󰁩󰁯󰁮󰁴󰁩󰁭󰁥

󰁴

󰁡󰁮󰁤󰁴󰁨󰁥󰁰󰁲󰁯󰁢󰁡󰁢󰁩󰁬󰁩󰁴󰁹󰁴󰁨󰁡󰁴  󰁴󰁨󰁥󰁴󰁲󰁡󰁩󰁬󰁩󰁮󰁧󰁴󰁥󰁡󰁭󰁳󰁣󰁯󰁲󰁥󰁳󰁴󰁨󰁥󰁮󰁥󰁸󰁴󰁧󰁯󰁡󰁬.󰁔󰁨󰁥󰁤󰁥󰁴󰁡󰁩󰁬󰁥󰁤󰁥󰁥󰁣󰁴󰁳󰁤󰁵󰁥󰁴󰁯

β

󰀱

󰁴

󰁡󰁲󰁥󰁮󰁯󰁴󰁥󰁡󰁳󰁩󰁬󰁹󰁡󰁳󰁳󰁥󰁳󰁳󰁥󰁤   󰁦󰁲󰁯󰁭F󰁩󰁧󰁵󰁲󰁥3󰁡󰁳󰁴󰁨󰁥󰁰󰁬󰁯󰁴󰁳󰁣󰁯󰁲󰁲󰁥󰁳󰁰󰁯󰁮󰁤󰁩󰁮󰁧󰁴󰁯

󰁳

=

−

1

󰀬

0

󰀬

1󰁡󰁲󰁥󰁳󰁩󰁭󰁩󰁬󰁡󰁲.󰁐󰁯󰁳󰁴󰁥󰁲󰁩󰁯󰁲󰁭󰁥󰁡󰁮󰁳󰁦󰁯󰁲

β

󰀱

󰁴

16

Millions of documents at your fingertips, ad-free Subscribe with a free trial

󰁩󰁮󰁴󰁨󰁥󰁳󰁥󰁣󰁯󰁮󰁤󰁨󰁡󰁬󰁦󰁯󰁦󰁡󰁭󰁡󰁴󰁣󰁨󰁡󰁲󰁥󰁧󰁩󰁶󰁥󰁮󰁩󰁮F󰁩󰁧󰁵󰁲󰁥4.󰁔󰁨󰁥󰁮󰁯󰁴󰁥󰁷󰁯󰁲󰁴󰁨󰁹󰁦󰁥󰁡󰁴󰁵󰁲󰁥󰁯󰁦F󰁩󰁧󰁵󰁲󰁥4󰁩󰁳  󰁴󰁨󰁡󰁴󰁴󰁨󰁥󰁥󰁳󰁴󰁩󰁭󰁡󰁴󰁥󰁳󰁡󰁲󰁥󰁮󰁯󰁴󰁤󰁩󰁳󰁣󰁥󰁲󰁮󰁩󰁢󰁬󰁥󰁦󰁲󰁯󰁭󰁺󰁥󰁲󰁯󰁷󰁨󰁥󰁮󰁬󰁯󰁯󰁫󰁩󰁮󰁧󰁡󰁴󰁴󰁨󰁥95󰁰󰁥󰁲󰁣󰁥󰁮󰁴󰁰󰁯󰁳󰁴󰁥󰁲󰁩󰁯󰁲  󰁩󰁮󰁴󰁥󰁲󰁶󰁡󰁬󰁢󰁡󰁮󰁤󰁳.󰁔󰁨󰁡󰁴󰁩󰁳,󰁡󰁴󰁡󰁮󰁹󰁴󰁩󰁭󰁥

󰁴

󰁤󰁵󰁲󰁩󰁮󰁧󰁴󰁨󰁥󰁳󰁥󰁣󰁯󰁮󰁤󰁨󰁡󰁬󰁦,󰁩󰁦󰁴󰁨󰁥󰁴󰁲󰁡󰁩󰁬󰁩󰁮󰁧󰁴󰁥󰁡󰁭󰁨󰁡󰁳󰁭󰁡󰁤󰁥  󰁭󰁯󰁲󰁥󰁳󰁵󰁢󰁳󰁴󰁩󰁴󰁵󰁴󰁩󰁯󰁮󰁳󰁴󰁨󰁡󰁮󰁴󰁨󰁥󰁬󰁥󰁡󰁤󰁩󰁮󰁧󰁴󰁥󰁡󰁭,󰁴󰁨󰁥󰁲󰁥󰁩󰁳󰁮󰁯󰁳󰁣󰁯󰁲󰁩󰁮󰁧󰁢󰁥󰁮󰁥󰁴.󰁔󰁨󰁩󰁳󰁮󰁤󰁩󰁮󰁧󰁩󰁳󰁩󰁮󰁳󰁴󰁡󰁲󰁫   󰁣󰁯󰁮󰁴󰁲󰁡󰁳󰁴󰁴󰁯M󰁹󰁥󰁲󰁳(2012)󰁷󰁨󰁯󰁣󰁬󰁡󰁩󰁭󰁥󰁤󰁴󰁨󰁥󰁲󰁥󰁩󰁳󰁡󰁳󰁴󰁲󰁯󰁮󰁧󰁢󰁥󰁮󰁥󰁴󰁴󰁯󰁴󰁨󰁥󰁴󰁲󰁡󰁩󰁬󰁩󰁮󰁧󰁴󰁥󰁡󰁭󰁷󰁨󰁥󰁮   󰁴󰁨󰁥󰁹󰁳󰁵󰁢󰁳󰁴󰁩󰁴󰁵󰁴󰁥󰁰󰁲󰁩󰁯󰁲󰁴󰁯󰁴󰁨󰁥58󰁴󰁨,73󰁲󰁤󰁡󰁮󰁤79󰁴󰁨󰁭󰁩󰁮󰁵󰁴󰁥󰁳. F󰁩󰁧󰁵󰁲󰁥4:󰁐󰁯󰁳󰁴󰁥󰁲󰁩󰁯󰁲󰁭󰁥󰁡󰁮󰁳󰁯󰁦󰁴󰁨󰁥󰁰󰁡󰁲󰁡󰁭󰁥󰁴󰁥󰁲󰁳

β

󰀱

󰁴

󰁢󰁡󰁳󰁥󰁤󰁯󰁮󰁴󰁨󰁥B󰁡󰁹󰁥󰁳󰁩󰁡󰁮󰁬󰁯󰁧󰁩󰁳󰁴󰁩󰁣󰁲󰁥󰁧󰁲󰁥󰁳󰁳󰁩󰁯󰁮   󰁭󰁯󰁤󰁥󰁬(3)󰁦󰁯󰁲󰁴󰁨󰁥󰁳󰁥󰁣󰁯󰁮󰁤󰁨󰁡󰁬󰁦󰁯󰁦󰁰󰁬󰁡󰁹.󰁔󰁨󰁥󰁬󰁩󰁮󰁥

β

󰀱

󰁴

=0󰁩󰁳󰁳󰁵󰁰󰁥󰁲󰁩󰁭󰁰󰁯󰁳󰁥󰁤󰁡󰁳󰁷󰁥󰁬󰁬󰁡󰁳󰁴󰁨󰁥95   󰁰󰁥󰁲󰁣󰁥󰁮󰁴󰁰󰁯󰁳󰁴󰁥󰁲󰁩󰁯󰁲󰁩󰁮󰁴󰁥󰁲󰁶󰁡󰁬󰁳. 󰁗󰁥󰁨󰁡󰁶󰁥󰁯󰁢󰁳󰁥󰁲󰁶󰁥󰁤󰁴󰁨󰁡󰁴󰁴󰁨󰁥󰁰󰁡󰁲󰁡󰁭󰁥󰁴󰁥󰁲󰁳

β

󰀰

󰁴

󰁡󰁮󰁤

β

󰀱

󰁴

󰁡󰁰󰁰󰁥󰁡󰁲󰁣󰁯󰁮󰁳󰁴󰁡󰁮󰁴󰁷󰁩󰁴󰁨󰁲󰁥󰁳󰁰󰁥󰁣󰁴󰁴󰁯

󰁴

󰁩󰁮󰁴󰁨󰁥B󰁡󰁹󰁥󰁳󰁩󰁡󰁮󰁡󰁮󰁡󰁬󰁹󰁳󰁩󰁳.F󰁯󰁲󰁳󰁡󰁫󰁥󰁯󰁦󰁣󰁯󰁭󰁰󰁡󰁲󰁩󰁳󰁯󰁮,󰁷󰁥󰁴󰁴󰁷󰁯󰁳󰁵󰁢-󰁭󰁯󰁤󰁥󰁬󰁳󰁯󰁦󰁭󰁯󰁤󰁥󰁬(3)󰁩󰁮   󰁡󰁣󰁬󰁡󰁳󰁳󰁩󰁣󰁡󰁬󰁬󰁯󰁧󰁩󰁳󰁴󰁩󰁣󰁡󰁬󰁲󰁥󰁧󰁲󰁥󰁳󰁳󰁩󰁯󰁮󰁣󰁯󰁮󰁴󰁥󰁸󰁴,󰁳󰁵󰁰󰁰󰁲󰁥󰁳󰁳󰁩󰁮󰁧󰁴󰁨󰁥󰁤󰁥󰁰󰁥󰁮󰁤󰁥󰁮󰁣󰁥󰁯󰁮󰁴󰁨󰁥󰁴󰁩󰁭󰁥󰁶󰁡󰁲󰁩󰁡󰁢󰁬󰁥

󰁴

. 󰁕󰁮󰁤󰁥󰁲󰁭󰁡󰁸󰁩󰁭󰁵󰁭󰁬󰁩󰁫󰁥󰁬󰁩󰁨󰁯󰁯󰁤󰁥󰁳󰁴󰁩󰁭󰁡󰁴󰁩󰁯󰁮,󰁷󰁥󰁯󰁢󰁳󰁥󰁲󰁶󰁥󰁤   󰋆

β

󰀰

=0.200󰁷󰁩󰁴󰁨󰁳󰁴󰁡󰁮󰁤󰁡󰁲󰁤󰁥󰁲󰁲󰁯󰁲0.039, 󰁡󰁮󰁤   󰋆

β

󰀱

=-0.088󰁷󰁩󰁴󰁨󰁳󰁴󰁡󰁮󰁤󰁡󰁲󰁤󰁥󰁲󰁲󰁯󰁲0.053.󰁔󰁨󰁥󰁳󰁥󰁲󰁥󰁳󰁵󰁬󰁴󰁳󰁡󰁲󰁥󰁣󰁯󰁮󰁳󰁩󰁳󰁴󰁥󰁮󰁴󰁷󰁩󰁴󰁨󰁴󰁨󰁥󰁭󰁡󰁧󰁮󰁩󰁴󰁵󰁤󰁥  󰁯󰁦󰁥󰁳󰁴󰁩󰁭󰁡󰁴󰁥󰁳󰁯󰁢󰁴󰁡󰁩󰁮󰁥󰁤󰁩󰁮󰁴󰁨󰁥B󰁡󰁹󰁥󰁳󰁩󰁡󰁮󰁡󰁮󰁡󰁬󰁹󰁳󰁩󰁳󰁡󰁳󰁳󰁥󰁥󰁮󰁩󰁮F󰁩󰁧󰁵󰁲󰁥3.

󰀴󰁄󰁉󰁓󰁃󰁕󰁓󰁓󰁉󰁏󰁎

󰁔󰁨󰁩󰁳󰁰󰁡󰁰󰁥󰁲󰁩󰁮󰁶󰁥󰁳󰁴󰁩󰁧󰁡󰁴󰁥󰁳󰁶󰁡󰁲󰁩󰁯󰁵󰁳󰁩󰁮󰁵󰁥󰁮󰁣󰁥󰁳󰁯󰁮󰁳󰁣󰁯󰁲󰁩󰁮󰁧󰁩󰁮󰁳󰁯󰁣󰁣󰁥󰁲󰁢󰁹󰁣󰁯󰁮󰁳󰁩󰁤󰁥󰁲󰁩󰁮󰁧󰁡󰁤󰁡󰁴󰁡󰁳󰁥󰁴  󰁩󰁮󰁶󰁯󰁬󰁶󰁩󰁮󰁧2,989󰁳󰁥󰁣󰁯󰁮󰁤󰁨󰁡󰁬󰁦󰁧󰁯󰁡󰁬󰁳󰁷󰁨󰁥󰁮󰁴󰁥󰁡󰁭󰁳󰁷󰁥󰁲󰁥󰁴󰁲󰁡󰁩󰁬󰁩󰁮󰁧. 17

Millions of documents at your fingertips, ad-free Subscribe with a free trial

A󰁮󰁩󰁭󰁰󰁯󰁲󰁴󰁡󰁮󰁴󰁲󰁥󰁳󰁵󰁬󰁴󰁴󰁨󰁡󰁴󰁤󰁯󰁥󰁳󰁮󰁯󰁴󰁳󰁥󰁥󰁭󰁴󰁯󰁢󰁥󰁷󰁩󰁤󰁥󰁬󰁹󰁲󰁥󰁣󰁯󰁧󰁮󰁩󰁺󰁥󰁤󰁩󰁳󰁴󰁨󰁡󰁴󰁷󰁨󰁥󰁮󰁴󰁥󰁡󰁭󰁳󰁡󰁲󰁥  󰁯󰁦󰁥󰁱󰁵󰁡󰁬󰁳󰁴󰁲󰁥󰁮󰁧󰁴󰁨(󰁩.󰁥.

󰁺

=0),󰁴󰁨󰁥󰁴󰁲󰁡󰁩󰁬󰁩󰁮󰁧󰁴󰁥󰁡󰁭󰁩󰁳󰁭󰁯󰁲󰁥󰁬󰁩󰁫󰁥󰁬󰁹󰁴󰁯󰁳󰁣󰁯󰁲󰁥󰁴󰁨󰁥󰁮󰁥󰁸󰁴󰁧󰁯󰁡󰁬󰁤󰁵󰁲󰁩󰁮󰁧   󰁴󰁨󰁥󰁳󰁥󰁣󰁯󰁮󰁤󰁨󰁡󰁬󰁦.󰁔󰁨󰁩󰁳󰁨󰁡󰁳󰁩󰁭󰁰󰁬󰁩󰁣󰁡󰁴󰁩󰁯󰁮󰁳󰁦󰁯󰁲󰁳󰁴󰁲󰁡󰁴󰁥󰁧󰁹.󰁗󰁨󰁥󰁮󰁴󰁥󰁡󰁭󰁳󰁡󰁲󰁥󰁬󰁥󰁡󰁤󰁩󰁮󰁧,󰁭󰁡󰁮󰁡󰁧󰁥󰁲󰁳  󰁳󰁨󰁯󰁵󰁬󰁤󰁥󰁮󰁣󰁯󰁵󰁲󰁡󰁧󰁥󰁴󰁨󰁥󰁩󰁲󰁴󰁥󰁡󰁭󰁳󰁴󰁯󰁰󰁬󰁡󰁹󰁴󰁨󰁥󰁳󰁯󰁲󰁴󰁯󰁦󰁳󰁴󰁹󰁬󰁥󰁴󰁨󰁡󰁴󰁡󰁬󰁬󰁯󰁷󰁥󰁤󰁴󰁨󰁥󰁭󰁴󰁯󰁯󰁢󰁴󰁡󰁩󰁮󰁴󰁨󰁥󰁬󰁥󰁡󰁤. G󰁯󰁩󰁮󰁧󰁩󰁮󰁴󰁯󰁡󰁤󰁥󰁦󰁥󰁮󰁳󰁩󰁶󰁥󰁳󰁨󰁥󰁬󰁬(󰁷󰁨󰁥󰁴󰁨󰁥󰁲󰁩󰁮󰁴󰁥󰁮󰁴󰁩󰁯󰁮󰁡󰁬󰁬󰁹󰁯󰁲󰁡󰁳󰁡󰁰󰁳󰁹󰁣󰁨󰁯󰁬󰁯󰁧󰁩󰁣󰁡󰁬󰁣󰁯󰁮󰁳󰁥󰁱󰁵󰁥󰁮󰁣󰁥)󰁩󰁳󰁮󰁯󰁴  󰁯󰁰󰁴󰁩󰁭󰁡󰁬.A󰁳󰁩󰁭󰁩󰁬󰁡󰁲󰁳󰁥󰁮󰁴󰁩󰁭󰁥󰁮󰁴󰁨󰁡󰁳󰁢󰁥󰁥󰁮󰁡󰁴󰁴󰁲󰁩󰁢󰁵󰁴󰁥󰁤󰁴󰁯J󰁯󰁨󰁮M󰁡󰁤󰁤󰁥󰁮󰁩󰁮󰁲󰁥󰁦󰁥󰁲󰁥󰁮󰁣󰁥󰁴󰁯A󰁭󰁥󰁲󰁩󰁣󰁡󰁮   󰁦󰁯󰁯󰁴󰁢󰁡󰁬󰁬:󲀜A󰁬󰁬󰁡󰁰󰁲󰁥󰁶󰁥󰁮󰁴󰁤󰁥󰁦󰁥󰁮󰁳󰁥󰁤󰁯󰁥󰁳󰁩󰁳󰁰󰁲󰁥󰁶󰁥󰁮󰁴󰁹󰁯󰁵󰁦󰁲󰁯󰁭󰁷󰁩󰁮󰁮󰁩󰁮󰁧.󲀝  E󰁶󰁥󰁮󰁭󰁯󰁲󰁥󰁳󰁵󰁲󰁰󰁲󰁩󰁳󰁩󰁮󰁧󰁴󰁨󰁡󰁮󰁴󰁨󰁥󰁡󰁢󰁯󰁶󰁥󰁲󰁥󰁳󰁵󰁬󰁴󰁩󰁳󰁴󰁨󰁥󰁩󰁭󰁰󰁡󰁣󰁴󰁯󰁦󰁳󰁵󰁢󰁳󰁴󰁩󰁴󰁵󰁴󰁩󰁯󰁮󰁳.󰁗󰁨󰁥󰁮󰁴󰁨󰁥  󰁳󰁴󰁲󰁥󰁮󰁧󰁴󰁨󰁯󰁦󰁴󰁨󰁥󰁴󰁥󰁡󰁭󰁳󰁡󰁮󰁤󰁴󰁨󰁥󰁴󰁩󰁭󰁥󰁯󰁦󰁴󰁨󰁥󰁭󰁡󰁴󰁣󰁨󰁨󰁡󰁶󰁥󰁢󰁥󰁥󰁮󰁣󰁯󰁮󰁳󰁩󰁤󰁥󰁲󰁥󰁤,󰁴󰁨󰁥󰁲󰁥󰁩󰁳󰁮󰁯󰁤󰁩󰁳󰁣󰁥󰁲󰁮󰁩󰁢󰁬󰁥  󰁢󰁥󰁮󰁥󰁴󰁦󰁯󰁲󰁴󰁨󰁥󰁴󰁥󰁡󰁭󰁴󰁨󰁡󰁴󰁨󰁡󰁳󰁭󰁡󰁤󰁥󰁭󰁯󰁲󰁥󰁳󰁵󰁢󰁳󰁴󰁩󰁴󰁵󰁴󰁩󰁯󰁮󰁳.󰁔󰁨󰁩󰁳󰁯󰁢󰁳󰁥󰁲󰁶󰁡󰁴󰁩󰁯󰁮󰁮󰁥󰁥󰁤󰁳󰁴󰁯󰁢󰁥󰁡󰁳󰁳󰁥󰁳󰁳󰁥󰁤   󰁣󰁡󰁲󰁥󰁦󰁵󰁬󰁬󰁹.󰁗󰁥󰁡󰁲󰁥󰁮󰁯󰁴󰁳󰁡󰁹󰁩󰁮󰁧󰁴󰁨󰁡󰁴󰁴󰁨󰁥󰁲󰁥󰁩󰁳󰁮󰁯󰁮󰁥󰁥󰁤󰁴󰁯󰁲󰁥󰁰󰁬󰁡󰁣󰁥󰁰󰁬󰁡󰁹󰁥󰁲󰁳.I󰁮󰁳󰁴󰁥󰁡󰁤,󰁷󰁥󰁢󰁥󰁬󰁩󰁥󰁶󰁥  󰁴󰁨󰁡󰁴󰁭󰁡󰁮󰁡󰁧󰁥󰁲󰁳󰁡󰁲󰁥󰁡󰁤󰁥󰁰󰁴󰁡󰁴󰁯󰁢󰁳󰁥󰁲󰁶󰁩󰁮󰁧󰁰󰁬󰁡󰁹󰁥󰁲󰁰󰁥󰁲󰁦󰁯󰁲󰁭󰁡󰁮󰁣󰁥.F󰁯󰁲󰁥󰁸󰁡󰁭󰁰󰁬󰁥,󰁷󰁨󰁥󰁮󰁡󰁰󰁬󰁡󰁹󰁥󰁲󰁩󰁳  󰁩󰁮󰁪󰁵󰁲󰁥󰁤󰁯󰁲󰁴󰁩󰁲󰁥󰁤,󰁴󰁨󰁩󰁳󰁩󰁳󰁮󰁯󰁴󰁩󰁣󰁥󰁤󰁢󰁹󰁴󰁨󰁥󰁭󰁡󰁮󰁡󰁧󰁥󰁲󰁡󰁮󰁤󰁴󰁨󰁥󰁹󰁳󰁵󰁢󰁳󰁴󰁩󰁴󰁵󰁴󰁥󰁡󰁣󰁣󰁯󰁲󰁤󰁩󰁮󰁧󰁬󰁹.M󰁡󰁮󰁡󰁧󰁥󰁲󰁳  󰁡󰁲󰁥󰁥󰁳󰁳󰁥󰁮󰁴󰁩󰁡󰁬󰁬󰁹󰁭󰁡󰁫󰁩󰁮󰁧󰁧󰁯󰁯󰁤󰁤󰁥󰁣󰁩󰁳󰁩󰁯󰁮󰁳,󰁡󰁮󰁤󰁴󰁨󰁥󰁲󰁥󰁡󰁲󰁥󰁮󰁯󰁰󰁲󰁯󰁬󰁯󰁮󰁧󰁥󰁤󰁰󰁥󰁲󰁩󰁯󰁤󰁳󰁷󰁨󰁥󰁲󰁥󰁴󰁥󰁡󰁭󰁳󰁡󰁲󰁥  󰁳󰁩󰁧󰁮󰁩󰁣󰁡󰁮󰁴󰁬󰁹󰁷󰁥󰁡󰁫󰁥󰁮󰁥󰁤.󰁗󰁨󰁡󰁴󰁨󰁡󰁳󰁨󰁡󰁰󰁰󰁥󰁮󰁥󰁤󰁶󰁩󰁡󰁳󰁵󰁢󰁳󰁴󰁩󰁴󰁵󰁴󰁩󰁯󰁮󰁩󰁳󰁴󰁨󰁡󰁴󰁡󰁱󰁵󰁡󰁬󰁩󰁴󰁹󰁰󰁬󰁡󰁹󰁥󰁲󰁨󰁡󰁳󰁢󰁥󰁥󰁮   󰁲󰁥󰁰󰁬󰁡󰁣󰁥󰁤󰁷󰁩󰁴󰁨󰁡󰁮󰁯󰁴󰁨󰁥󰁲󰁱󰁵󰁡󰁬󰁩󰁴󰁹󰁰󰁬󰁡󰁹󰁥󰁲,󰁡󰁮󰁤󰁴󰁨󰁥󰁲󰁥󰁩󰁳󰁬󰁩󰁴󰁴󰁬󰁥󰁤󰁩󰁳󰁴󰁩󰁮󰁣󰁴󰁩󰁯󰁮.󰁔󰁨󰁥󰁲󰁥󰁦󰁯󰁲󰁥,󰁩󰁮󰁯󰁵󰁲󰁡󰁮󰁡󰁬󰁹󰁳󰁩󰁳, 󰁴󰁨󰁥󰁲󰁥󰁡󰁲󰁥󰁮󰁯󰁴󰁩󰁭󰁥󰁳

󰁴

󰁩󰁮F󰁩󰁧󰁵󰁲󰁥4󰁴󰁨󰁡󰁴󰁡󰁰󰁰󰁥󰁡󰁲󰁡󰁤󰁶󰁡󰁮󰁴󰁡󰁧󰁥󰁯󰁵󰁳󰁷󰁩󰁴󰁨󰁲󰁥󰁳󰁰󰁥󰁣󰁴󰁴󰁯󰁳󰁵󰁢󰁳󰁴󰁩󰁴󰁵󰁴󰁩󰁯󰁮.I󰁮   󰁦󰁡󰁣󰁴,󰁯󰁮󰁥󰁭󰁡󰁹󰁡󰁲󰁧󰁵󰁥󰁴󰁨󰁡󰁴󰁭󰁡󰁮󰁡󰁧󰁥󰁲󰁳󰁴󰁹󰁰󰁩󰁣󰁡󰁬󰁬󰁹󰁰󰁵󰁴󰁯󰁵󰁴󰁴󰁨󰁥󰁩󰁲󰁢󰁥󰁳󰁴󰁴󰁥󰁡󰁭󰁳󰁡󰁴󰁴󰁨󰁥󰁳󰁴󰁡󰁲󰁴󰁯󰁦󰁡󰁭󰁡󰁴󰁣󰁨, 󰁡󰁮󰁤󰁴󰁨󰁥󰁲󰁥󰁦󰁯󰁲󰁥󰁳󰁵󰁢󰁳󰁴󰁩󰁴󰁵󰁴󰁩󰁯󰁮󰁳󰁡󰁲󰁥󰁯󰁦󰁴󰁥󰁮󰁣󰁡󰁳󰁥󰁳󰁯󰁦󰁲󰁥󰁰󰁬󰁡󰁣󰁩󰁮󰁧󰁱󰁵󰁡󰁬󰁩󰁴󰁹󰁷󰁩󰁴󰁨󰁳󰁬󰁩󰁧󰁨󰁴󰁬󰁹󰁬󰁯󰁷󰁥󰁲󰁱󰁵󰁡󰁬󰁩󰁴󰁹. 󰁐󰁥󰁲󰁨󰁡󰁰󰁳󰁴󰁨󰁩󰁳󰁩󰁳󰁷󰁨󰁹󰁷󰁥󰁳󰁥󰁥󰁴󰁨󰁥󰁴󰁲󰁥󰁮󰁤󰁩󰁮F󰁩󰁧󰁵󰁲󰁥4󰁦󰁡󰁬󰁬󰁩󰁮󰁧󰁳󰁬󰁩󰁧󰁨󰁴󰁬󰁹󰁢󰁥󰁬󰁯󰁷󰁴󰁨󰁥󰁬󰁩󰁮󰁥

β

󰀱

󰁴

=0.I󰁮   󰁳󰁵󰁭󰁭󰁡󰁲󰁹,󰁷󰁥󰁳󰁵󰁧󰁧󰁥󰁳󰁴󰁴󰁨󰁡󰁴󰁭󰁡󰁮󰁡󰁧󰁥󰁲󰁳󰁳󰁨󰁯󰁵󰁬󰁤󰁳󰁵󰁢󰁳󰁴󰁩󰁴󰁵󰁴󰁥,󰁥󰁳󰁰󰁥󰁣󰁩󰁡󰁬󰁬󰁹󰁷󰁨󰁥󰁮󰁴󰁨󰁥󰁹󰁳󰁥󰁥󰁡󰁤󰁲󰁯󰁰󰁩󰁮󰁡   󰁰󰁬󰁡󰁹󰁥󰁲’󰁳󰁰󰁥󰁲󰁦󰁯󰁲󰁭󰁡󰁮󰁣󰁥.B󰁵󰁴󰁴󰁨󰁥󰁲󰁥󰁩󰁳󰁮󰁯󰁲󰁥󰁡󰁳󰁯󰁮󰁴󰁯󰁴󰁩󰁥󰁴󰁨󰁥󰁳󰁥󰁳󰁵󰁢󰁳󰁴󰁩󰁴󰁵󰁴󰁩󰁯󰁮󰁳󰁴󰁯󰁣󰁲󰁩󰁴󰁩󰁣󰁡󰁬󰁴󰁩󰁭󰁥󰁳󰁳󰁵󰁣󰁨   󰁡󰁳󰁴󰁨󰁥58󰁴󰁨,73󰁲󰁤󰁡󰁮󰁤79󰁴󰁨󰁭󰁩󰁮󰁵󰁴󰁥󰁳󰁡󰁳󰁩󰁮M󰁹󰁥󰁲󰁳(2012). 󰁗󰁥󰁡󰁬󰁳󰁯󰁲󰁥󰁭󰁡󰁲󰁫󰁴󰁨󰁡󰁴󰁳󰁯󰁣󰁣󰁥󰁲󰁭󰁡󰁴󰁣󰁨󰁥󰁳󰁡󰁲󰁥󰁮󰁯󰁴󰁲󰁡󰁮󰁤󰁯󰁭󰁩󰁺󰁥󰁤󰁥󰁸󰁰󰁥󰁲󰁩󰁭󰁥󰁮󰁴󰁳󰁷󰁨󰁥󰁲󰁥󰁳󰁵󰁢󰁳󰁴󰁩󰁴󰁵󰁴󰁩󰁯󰁮󰁳  󰁡󰁲󰁥󰁭󰁡󰁤󰁥󰁡󰁣󰁣󰁯󰁲󰁤󰁩󰁮󰁧󰁴󰁯󰁳󰁯󰁭󰁥󰁲󰁡󰁮󰁤󰁯󰁭󰁩󰁺󰁡󰁴󰁩󰁯󰁮󰁰󰁲󰁯󰁴󰁯󰁣󰁯󰁬.A󰁳󰁩󰁳󰁷󰁥󰁬󰁬󰁫󰁮󰁯󰁷󰁮,󰁲󰁡󰁮󰁤󰁯󰁭󰁩󰁺󰁡󰁴󰁩󰁯󰁮󰁨󰁥󰁬󰁰󰁳  󰁤󰁥󰁡󰁬󰁷󰁩󰁴󰁨󰁴󰁨󰁥󰁩󰁮󰁵󰁥󰁮󰁣󰁥󰁯󰁦󰁣󰁯󰁮󰁦󰁯󰁵󰁮󰁤󰁩󰁮󰁧󰁶󰁡󰁲󰁩󰁡󰁢󰁬󰁥󰁳. A󰁬󰁬󰁳󰁯󰁣󰁣󰁥󰁲󰁦󰁡󰁮󰁳󰁰󰁲󰁯󰁢󰁡󰁢󰁬󰁹󰁲󰁥󰁣󰁡󰁬󰁬󰁯󰁣󰁣󰁡󰁳󰁩󰁯󰁮󰁳󰁷󰁨󰁥󰁮󰁡󰁳󰁵󰁢󰁳󰁴󰁩󰁴󰁵󰁴󰁥󰁩󰁭󰁭󰁥󰁤󰁩󰁡󰁴󰁥󰁬󰁹󰁭󰁡󰁤󰁥󰁡󰁮󰁩󰁭󰁰󰁡󰁣󰁴  󰁯󰁮󰁴󰁨󰁥󰁧󰁡󰁭󰁥,󰁰󰁥󰁲󰁨󰁡󰁰󰁳󰁢󰁹󰁳󰁣󰁯󰁲󰁩󰁮󰁧󰁡󰁣󰁲󰁩󰁴󰁩󰁣󰁡󰁬󰁧󰁯󰁡󰁬.󰁗󰁡󰁳󰁴󰁨󰁩󰁳󰁭󰁡󰁮󰁡󰁧󰁥󰁲󰁩󰁡󰁬󰁢󰁲󰁩󰁬󰁬󰁩󰁡󰁮󰁣󰁥󰁩󰁮󰁴󰁥󰁲󰁭󰁳  󰁯󰁦󰁫󰁮󰁯󰁷󰁩󰁮󰁧󰁷󰁨󰁥󰁮󰁴󰁯󰁳󰁵󰁢󰁳󰁴󰁩󰁴󰁵󰁴󰁥?󰁐󰁥󰁲󰁨󰁡󰁰󰁳󰁩󰁴󰁩󰁳󰁳󰁩󰁭󰁰󰁬󰁹󰁡󰁣󰁡󰁳󰁥󰁯󰁦󰁭󰁥󰁭󰁯󰁲󰁹󰁢󰁩󰁡󰁳󰁡󰁮󰁤󰁣󰁯󰁮󰁲-  󰁭󰁡󰁴󰁩󰁯󰁮󰁢󰁩󰁡󰁳(󰁓󰁣󰁨󰁡󰁣󰁴󰁥󰁲1999).I󰁮󰁳󰁰󰁯󰁲󰁴󰁳(󰁡󰁮󰁤󰁩󰁮󰁯󰁴󰁨󰁥󰁲󰁡󰁣󰁴󰁩󰁶󰁩󰁴󰁩󰁥󰁳),󰁰󰁥󰁯󰁰󰁬󰁥󰁴󰁥󰁮󰁤󰁴󰁯󰁲󰁥󰁭󰁥󰁭󰁢󰁥󰁲  󰁯󰁵󰁴󰁳󰁴󰁡󰁮󰁤󰁩󰁮󰁧󰁥󰁶󰁥󰁮󰁴󰁳󰁡󰁮󰁤󰁵󰁳󰁥󰁴󰁨󰁥󰁳󰁥󰁯󰁣󰁣󰁡󰁳󰁩󰁯󰁮󰁳󰁴󰁯󰁳󰁯󰁬󰁩󰁤󰁩󰁦󰁹󰁰󰁲󰁥󰁶󰁩󰁯󰁵󰁳󰁬󰁹󰁨󰁥󰁬󰁤󰁯󰁰󰁩󰁮󰁩󰁯󰁮󰁳. 18

Millions of documents at your fingertips, ad-free Subscribe with a free trial

F󰁩󰁮󰁡󰁬󰁬󰁹,󰁩󰁮󰁴󰁨󰁥󰁣󰁯󰁭󰁰󰁡󰁲󰁩󰁳󰁯󰁮󰁯󰁦󰁯󰁵󰁲󰁡󰁰󰁰󰁲󰁯󰁡󰁣󰁨󰁷󰁩󰁴󰁨M󰁹󰁥󰁲󰁳(2012),󰁷󰁥󰁮󰁯󰁴󰁥󰁴󰁨󰁡󰁴󰁤󰁩󰁥󰁲󰁥󰁮󰁴  󰁲󰁥󰁳󰁰󰁯󰁮󰁳󰁥󰁶󰁡󰁲󰁩󰁡󰁢󰁬󰁥󰁳󰁷󰁥󰁲󰁥󰁵󰁳󰁥󰁤󰁡󰁮󰁤󰁴󰁨󰁡󰁴󰁯󰁵󰁲󰁡󰁰󰁰󰁲󰁯󰁡󰁣󰁨󰁩󰁮󰁴󰁲󰁯󰁤󰁵󰁣󰁥󰁤󰁮󰁥󰁷󰁣󰁯󰁶󰁡󰁲󰁩󰁡󰁴󰁥󰁳.󰁔󰁨󰁥󰁲󰁥󰁦󰁯󰁲󰁥, 󰁡󰁬󰁴󰁨󰁯󰁵󰁧󰁨󰁢󰁯󰁴󰁨󰁡󰁮󰁡󰁬󰁹󰁳󰁥󰁳󰁡󰁤󰁤󰁲󰁥󰁳󰁳󰁴󰁨󰁥󰁳󰁵󰁢󰁳󰁴󰁩󰁴󰁵󰁴󰁩󰁯󰁮󰁰󰁲󰁯󰁢󰁬󰁥󰁭,󰁴󰁨󰁥󰁹󰁤󰁯󰁳󰁯󰁩󰁮󰁤󰁩󰁥󰁲󰁥󰁮󰁴󰁷󰁡󰁹󰁳󰁡󰁮󰁤󰁴󰁨󰁥  󰁲󰁥󰁳󰁵󰁬󰁴󰁳󰁡󰁲󰁥󰁮󰁯󰁴󰁤󰁩󰁲󰁥󰁣󰁴󰁬󰁹󰁣󰁯󰁭󰁰󰁡󰁲󰁡󰁢󰁬󰁥.I󰁮󰁴󰁥󰁲󰁭󰁳󰁯󰁦󰁰󰁲󰁡󰁣󰁴󰁩󰁣󰁥,M󰁹󰁥󰁲󰁳(2012)󰁳󰁴󰁡󰁴󰁥󰁳󰁴󰁨󰁡󰁴󰁭󰁡󰁮󰁡󰁧󰁥󰁲󰁳  󰁳󰁨󰁯󰁵󰁬󰁤󰁳󰁵󰁢󰁳󰁴󰁩󰁴󰁵󰁴󰁥󰁡󰁣󰁣󰁯󰁲󰁤󰁩󰁮󰁧󰁴󰁯󰁴󰁨󰁥58-73-79󰁭󰁩󰁮󰁵󰁴󰁥󰁲󰁵󰁬󰁥.󰁏󰁮󰁴󰁨󰁥󰁯󰁴󰁨󰁥󰁲󰁨󰁡󰁮󰁤,󰁯󰁵󰁲󰁡󰁮󰁡󰁬󰁹󰁳󰁩󰁳  󰁳󰁵󰁧󰁧󰁥󰁳󰁴󰁳󰁴󰁨󰁡󰁴󰁴󰁨󰁥󰁲󰁥󰁩󰁳󰁮󰁯󰁤󰁩󰁳󰁣󰁥󰁲󰁮󰁩󰁢󰁬󰁥󰁴󰁩󰁭󰁥󰁤󰁵󰁲󰁩󰁮󰁧󰁴󰁨󰁥󰁳󰁥󰁣󰁯󰁮󰁤󰁨󰁡󰁬󰁦󰁷󰁨󰁥󰁲󰁥󰁴󰁨󰁥󰁲󰁥󰁩󰁳󰁡󰁣󰁬󰁥󰁡󰁲󰁢󰁥󰁮󰁥󰁴  󰁤󰁵󰁥󰁴󰁯󰁳󰁵󰁢󰁳󰁴󰁩󰁴󰁵󰁴󰁩󰁯󰁮.󰁗󰁨󰁡󰁴󰁴󰁨󰁥󰁮󰁩󰁳󰁡󰁭󰁡󰁮󰁡󰁧󰁥󰁲󰁴󰁯󰁤󰁯?󰁗󰁥󰁬󰁥󰁡󰁶󰁥󰁴󰁨󰁩󰁳󰁡󰁳󰁡󰁢󰁩󰁴󰁯󰁦󰁡󰁣󰁯󰁮󰁵󰁮󰁤󰁲󰁵󰁭    󰁴󰁨󰁡󰁴󰁭󰁡󰁹󰁢󰁥󰁣󰁯󰁮󰁳󰁩󰁤󰁥󰁲󰁥󰁤󰁩󰁮󰁦󰁵󰁴󰁵󰁲󰁥󰁲󰁥󰁳󰁥󰁡󰁲󰁣󰁨.

󰀵󰁒󰁅󰁆󰁅󰁒󰁅󰁎󰁃󰁅󰁓

A󰁮󰁤󰁥󰁲󰁳󰁯󰁮,C.󰁡󰁮󰁤󰁓󰁡󰁬󰁬󰁹,D.(2013).

󰁔󰁨󰁥󰁎󰁵󰁭󰁢󰁥󰁲󰁳󰁇󰁡󰁭󰁥󰀺󰁗󰁨󰁹󰁅󰁶󰁥󰁲󰁹󰁴󰁨󰁩󰁮󰁧󰁹󰁯󰁵󰁫󰁮󰁯󰁷󰁡󰁢󰁯󰁵󰁴󰁓󰁯󰁣󰁣󰁥󰁲   󰁩󰁳󰁗󰁲󰁯󰁮󰁧

.󰁐󰁥󰁮󰁧󰁵󰁩󰁮B󰁯󰁯󰁫󰁳:󰁎󰁥󰁷󰁙󰁯󰁲󰁫. A󰁲󰁭󰁡󰁴󰁡󰁳,󰁖.,󰁙󰁩󰁡󰁮󰁮󰁡󰁫󰁯󰁳,A.󰁡󰁮󰁤󰁓󰁩󰁬󰁥󰁬󰁯󰁧󰁬󰁯󰁵,󰁐.(2007).󰁒󰁥󰁬󰁡󰁴󰁩󰁯󰁮󰁳󰁨󰁩󰁰󰁢󰁥󰁴󰁷󰁥󰁥󰁥󰁮󰁴󰁩󰁭󰁥󰁡󰁮󰁤󰁧󰁯󰁡󰁬  󰁳󰁣󰁯󰁲󰁩󰁮󰁧󰁩󰁮󰁳󰁯󰁣󰁣󰁥󰁲󰁧󰁡󰁭󰁥󰁳:󰁡󰁮󰁡󰁬󰁹󰁳󰁩󰁳󰁯󰁦󰁴󰁨󰁲󰁥󰁥󰁗󰁯󰁲󰁬󰁤C󰁵󰁰󰁳.

󰁉󰁮󰁴󰁥󰁲󰁮󰁡󰁴󰁩󰁯󰁮󰁡󰁬󰁊󰁯󰁵󰁲󰁮󰁡󰁬󰁯󰁦󰁐󰁥󰁲󰁦󰁯󰁲󰁭󰁡󰁮󰁣󰁥   󰁁󰁮󰁡󰁬󰁹󰁳󰁩󰁳󰁩󰁮󰁓󰁰󰁯󰁲󰁴

,7(2),48-58. B󰁡󰁳󰁫󰁵󰁲󰁴,󰁚.󰁡󰁮󰁤E󰁶󰁡󰁮󰁳,󰁍.(2015).󰁇󰁯󰁯󰁤󰁮󰁥󰁳󰁳󰁯󰁦󰁴󰁡󰁮󰁤󰁩󰁮󰁦󰁥󰁲󰁥󰁮󰁣󰁥󰁦󰁯󰁲󰁴󰁨󰁥󰁬󰁯󰁧󰁩󰁳󰁴󰁩󰁣󰁲󰁥󰁧󰁲󰁥󰁳󰁳󰁩󰁯󰁮󰁭󰁯󰁤󰁥󰁬. 󰁔󰁥󰁣󰁨󰁮󰁩󰁣󰁡󰁬󰁒󰁥󰁰󰁯󰁲󰁴,D󰁥󰁰󰁡󰁲󰁴󰁭󰁥󰁮󰁴󰁯󰁦󰁓󰁴󰁡󰁴󰁩󰁳󰁴󰁩󰁣󰁡󰁬󰁓󰁣󰁩󰁥󰁮󰁣󰁥󰁳,󰁕󰁮󰁩󰁶󰁥󰁲󰁳󰁩󰁴󰁹󰁯󰁦󰁔󰁯󰁲󰁯󰁮󰁴󰁯. C󰁨󰁯󰁬󰁳󰁴,󰁎.(2013).󰁒󰁥󰁳󰁥󰁡󰁲󰁣󰁨󰁲󰁯󰁵󰁮󰁤󰁵󰁰-󰁴󰁨󰁥󰁢󰁥󰁳󰁴󰁳󰁵󰁢󰁳󰁴󰁲󰁡󰁴󰁥󰁧󰁹,󰁷󰁩󰁬󰁬󰁮󰁡󰁮󰁣󰁩󰁡󰁬󰁦󰁡󰁩󰁲󰁰󰁬󰁡󰁹󰁲󰁵󰁩󰁮󰁍󰁡󰁮C󰁩󰁴󰁹, 󰁡󰁮󰁤󰁷󰁨󰁹󰁹󰁯󰁵󰁳󰁨󰁯󰁵󰁬󰁤󰁮’󰁴󰁡󰁬󰁷󰁡󰁹󰁳󰁲󰁥󰁹󰁯󰁵󰁲󰁣󰁯󰁡󰁣󰁨.󰁉󰁮

󰁃󰁡󰁦󰂴󰁥󰁆󰁵󰁴󰁥󰁢󰁯󰁬

,󰁨󰁴󰁴󰁰://󰁷󰁷󰁷.󰁣󰁡󰁦󰁥󰁦󰁵󰁴󰁥󰁢󰁯󰁬.󰁮󰁥󰁴  /2013/12/20/󰁲󰁥󰁳󰁥󰁡󰁲󰁣󰁨-󰁲󰁯󰁵󰁮󰁤󰁵󰁰-󰁰󰁡󰁲󰁴-󰁯󰁮󰁥/. C󰁬󰁡󰁲󰁫󰁥,󰁓.󰁒.󰁡󰁮󰁤󰁎󰁯󰁲󰁭󰁡󰁮,󰁊.󰁍.(1995).󰁈󰁯󰁭󰁥󰁧󰁲󰁯󰁵󰁮󰁤󰁡󰁤󰁶󰁡󰁮󰁴󰁡󰁧󰁥󰁯󰁦󰁩󰁮󰁤󰁩󰁶󰁩󰁤󰁵󰁡󰁬󰁣󰁬󰁵󰁢󰁳󰁩󰁮E󰁮󰁧󰁬󰁩󰁳󰁨   󰁳󰁯󰁣󰁣󰁥󰁲.

󰁔󰁨󰁥󰁓󰁴󰁡󰁴󰁩󰁳󰁴󰁩󰁣󰁩󰁡󰁮

,44,509-521. D󰁥󰁬C󰁯󰁲󰁲󰁡󰁬,󰁊.,B󰁡󰁲󰁲󰁯󰁳,C.󰁐.󰁡󰁮󰁤󰁐󰁲󰁩󰁥󰁴󰁯-󰁒󰁯󰁤󰁲󰁩󰁧󰁵󰁥󰁺,󰁊.(2008).󰁔󰁨󰁥󰁤󰁥󰁴󰁥󰁲󰁭󰁩󰁮󰁡󰁮󰁴󰁳󰁯󰁦󰁰󰁬󰁡󰁹󰁥󰁲󰁳󰁵󰁢󰁳󰁴󰁩-  󰁴󰁵󰁴󰁩󰁯󰁮󰁳:A󰁳󰁵󰁲󰁶󰁩󰁶󰁡󰁬󰁡󰁮󰁡󰁬󰁹󰁳󰁩󰁳󰁯󰁦󰁴󰁨󰁥󰁓󰁰󰁡󰁮󰁩󰁳󰁨󰁳󰁯󰁣󰁣󰁥󰁲󰁬󰁥󰁡󰁧󰁵󰁥.

󰁔󰁨󰁥󰁊󰁯󰁵󰁲󰁮󰁡󰁬󰁯󰁦󰁓󰁰󰁯󰁲󰁴󰁳󰁅󰁣󰁯󰁮󰁯󰁭󰁩󰁣󰁳

, 9,160-172. D󰁩󰁡󰁭󰁯󰁮󰁤,󰁊.(2011).󰁔󰁨󰁥󰁳󰁣󰁩󰁥󰁮󰁣󰁥󰁯󰁦󰁳󰁯󰁣󰁣󰁥󰁲󰁳󰁵󰁢󰁳󰁴󰁩󰁴󰁵󰁴󰁩󰁯󰁮󰁳.󰁉󰁮

󰁔󰁨󰁥󰁗󰁡󰁬󰁬󰁓󰁴󰁲󰁥󰁥󰁴󰁊󰁯󰁵󰁲󰁮󰁡󰁬

,󰁨󰁴󰁴󰁰://󰁷󰁷󰁷. 󰁷󰁳󰁪.󰁣󰁯󰁭/󰁡󰁲󰁴󰁩󰁣󰁬󰁥󰁳/󰁓B10001424052748704364004576132203619576930. 󰁇󰁯󰁬󰁤󰁳󰁴󰁥󰁩󰁮,󰁍.(2006).󰁓󰁵󰁢󰁪󰁥󰁣󰁴󰁩󰁶󰁥B󰁡󰁹󰁥󰁳󰁩󰁡󰁮󰁡󰁮󰁡󰁬󰁹󰁳󰁩󰁳:󰁰󰁲󰁩󰁮󰁣󰁩󰁰󰁬󰁥󰁳󰁡󰁮󰁤󰁰󰁲󰁡󰁣󰁴󰁩󰁣󰁥.

󰁂󰁡󰁹󰁥󰁳󰁩󰁡󰁮󰁁󰁮󰁡󰁬󰁹󰁳󰁩󰁳

, 1,403-420. 󰁈󰁩󰁲󰁯󰁴󰁳󰁵,󰁎.󰁡󰁮󰁤󰁗󰁲󰁩󰁧󰁨󰁴,󰁍.(2002).󰁕󰁳󰁩󰁮󰁧󰁡󰁍󰁡󰁲󰁫󰁯󰁶󰁰󰁲󰁯󰁣󰁥󰁳󰁳󰁭󰁯󰁤󰁥󰁬󰁯󰁦󰁡󰁮A󰁳󰁳󰁯󰁣󰁩󰁡󰁴󰁩󰁯󰁮󰁦󰁯󰁯󰁴󰁢󰁡󰁬󰁬  󰁭󰁡󰁴󰁣󰁨󰁴󰁯󰁤󰁥󰁴󰁥󰁲󰁭󰁩󰁮󰁥󰁴󰁨󰁥󰁯󰁰󰁴󰁩󰁭󰁡󰁬󰁴󰁩󰁭󰁩󰁮󰁧󰁯󰁦󰁳󰁵󰁢󰁳󰁴󰁩󰁴󰁵󰁴󰁩󰁯󰁮󰁳󰁡󰁮󰁤󰁴󰁡󰁣󰁴󰁩󰁣󰁡󰁬󰁤󰁥󰁣󰁩󰁳󰁩󰁯󰁮󰁳.

󰁊󰁯󰁵󰁲󰁮󰁡󰁬󰁯󰁦󰁴󰁨󰁥   󰁏󰁰󰁥󰁲󰁡󰁴󰁩󰁯󰁮󰁡󰁬󰁒󰁥󰁳󰁥󰁡󰁲󰁣󰁨󰁓󰁯󰁣󰁩󰁥󰁴󰁹

,53,88-96. 󰁋󰁡󰁲󰁬󰁩󰁳,D.󰁡󰁮󰁤󰁎󰁴󰁺󰁯󰁵󰁦󰁲󰁡󰁳,󰁉.(2003).A󰁮󰁡󰁬󰁹󰁳󰁩󰁳󰁯󰁦󰁳󰁰󰁯󰁲󰁴󰁳󰁤󰁡󰁴󰁡󰁵󰁳󰁩󰁮󰁧󰁢󰁩󰁶󰁡󰁲󰁩󰁡󰁴󰁥󰁰󰁯󰁩󰁳󰁳󰁯󰁮󰁭󰁯󰁤󰁥󰁬󰁳.

󰁔󰁨󰁥   󰁓󰁴󰁡󰁴󰁩󰁳󰁴󰁩󰁣󰁩󰁡󰁮

,52,381-393.

19

Millions of documents at your fingertips, ad-free Subscribe with a free trial

󰁋󰁮󰁯󰁲󰁲-󰁈󰁥󰁬󰁤,󰁌.(2000).D󰁹󰁮󰁡󰁭󰁩󰁣󰁲󰁡󰁴󰁩󰁮󰁧󰁯󰁦󰁳󰁰󰁯󰁲󰁴󰁳󰁴󰁥󰁡󰁭󰁳.

󰁔󰁨󰁥󰁓󰁴󰁡󰁴󰁩󰁳󰁴󰁩󰁣󰁩󰁡󰁮

,49,261-276. 󰁋󰁯󰁮󰁩󰁮󰁧,󰁒.󰁈.(2000).B󰁡󰁬󰁡󰁮󰁣󰁥󰁩󰁮󰁣󰁯󰁭󰁰󰁥󰁴󰁩󰁴󰁩󰁯󰁮󰁩󰁮D󰁵󰁴󰁣󰁨󰁳󰁯󰁣󰁣󰁥󰁲.

󰁔󰁨󰁥󰁓󰁴󰁡󰁴󰁩󰁳󰁴󰁩󰁣󰁩󰁡󰁮

,49,419-431. 󰁌󰁩󰁮󰁤󰁬󰁥󰁹,D.(2000).󰁔󰁨󰁥󰁰󰁨󰁩󰁬󰁯󰁳󰁯󰁰󰁨󰁹󰁯󰁦󰁳󰁴󰁡󰁴󰁩󰁳󰁴󰁩󰁣󰁳(󰁷󰁩󰁴󰁨󰁤󰁩󰁳󰁣󰁵󰁳󰁳󰁩󰁯󰁮).

󰁔󰁨󰁥󰁓󰁴󰁡󰁴󰁩󰁳󰁴󰁩󰁣󰁩󰁡󰁮

,49,293-337. 󰁍󰁯󰁲󰁲󰁩󰁳,D.(1981).

󰁔󰁨󰁥󰁓󰁯󰁣󰁣󰁥󰁲󰁔󰁲󰁩󰁢󰁥

,󰁌󰁯󰁮󰁤󰁯󰁮:󰁊󰁯󰁮󰁡󰁴󰁨󰁡󰁮C󰁡󰁢󰁥. 󰁍󰁹󰁥󰁲󰁳,B.󰁒.(2012).A󰁰󰁲󰁯󰁰󰁯󰁳󰁥󰁤󰁤󰁥󰁣󰁩󰁳󰁩󰁯󰁮󰁲󰁵󰁬󰁥󰁦󰁯󰁲󰁴󰁨󰁥󰁴󰁩󰁭󰁩󰁮󰁧󰁯󰁦󰁳󰁯󰁣󰁣󰁥󰁲󰁳󰁵󰁢󰁳󰁴󰁩󰁴󰁵󰁴󰁩󰁯󰁮󰁳.

󰁊󰁯󰁵󰁲󰁮󰁡󰁬󰁯󰁦   󰁑󰁵󰁡󰁮󰁴󰁩󰁴󰁡󰁴󰁩󰁶󰁥󰁁󰁮󰁡󰁬󰁹󰁳󰁩󰁳󰁩󰁮󰁓󰁰󰁯󰁲󰁴󰁳

,8,A󰁲󰁴󰁩󰁣󰁬󰁥9. 󰁎󰁹󰁢󰁥󰁲󰁧,󰁈.(2014).A󰁭󰁵󰁬󰁴󰁩󰁮󰁯󰁭󰁩󰁡󰁬󰁬󰁯󰁧󰁩󰁴-󰁢󰁡󰁳󰁥󰁤󰁳󰁴󰁡󰁴󰁩󰁳󰁴󰁩󰁣󰁡󰁬󰁴󰁥󰁳󰁴󰁯󰁦󰁡󰁳󰁳󰁯󰁣󰁩󰁡󰁴󰁩󰁯󰁮󰁦󰁯󰁯󰁴󰁢󰁡󰁬󰁬󰁢󰁥󰁴󰁴󰁩󰁮󰁧󰁭󰁡󰁲󰁫󰁥󰁴  󰁥󰁣󰁩󰁥󰁮󰁣󰁹.

󰁈󰁥󰁬󰁳󰁩󰁮󰁫󰁩󰁃󰁥󰁮󰁴󰁥󰁲󰁯󰁦󰁅󰁣󰁯󰁮󰁯󰁭󰁩󰁣󰁒󰁥󰁳󰁥󰁡󰁲󰁣󰁨(󰁈󰁅󰁃󰁅󰁒)󰁄󰁩󰁳󰁣󰁵󰁳󰁳󰁩󰁯󰁮󰁐󰁡󰁰󰁥󰁲󰁳

,󰁎󰁯.380. 󰁒󰁩󰁤󰁤󰁥󰁲,󰁇.,C󰁲󰁡󰁭󰁥󰁲,󰁊.󰁓.󰁡󰁮󰁤󰁈󰁯󰁰󰁳󰁴󰁡󰁫󰁥󰁮,󰁐.(1994).D󰁯󰁷󰁮󰁴󰁯󰁴󰁥󰁮:󰁥󰁳󰁴󰁩󰁭󰁡󰁴󰁩󰁮󰁧󰁴󰁨󰁥󰁥󰁥󰁣󰁴󰁯󰁦󰁡󰁲󰁥󰁤   󰁣󰁡󰁲󰁤󰁩󰁮󰁳󰁯󰁣󰁣󰁥󰁲.

󰁊󰁯󰁵󰁲󰁮󰁡󰁬󰁯󰁦󰁴󰁨󰁥󰁁󰁭󰁥󰁲󰁩󰁣󰁡󰁮󰁓󰁴󰁡󰁴󰁩󰁳󰁴󰁩󰁣󰁡󰁬󰁁󰁳󰁳󰁯󰁣󰁩󰁡󰁴󰁩󰁯󰁮

,89,1124-1127. 󰁓󰁣󰁨󰁡󰁣󰁴󰁥󰁲,D.󰁌.(1999).󰁔󰁨󰁥󰁳󰁥󰁶󰁥󰁮󰁳󰁩󰁮󰁳󰁯󰁦󰁭󰁥󰁭󰁯󰁲󰁹:󰁩󰁮󰁳󰁩󰁧󰁨󰁴󰁳󰁦󰁲󰁯󰁭󰁰󰁳󰁹󰁣󰁨󰁯󰁬󰁯󰁧󰁹󰁡󰁮󰁤󰁣󰁯󰁧󰁮󰁩󰁴󰁩󰁶󰁥󰁮󰁥󰁵󰁲󰁯-  󰁳󰁣󰁩󰁥󰁮󰁣󰁥.

󰁁󰁭󰁥󰁲󰁩󰁣󰁡󰁮󰁐󰁳󰁹󰁣󰁨󰁯󰁬󰁯󰁧󰁩󰁳󰁴

,54,182-203. 󰁓󰁷󰁡󰁲󰁴󰁺,󰁔.B.󰁡󰁮󰁤A󰁲󰁣󰁥,A.(2014).󰁎󰁥󰁷󰁩󰁮󰁳󰁩󰁧󰁨󰁴󰁳󰁩󰁮󰁶󰁯󰁬󰁶󰁩󰁮󰁧󰁴󰁨󰁥󰁨󰁯󰁭󰁥󰁴󰁥󰁡󰁭󰁡󰁤󰁶󰁡󰁮󰁴󰁡󰁧󰁥.

󰁉󰁮󰁥󰁴󰁥󰁲󰁮󰁡-  󰁴󰁩󰁯󰁮󰁡󰁬󰁊󰁯󰁵󰁲󰁮󰁡󰁬󰁯󰁦󰁓󰁰󰁯󰁲󰁴󰁳󰁓󰁣󰁩󰁥󰁮󰁣󰁥󰁡󰁮󰁤󰁃󰁯󰁡󰁣󰁨󰁩󰁮󰁧

,9,681-692. 󰁓󰁰󰁩󰁥󰁧󰁥󰁬󰁨󰁡󰁬󰁴󰁥󰁲,D.,󰁔󰁨󰁯󰁭󰁡󰁳,A.,B󰁥󰁳󰁴,󰁎.󰁡󰁮󰁤󰁌󰁵󰁮󰁮,D.󰁊.(2003).󰁗󰁩󰁮B󰁕󰁇󰁓(󰁖󰁥󰁲󰁳󰁩󰁯󰁮1.4.3)󰁕󰁳󰁥󰁲  󰁍󰁡󰁮󰁵󰁡󰁬.󰁍󰁒CB󰁩󰁯󰁳󰁴󰁡󰁴󰁩󰁳󰁴󰁩󰁣󰁳󰁕󰁮󰁩󰁴,C󰁡󰁭󰁢󰁲󰁩󰁤󰁧󰁥,󰁕󰁋.

## [596435689#7] Value Betting Strategies Explained
url: https://www.scribd.com/document/596435689/Strategy-in-Value-Betting | bucket: betting_pricing | score: 19.0 | formula_density: 0.0 | master_overlap: 0.63

moving their 2,5% vig, the true odds would be 2.26) resulng in a 30.5 % edge \[ ((2.95 / 2.26) -1) \*100% \]. Next, Norsk Tipping most likely nocing a large amount of money placed on a Ural win adjusted their odds to 2.6 resulng in the odds below.However, this was sll a 15% edge versus the Asian bookmaker. I placed the bet at 2.6 on NT with a stake of 850 NOK or approximately 100 USD. If Ural wins I would get a return of 260 USD and a prot of 160 USD (Stake returned - Inial stake). Aer I had placed my inial bet, I kept monitoring the odds at the Asian bookmaker, which kept dropping. With such a large edge I now had the opportunity to hedge my bet to com

-

pletely eliminate any potenal losses if Ural failed to win, while making a smaller prot if they win. This was achieved by placing a bet on Rostov to win on the Asian Handicapline of +0.5 at Pinnacle at 1.96 in odds about 20 minutes aer taking my inial posi

-

on. Meaning that if the match ended in a draw, Rostov would have a 0.5 goal handi

-

cap, the result being a Rostov win. By hedging on the Asian bookmaker I would have a return on investment of 11,7% given a Ural win \[ 1 / (1/2.6 + 1/1.96) \]. While breaking even on any other outcome (a draw or a Rostov win), so basically I was freerolling the game without any risk of potenal losses. An important point to note is that hedging diers from arbitrage, because the bets take place at dierent points in me. This enabled me to get a much higher ROI while taking posions on both sides than what I would have achieved through arbitrage at the me I placed my inial bet.

Hedging bets: a Strategy for Reducing Risks When Trading Sports 14

Opening odds at Norsk TippingUral win

Draw

Rostov winNovember 30th, 12:412.62.72.45

NEW INFORMATION IN THE FORM OF LINEUP CHANGES MADE THE ODDS DROP

## [467007843#0] FX Market Making: Inventory & Risk Management
url: https://www.scribd.com/document/467007843/Optimal-FX-Market-Making-under-Inventory-Risk-and-Adverse-Selection-Constraints | bucket: quant_trading | score: 18.0 | formula_density: 0.0 | master_overlap: 0.023

# FX Market Making: Inventory & Risk Management

Bptmkhn LV Khroit Khomgc ug\`ir Mgvigtbry Tmso hg\` H\`virsi Uinietmbg EbgstrhmgtsUiptikdir 4189

•

U. Cfbsfhn, U. Tbdirts

Bptmkhn LV Khroit Khomgc ug\`ir Mgvigtbry Tmso hg\`H\`virsi Uinietmbg Ebgstrhmgts

U

m\`

C

fbsfhn

Ygmvirsmty bl Bxlbr\`sm\`\`hrtfh.cfbsfhnAigc.bx.he.uo

U

tipfig

T

bdirts

Ygmvirsmty bl Bxlbr\`sjrbdArbdbts.bx.he.uo

Hdstrhet

Khroit khoirs hri lhei\` wmtf tfi ebkpnix bptmkmshtmbg prbdnik bl khxmkmsmgc tfimr prb﬈t wfmni

kmgmkmsmgc tfimr mgvigtbry rmso. Pfms \`uhn khg\`hti ixirts mgfirigtny bppbsmgc lbreis: tfi smkpnist why tb

hvbm\` mgvigtbry ms tb khmgthmg wm\`i dm\`-bllir sprih\`s, yit \`bmgc sb wmnn privigt \`ihn ﬄbw hg\` tfirilbrigiutir prb﬈thdmnmty. Ebgvirsiny, sfbwmgc ebkpitmtmvi twb-why prmeis wmnn igsuri fihvmir vbnukis bgdbtf sm\`is bl tfi br\`ir dbbo hg\` tfirilbri nbeo-mg chmgs lrbk enmigts erbssmgc tfi dm\`-bllir sprih\`, dut

bpigs tfi fhzhr\` bl dumn\`mgc up smzihdni mgvigtbry rmso ml trh\`i ﬄbw ms tikpbrhnny hsykkitrme. H lurtfir

ebgeirg lbr \`ihnirs ms tfi tfriht bl h\`virsi sinietmbg dy khroit prblissmbghns ixpnbmtmgc hg mglbrkhtmbgh\`vhgthci. Ixmstmgc wbro mg ﬈ghgei hg\` stbefhstme ebgtrbn prbvm\`is h rbdust lrhkiwbro lbr \`yghkmehnny

dhnhgemgc mgvigtbry, dut \`bis nmttni tb h\`\`riss h\`virsi sinietmbg mg bvir-tfi-ebugtir khroits wfiri prmeis

ehg di mg\`mvm\`uhnny tugi\` lbr ihef ebugtirphrty. Mg tfms phpir, wi ebgsm\`ir h \`hth-\`rmvig h\`justkigt tb

tfi sthti-bl-tfi-hrt kb\`in dhsi\` bg tfi igtrbpy bl h fmcf-\`mkigsmbghn, prbdhdmnmstme riprisigthtmbg bl ihef

ebggietmbg”s difhvmbur. Dhyismhg ebkkugmty \`itietmbg tiefgmquis hri hppnmi\` tb hg h\`jheigey khtrmx bl

drboir \`mstrmdutmbgs, tb ri\`uei \`mkigsmbghnmty hg\` cuhrhgtii tfi sehnhdmnmty bl bur hpprbhef. Bur igtrbpy

kitrmes prbvm\`i h dhsms lbr kihsurmgc h\`virsi sinietmbg hg\` lii\` \`mrietny mgtb tfi Fhkmntbg-Jhebdm-Dinnkhg

lrhkiwbro lbr \`irmvmgc mgvigtbry-bptmkhn dm\` hg\` bllir prmeis.

M. M

gtrb\`uetmbg

Khroit khoirs hri thsoi\` wmtf prbvm\`mgc nmq-um\`mty dy qubtmgc twb prmeis, tfimr dm\` hg\`bllir, riﬄietmgc wfiri tfiy hri wmnnmgc tb duyhg\` sinn h ﬈xi\` quhgtmty bl hg hssit. Pfi chp ditwiig tfisi prmeis, nbeoi\` mg hs prb﬈t lbriviry ebgtikpbrhgibus duy hg\` sinn br\`ir bl

m\`igtmehn smzi, ixmsts tb ebkpigshti \`ihnirs lbr

tfimr twb khmg sbureis bl rmso:

mgvigtbry rmso

hg\`

h\`virsi sinietmbg rmso

.

Mgvigtbry rmso stiks lrbk vhrmhtmbgs mg tfi

vhnui bl tfi hssit fin\`, hg\` h\`virsi sinietmbg

rilirs tb mgsthgeis wfiri ogbwni\`cihdni ebug-tirphrtmis thoi h\`vhgthci bl mglbrkhtmbg hsyk-

kitry tb dumn\` hg (ivigtuhnny) nuerhtmvi pb-smtmbg, tb tfi \`itrmkigt bl tfi khroit khoir.

Utbefhstme ebgtrbn kb\`ins pmbgiiri\` dy Fb hg\`

Utbnn \_8\[ hg\` lurtfir \`ivinbpi\` dy Hvinnhgi\`h

hg\` Utbmobv \_4\[ prbvm\`i h rbdust lrhkiwbro lbr

\`yghkmehnny h\`justmgc dm\` hg\` bllir prmeis tb

khghci hssit-spiem﬈e mgvigtbry rmso. H\`virsisinietmbg, fbwivir, ms h enmigt-spiem﬈e rmso tfht

\`bis gbt rih\`mny ﬈t wmtf tfi Fhkmntbg-Jhebdm-

Dinnkhg hpprbhef.

Bvir-tfi-ebugtir (BPE) LV khroits \`mllir

8

Bptmkhn LV Khroit Khomgc ug\`ir Mgvigtbry Tmso hg\` H\`virsi Uinietmbg EbgstrhmgtsUiptikdir 4189

•

U. Cfbsfhn, U. Tbdirts

## [897401204#12] NFL Analytics with R: A Comprehensive Guide
url: https://www.scribd.com/document/897401204/Introduction-to-NFL-Analytics-with-R | bucket: analytics_coaching_injury | score: 18.0 | formula_density: 0.0 | master_overlap: 0.288

, and more. As well, readers will learn to use

facet\_wrap

and

facet\_grid

todisplay data over multiple seasons. For visualizations that include team logos or player headshots,instruction will cover both how to do the coding manually using

teams\_colors\_logos

or

load\_rosters

and to use the

nflplotr

package to avoid the need to use

left\_join

to merge

teams\_colors\_logos

toyour data frame. At the conclusion of the chapter, readers will be introduced to the

gt

and

gtExtras

packages for creating sleek tables as well as be walked through the creation of their first Shiny App.

Chapter 5

introduces advanced methods in R using

nflverse

data, with a specific focus on modeling andmachine learning. To streamline the process of learning, readers will be introduced to

tidymodels

, a“collection of packages for modeling and machine learning using

tidyverse

principles” (

Silge, n.d.

).Readers will first be introduced to the modeling process by creating and running a simple linear regressionmodel. Aer, regressions are built upon with multiple linear regressions, binary regressions, and binomialregression. Readers will then begin working with more advanced methods of machine learning, such as k-means clustering and building an XGBoost model.I (Bradley Congelio) am currently an Assistant Professor in the College of Business at

Kutztown University of Pennsylvania

. Aside from my core area of instruction, I also teach the very popular Sport Analytics (SPT 313)course.

04/08/2025, 21:17Introduction to NFL Analytics with Rhttps://bradcongelio.com/nfl-analytics-with-r-book/17/20

Millions of documents at your fingertips, ad-free Subscribe with a free trial

I earned my Ph.D. from the University of Western Ontario and received a specialized certificate in R for DataAnalytics from the University of California, San Diego in 2021. I am a proud undergraduate alumni of

WestLiberty University

and am a strong advocate of a broad-based liberal arts education.My research focuses on using big data, the R programming language, and analytics to explore the impact of professional stadiums on neighboring communities. I use the proprietary Zillow ZTRAX database as well as U.S.Census and other forms of data to create robust, applied, and useful insight into how best to protect thoseliving in areas where stadiums are proposed for construction.As well, my work in sport analytics, specifically the NFL, has been featured on numerous media outlets,including the

USA Today

and

Sports Illustrated

.Finally, my most recent academic, peer-reviewed publications include:1\. Congelio, B. (2022). ʼExamining the Impact of New Stadium Construction on Local Property Prices UsingData Analytics and the Zillow ZTRAX Database.”

Journal of Business, Economics, and Technology

Spring2022, 39-55.2\. Congelio, B. (2021). “Monitoring the Policing of Olympic Host Cities: A Novel Approach Using DataAnalytics and the LA2028 Olympic Summer Games.”

Journal of Olympic Studies

## [821939461#1] NFL Playoff Predictor Analysis 2017
url: https://www.scribd.com/document/821939461/Kiss-Ell-2017 | bucket: analytics_coaching_injury | score: 18.0 | formula_density: 0.0 | master_overlap: 0.395

The top eight were all playoff teams, with the next playoff team com-ing in at No. 11 (Washington). The Chicago Bears, who finished lastin the NFC North at 6



10, were ranked No. 13, one spot ahead of the AFC South champion Houston Texans. The two playoff represen-tatives from the NFC North finished far down the rankings, with thechampion Minnesota Vikings ranked No. 23 and the wild card GreenBay Packers at No. 28.The Cardinals were ranked No. 1 by this model, helped in large partby their 8.07 yards per offensive pass attempt, which was at least half a yard better than all other teams except the Steelers (7.82) and Seahawks(7.63). The Panthers finished in the No. 4 slot just a fraction behindSeattle, with the Broncos coming in at No. 8. These ranking results areshown in[Table 6.1](http://-/?-).

Example

The Cowboys and Raiders had nearly identical yards gained per passattempt (Oakland 6.40, Dallas 6.56) and yards allowed per rush (Oakland4.13, Dallas 4.20), while the Cowboys had an advantage on rushingoffense (4.63 to 3.94) as did the Raiders on pass defense (6.46 to 7.19).But as the model’s beta value for pass defense (

2

6.93) was much more

165

Football

—

NFL

significant than that for rushing offense (

2

1.64). Predictions from thismodel find Oakland as a 4-point favorite:

Est Marginof Victory

5

21

:

795

2

1

:

635 4

:

63

ð Þ

1

4

:

349 6

:

56

ð Þ

1

0

:

258 4

:

20

ð Þ

2

6

:

931 7

:

19

ð Þ

2

2

:

555 3

:

94

ð Þ

2

4

:

246 6

:

40

ð Þ

2

4

:

886 4

:

13

ð Þ

2

9

:

179 6

:

46

ð Þ

6

SE

52

4

:

09

6

12

:

26The estimated victory margin of

2

4.09 points is equivalent to a winprobability of 36.9% for the Cowboys:

p

5

1

2

NormCDF

0

;

2

4

:

09

;

12

:

26

ð Þ

5

36

:

94

%

6.3 LOGISTIC PROBABILITY MODEL

The logistic probability model infers a team strength rating based only ongame outcomes such as whether the team won, lost, or tied the game.The result of the game is determined from the perspective of the hometeam, but analysts can use the same approach from the perspective of thevisiting team.The logistic model is as follows:

y



5

11

1

exp

2

b

0

1

b

h

2

b

a

ð Þ

 

Here,

b

0

denotes a home field advantage parameter,

b

h

denotes thehome team rating parameter value, and

b

a

## [430082705#0] Ensembling Methods in Machine Learning
url: https://www.scribd.com/document/430082705/Group9-ABA-Ensemble-Model | bucket: ml_models | score: 17.9 | formula_density: 0.63 | master_overlap: 0.608

# Ensembling Methods in Machine Learning

1

Ensembling Methods

Group 9 Raj Ratan Soren Gopal Singh Lora Reshma Deeksha Sharma Pooja Gupta

2

Ensemble Model

:

Ensemble method is a process of combining and creating two or more models of same or different types to produce improved results. It is used to produce a more accurate solution than a single model would. It is a robust approach to improving the accuracy of the predictive models. In layman terms, it is considering opinion from all relevant people and later applying a voting system or giving equal or higher weightage to some people.

ensemble models are composed of several supervised learning models that are independently trained, and the results are combined in different ways to obtain the final prediction result.

Types of ensembling Bagging

:

Bagging is also called as bootstrap aggregation. It is used to decrease variance error of models result. For this first we have to understand bootstrapping. Bootstrapping is a sampling technique in which we have to prepare random samples from training data set in

which repeated samples can be created and each selected sample is being replaced, so it’s

like a replacement model . If you want to create a random samples with m elements, you should select a random sample from the original dataset m times. Then same leaning algorithm models are built on each random sample to combine their results using averaging to get best predictive outcome. Random forest is an example of Bagging or bootstrap aggregation.

Input Sample BootStrap Sample 1 Model 1 BootStrap Sample 2 BootStrap Sample 3 BootStrap Sample 4 Model 2 Model 3 Model 4 Bagging Model

3 N = {23,45,55,47,34,88,95,27,87,78,26,19,10,3,4,17}

–

Original sample with 16 elements Bootstrap sample 1: {10, 78, 87, 55, 26, 88, 10} Bootstrap sample 2: {55, 78, 45, 78, 55, 23, 23} Bootstrap sample 3: {88, 27, 10, 27, 34, 34, 23}

Boosting

:

## [430082705#1] Ensembling Methods in Machine Learning
url: https://www.scribd.com/document/430082705/Group9-ABA-Ensemble-Model | bucket: ml_models | score: 17.0 | formula_density: 0.0 | master_overlap: 0.609

Boosting is a sequential technique used to convert weak models into strong models in which, the first algorithm is trained on the entire dataset and the subsequent algorithms are built by fitting the residuals of the first algorithm, thus giving higher weight to those observations that were poorly predicted by the previous model. It helps to reduce mostly bias in the data set and somewhat leads to a reduction in variance as well. Boosting also requires bootstrapping. However, there is another difference here. Unlike in bagging, boosting weights each sample of data. When boosting runs each model, it tracks which data samples are the most successful and which are not. The data sets with the most misclassified outputs are given heavier weights. These are considered to be data that have more complexity and requires more iterations to properly train the model. That way, when

the “voting” occurs, like in bagging, the models with better outcomes have a stronger pull

on the final output Some examples of boosting are XGBoost, GBM, ADABOOST, etc. How Boosting Algorithm Works: Step 1:

The base learner takes all the distributions and assign equal weight or attention to each observation. Step 2: If there is any prediction error caused by first base learning algorithm, then we give higher attention to observations having prediction error. Then, we apply the next base learning algorithm. Step 3: Iterate Step 2 till the limit of base learning algorithm is reached or higher accuracy is achieved.

Stacking:

Also called as super learning and stacked regression. In stacking multiple layers of machine learning models are placed one over another where each of the models passes their predictions to the model in the layer above it and the top layer model takes decisions based on the outputs of the models in layers below it.

Let’s understand it with an example:

4 Here, we have two layers of machine learning models:



Bottom layer models (d1, d2, d3 ) which receive the original input features(x) from the dataset.



Top layer model, f() which takes the output of the bottom layer models (d1, d2, d3 ) as its input and predicts the final output. Here, we have used only two layers but it can be any number of layers and any number of models in each layer. Two of the key principles for selecting the models:



The individual models fulfill particular accuracy criteria.



## [357939178#28] The Mathematics of Poker Parte 2
url: https://www.scribd.com/document/357939178/The-Mathematics-of-Poker-Parte-2 | bucket: betting_pricing | score: 16.7 | formula_density: 5.79 | master_overlap: 0.422

\*his game has a sort of symmetry to it. $irst, consider the case where X bets. Y will raise with some fraction of his hands. all this fraction 5as before; =.y

F

G =%

!

,

5&ust as in the previous game;

owever, in this game, = is not

!

"

L X can reraise. onsider the situation once Y has raised. Yholds a hand in the range +, =%

!

. Cow X wants to put in a raise with a fraction of the hands Yraised with. \*he situation for X here is the same as the situation for Y was on the previous bet - Yhas a range, X wants to raiseL his raising standard will be the same as Y(s - he will raise with = of the hands that Y has.%

:

G =y

F

And now Y faces a bet from X, and will raise with = of the hands X has, and so on. 7enerally,then, for n 6 !>y

n

G =%

n-!

5note that y

:

, y

"

, etc., do not e%ist;%

n

G =y

n-!

5note that %

F

, %

N

, etc., do not e%ist;2e have called +,! 7ame 8B /the raising game,/ because it contains the answer to a fre)uentlyasked )uestion about poker - /how often should I raise my opponent if he can reraise me and noone can foldQ/ If we solve for =, we will know the proper fre)uency and be able to answer this)uestion. Ce%t, consider the situation where X checks. 2e know that Y will bet with all the hands better  3333333333333333333333333333333333333333333333333333333333333333333333333

THE MATHEMATICS OF POKER

!M

than %

!

and half the hands worse than %

!

>y

!

G 5!@%

!

; ? FAdditionally, the same indifference at y

!

holds from the previous game 5as there is no check-raising;, leading to the si#e of Y(s raising region y

F

being the same si#e as his checking region>

yF

G !  y

!

ubstituting>yF G l  5l @ %

!

;?FF=%

!

G F  ! %

!

%

!

G !?5F= @ !;Esing this value, we can now find the values of all the thresholds y

F

, %

:

, y

N

and so on, in terms of = by multiplying by = the appropriate number of times. Additionally, we can find y

!

in terms of =.'ut what is the value of



$or this we need one more indifference e)uation>$or Y at y

F

5indifference between raising and calling;>

X6s &anY \*aisesY callsY ie\*ence0\*uc%

+, %

:

-:-!@FF%

:

+%

:

, y

F

-F-!@!y

F

 %

:

+y

F

, %

!

## [683875922#0] Mastering Pick & Roll Spacing Techniques
url: https://www.scribd.com/document/683875922/Andreas-Pick-and-Roll-PDF | bucket: analytics_coaching_injury | score: 16.0 | formula_density: 0.0 | master_overlap: 0.44

# Mastering Pick & Roll Spacing Techniques

Andrea

Trinchieri Brose Baskets Bamberg (back-to-back German Championships)

-“Pick & Roll” is a 5-man game, not just a 2-man game. As a coach, if you’re solely focused on the screen itself, you’re limiting the effectiveness of the play. The spacing of the other 3 players is just as important. -Average pick & roll teams play pick & roll with two players, a good team does so with 3, but the best play pick & roll with 4-5. Why the pick & roll? -Quickest way to create an advantage (vitally important with the FIBA’s 24-second shot clock. Those 6 seconds (FIBA going from a 30-second shot clock to a 24-second clock) changed the game. You can’t go side-to-side and wait for the defense to make a mistake. -Involves several players in one action (all five defenders need to be engaged in a pick & roll executed with proper spacing). -A lack of proper spacing prevents your best players from attacking 1:1 situations. -It’s difficult to teach spacing. -Installing the concepts that provide proper spacing. -Getting your players to understand why it is so important. -Young players have very little understanding of how to play without the ball. -For a long time, the adage in coaching was for players to be spaced 5 meters (15 feet) apart, but as defenders have become more athletic, we must adjust this to play with even greater distance between the individual players. -Spacing used to mean “Find your positioning, get to your spot and be ready when your man is helping.” -Defenses now are broken down by the closeout not by the help (“you get beat in recovery not in help”). The most important offense is closeout offense. Offensive basketball nowadays is played through the recovery. -In Pick & Roll, there’s two spacing options: -4-out/1-in (4 players on the perimeter with a roller “breaking” the defense) -3-out/2-in (harder to learn and play, but a necessary style if you don’t have 4 shooters).

## [897401204#13] NFL Analytics with R: A Comprehensive Guide
url: https://www.scribd.com/document/897401204/Introduction-to-NFL-Analytics-with-R | bucket: analytics_coaching_injury | score: 16.0 | formula_density: 0.0 | master_overlap: 0.205

2(2), 129-145.3\. Congelio, B. “Predicting the Impact of a New Stadium on Surrounding Neighborhoods Through the Use of a

k

-means Unsupervised Clustering Algorithm.” Currently under peer review.4\. Congelio, B. “Examining Megaeventʼs Impact on Foot Traic to Local Businesses Using Mobility andDemographic Aggregation Data.” Currently writing and funded by a $15,000 grant.I am sometimes asked why I spend time in the classroom teaching this material rather than taking my domainknowledge to the “industry side” and working in the NFL or an otherwise NFL-connected outlet.The honest and, likely boring, answer is this: I love teaching. My favorite experience in the classroom yet isalways in my Sport Analytics course. The frustration and sense of helplessness is palpable in the first weeks of the semester as students attempt to wrap their head around, what a former student called, “this \[censored\]foreign language.” I insist that they keep pushing through the exercises and assignments. Oen, there is lineout my door and extending down the hallway during oice hours comprised of just students from the SportAnalytics class.And then something amazing happens.Typically about halfway through the semester, I start seeing the light bulbs go o. Instead of cursing in anger atthe “foreign language,” students begin randomly cursing in excitement as the flow of the

tidyverse

language“clicks.” Once that happens, it is o to the races because, once they understand speaking in

tidyverse

,learning more diicult packages (like

tidymodels

) seems doable.And that is why I teach. That moment where I realize my lecturing, assisting, explaining, and gentle nudging areall finally paying dividends - not for me, though. For the students.This book serves as an extension of that classroom experience. As a reader of this book, you are now a“student” and I hope you do not hesitate to reach out to me if you ever have any questions or, moreimportantly,

when (not if)

you have that “light bulb moment” and everything begins to click for you.

04/08/2025, 21:17Introduction to NFL Analytics with Rhttps://bradcongelio.com/nfl-analytics-with-r-book/18/20

Millions of documents at your fingertips, ad-free Subscribe with a free trial

This book was written using RStudioʼs

Visual Editor for R Markdown

. It was published using the

Quarto

publishing system built on

Pandoc

. As well, the following packages were used in this book:

Packages Used In This Book

arrow10.0.1CRAN (R 4.1.3)bonsai0.2.1CRAN (R 4.1.3)caret6.0-94CRAN (R 4.1.3)cowplot1.1.1CRAN (R 4.1.1)cropcircles0.2.1CRAN (R 4.1.3)doParallel1.0.17CRAN (R 4.1.3)dplyr1.1.1CRAN (R 4.1.3)extrafont0.19CRAN (R 4.1.3)factoextra1.0.7CRAN (R 4.1.1)geomtextpath0.1.1CRAN (R 4.1.3)ggcorrplot0.1.4CRAN (R 4.1.3)ggfx1.0.1CRAN (R 4.1.3)ggimage0.3.1CRAN (R 4.1.3)ggplot23.4.2CRAN (R 4.1.3)ggpmisc0.5.2CRAN (R 4.1.3)ggrepel0.9.2CRAN (R 4.1.3)ggridges0.5.4CRAN (R 4.1.3)ggtext0.1.2CRAN (R 4.1.3)glue1.6.2CRAN (R 4.1.3)gt0.8.0CRAN (R 4.1.3)gtExtras0.4.5CRAN (R 4.1.3)lightgbm3.3.5CRAN (R 4.1.3)magick2.7.3CRAN (R 4.1.1)nflfastR4.5.1CRAN (R 4.1.3)nflreadr1.3.2CRAN (R 4.1.3)nflverse1.0.2https://nflverse.r-universe.dev (R 4.1.3)nnet7.3-16CRAN (R 4.1.1)RColorBrewer1.1-3CRAN (R 4.1.3)reshape21.4.4CRAN (R 4.1.1)scales1.2.1CRAN (R 4.1.3)tidymodels1.0.0CRAN (R 4.1.3)

packageversionsource

04/08/2025, 21:17Introduction to NFL Analytics with Rhttps://bradcongelio.com/nfl-analytics-with-r-book/19/20

## [1033162731#2] US Sports Betting Apps Tested Scored and Ranked 1H25
url: https://www.scribd.com/document/1033162731/US-Sports-Betting-Apps-Tested-Scored-and-Ranked-1H25 | bucket: betting_pricing | score: 16.0 | formula_density: 0.0 | master_overlap: 0.256

No ratings yet

Myconid Druid Stats and Abilities

- Combatting Provisioning Fraud in Payments

No ratings yet

Combatting Provisioning Fraud in Payments

- Apple Security Features Overview

No ratings yet

Apple Security Features Overview

- Dark Elf Rogue Character Sheet

No ratings yet

Dark Elf Rogue Character Sheet

- Solutions To The GSM Security Weaknesses

No ratings yet

Solutions To The GSM Security Weaknesses

- Verifone Ruby

100%

Verifone Ruby

- EMTP® User Manual Version 4.4

No ratings yet

EMTP® User Manual Version 4.4

- QwikCilver Gift Card Market Overview

100%

QwikCilver Gift Card Market Overview

- SRS - Fortify Security Report

No ratings yet

SRS - Fortify Security Report

- Understanding Cryptocurrency Basics

No ratings yet

Understanding Cryptocurrency Basics

- 93 Best Websites For Bulk Buy Outlook?Accounts - Professional Buying Guide

100%

93 Best Websites For Bulk Buy Outlook?Accounts - Professional Buying Guide

- 2022 Attack Vectors Report

No ratings yet

2022 Attack Vectors Report

- Risks of Sideloading on iPhone Security

No ratings yet

Risks of Sideloading on iPhone Security

- FinTech Made Simple: A Guide

No ratings yet

FinTech Made Simple: A Guide

- Investigation Report Template Fixed

No ratings yet

Investigation Report Template Fixed

- Krungthai 3D Secure Solutions Overview

No ratings yet

Krungthai 3D Secure Solutions Overview

- Cracked Accounts for Popular Services

No ratings yet

Cracked Accounts for Popular Services

- Complete Guide To Preventing Account Takeover PDF

No ratings yet

Complete Guide To Preventing Account Takeover PDF

- GeryHat Hacking

100%

GeryHat Hacking

- Weekly Learning Activities Planner

No ratings yet

Weekly Learning Activities Planner

- Data Insertion Methods in Bitcoin

100%

Data Insertion Methods in Bitcoin

- Vietnam War Draft Simulation Activity

No ratings yet

Vietnam War Draft Simulation Activity

- Risks of Social Gaming for Youth

No ratings yet

Risks of Social Gaming for Youth

- Random Saga Battles Overview

100%

Random Saga Battles Overview

- Hacking iOS Applications

No ratings yet

Hacking iOS Applications

- Flinch Card Game Rules Explained

No ratings yet

Flinch Card Game Rules Explained

- Deck Check Form for Card Games

No ratings yet

Deck Check Form for Card Games

- Analysis of Pegasus Spyware Impact

No ratings yet

Analysis of Pegasus Spyware Impact

- Kapwa Model's Impact on Online Gambling

No ratings yet

Kapwa Model's Impact on Online Gambling

- Mahjong in Action - Google Search

No ratings yet

Mahjong in Action - Google Search

- Vulnerabilities in Two-Factor Authentication

No ratings yet

Vulnerabilities in Two-Factor Authentication

- Conseils de Paris Sportifs Quotidiens

No ratings yet

Conseils de Paris Sportifs Quotidiens

- Betway First Deposit Promotions

No ratings yet

Betway First Deposit Promotions

## [185904143#0] Physics of Football Punting Analysis
url: https://www.scribd.com/document/185904143/Physics-of-Punting-a-Football | bucket: analytics_coaching_injury | score: 15.3 | formula_density: 0.22 | master_overlap: 0.29

# Physics of Football Punting Analysis

Physics of Punting a Football

Ryan D. Hartschuh

Physics Department, The College of Wooster, Wooster, Ohio 44691

May 2, 2002A digital video camcorder was used to film the kicking leg and initial balltrajectory when punting a football. The film was analyzed frame by frameand velocities for the knee, shin, ankle, toe and two tips of the footballwere calculated as well as the launch angle of each punt. Upper and lowerleg velocities agreed with published results for similar types of kicks.Using initial velocities and launch angles in projectile motion equations,the estimated distances and hang times, neglecting air viscous forces, werecalculated and compared to the actual results. Each punt’s actual distancewas 24-33% less than estimated, but the hang time for two of three puntswas consistent with estimates.

INTRODUCTION

Sports provide an environment of controlled movements, and thus allow practicalstudies of classical Newtonian physics. Thehuman leg is utilized in several types of specifickicking actions: martial arts, placekicking a ballfrom the ground, and dropkicking a ball in mid-air. This report will focus on the leg and ballvelocities for punting an American football(dropkick in mid-air).When air viscous forces are neglected aprojectile’s range is symmetric about 45˚. Underactual conditions, however, a punt’s range may bemaximized at angles less than 45˚. This is of concern to a punter whose objective is two-fold:maximize hang time to allow time for histeammates to run down field and maximizedistance to help his team’s field position. Themaximization of both goals is what Brancazio

1

refers to as the “kicker’s dilemma.”In a kicking motion, the leg acts like awhip. The hip muscles accelerate the upper legthrough the back swing while the knee is bent.Once the foot has cleared the ground, the upperleg muscles extend the lower leg at the knee tostrike the ball with the foot at maximum velocity.The foot meets the ball for a punt after the ball isdropped from the hands. The height at which itimpacts the foot is the

impact height

. A well-kicked punt will leave the foot with a rotationabout its long axis, providing a stable spiralthroughout the punt’s flight.Initial velocities and launch angles of threepunts were calculated from video analysis andused to estimate distances and hang times basedon simple projectile motion equations. Theestimated values were then compared to the actualresults. Differences can be attributed to airresistances and lifts resulting from the ball’sorientation during its flight path. The impactheights and foot angles of three other punts werecompared to their launch angles. Velocities of theknee, shin, ankle, and toe on the kicking leg werealso determined.

THEORY

Equations for hang time and horizontaldistance can be derived from the projectileequations of motion

y t v t a t

oy y

( )

= −

12

## [869388333#5] Understanding Market Microstructure
url: https://www.scribd.com/document/869388333/1-MM | bucket: quant_trading | score: 15.0 | formula_density: 0.0 | master_overlap: 0.471

techniques like "information share" to estimate the contribution of different trading venues or participant types to the price discovery process. They also analyze how information is incorporated into prices, distinguishing between gradualand rapid price adjustments.\\* \*\*High-Frequency Trading Strategies and Their Impact:\*\* A substantial portion of recent empirical work examines the actual strategies employed by HFT firms and their effects on market quality. This includes analyzing the profitability of HFT strategies, their contribution to liquidity, and their role in events like flash crashes.\\* \*\*The Limit Order Book (LOB) Dynamics:\*\* With the dominance of order-driven markets, empirical studies of the LOB are crucial. Researchers analyze order submission and cancellation patterns, the shape of the LOB, and how the book reactsto incoming orders and information.\\* \*\*Regulation and Market Design:\*\* Empirical research plays a vital role in evaluating the impact of regulatory changes (e.g., tick size changes, circuit breakers, dark pool regulations) on market microstructure outcomes. These studies provide evidence-based insights for policymakers.\*\*Methodologies in Empirical Microstructure:\*\*Empirical microstructure often employs advanced econometric and statistical techniques to analyze massive datasets. These include:\\* \*\*Time Series Analysis:\*\* Techniques like Vector Autoregressions (VAR) and VectorError Correction Models (VECM) are used to model the dynamic relationships between prices, volumes, and order flow.\\* \*\*Event Studies:\*\* Researchers analyze market behavior around specific events (e.g., earnings announcements, news releases) to understand how information is incorporated into prices.\\* \*\*High-Frequency Econometrics:\*\* Specialized methods are developed to handle the unique characteristics of tick data, including irregular time intervals, discreteness of prices, and microstructure noise.\\* \*\*Machine Learning and AI:\*\* Increasingly, machine learning algorithms are being used to identify complex patterns in high-frequency data, predict market movements,and even design trading strategies.\*\*Current Research Frontiers:\*\*The field of empirical market microstructure continues to evolve, with several exciting research frontiers:\\* \*\*Cryptocurrency Market Microstructure:\*\* The unique characteristics of cryptocurrency markets (decentralization, high volatility, different regulatory environments) present new challenges and opportunities for microstructure research.\\* \*\*The Role of Artificial Intelligence and Machine Learning:\*\* Moving beyond simple applications, researchers are exploring how advanced AI models can better understand and even simulate complex market dynamics, including the interactions ofdifferent algorithmic strategies.\\* \*\*Market Resilience and Stability:\*\* In the wake of events like flash crashes, there is a growing focus on understanding and measuring market resilience – the ability of markets to recover from shocks.\\* \*\*Interconnectedness Across Markets:\*\* Research is increasingly examining how microstructure effects propagate across different asset classes (e.g., equities, bonds, derivatives) and across international borders.\\* \*\*Regulatory Technology (RegTech):\*\* The application of technology, including AI,to improve regulatory oversight and surveillance of financial markets is a growing area.

## [202297038#9] NCAA Ball Screen Concepts Explained
url: https://www.scribd.com/document/202297038/Chalkboard-Combo | bucket: analytics_coaching_injury | score: 15.0 | formula_density: 0.0 | master_overlap: 0.493

8 Areas to Cover During a Timeout8 Areas to Cover During a Timeout8 Areas to Cover During a Timeout8 Areas to Cover During a Timeout

1\. Who has possession and where is it? (“Where’s the ball?) 2\. What defense are you in? (Matchups?) 3\. What offensive set are you running? 4\. Foul situation (Are you in bonus? Is anyone in trouble?) 5\. Timeouts remaining (Chris Webber rule) 6\. How are you handling ball screens? 7\. How are you guarding the post? 8\. Time and score

Zak Boisvert 04/07/10 Daily Chalkboard Twitter: @ZakBoisvert

Zak Boisvert 04/07/10 Daily Chalkboard

Twitter: @ZakBoisvert

April 7, 2010 Chalkboard

NCAA Championship Game X’s & O’s Breakdown: Butler

Shallow Cut + Seal

Despite this being a relatively simple action, Butler had a large amount of success on this. 2 (Shelvin Mack) crosses halfcourt just wide of the lane line extended with 1 (Ronald Nored) off of the opposite lane line. What makes the play work is the timing of Nored and Mack working together. Right as 1 starts to make his shallow cut, 2 drives the left through the gap 1 just vacated. The final part is 5’s seal. This is NOT a duck-in, rather 5 is trying to catch x5 on his high side and drive him up towards the free throw line to clear space for either a drive by 2 or a hook post feed by 2.

Ball Screen set: Diagram 1:

Starting in a double stacks set, 2 pops for a catch as 1 goes to screen 5 after passing.

Diagram 2:

5 sprints into a side ball screen for 2. 3 moves up the wing area acting as if he is going to back screen on 5’s roll (something Butler likes to do).

Diagram 3:

Instead of back screening for 5, 3 turns and looks to screen in for 4. 4 comes over the top of both 3 and 5’s screen (who turned after setting the ball screen). 2 looks to throw

Zak Boisvert 04/07/10 Daily Chalkboard Twitter: @ZakBoisvert

Zak Boisvert 04/07/10 Daily Chalkboard

Twitter: @ZakBoisvert

back to 4 for a three (this is tough for 4 to get his feet down, but run it for your best shooter—Butler runs it for Hayward—and you’ll be fine).

Zak Boisvert 02/23/10 Daily Chalkboard Twitter: @ZakBoisvert

February 23, 2010 Chalkboard

Butler set play vs 2-3 zone

Run to start the 2

nd

half in their “Bracket Buster” game vs Siena’s 2-3 zone

1 2

Diagram 1:

The action is initiated by 3 running off of 5 to loop up to the left elbow while 2 cuts over the top to head to the right wing. 4 pops to the left corner.

Diagram 2:

## [102628372#24] Banc De Binary: A Comprehensive Guide
url: https://www.scribd.com/document/102628372/Binary-Options-e-Book | bucket: quant_trading | score: 15.0 | formula_density: 0.0 | master_overlap: 0.397

A level is the quoted price for an option of an underlying asset. The level changes and is updated frequently according to different parameters that Banc De Binary proprietary algorithms take into account. The levels we present in the trading boxes are those at which Banc De Binary is willing to sell options and are Reuters real-time market levels. For more details about how expiry levels are determined, refer to the website (www.bbinary.com).

What is the expiry rate?

The expiry rate is the price of the underlying asset according to Reuters at the time of expiry of the option. This rate determines if the option has expired in-the-money or out-of-the-money. A different expiry rate is determined for each underlying asset. The calculation of the expiry rates is detailed on the Banc De Binary website (www.bbinary.com).

What is the expiry time?

The expiry time is the time and date when the trade ends. If your forecast is correct at this time, you will be “in-the-money”.

What is the difference between purchasing options in Banc De Binary and buying Put and/or Call options in the stock market?

The options available in Banc De Binary are binary options (refer

to the rst question for a detailed denition). They are different

to standard (“vanilla”) option chains that are offered by stock

exchanges. The latter typically have longer expiry dates, signicantly uctuating yields, and can be sold before expiry. Binary options have a xed return and are offered for different expiry points from the

end of an hour to the end of a month.

Frequently Asked Questions

Millions of documents at your fingertips, ad-free Subscribe with a free trial

55

Banc de Binary

Where can I view the precise trading hours of each asset?

A detailed list of all our available assets, their description, expiry times, symbol and trading hours is presented in the Platform Asset Index on the Banc De Binary website (www.bbinary.com).

What happens if the expiry rate of a given underlying asset is identical to the rate at which the transaction was made?

The option nishes at-the-money and the amount of the

investment is returned to you.

What is the time zone of the expiry time?

The site’s trading hours and expiry times are shown in a GMT time zone.

Are the prots taxable?

As a Banc De Binary customer, you are responsible for your taxation liabilities, if any, at your place of residence. See our general terms for more details.

Why can’t I invest?

## [903855297#1] Model Calibration and Backtesting Guide
url: https://www.scribd.com/presentation/903855297/Model-Calibration-and-Backtesting | bucket: ml_models | score: 15.0 | formula_density: 0.0 | master_overlap: 0.471

Backtesting is the process of evaluating a nancial strategy or model by applying it to historical data. For startups, this means testing their [nancial decisions against past](https://fastercapital.com/content/Sunk-Cost-Fallacy--Navigating-the-Sunk-Cost-Fallacy--Smart-Financial-Decisions-Beyond-Past-Losses.html) market conditions, economic cycles, and unforeseen events

Example: A ntech startup wants to launch a new lending product. By backtesting against historical credit cycles, they can estimate default rates during economic downturns and adjust their risk appetite.

How Backtesting Works

Analysts use backtesting as a way to test and compare various trading techniques without risking money. The theory is that if their strategy performed poorly in the past, it is unlikely to perform well in the future (and vice versa). The two main components looked at during testing are the overall protability and the risk level taken.

Implementation

A backtest is usually coded by a [programmer](https://corporatefinanceinstitute.com/resources/management/programming/) running a simulation on the trading strategy. The simulation is run using historical data from stocks, bonds, and other nancial instruments. The person facilitating the backtest will assess the returns on the model across several dierent datasets.

Common Backtesting Measures

•

Net Prot/Loss

•

Return

: The total return of the portfolio over a given time frame

•

[Risk-Adjusted Return](https://corporatefinanceinstitute.com/resources/wealth-management/risk-adjusted-return-ratios/)

: The return of the portfolio adjusted for a level of risk

•

Market Exposure

: the degree of exposure to dierent segments of the market

•

[Volatility](https://corporatefinanceinstitute.com/resources/career-map/sell-side/capital-markets/volatility-vol/)

: The dispersion of returns on the portfolio

## [542103346#2] Effective Pick and Roll Strategies
url: https://www.scribd.com/document/542103346/Pick-and-Roll-for-Basketball | bucket: analytics_coaching_injury | score: 14.0 | formula_density: 0.0 | master_overlap: 0.443

3\. Correct Screening Angle

The angle that the screen is set on is arguably the most important part of the pick and roll yet is often overlooked by most coaches.

If you take anything at all from this article, let it be that you focus more on the angle your players are setting on- ball screens.

It’s one of those small details that can lead to big results on the court.

So, what’s the correct screening angle?

Players should be setting the screen on the back hip of the on-ball defender.

This will force the on-ball defender to fight over the screen and will lead the dribbler in the direction of the  basket.

For an example, imagine a pick and roll at the top of the key…

Most of the players I currently see at a youth level will set the screen with their back facing the sideline.

This isn’t effective as it allows the on

-ball defender to slip under the screen and re-establish position quickly. The correct way to set this screen would be with their back facing the corner of the court. This makes it difficult for the defender to slip under the screen and will give the dribbler (and offense) a big advantage when attacking the paint to create a scoring opportunity.

4\. Screener Makes Contact

The final part of preparing for the pick and is for the screener to make contact when setting the screen.

This requires them to hunt out the on-ball defender, focus on the correct angle, and then make contact as they set a strong screen.

As this screen is set, 100% focus should be on setting a solid screen. I see far too many players set weak screens

as they’re too focused on rolling quickly and getting the basketball.

The reason making contact is beneficial when performing the pick and roll is that it leaves no room for the defender to maneuver around the screen.

If the screen is set a step off and there’s extra space, it’s far easier for the on

-ball defender to drop their shoulders and beat the stationary screen. This rule also prevents young players from setting a screen on an area instead of seeking out one of the defenders which can be a big problem for young teams.

5\. Dribbler Attacks Off the Screen

Once the screen has been set correctly, it’s now up to the dribbler to read the defense and use the screen.

When dribbling off the screen, the dribbler must drive by the screener shoulder-to-shoulder and use at least two dribbles to create separation and see how the defense reacts.

The dribbler must have an attacking mindset!

## [980425496#1] Carbon Markets: Pricing and Policy Insights
url: https://www.scribd.com/document/980425496/Carbon-Markets-Microstructure-Pricing-and-Policy-ISBN-9783319728469-3319728466-Accessible-PDF-Download | bucket: quant_trading | score: 14.0 | formula_density: 0.0 | master_overlap: 0.465

TRS TSPRUNFCCC VARWPC WPCT

Intercontinental ExchangeInternational Emissions TradingIndependent Software VendorsInternational Transaction LogJoint ImplementationMarket-Efficiency CoefficientMarket Stability ReserveMegawatts National Allocation Plans New York Stock ExchangeOver the Counter Person Holding AccountResponsible IndividualRelative SpreadRegular Trading HoursSaudi Stock MarketTonne of CO

2

Trade Registration SystemTraded SpreadUnited Nations Framework Convention on Climate ChangeVector Autoregressive ModelWeighted Price ContributionWeighted Price Contribution per Trade

Contents

1 An Introduction to the Book 2 Emissions Trading in Europe: Background and Policy3 Price Discovery and Trading After Hours on the ECX4 The Price Impact of Block Emissions Permit Trades5 The Liquidity Effects of Trading Carbon Financial Instruments6 Liquidity and Market Efficiency in Carbon Markets7 The FutureBibliographyIndex

List of Figures

Fig. 2.1 Response of carbon financial instruments to a recession

Fig. 3.1 Trading volume and volatility

Fig. 3.2 Log median and mean trade size

Fig. 3.3 Unbiasedness regressions by intervals

Fig. 4.1 Intraday variations in relative bid-ask spread on the ECX

Fig. 5.1 Time series of quoted, relative and effective bid-ask spreadestimates

Fig. 6.1 Market efficiency measured by 15-minute return predictions with15-minute lagged Euro Order Imbalance

Fig. 6.2 Daily average traded spread and relative spread for ECX, 2008– 2012

Fig. 6.3 Monthly illiquidity/price impact ratios

List of Tables

Table 2.1 Phases of the European Union Emissions Trading Scheme (EU-ETS)

Table 3.1 Trading summary

Table 3.2 Information asymmetry and half-spread by time interval

Table 3.3 Weighted price contribution by time intervals

Table 3.4 Weighted price contribution per trade by time intervals

Table 3.5 Unbiasedness regressions by intervals

Table 4.1 Summary statistics for block trades

Table 4.2 Determinants of price impact of block trades

Table 4.3 Determinants of price impact and block trade sizes (purchases)

Table 4.4 Determinants of price impact and block trade sizes (sales)

Table 5.1 Table of events and corresponding dates

Table 5.2 Descriptive statistics

Table 5.3 Average abnormal returns

Table 5.4 Short-term trading volume changes around events

Table 5.5 Long-term trading volume around events

Table 5.6 Short- and long-term liquidity changes on the EEX

Table 6.1 Descriptive statistics for 15-minute liquidity and order imbalance proxies

Table 6.2 Correlations for 15-minute trading intervals on the ECX

Table 6.3 Predictive regressions of 15-minute returns on lagged order imbalance

Table 6.4 Distribution of liquid and illiquid days on the ECX (2008–2011)

Table 6.5 Predictive regressions of 15-minute returns on lagged

OIB€

t

andlagged

OIB€

t

interacted with an illiquidity dummy

Table 6.6 Liquidity and market efficiency dynamics: Granger causalityanalysis

Table 6.7 Daily variance ratios for EUA futures contracts across trading periods

(1)(2)

© The Author(s) 2018Gbenga Ibikunle and Andros Gregoriou, Carbon Markets, https://doi.org/10.1007/978-3-319-72847-6\_1

1\. An Introduction to the Book

Gbenga Ibikunle

1

and Andros Gregoriou

2

University of Edinburgh, Edinburgh, UK University of Brighton,[Bri](http://0.0.0.0/)ghton, UK

## [356945215#2] Football Basics for Beginners
url: https://www.scribd.com/document/356945215/Football-101 | bucket: analytics_coaching_injury | score: 14.0 | formula_density: 0.0 | master_overlap: 0.547

Offensive Guard (G)

A member of the offensive line. There are two guards on every play, and they line up on either side of the offensive center. Their job is to block various defensive players.

Center (C)

The offensive lineman who hikes (or snaps) the ball to the quarterback at the start of each play. The center lines up in the middle of the offensive line, between the offensive guards. His or Her primary job is to hike the ball and then to block various defensive players.

Additional Offensive Thoughts: two main advantages a.

Lineman i.

Snap count ii.

Direction of play – get position  b.

QB – Limit mistakes i.

Throw the short pass short ii.

Throw the long pass long c.

RB i.

Run to day light (eyes up) ii.

Run hard (keep your knees up) iii.

Run north and south – meaning run straight ahead. Limit running sideways d.

Other considerations i.

Moving the chain: You don’t need to gain 50 yards on every play. Ideally, gain 3.5 yards per play. Gain 3.5 yard per play average, good chance you’ll win more games than you don’t. ii.

Down & distance: You’ll hear this phrase often if you watch the NFL or Collegegames. What it tells you is the down and distance needed for a first down. Favorable down and distance numbers are: 1.

1

st

& < 11 yards (normally 1

st

& 10 yards) 2.

2

nd

& < 7 yards 3.

3

rd

& < 4 yards a.

If our down and distance lies outside these numbers then our odds for moving the chains (getting a first down goes down)  Note: See “What is Down & Distance?”

Defense

Normally there are no restrictions on alignment of players for defensive teams. The MYFL  prohibits “crashing” linebackers which means no blitzing of linebackers before the ball is snapped (offence starts the play).

Defensive End (DE):

A defensive player who lines up at the end of the defensive line. The job of the defensive end is to contain the running back/quarter back on running plays to the outside, and rush the quarterback on passing plays. The defensive end may also be called an outside linebacker.

Defensive Tackle (DT):

A defensive player who lines up on the interior of the defensive line. The duties of a defensive tackle include stopping the running back on running plays, getting  pressure up the middle on passing plays, and occupying blockers so the linebackers can roam free. He usually lines up on or near the offensive tackle.

Nose Tackle (NT

## [925450676#0] Cricket Analytics: Transforming the Game
url: https://www.scribd.com/document/925450676/Sports-Analytics-in-Cricket | bucket: analytics_coaching_injury | score: 13.0 | formula_density: 0.0 | master_overlap: 0.359

# Cricket Analytics: Transforming the Game

Sports Analytics in Cricket: How Data is Changingthe Game

Abstract

This paper explores the growing role of sports analytics in cricket, examining how data hastransformed player performance analysis, strategy, and fan engagement. From predictive modelingand video analysis to Hawk-Eye technology and data-driven selection policies, analytics hasredefined cricket in the 21st century. The findings suggest that analytics enhances decision-makingbut also raises questions about over-reliance on data.

Introduction

Cricket, historically reliant on intuition and traditional coaching methods, has undergone a revolutionwith the integration of sports analytics. The increasing availability of data has changed howcoaches, players, and teams approach the game. Today, franchises like the IPL and national teamsleverage technology to improve performance and gain competitive advantage.

Literature Review

Studies on sports analytics in cricket draw parallels to the 'Moneyball' effect in baseball.Researchers highlight that cricket analytics encompasses batting strike rates, bowling lengths,fielding efficiency, and even psychological readiness. Reports from the International Cricket Council(ICC) and analytics firms show that teams adopting data-driven strategies outperform those relyingsolely on traditional methods.

Methodology

This paper employs a qualitative review of secondary data, focusing on technologies such asHawk-Eye, Decision Review System (DRS), player tracking systems, and match prediction models.Data from league reports, peer-reviewed articles, and performance analytics case studies havebeen used to understand the impact of analytics on cricket.

Analysis & Discussion

1\. Batting and Bowling Strategies: Analytics helps identify bowlers’ weaknesses and optimal battingzones. 2. Player Selection: Teams use algorithms to scout talent based on strike rate consistency,economy rates, and fitness levels. 3. Workload Management: GPS tracking and performance datareduce injuries by monitoring player workload. 4. Match Predictions: Predictive analytics providefans and franchises with insights into winning probabilities. 5. Fan Engagement: Platforms now uselive data visualization and stats dashboards to enhance the spectator experience.

Conclusion

Sports analytics has transformed cricket from an intuition-driven sport into a data-powered game.While data improves performance and commercial appeal, the challenge lies in balancing analyticswith human judgment. The future of cricket will likely see deeper integration of AI, machine learning,and real-time analytics, further shaping the strategies and experiences of players and fans alike.

References

1\. International Cricket Council (2023). ICC Annual Report. 2. Lewis, J. (2021). Sports Analytics inCricket. Journal of Data Science in Sport. 3. Patel, A. (2020). Hawk-Eye Technology and CricketDecision-Making. Sports Technology Review. 4. ESPNcricinfo Analytics Reports (2019–2023). 5.Kumar, R. (2019). The Data Revolution in Cricket. Analytics in Sports Journal.

## [1036187742#2] Case Studies MM - 260330 - 160953
url: https://www.scribd.com/document/1036187742/Case-Studies-MM-260330-160953 | bucket: quant_trading | score: 12.0 | formula_density: 0.0 | master_overlap: 0.414

- Factor Models and Arbitrage Pricing Theory

No ratings yet

Factor Models and Arbitrage Pricing Theory

- Behavioral Factors in Investment Decisions

No ratings yet

Behavioral Factors in Investment Decisions

- Overview of Financial Markets Concepts

No ratings yet

Overview of Financial Markets Concepts

- Practice Questions For Slide-IB-4

No ratings yet

Practice Questions For Slide-IB-4

- Asset Pricing with Asymmetric Information

No ratings yet

Asset Pricing with Asymmetric Information

- Kyle Model in Market Microstructure

No ratings yet

Kyle Model in Market Microstructure

- Portfolio Management Models Overview

No ratings yet

Portfolio Management Models Overview

- Empirical Asset Pricing Overview

No ratings yet

Empirical Asset Pricing Overview

- Optimal High-Frequency Trading Strategies

No ratings yet

Optimal High-Frequency Trading Strategies

- Market Making Dynamics with Price Competition

No ratings yet

Market Making Dynamics with Price Competition

- Asset Pricing: EMH & Behavioral Finance

No ratings yet

Asset Pricing: EMH & Behavioral Finance

- Asset Pricing Models in Pakistan Stock Exchange

No ratings yet

Asset Pricing Models in Pakistan Stock Exchange

- Asymmetric Information in Asset Pricing

No ratings yet

Asymmetric Information in Asset Pricing

- Behavioral Finance in Wealth Management

No ratings yet

Behavioral Finance in Wealth Management

- Investment Banking Risk Management Quiz

No ratings yet

Investment Banking Risk Management Quiz

- Practice Questions For Slide-IB-5

No ratings yet

Practice Questions For Slide-IB-5

- Behiviroral Finance Notes Sem 6-Aditya Shet

No ratings yet

Behiviroral Finance Notes Sem 6-Aditya Shet

- FINA 4310 Midterm Exam Solutions

No ratings yet

FINA 4310 Midterm Exam Solutions

- Analyzing Liquidity in Pakistan's Stock Market

No ratings yet

Analyzing Liquidity in Pakistan's Stock Market

- 01 - HFT in A Limit Order Book

No ratings yet

01 - HFT in A Limit Order Book

- Finance Fundamentals: Risk and Value

No ratings yet

Finance Fundamentals: Risk and Value

- High-Frequency Market Making Strategies

No ratings yet

High-Frequency Market Making Strategies

- Contemporary Finance Issues 2023-24

No ratings yet

Contemporary Finance Issues 2023-24

- Narrative Asset Pricing from News Text

No ratings yet

Narrative Asset Pricing from News Text

- مقارنة نماذج تسعير الأصول

No ratings yet

مقارنة نماذج تسعير الأصول

- Narrative Factors in Asset Pricing

No ratings yet

Narrative Factors in Asset Pricing

- JDA Payment Demand Note Details

No ratings yet

JDA Payment Demand Note Details

- South Point High School Fee Structure 2024-25

No ratings yet

South Point High School Fee Structure 2024-25

- Financial Management Quiz Answers

No ratings yet

Financial Management Quiz Answers

- Valuation Guidelines for Corporate Finance

No ratings yet

Valuation Guidelines for Corporate Finance

- History and Economy of South Korea

100%

History and Economy of South Korea

- Legal Objection to Bank Demand Notice

## [705667332#1] Binary Options Trading Bible
url: https://www.scribd.com/document/705667332/Binary-Options-Trading-Bible | bucket: quant_trading | score: 12.0 | formula_density: 0.0 | master_overlap: 0.436

Select the asset you want to trade. You might choose commodities like oil or gold, stocks like Google or Microsoft, currencies like USD/JPY, or indices like NASDAQ. 2.

Predict the Price Movement:

Decide whether the price of the chosen asset will go up or down within the selected time frame. 3.

Investment Amount

: Determine the amount of money you wish to invest in this trade. This amount is at risk and may be lost if your  prediction is inaccurate. 4.

Select Call or Put Option:

If you believe the price will go up, choose a call option. If you think it will go down, select a put option.

5.

Set Expiry Time

:

Choose the duration of the trade. Binary options can have short expiration times, such as 60 seconds, or longer ones, like several hours or days.

6.

Monitor the Trade:

Once the trade is active, monitor the price movement of the asset. If it moves in the direction you predicted and stays within the predetermined range, you win the trade. 7.

Outcome:

When the trade expires, you either receive a fixed payout (if your prediction is correct) or lose your investment (if your  prediction is wrong).

Risks and Considerations:

High Risk:

Binary options trading can be highly speculative and involves a significant risk of losing the invested capital. The outcome is binary, meaning you either win a fixed amount or lose your entire investment.

Broker Dependence:

The trading experience and potential payouts can vary significantly between different brokers. It's crucial to choose a reputable and regulated broker.

Market Volatility:

Sudden market movements can cause losses, especially if the trade's expiry time is very short.

Lack of Ownership:

When you trade binary options, you don't own the underlying asset; you are merely predicting its price movement.

Education and strategy:

Successful binary options trading often requires a deep understanding of the markets and a well-thought-out trading strategy. Without proper knowledge, it's almost like gambling.

IMPORTANT NOTE

\- It's important to thoroughly research and understand  binary options trading and consider seeking advice from a financial advisor  before engaging in this type of trading, especially if you are new to financial markets.

ABOUT THE BOOK The

purpose of this book is to teach you and educate you on how to make money in binary options trading.

## [1019141524#1] Digital Option
url: https://www.scribd.com/document/1019141524/Digital-Option | bucket: quant_trading | score: 11.7 | formula_density: 7.78 | master_overlap: 0.421



 

√ 

∫





\*



√ +



 √ 

dz Let





√ 

= p, dz = dp, z =

 √ 

, p =



√ 





√ 

W(x,t) =







 

√ 

∫











√ 





√ 

dp, let

√ 





√ 

=





W(x,t) =















√ 

∫













dp =

















√ 

∫















dp (We can change the limits of the Integrand because what we have is the PDF of the Standard Normal distribution, and Normal distribution is symmetric in nature)

W(x,t) =

















N(





),





=

√ 





√ 

Z(x,τ) = =

















W(x,τ), x = ln(S/K), τ =









, Z(x,τ) =





Z(x,τ) =











































N(





) =





























N(





)

Z(x,τ) =









N(





)





=











N(





)



= D





N(





) This is the formula for a Digital Option paying $D at maturity if the Spot > Strike at maturity.





=

(



)√ 





(





)√ 

=

(



) 





\+



(





) 









=

(



)



+





\[









\] =

(



) 



















=

(



) 













## Share this document

- Share on Facebook, opens a new window
- Share on LinkedIn, opens a new window
- [Share with Email, opens mail client](mailto:?subject=Read%20Digital%20Option%20on%20Scribd&body=I%E2%80%99m%20reading%20Digital%20Option%20on%20Scribd:%20https%3A%2F%2Fwww.scribd.com%2Fdocument%2F1019141524%2FDigital-Option)

Millions of documents at your fingertips, ad-freeSubscribe with a free trial

## You might also like

- MIT18 02SCF10Rec 65 300k

10 views

MIT18 02SCF10Rec 65 300k

- 3bab03c6422f45cf89 251115 033832

12 views

3bab03c6422f45cf89 251115 033832

- Action Principle in Path Calculus

Action Principle in Path Calculus

- Lec3 Phy101

Lec3 Phy101

- Stochastic Differential Equations: Florian Herzog 2013

16 views

Stochastic Differential Equations: Florian Herzog 2013

## [13019008#23] Making A Fortune From Fixed Odds Financial Trading
url: https://www.scribd.com/doc/13019008/Making-a-Fortune-From-Fixed-Odds-Financial-Trading | bucket: betting_pricing | score: 11.0 | formula_density: 0.0 | master_overlap: 0.405

as well known. Seasonality involves the usage of the calendar and past results to forecast the likelihood of the same event happening again. For example, Gold tends to be strong in September whereas stock markets tend to be weak. Periods around market holidays such as Christmas, anksgiving, Independence Day and the rst few days of the month tend to be stronger. e well known saying, “Sell in May and go away,” whilst not perfect, has worked as a good base to a trading system which I used to make large prots in 2008. You will also nd seasonality in commodities and some currencies. Watch the JPY strengthen around March, as large Japanese companies close their nancial books and tend to put Yen back on their balance sheet.

•

Combine Spread Bets and Fixed Odds

Let’s say you have a core view that the FTSE100 is going down and you have placed a spread bet to back this idea. Aer a week or so the FTSE100 starts going up or sideways. You could of course close your spread bet, or you could leave it open and look to place a xed odds bet to run along side it; maybe a barrier range, so whilst the market is going sideways your spread bet will not be making money, but at least your xed odds will make a prot.

Millions of documents at your fingertips, ad-free Subscribe with a free trial

A

re you missing out?Fixed Odds nancial betting is now over 10 years old and has come a long way, oering both small and not so small clients a way to back markets in unique ways. I have personally used BetOnMarkets.com since 1999 and have traded a good few million pounds worth of bets during the last few years. I can assure you that it’s a serious trading vehicle that can compliment both spread betting and other forms of investing and its popularity will continue to grow. You can open a xed odds account within minutes and start trading with as little as £25.Regardless of what the nancial markets are doing, there are plenty of opportunities for you to prot using BetOnMarkets’ xed odds bets with strictly limited risk.May I wish you every success as a professional xed odds nancial trader.

Conclusion

Millions of documents at your fingertips, ad-free Subscribe with a free trial

About Vince Stanzione

V

ince Stanzione has been trading markets for over 23 years. He now trades his own accounts as well as teaching others and is the author of “Making Money from Financial Trading.” For more information go to www.ntrader.net

Millions of documents at your fingertips, ad-free Subscribe with a free trial

## [1043667360#7] Binary Formula 1
url: https://www.scribd.com/document/1043667360/Binary-Formula-1 | bucket: quant_trading | score: 11.0 | formula_density: 0.0 | master_overlap: 0.118

.Whenit'sdoubled,place$30 trades for month2.

And

whenit's tripled,play$40

t

rades

.

Thehigher your account balancegets,thebigger

your

stakescan

b

e.It's beensaid that 95%of traders losetheir

mon

e

y

.I feelthe

ﬁgure'sh

i

gher

.95 peopleout of a100 opentheir account withthe

grand

ideaofgetting richfrom

pushing

afew

buttons

on

theircomputerkeyboard

.But thefact is,theyDON'THAVE ATRADING P

LA

N.And thisis what willmakeyourichinthelong

run

.Youdon't havetowinevery

trade.

Your wins just need to FARoutpaceyour losses

and

you'reingood

stead

.I canassureyouthat evenif youmistimeyour

t

rades;

youcanmakeat LEAST100%amonthonyour

accoun

t

.And THATis being

conserv

a

ti

v

e.If youwant to read further,thebest money

managemen

t

systemfor traders is

outlined

inRyanJones'

book

The Trading Game: Playing by the Numbers toMake Millions.Init,he

outlines

how 'Fixed Ratio' money

man

a

gemen

t

canmakeyourichinthelong run.It's agood read

and

abook everytrader should havewithinarms

reach

wherever you

trade

FINALTHOUGHTSWhenyou

purchased

this book,it showed that

you

'r

eserious aboutmaking moneyand

changing

thelife

you

'r

e

currently

living

now

.I hopethat youmaster this

t

rad

i

ngtechnique

becauseitcanserveyoufor

lif

e.As long as youlive,youcanget up everyday

know

i

ng

that youhave

multipleopportunities

to makea

pro

fit

.Thelaws of this trading strategyWILLNEVERCH

A

NGE.Theyare

mathematical.Scientiﬁc.

And willremain

constan

t

over thepassageoftime

regardless

of what

happ

e

ns

withinthe

markets.

This is theperfect side

business

youcould ever start

t

hat

hands you

super-normal

gains inverylittle

ti

m

e.Likeany

business,

youwillhavelosses.But theywill

pal

ein

comparison

to the

multitude

of

winning

trades you

w

ill

h

a

v

e.I wishyouthebest of luck inyour trading career.And

t

hat

youwillindeed reward

yourself

withthe

i

ndepend

e

nceand

freedomthatcomes withhaving hugeamounts of success.

## [934978451#0] Over/Under Betting Insights in Football
url: https://www.scribd.com/document/934978451/Selection-Tool-Columns-Guide | bucket: analytics_coaching_injury | score: 10.3 | formula_density: 1.56 | master_overlap: 0.641

# Over/Under Betting Insights in Football

[Pro Trader Stats Explained](https://www.youtube.com/watch?v=959N8Uovbt0)

Contents

Pro Trader Stats Explained

......................................................................................................................

1

G: Lowest GP (Games Played)

.............................................................................................................

2

H: Lay Over 3.5 – 0-10 min Goal %

......................................................................................................

3

I: Lay Over 3.5 – 11-20 min Goal %

.....................................................................................................

3

J: FHG – Last 8 H Team (S or C) at H

....................................................................................................

4

K: FHG – Last 8 A Team (S or C) at A

....................................................................................................

4

L: FHG – Last 8 Games with a FHG

......................................................................................................

5

M: Season Based FHG %

......................................................................................................................

6

R: Season Based SHG %

.......................................................................................................................

6

N – O: Aaron's FHG STATS

...................................................................................................................

7

P – Q: Aaron's SHG STATS

....................................................................................................................

7

R: Season-Based SHG Season

..............................................................................................................

8

S: Last 8 Games with a SHG

.................................................................................................................

9

T – W: Last 8 0.5, 1.5, 2.5, 3.5

...........................................................................................................

10

X – AA: Implied Odds

.........................................................................................................................

11

AB – AC: SHG % in Last 8 Games

.......................................................................................................

12

AD – AK: Home Team L8 / Away Team L8

.........................................................................................

13

AL – AP: Points Per Game Home Team

.............................................................................................

14

AQ – AU: Points Per Game Away Team

.............................................................................................

15

AV: Points Per Game Home vs Away Relevance

................................................................................

16

AW – BA: Aack vs Defence Stats (1 Highest Rated)

.........................................................................

17

BA: Relevance 2

.................................................................................................................................

18

BB: Magic number

.............................................................................................................................

19

BC: Home Average Goals

...................................................................................................................

20

BD: Away Average Goals

...................................................................................................................

20

BE: BTTS Season

................................................................................................................................

21

BF: BTTS L8

........................................................................................................................................

21

BG – BJ: Home Team standard deviaon

..........................................................................................

22

BK – BN: Away Team standard deviaon

..........................................................................................

22

Millions of documents at your fingertips, ad-free Subscribe with a free trial

[G: Lowest GP (Games Played)](https://youtu.be/959N8Uovbt0?t=203)

Shows the lowest number of games played so far in the current season by either team. Recommended minimum number is 8. If Team A has played 10 games and Team B has played 8 games, the number shown here will be 8.

Millions of documents at your fingertips, ad-free Subscribe with a free trial

[H: Lay Over 3.5 – 0-10 min Goal %](https://youtu.be/959N8Uovbt0?t=230)[I: Lay Over 3.5 – 11-20 min Goal %](https://youtu.be/959N8Uovbt0?t=230)

Columns H and I are relevant to the Lay The Over 3.5 strategy. The percentage gures at the top set the boundaries for the green gures.

The gures show the percentage of total goals scored or conceded by both teams within either 0-10 minutes or 11-20 minutes. The over 3.5 strategy requires numbers that are less than 5% for that game. This is the number of goals scored or conceded in that me period divided by the total number of goals scored or conceded by each team.

Millions of documents at your fingertips, ad-free Subscribe with a free trial

## [690743551#5] Financial Market Microstructure Analysis
url: https://www.scribd.com/document/690743551/Financial-Market-Microstructure-Assignment | bucket: quant_trading | score: 9.0 | formula_density: 0.0 | master_overlap: 0.442

Inventory Holding Costs:

9

Like in the Two-Way model, inventory holding costs in the Three-Way model refer to the costs incurred by market makers in holding positions. Increased inventory holding costs are associated with wider spreads and reduced liquidity.

WEAKNESSES OF THE TWO-WAY DECOMPOSITION MODEL

➢

Simplification of Market Dynamics:

The Two-Way Decomposition model simplifies market dynamics by focusing primarily on adverse selection, order processing costs, and inventory holding costs. This simplification may not fully capture the complexity of real-world market conditions.

➢

Limited Consideration of Market Microstructure:

The model does not explicitly incorporate other aspects of market microstructure, such as market depth, order book dynamics, or the impact of high-frequency trading. These factors can also play a significant role in price discovery and liquidity.

➢

Assumption of Rational Behavior:

The model assumes rational behavior on the part of market participants. In reality, behavioral factors and market sentiment can influence trading decisions, affecting price dynamics in ways not explicitly considered in the Two-Way Decomposition.

THREE-WAY DECOMPOSITION MODEL IMPROVEMENTS

➢

Inclusion of Order Imbalance:

One significant improvement of the Three-Way Decomposition model is the inclusion of order imbalance as a factor influencing liquidity. Order imbalance considers the relative proportion of  buy and sell orders, providing a more nuanced understanding of market dynamics.

➢

Enhanced Understanding of Price Impact:

10

By incorporating order imbalance, the Three-Way model offers a more comprehensive explanation of how supply and demand imbalances contribute to bid - ask spread adjustments and, consequently, price impact.

➢

Consideration of Dynamic Factors:

The Three-Way model considers dynamic factors, providing insights into how changes in order flow and market conditions influence liquidity and price discovery over time.

IMPLICATIONS AND CONCLUSIONS

The Two-Way Decomposition Model despite its weaknesses, provides a straightforward framework for understanding the impact of adverse selection, order processing costs, and inventory holding costs on liquidity and prices. The Three-Way model offers a more nuanced analysis by incorporating order imbalance, recognizing the importance of understanding the relative proportions of buying and selling activity in the market. Both models emphasize the role of bid-ask spreads as a key metric for measuring liquidity. Wider spreads are associated with higher transaction costs and lower liquidity, while narrower spreads suggest a more liquid market. Adverse selection and order processing costs contribute to transaction costs. Understanding and quantifying these costs are crucial for market participants seeking to optimize trading strategies.

11

## [498470412#25] (15590410 - Journal of Quantitative Analysis in Sports) Bayesian Statistics Meets Sports A Comprehensive Review
url: https://www.scribd.com/document/498470412/15590410-Journal-of-Quantitative-Analysis-in-Sports-Bayesian-statistics-meets-sports-a-comprehensive-review | bucket: advanced_stats | score: 8.8 | formula_density: 3.21 | master_overlap: 0.028

,pp. 14;—194.Lnmsfkr, T., T. Trnvesteve, J. Jnm, emi I. A. Iumshm. 1?52.‚Qhaust emi Tdejeajk Aeyks vne e Lkinem h Tuaskt \_hstk-rnhr Lkesurks.“

Yck Ghurmej h Ledcnmk Jkermnmb Qkskerdc

5379933—9;12.Lnsfnm, L. E., B. R. @kjjnmbcel, emi J. R. @jhrkmdk. 1?5?. ‚TfnjjNlphrtemdk nm Rhlkm„s Phjjkyaejj.“

Ghurmej h Uuemtntetnvk Emejysns nm Tphrts

0.Lurrey, Y. E. 1?52. ‚Qemfnmb \[jtnletk Ykels \[snmb e AeyksnemTdhrk-Eublkmtki Rnm-Jhss Lhikj.“

Ghurmej h Uuemtnte-tnvk Emejysns nm Tphrts

54704—23.[cttp7//www.ikbruytkr.dhl/](http://www.degruyter.com/view/j/jqas.2017.13.issue-2/jqas-2016-0097/jqas-2016-0097.xml)[vnkw/g/gqes.1?52.54.nssuk-1/gqes-1?50-??>2/gqes-1?50-](http://www.degruyter.com/view/j/jqas.2017.13.issue-2/jqas-2016-0097/jqas-2016-0097.xml)[??>2.xlj](http://www.degruyter.com/view/j/jqas.2017.13.issue-2/jqas-2016-0097/jqas-2016-0097.xml).Lutcîm, J. emi A. Lutcîm. 5>>3-1?51.

Lpjus \[skr„s Bunik (2tc ki.).

Jhs Embkjks, DE7 Lutcîm & Lutcîm.Mkej, I., G. Yem, @. Ceh, emi T. T. Ru. 1?5?. ‚Tnlpjy Akttkr7\[snmb Qkbrkssnhm Lhikjs th Kstnletk Leghr Jkebuk Aet-tnmb Evkrebks.“

Ghurmej h Uuemtntetnvk Emejysns nm Tphrts

075—59.Hhbcn, A., G. Wkjkzmnfhw, D. LedLechm, emi I. Iwykr. 1?54.‚Tupphrtnmb Etcjktk Tkjkdtnhm emi Ttretkbnd \_jemmnmb nmYredf Dydjnmb Hlmnul7 E Ttetnstndej emi Ledcnmk JkermnmbEpprhedc.“

Nmhrletnhm Tdnkmdks

14471??—154.\_eskf, G., wntc shlk essnstemdk rhl Ejkx Yecf, shlk dhik lhi-nki rhl Q-dhrk, Eiintnhmej dhmtrnautnhms ay Bkmk Dujtkr,emi L. Tdcwklljk. 1?50.

Rknbcts7 Rknbctnmb emi Rknbctki Ttetnstnds

.[cttps7//DQEM.Q-prhgkdt.hrb/pedfebk<wknbcts](https://cran.r-project.org/package=weights), Qpedfebk vkrsnhm ?.3;.\_krdy, I. @. 1?54. ‚Bkmkrnd Cemindeppnmb hr \_erejylpnd Tphrts.“

NLE Ghurmej h Lemebklkmt Letckletnds

19749>—405.[cttps7//](https://academic.oup.com/imaman/article-lookup/doi/10.1093/imaman/dps013)[edeiklnd.hup.dhl/nlelem/ertndjk-jhhfup/ihn/5?.5?>4/](https://academic.oup.com/imaman/article-lookup/doi/10.1093/imaman/dps013)[nlelem/ips?54.](https://academic.oup.com/imaman/article-lookup/doi/10.1093/imaman/dps013)\_jullkr, L. 1?50.

rgebs7 Aeyksnem Brepcndej Lhikjs \[snmb LDLD

.[cttps7//DQEM.Q-prhgkdt.hrb/pedfebk<rgebs,](https://cran.r-project.org/package=rjags) Q pedfebk vkrsnhm9-0.

K. Temths-@krmemikz kt ej.7 Aeyksnem stetnstnds lkkts sphrts7 e dhlprkckmsnvk rkvnkw

\|

455

\_jullkr, L., M. Akst, F. Dhwjks, emi F. Pnmks. 1??0. ‚Dhie7 Dhm-vkrbkmdk inebmhsns emi Hutput Emejysns hr LDLD.“

Q Mkws

072—55.[cttps7//ghurmej.r-prhgkdt.hrb/erdcnvk/.](https://journal.r-project.org/archive/)\_reinkr, L. @., @. G. Qunz, emi @. \_krkz-Druz. 1?50. ‚\_rnhr Iksnbm hrIkpkmikmt Inrndcjkt \_rhdkssks7 Em Eppjndetnhm th LeretchmLhikjnmb.“

\_JhT Hmk

557k?5929?1.\_ytchm Thtwerk @humietnhm. 1?52.

\_ytchm Jembuebk Qkkrkmdk

.[cttp7//www.pytchm.hrb](http://www.python.org/).Q Dhrk Ykel. 1?52.

Q7 E Jembuebk emi Kmvnrhmlkmt hr Ttetnstn-dej Dhlputnmb

. Pnkmme, Eustrne7 Q @humietnhm hr TtetnstndejDhlputnmb.[cttps7//www.Q-prhgkdt.hrb/.](https://www.r-project.org/)Qezejn, M., E. Lustepce, @. E. ^etnl, emi Q. Ea Eznz. 1?52. ‚\_rk-indtnmb @hhtaejj Letdcks Qksujts usnmb Aeyksnem Mktwhrfshr Kmbjnsc \_rklnkr Jkebuk (K\_J).“

NH\_ Dhmkrkmdk Tkrnks7Letkrnejs Tdnkmdk emi Kmbnmkkrnmb

1107?51?>>.[cttp7//](http://stacks.iop.org/1757-899X/226/i=1/a=012099?key=crossref.e4dede28b99ccb519dbad2dc125920ef)[stedfs.nhp.hrb/52;2-3>>S/110/n<5/e<?51?>>8fky<drhssrk.](http://stacks.iop.org/1757-899X/226/i=1/a=012099?key=crossref.e4dede28b99ccb519dbad2dc125920ef)[k9ikik13a>>dda;5>iaei1id51;>1?k.](http://stacks.iop.org/1757-899X/226/i=1/a=012099?key=crossref.e4dede28b99ccb519dbad2dc125920ef)Qkndc, A. G., G. T. Chibks, A. \_. Derjnm, emi E. L. Qkndc. 1??0. ‚ETpetnej Emejysns h Aesfktaejj Tcht Dcert Iete.“

Yck ElkrndemTtetnstndnem

0?74—51.Qkvnk, L., F. G. Rnjshm, Q. Chjiswhrtc, emi T. ^ujk. 1?52. ‚Hm Lhikj-nmb \_jeykr @ntmkss nm Yrenmnmb hr Ykel Tphrts wntc Eppjndetnhmth \_rhkssnhmej Qubay.“

Nmtkrmetnhmej Ghurmej h Tphrts Tdnkmdk& Dhedcnmb

517534—5>4.Qhanmshm, I. 1?52.

Nmtrhiudtnhm th Klpnrndej Aeyks7 Kxelpjks rhlAeskaejj Ttetnstnds

. Bulrhei.[cttps7//bntcua.dhl/ibrtwh/](https://github.com/dgrtwo/empirical-bayes-book)[klpnrndej-aeyks-ahhf.](https://github.com/dgrtwo/empirical-bayes-book)Qhanmshm, M., \_.-K. Thttes, \_. Lembnm, emi L. Teuby. 1??2.‚Aeyksnem Iktkdtnhm h Eamhrlej Cklethjhbndej Pejuksth Nmtrhiudk e Mh-Ttert Qujk hr Cktkrhbkmkhus \_hpuje-tnhms h Etcjktks.“

Ceklethjhbnde

>175594—5599.[cttp7//](http://www.haematologica.org/cgi/doi/10.3324/haematol.11182)[www.ceklethjhbnde.hrb/dbn/ihn/5?.4419/ceklethj.55531](http://www.haematologica.org/cgi/doi/10.3324/haematol.11182).Quk, C. emi H. Tejvkskm. 1???. ‚\_rkindtnhm emi Qktrhspkd-tnvk Emejysns h Thddkr Letdcks nm e Jkebuk.“

Ghurmej h tck Qhyej Ttetnstndej Thdnkty7 Tkrnks I (Yck Ttetnstndnem)

9>74>>—953.Qunz, @. G. emi @. \_krkz-Druz. 1?5;. ‚E Bkmkretnvk Lhikj hr \_rkindt-nmb Hutdhlks nm Dhjjkbk Aesfktaejj.“

Ghurmej h Uuemtntetnvk Emejysns nm Tphrts

## [683875922#2] Mastering Pick & Roll Spacing Techniques
url: https://www.scribd.com/document/683875922/Andreas-Pick-and-Roll-PDF | bucket: analytics_coaching_injury | score: 8.0 | formula_density: 0.0 | master_overlap: 0.413

-Trinchieri believes the best way to begin teaching pick & roll spacing is out of the following set (what he calls “Shake Pick & Roll”) because the offense is able to easily read who is helping. It’s a very elementary set to explore the concepts of spacing. -Versus Drop: Hold screen + deep roll -Versus Hedge: Slip to a short roll -A constant them in Trichieri’s spacing concepts is to engage the defense on one side to attack the other. -Very simple action, but this cut by 4 can put a ton of stress on the defense if 3 sprints up to the wing properly. -For the first guy receiving the pass out of the ball screen (be it the roller on a short roll or a perimeter player on a kickout), it can sometimes be more important to decide quickly than to decide what to do. Versus ICE: -Flip the screen to set it on the baseline side (important that is set as close to the middle of the floor as possible to keep it away from the sideline where a ball screen trap by the screener’s defender would be dangerous). A “snake dribble” off this step-up can be very effective. -Engage the screener’s defender by the ball-handler dribbling at him before throwing back to the screener. On the screener’s catch, 4 cuts.

## [534832538#2] Binary Options Pricing with Finite Difference
url: https://www.scribd.com/document/534832538/Mod-3-exam-Jun-2015 | bucket: quant_trading | score: 8.0 | formula_density: 0.0 | master_overlap: 0.479

28 views

Numerical Methods for Option Pricing

- Enhanced Black-Scholes Option Pricing

12 views

Enhanced Black-Scholes Option Pricing

- Closed Formulas for Option Pricing

68 views

Closed Formulas for Option Pricing

- Computational Option Pricing Methods

37 views

Computational Option Pricing Methods

- The Black-Scholes Model

33 views

The Black-Scholes Model

- CQF Module 2 Exam Overview

276 views

CQF Module 2 Exam Overview

- Numerical Methods for American Options

19 views

Numerical Methods for American Options

- CQF Module 3 Exam Overview

2.9K views

CQF Module 3 Exam Overview

- Digital Call Option Pricing in Heston Model

21 views

Digital Call Option Pricing in Heston Model

- Black-Scholes Formula Derivation Methods

409 views

Black-Scholes Formula Derivation Methods

- Risk-Neutral Option Pricing Explained

19 views

Risk-Neutral Option Pricing Explained

- Black-Scholes Model in Finance

72 views

Black-Scholes Model in Finance

- Options and Futures Risk Management Solutions

67 views

Options and Futures Risk Management Solutions

- Implied Variances in Black-Scholes Model

32 views

Implied Variances in Black-Scholes Model

- Certificate in Derivatives Exam Paper

19 views

Certificate in Derivatives Exam Paper

- Binomial Tree Model and Option Pricing

40 views

Binomial Tree Model and Option Pricing

- Black Scholes Pde

28 views

Black Scholes Pde

- Stock Price Approximation Methods

30 views

Stock Price Approximation Methods

- Black-Scholes PDE Derivation and Solution

42 views

Black-Scholes PDE Derivation and Solution

- SP6 Financial Derivatives Solutions

88 views

SP6 Financial Derivatives Solutions

- ct82010 2014

122 views

ct82010 2014

- Circle Generating Algorithms Overview

495 views

Circle Generating Algorithms Overview

- Understanding Ambiguous Grammar

313 views

Understanding Ambiguous Grammar

- Boston Housing Feature Selection Methods

17 views

Boston Housing Feature Selection Methods

- KNN Classifier for Data Classification

18 views

KNN Classifier for Data Classification

- LRU Page Replacement Example with 3 Frames

71 views

LRU Page Replacement Example with 3 Frames

- Introduction to Algorithm Design

10 views

Introduction to Algorithm Design

- Operations Research: Dual Module Overview

15 views

Operations Research: Dual Module Overview

- Understanding Big-O Notation in Algorithms

11 views

Understanding Big-O Notation in Algorithms

- Discrete Mathematics: Graph Theory Basics

36 views

Discrete Mathematics: Graph Theory Basics

- Linear Programming Problems

10 views

Linear Programming Problems

- Clustering Techniques: K-means, FCM, SOM

Clustering Techniques: K-means, FCM, SOM

- Automata and Formal Languages Explained

49 views

Automata and Formal Languages Explained

- Industrial Training Certificate - World Chem Industries

17 views

Industrial Training Certificate - World Chem Industries

- Overview of Number Systems

37 views

Overview of Number Systems

- Machine Learning Techniques Question Bank

31 views

Machine Learning Techniques Question Bank

- Introduction to Data Structures and Algorithms

26 views

Introduction to Data Structures and Algorithms

## [489652023#3] Effective Strategies for Pick and Roll Defense
url: https://www.scribd.com/document/489652023/ettore-messina-pick-and-roll-defense | bucket: analytics_coaching_injury | score: 7.7 | formula_density: 0.49 | master_overlap: 0.0

\\nkd auttkr os auttodl tgwmrh tnk sohkiodk... \\k cgiigw/tmoi tnk auttkr tnrguln tg ekkp gd tnk sohkiodk. \\k hg dgt wmdt tg lg udhkr fkamusk tnkd wk mrk susakptofik tg tnk rk-sarkkd, wnkrk tnk fmii-nmdhikr os rkakovodl tnk rk-sarkkd lgodl tg tnk johhik gc tnk ﬆggr.\\nkd auttkr os auttodl tgwmrh tnk johhik... \\k lg tnrguln (udhkr). Oc tnky rk-sarkkd, wk mrk dgw hgwdodl...Eky mlmodst hroffik nmdhgcc - wk wmdt gur fol jkd tg prkssurk mdh tnkd imst skagdh, ikt hkckdhkr lumrhodl auttkr tnrguln. \\otn dg prkssurk, tnk gcckdsk os dgw mfik tg lkt fkttkr mdlik gc mttmae wnkd usodl tnk hroffik nmdhgcc. Just nmvk prkssurk.\*\*\*Cgr fgtn sotumtogds tnk eky os wnkrk tnk ; jmd amtanks tnk fmii... x; just wgre nmrh tg cgrak ;‟s amtan ms gut gc pgsotogd ms pgssofik. O wmdt tg hkdy tnk noln pgst...~~Gvkrvokw~~ =.Hg tnk \`gf fkcgrk tnk jmod matogd tmeks pimak (Hg ygur wgre kmriy).6.Xry tg aut mdliks, ekkp tnk fmii gd gdk sohk gc tnk ﬆggr (Hg dgt lovk tnk gcckdsk juitopik gptogds). 1.Cgrak tnk hkckdsk tg hg wnmt tnky hg dgt wmdt tg hg.8.\[dhkrstmdh wnkd tg fk mllrkssovk mdh wnkd tg agdtmod/prgtkat od m pgsskssogd.

Dgtks prgvohkh fy @gd Loksfrkant ‘ Kjmoi0 AgmanLoksfrkantBljmoi.agjCgiigw Agman Loksfrkant gd Xwottkr! BAgmanLoksfrkant

## [194600163#1] Match-Up Zone Defense Strategies
url: https://www.scribd.com/document/194600163/Match-Up-Zone-Defense-Basketball | bucket: analytics_coaching_injury | score: 7.0 | formula_density: 0.0 | master_overlap: 0.535

To properly execute the match-up defense,  there are several important rules that need  to be followed. 1\. You have to stay with your man or else change your assignment if your player cuts towards the ball or towards the basket.2\. Is necessary to observe the opponents’ game plan, because it’s very important  to execute a lot of tactical adaptations.3\. Each defensive player must have an of-fensive player to defend against in his own defensive area. If there aren’t play-ers in this area, the defensive player will go into the paint area. If the offensive player with the ball goes inside the paint area, the defensive player must do his best to keep his opponent from scoring. However, if there is a pass between the

Fiba Assist Magazine

\| 36 2009 \| P

age 21

offensive player and the ball, the defen-sive player must anticipate him in open position. If the pass between the offen-sive player and the ball are two or he is on the same side of the ball, the main  thing to do is to stay in the lanewith both feet.I will now focus on the defensive attitude of  the perimeter players. One thing that our perimeter players must always do is follow and press the offensive player, who is drib-bling. The defender, who is defending the man with the ball, must keep him from pen-etrating to the basket. The defensive player will do this by guarding the area between  the offensive player and the painted area (diagr. 1). If the player with the ball tries to go to one side of the court, the defensive player on that side must pick up the player (diagr. 2).

D.

9

D.

10

D.

11

D.

12

D.

13

D.

14

D.

15

D.

16

D.

18

D.

17

page 22

\| 36 2009 \| Fiba Assist Magazine COACHES - DEFENSE

COACHES - defense

D.

19

D.

20

## [683875955#3] Billy Donovan's Offensive Strategy Insights
url: https://www.scribd.com/document/683875955/BillyDonovanSpreadPNRNotes | bucket: analytics_coaching_injury | score: 7.0 | formula_density: 0.0 | master_overlap: 0.415

-getting back in transition and matching up -constantly closing out -getting broken down by dribble drive -make them pay when scrambling -you must know your -the personnel and how they perform in the offense -this offense is a point A to point B offense. You must READ & PLAY the game of basketball -We try to gain an advantage at the three point like by creating situations offensively and taking it away defensively -A 4 that can shoot it creates so many offensive opportunities for your team -The more you force the defense to closeout on you, the greater chance you have of getting to the paint. So, your thinking offensively should be “how do I create closeout opportunities?” -Loves flat ballscreen because defense has to go so deep under them to get through and because if the ball screen is overplayed, it is so easy to switch the angle to cat the defense -Wants to keep the ball in the “alley (middle of the court between the two elbows) because it prevents teams from establishing helpside -on a make we want the ball inbounded as quickly as possible, by whichever big is closest to the ball and we want the ball advanced up the floor as quickly as possible as well (in practice if ball isnt across half court in 4 seconds its an automatic turnover) -no set lanes in transition, wants his players to play. Wants wings to run as wide as possible sprinting up the floor. If both on the same side, its 2nd players responsibility to yell “push and send the first wing through to the other side. -At the end of the game I’m putting my 5 best scorers in the game -If you have two unskilled forwards run a lot of ball screen into a pindown screen for a shooter -Good shooting teams create good spacing -To be a great shooting team you have to get the ball going toward the basket, try to get 2 defenders guarding the ball -Likes to give players freedom, but there is responsibility to get that freedom -Runs action that gets both guards a look at a shot, & an option for big to seal his man -Guard coming off PNR should take TWO DRIBBLES to clear the screen and either throwback or penetrate & pitch -Teaching points: Shot Selection, Individual Improvement, Spacing Techniques -Practice transition offense everyday

## [510849536#8] Basketball Defense Terminologies Explained
url: https://www.scribd.com/document/510849536/Basketball-Terminologies | bucket: analytics_coaching_injury | score: 7.0 | formula_density: 0.0 | master_overlap: 0.0

Orh\`t Nhurt: Waf hoof\`sivf drfd ru\`\`i\`e orhm mig-nhurt th taf f\`g-bi\`f.

Io rfofrri\`e thd\` drfd ho taf nhurt, taf orh\`tnhurt is taf adbo ho taf nhurt i\` waina d tfdm dttfmpts th snhrf.47.

Orh\`tnhurt (pbdyfrs) - Waf tfrm orh\`tnhurt nd\` dbsh kf usfg th rfofr th taf twh ohrwdrgs d\`g taf nf\`tfr h\` d tfdm. Waf smdbb ohrwdrg, phwfr ohrwdrg, d\`g nf\`tfr.46.Aiea phst: D pbdyfr wah is stdtih\`fg i\` hr \`fdr taf orff-tarhw sfminirnbf h\` hoof\`sf.4?.

Bivf Kdbb

:

D kdbb i\` pbdy.

45.

\\hssfssih\`: Wh advf taf kdbb.

41.\\frsh\`db Ohub: Nh\`tdnt kftwff\` pbdyfrs, waina mdy rfsubt i\` fxnfssivf paysindb nh\`tdnt hr prhvigf h\`f tfdm wita d\` u\`odir dgvd\`tdef. \\bdyfrs mdy \`ht pusa, ahbg, trip, adnc, fbkhw, rfstrdi\` hr nadref i\`th d\` hpph\`f\`t. Wafsf drf dbsh nhu\`tfg ds tfdm ohubs.49.\\bdymdcfr - D pbdyfr is rfofrrfg th ds d 'pbdymdcfr' waf\` tafy nd\` nrfdtf hpf\` sahts ohr tafir tfdmmdtfs hr eivf tafm d\` dgvd\`tdef h\` hoof\`sf th snhrf. Vsudbby taf phi\`t eudrg.;<.^ukstitutf: D pbdyfr wah nhmfs i\`th taf edmf th rfpbdnf d pbdyfr h\` taf nhurt.;4.

^tdrti\`e Bi\`fup: Waf oivf pbdyfrs tadt kfei\` taf edmf.

;;.

^trh\`e ^igf: Waf sigf ho taf nhurt nh\`tdi\`i\`e taf bivf kdbb.

;>.^ixta Md\` - D pbdyfr wah stdrts taf edmf h\` taf kf\`na kut is taf oirst pbdyfr th sukstitutf h\` taf nhurt d\`g rfpbdnf d stdrtfr.;7.^ukstitutih\` - Uaf\` d pbdyfr wah wds hoo taf nhurt swdps wita d pbdyfr h\` taf nhurt, it's ndbbfg sukstitutih\`. D 'suk' ohr sahrt.;6.Wrdibfr: D\` hoof\`sivf pbdyfr tadt ohbbhws kfai\`g taf kdbb-ad\`gbfr.;?.Wfna\`indb Ohub: D spfnidb vihbdtih\` ndbbfg dt taf gisnrftih\` ho taf rfofrff thwdrgs pbdyfrs, nhdnafs, hr taf tfdm. I\`ordntih\`s i\`nbugf d\` i\`tf\`tih\`db hr obderd\`t nh\`tdnt ohub, u\`sphrtsmd\`bicf nh\`gunt, hr htafr dntih\`s gftrimf\`tdb th taf spirit ho taf edmf.

45

45

(\`.g.). Kdscftkdbb Wfrmi\`hbhey - Mdrykhrhuea Kdscftkdbb. \[ftrifvfg Dprib ;4, ;<;4, orhm

[aps://www.mdrykhrhueakdscftkdbb.nhm/kdscftkdbb-tfrmi\`hbhey/](https://www.maryboroughbasketball.com/basketball-terminology/)

;5.

Ufdc ^igf: Waf sigf ho taf nhurt dksf\`t taf bivf kdbb.

41

;1.Ui\`e - D\` drfd ho taf nhurt bhndtfg dt taf i\`tfrsfntih\` ho orff-tarhw bi\`f fxtf\`gfgd\`g taf tarff-phi\`t bi\`f.

49

## [748356755#0] Binary Options Trading Explained
url: https://www.scribd.com/document/748356755/Binaries | bucket: quant_trading | score: 7.0 | formula_density: 0.0 | master_overlap: 0.322

# Binary Options Trading Explained

Binary Optons: An Overview

Wha are Binary Optons?

Binary optons are a ype of nancial derivatve where he payo is eiher a xed amoun or nohing a all. They are called "binary" because here are only wo possible oucomes: win or lose. Binary optons are used for speculatve purposes, allowing raders o be on he directon of an asse's price movemen.

Types of Binary Optons

High/Low (Up/Down)

The mos common ype of binary opton. The rader predics wheher he price of he underlying asse will be higher or lower han he curren price a he opton's expiraton.

One Touch/No Touch

In a one-ouch binary opton, he rader bes ha he price will reach a specic level before expiraton. A no-ouch binary opton is he opposie; he rader bes ha he price will no reach a specic level.

Range (Boundary)

The rader predics wheher he price will say wihin a specied range untl he opton's expiraton. If he price remains wihin he range, he rader wins; if i moves ouside he range, he rader loses.

Key Terms in Binary Optons Trading

Underlying Asse

The nancial insrumen on which he binary opton is based, such as socks, commodites, currencies, or indices.

Srike Price

The predeermined price level ha he rader bes he underlying asse will be aboveor below a expiraton.

Expiraton Time

The specic tme and dae when he binary opton conrac expires. This can range from minues o monhs.

Payou

The xed amoun of money ha he rader receives if he binary opton expires in he money (successful predicton).

In he Money (ITM)

A erm used when he binary opton expires wih a winning oucome for he rader.

Ou of he Money (OTM)

A erm used when he binary opton expires wih a losing oucome for he rader.

How Binary Optons Work

Trading Plaorms

Binary optons are ypically raded on specialized online plaorms ha oer various underlying asses and conrac ypes.

Fixed Reurns

The reurn on a binary opton is predeermined and xed, regardless of how much he asse's price moves. This makes binary optons dieren from raditonal optons,where he reurn is proportonal o he price movemen.

Simpliciy

Binary optons rading is sraighorward, wih only wo possible oucomes, making iaccessible o beginner raders. The simpliciy, however, comes wih high risk.

Sraegies Involving Binary Optons

Trend Following

Traders identfy and follow rends in he marke, beng ha he price will contnue in he curren directon.

Range Trading

Traders identfy price ranges where an asse ypically rades and be ha he price will say wihin his range.

News Trading

## [470165503#1] 5-Madhavan FAJ 2002 Market Microstructure - A Practitioners Guide
url: https://www.scribd.com/document/470165503/5-Madhavan-FAJ-2002-Market-microstructure-A-Practitioners-Guide | bucket: quant_trading | score: 6.2 | formula_density: 4.12 | master_overlap: 0.0

\`hs-krdpfikhds ldtwddi prhkd fi\` vfeud faadkt tbd edvdefi\` kbnhkd na knrpnrftd ahifikhio, prnvh\`hio f ehijtn tbd ahde\` na knrpnrftd ahifikd.Jinwed\`od na ghkrnstrukturd bfs ornwi dxpen-shvdey hi rdkdit ydfrs fs kngpedx idw gn\`des bfvd lddi \`dvdenpd\` fi\` rhkb hitrf\`fy \`ftf arng f vfrh-dty na snurkds bfvd ldkngd fvfhefled. @dsphtd tbdhrprfkthkfe vfeud, bnwdvdr, gfiy hgpnrtfit tbdnrdth-kfe hishobts fi\` dgphrhkfe rdsuets arng fkf\`dghkrdsdfrkb frd int rdf\`hey fkkdsshled tn prfkththnidrs.F sfgped na sukb tnphks wnue\` hikeu\`d gn\`des tnprd\`hkt trfisfkthni knsts anr trf\`drs nr pnrtanehngfifodrs, ehght-nr\`dr gn\`des anr hitrf\`fy trf\`hiostrftdohds nr futngftd\` gfrjdt gfjhio, ehquh\`hty fsf afktnr hi fssdt rdturis fi\` hi pnrtanehn rhsj, dxpef-ifthnis na rdturi fingfehds fssnkhftd\` whtb pdrh-n\`hk hi\`dx rdknisthtuthni, tbd daadkt \`hspefyhio tbdehght-nr\`dr lnnj gfy bfvd ni ehquh\`hty fi\` vnefthe-hty, tbd kbnhkd ldtwddi futngftd\` nr aennr trf\`hiosystdgs, \`dtdrghifits na hitdrifthnife kfphtfe gfr-jdt sdogditfthni, fi\` tbd ehij ldtwddi prhkhio na hihthfe pulehk naadrhios (H\]Ns) fi\` tbd fkthvhty na sdkni\`fry-gfrjdt \`dfedrs.Pbhs frthked prnvh\`ds f prfkththnidr-nrhditd\`rdvhdw na tbd ehtdrfturd tn kngpedgdit fkf\`dghksurvdys ly Lhfhs, Oenstdi, fi\` \[pftt (<==<), Eynis(<==6), Bfrrhs (<==6), Gf\`bfvfi (<===), Jdhg fi\`Gf\`bfvfi (6882), fi\` N‘Bfrf (6884). Fiy survdygust ld sdedkthvd, dspdkhfeey anr tbd ghkrnstrukturdehtdrfturd, wbhkb kngprhsds ehtdrfeey tbnusfi\`s na rdsdfrkb frthkeds spfiihio \`dkf\`ds. Gy <=== pfpdrprnvh\`ds f gnrd kngpedtd sdt na khtfthnis tbfi H \`nbdrd. H sbnue\` fesn dgpbfshzd tbft tbhs frthked hs intf survdy na tnphks ui\`dr kurrdit \`dlftd (d.o., \[updr-Gnitfod). \[ukb tnphks kbfiod ardquditey fi\`rdkdhvd kngprdbdishvd knvdrfod hi prdss fi\`hi\`ustry pulehkfthnis. \\ftbdr, H prnvh\`d f sdedkthvdrdvhdw na tbd fkf\`dghk ehtdrfturd, whtb fi dgpbfshsni tbd gn\`dri ehid na tbnuobt tbft ankusds ni

hianr-gfthni

. Pbd nlcdkthvd hs tn prnvh\`d tbd rdf\`dr whtbf knikdptufe arfgdwnrj tbft whee prnvd vfeufled hifttfkjhio f vfrhdty na prfkthkfe prnledgs, lntb kur-rdit fi\` auturd.Pbd frthked hs nrofihzd\` frnui\` anur tnphks tbftrnuobey knrrdspni\` tn tbd bhstnrhkfe dvneuthni na ghkrnstrukturd3 •ahrst, prhkd anrgfthni fi\` prhkd \`hsknvdry‐hikeu\`hio lntb stfthk hssuds (sukb fs tbd \`dtdr-ghifits na trf\`hio knsts) fi\` \`yifghk hssuds(sukb fs tbd prnkdss ly wbhkb prhkds kngd tnhgpnui\` hianrgfthni nvdr thgd). Pbd onfe hs tn

Fifitb Gf\`bfvfi hs gfifohio \`hrdktnr ft HPO Hik.,Idw Xnrj.

Gfrjdt Ghkrnstrukturd

\[dptdgldr/Nktnldr <==<

<8

## [552066087#9] Data Analytics in Football: Liverpool F.C.
url: https://www.scribd.com/document/552066087/2020-21-Fall-41553-Bernardo-pinto | bucket: analytics_coaching_injury | score: 5.3 | formula_density: 3.51 | master_overlap: 0

L7?\*&.%%A =%%,\\2AA GA6\ \`L=G %& L7?\*&.%%A =DGDc 7/ 2 .&%3\*//7%02A 3%%,\\2AA +A6\ 3&%8 ,4\* +7,\[ %3 L7?\*&.%%A ,42, +%8.\*,\*/ 70 ,4\* C0<A7/4 ,%. 17?7/7%0- ,4\* (&\*87\*& L\*2<6\*- 201 971\*A\[ &\*+%<07h\*1 2/ %0\* %3 ,4\* 8%/, /6++\*//36A +A6\\/ 70 ,4\* 47/,%&\[ %3 ,4\* /.%&,D F90\*&/ %3 ,&%.4\[ +2\\70\*, ,42, 9%6A1 \*0?\[ 8%/, +A6\\/ 70 ,4\* 9%&A1 201 2 47/,%&\[ %3 ,&\*8\*01%6/ /6++\*//\- \*?\*& /70+\* ,4\*7& \[\*2&/ %3 1%87020+\* 70 \\\*,9\*\*0 ,4\* Sbd";/ 201 Sbg";/- 201 \\\[ +%0/\*56\*0+\* %3 ,4\* 70+&\*2/70<A\[ +%8.\*,7,7?\* \*0?7&%08\*0,- ,4\* +A6\ 92/ /,&6<<A70< ,% 3701 ,4\* .2,4 ,% <A%&\[ 201 421 ,% /\*\*' 2A,\*&02,7?\*/ 70 ,4\*7& /,&7?\* 3%& /6++\*// \`L7+4,\*0,42A\*&- Y"Y"cD H4\* 2+567/7,7%0 %3 ,4\* +A6\  \\\[ ,4\* =\*092\[ J&%6. 70 Y"S" 2A7<0\*1 97,4 ,4\* 70,&%16+,7%0 %3 2 12,2 /+7\*0+\* ,\*28 A\*1 \\\[ N20 J&2428 70 Y"SY &\*.&\*/\*0,/ ,4\* 32+\* %3 ,4\* +420<\* 201 2 0\*9 2..&%2+4 ,%92&1/ ,4\* 8202<\*8\*0,

SY %3 2 +A6\ ,42, 92/ +A%/\* ,% \\20'&6.,+\[ \`L7+4,\*0,42A\*&- Y"Y"cD $7,4 ,4\* .&\*87\*& A\*2<6\* ,7,A\* 70 /7<4, 3%& U" \[\*2&/- L7?\*&.%%A =DGD 3702AA\[ 8202<\*1 ,% <\*, ,4\*7& 4201/ %0 ,4\* /7A?\*&92&\* ,47/ \[\*2& 201 2&\* ,&\[70< ,% +\*8\*0, ,4\*7& 1%8702,70< .%/7,7%0 70 9%&A1 3%%,\\2AA 97,4 ,4\* 4\*A. %3 12,2D

J10101 O\*3,&+ B7-%$# P%-47 QOBPR

B\*3%&\* 2+567&70< L7?\*&.%%A =DGD- ,4\* =\*092\[ @.%&,/ J&%6. 421 2A&\*21\[ \\\*<60 7,/ 12,2 &\*?%A6,7%0 70 /.%&,70< 9%&A1 97,4 ,4\* B%/,%0 O\*1 @%Z \`$7AA728/- Y"Y"cD N0 32+,- =J@ 421 2A&\*21\[ ,&7\*1 ,% 82'\* B7AA\[ B\*20\* \`,4\* 820 &\*/.%0/7\\A\* 3%& :%0\*\[\\2AAc ,4\* J\*0\*&2A :202<\*& %3 ,4\* O\*1 @%Z 70 Y""Y \`O7+\*XG%2,\*/- Y"Y"c- /6..%&,70< ,4\* \*?71\*0+\* ,42, ,4\* <&%6. 92/ 3%+6/\*1 %0 \*8\\&2+70< 12,2 ,%92&1/ 1\*+7/7%0X82'70<D @70+\* 2+567&70< ,4\* +A6\\- ,4\* <&%6. 2..%70,\*1 K287\*0 G%8%AA7 2/ ,4\*7& 37&/, 17&\*+,%& %3 3%%,\\2AA ,% A\*21 ,4\* +A6\ ,%92&1/ 2 12,2X1&7?\*0 2..&%2+4 \`\\\[ 7017+2,7%0 %3 B\*20\*c- 2A%0</71\* ,4\* 17&\*+,%& %3 &\*/\*2&+4 N20 J&2428 201 ,4\* 4\*21 %3 .\*&3%&820+\* 202A\[/7/ :7+42\*A C192&1/ \`#117/%0- Y"Y"cD H4\* \*Z.%0\*0,72A .&\*.%01\*&20+\* 201 ?7/7%0 ,%92&1/ 12,2 202A\[,7+/ 3&%8 ,4\* <&%6. 7/ 601\*&/,%%1 \\\[ ,4\* 2..%70,8\*0, %3 :7+42\*A C192&1/- 97,4 2 .2/, 70 12,2 /+7\*0+\*- 2/ ,4\* +A6\\/ /.%&,70< 17&\*+,%& 2/ %3 Y"Sk- 201 971\*A\[ +%0/71\*&\*1 2/ %0\* %3 ,4\* 82/,\*&8701/ %3 ,4\* +A6\\;/ &\*?7?2A 2A%0</71\* N20 J&2428 \`#117/%0- Y"Y"cD I01\*& ,4\* %90\*&/47. %3 ,4\* <&%6.- L7?\*&.%%A =DGD 42?\* 78.&%?\*1 ,4\*7& .\*&3%&820+\* %0 ,4\* .7,+4- 70 947+4 2 \\7< .2&, 86/, \\\* 2,,&7\\6,\*1 ,%92&1/ ,4\* =\*092\[ J&%6. 201 7,/ ?7/7%0 ,%92&1/ 2 &\*?%A6,7%02&\[ 2..&%2+4 ,% ,4\* <28\* %3 3%%,\\2AAD

J1<1 8\*%;-%:&3'\* J1<101 S3A95#M 8%\*:5\*% =\*&A4\*

## [673763549#3] Price Action Pattern 3.0 With Option Strategy 2.0
url: https://www.scribd.com/document/673763549/Price-Action-Pattern-3-0-With-Option-Strategy-2-0 | bucket: quant_trading | score: 5.0 | formula_density: 0.0 | master_overlap: 0.424

In this part, we will learn how traps actually work and whether traps are created in the market to deceive traders. If you observe the previous market structure while taking a trade, it will become clear whether a trap has been set or if we are falling into the trap ourselves

.

OPTION STRATEGY (2)

Millions of documents at your fingertips, ad-free Subscribe with a free trial

PATTERN KIO FAIL HOTA HAI OR KONSE TIME FRAME MAIN JYADA PATTERN FAIL HO JOTE HAI JO KI KAAM NHI KRTA HAI NICHE APKO DETAIL MAIN ISKME BAARE MAIN JANKARI MIL JAYEGI.

Millions of documents at your fingertips, ad-free Subscribe with a free trial

. Why do patterns fail and in which time frame do patterns fail more often, which does not work? Below, you will find detailed information on this topic 1.

Market unpredictability: Patterns are based on historical data and trends, but the market can be unpredictable, leading to pattern failures. 2.

False signals: Patterns can sometimes generate false signals, leading to incorrect predictions or trades. 3.

Changing market conditions: Market conditions can change, rendering previously successful patterns ineffective. 4.

Low probability: Some patterns have a low probability of success, making them more likely to fail.

Millions of documents at your fingertips, ad-free Subscribe with a free trial

JESE YEHA PR DOUBLE TOP PATTERN BANA HAI. JRURI YEH HOTA HAI KI YEH TOP PR BANE TB YEH JYADA EFFECTIVE HOTA HAI.

Like here a double top pattern has been formed. It is important that this pattern is formed at the top for it to be more effective.

DOUBLE TOP PATTERN

STRATEGY

Millions of documents at your fingertips, ad-free Subscribe with a free trial

YEH STRATEGY BHUT POWERFULL HAI, YEH METHOD HMESHA UPTREND MAIN KAAM KRTA HAI MID RANGE MAIN NHI.

This strategy is very powerful, it always works in an uptrend but not in the mid-range.

Millions of documents at your fingertips, ad-free Subscribe with a free trial

IS TARAF KE MARKET MAIN DOUBLE TOP PATTERN BAHUT RARE KAAM KRTA HAI

.

In this type of market, the double top pattern works very rarely.

Millions of documents at your fingertips, ad-free Subscribe with a free trial

YEHA EK HOR EXAMPLE HAI DOUBLE TOP PATTERN KA AGAR BREAKDOWNDEKE RETEST NA DE TO KESE TRADE LE OR RETEST PR KESE TRADE LETE HAI. SBSE PHELE APKO YEH JRUR PATA HONA CHAYIE KI RETEST OR BREADOWN MAIN TRADE KESE LETE HAI. MAIN EXAMPLE DIKHA DETA HU KESE TRADE LENA HAI OR JAB RETEST MARKET NA DE TO US SAMYE KESE TRADE LENA HAI NHI SB EXAMPLA MAIN DIKHA DE RHA HU.

## [582918497#2] ESPN's QBR: Analytics in NFL Ratings
url: https://www.scribd.com/document/582918497/QBR-Lessons | bucket: analytics_coaching_injury | score: 4.8 | formula_density: 3.23 | master_overlap: 0.0

\]hki cingt afsh dhr gotirmiptgho rituro

•

Khri dhr sehrt passis th sgcifgoi (40%)

•

Fiss dhr ciip passis hr kgccfi hd tei dgifc (>0%)

CGTG\]GHO HD M^ICGS, ^Y\]EI\]

Pirmiot hd Karlgoaf IPA Asshmgatic wgte \]ilkiot hd Warcali ho Cisgloic ^use

Cgrimtgho ↞Phrtgho hd Warcs Lagoic ↝

Gosgci SamjfisHutsgci Samjfis

Oilatgvi Warcali

34.>5%3<.4%

0-3 Warcs drhk Fgoi hd \]mrgkkali

=3.97%=7.79%

9-10 Warcs drhk Fgoi hd \]mrgkkali

90.7%41.<%

11+ Warcs drhk Fgoi hd \]mrgkkali

57%7=%

Pirmiot hd Shtaf IPA Asshmgatic wgte \]mraknfi

Cgrimtgho ↞

Gosgci SamjfisHutsgci Samjfis

70%51%

^YOOGOL QN\]

•

Gd oht PJ

## [1105859695#3] CSE490D\_Lecture\_5.pdf
url: https://www.scribd.com/document/1105859695/CSE490D-Lecture-5-pdf | bucket: advanced_stats | score: 3.3 | formula_density: 2.21 | master_overlap: 0.362

Built a statistical model linking playeractions to goal creation.

•

Counted actions per match:

•

Passing, tackling

•

Crossing

•

Dribbling

•

Blocking & clearing

•

Yellow/red cards

•

Used statistical tting to estimate how theseactions predict:

•

Team shots

•

Opponent shots

Key Findings (Premier League2003–2006)

•

More passes

→

more chances created

•

Successul crosses are highly valuable

•

1 successul cross

≈

10 standard passes (inshot creation value)

•

A red card

≈

losing the value o 41interceptions

Tasneem Mazhar (BRAC University)Football Data & AnalyticsFall 2026 19/22

Millions of documents at your fingertips, ad-free Subscribe with a free trial

The EA Sports Player Perormance Index

Who Was “Best” According to the Model?

•

Top player:

Mark Schwarzer (Fulham, GK) = 7.29

•

2nd: Gareth Barry = 7.06

•

3rd: Sol Campbell = 6.86

•

No Manchester United player in top 20

•

Only one striker (Nicolas Anelka) and one midfelder(Barry) in top ranks

•

Majority were

goalkeepers and deenders

Why Deenders Ranked Higher

•

Strikers & attacking midfelders were inecient fnishers

•

Example: Frank Lampard

⇒

highly variable shooting

•

Deensive actions (interceptions, blocks) prevented goals

•

Preventing goals

>

scoring goals (in model value)

Tasneem Mazhar (BRAC University)Football Data & AnalyticsFall 2026 20/22

Millions of documents at your fingertips, ad-free Subscribe with a free trial

The EA Sports Player Perormance Index

Improvement

Can be improved by adding goals,clean sheets, wins, etc.

Caveat

But this is somewhat unprincipled.

Tasneem Mazhar (BRAC University)Football Data & AnalyticsFall 2026 21/22

Millions of documents at your fingertips, ad-free Subscribe with a free trial

Questions?

Tasneem Mazhar \| CSE490 (D) \| BRAC University

## [506509659#19] Nike Basketball Clinic: Defensive Strategies
url: https://www.scribd.com/document/506509659/Nike-myrtle-beach-2009-1 | bucket: analytics_coaching_injury | score: 1.5 | formula_density: 1.0 | master_overlap: 0.0

t\`

fnonksivn pldynr stdkfs dt t\`n mppmsitn omul likn fnonkfikh t\`n bdsgnt. D emde\` t\`rmws d bdll tm mkn mo t\`n 6 moonksivn pldynrs situdtnf mk t\`n wikhs dkf t\`ny trdksitimk up t\`n emurt ds fnonksn sprikts tm hnt bdeg tm fnonkf.-Tuieg Moonksivn V\`muh\`ts1-Sldy 6-mut, 4-ik. Xill ruk vnry sijildr t\`ikhs vnrsus bmt\` jdk dkf zmkn.-V\`nir jmtimk snt is liotnf tm t\`n pmikt w\`nrn wikhs drn situdtnf kmt ik t\`n emrknrs,  but dt omul likn nxtnkfnf.-Xndgsifn pmsitimks will bn nit\`nr sernnkikh dwdy mr rukkikh oldrn sernnks omr nde\` mt\`nr.

GnvikBmyln

Udikt Sdtrieg @ih\` Ue\`mmlNlizdbnt\`, Knw Anrsny

“Dttdegikh QmknFnonksns‚

-Oirst, rnemhkizn w\`y t\`n tndj is pldyikh ymu zmkn1 Is it t\`nir stdpln= Motnk, it’s kmt. Motnk, it’s bnedusn nit\`nr t\`ny edk’t hudrf ymu, t\`ny’rn kmt fnnp sm t\`ny’rn tryikh tm stdy mut mo omul trmubln, t\`ny’rn tryikh tm jdgn up omr d sizn fnoieinkey, mr t\`ny’rn sdyikh ymu edk’t s\`mmt.-V\`n bnst wdy tm bndt d zmkn is tm bndt t\`n zmkn fmwk t\`n olmmr wit\` t\`n odst brndg. Fmk’t lnt t\`n zmkn hnt snt. Bndt t\`n zmkn bnomrn it is d zmkn. Nit\`nr by t\`rmwikh mvnr t\`n tmp tm d

KIGN E@DJSIMKU@IS BDUGNVBDLL ELIKIE

Dpril 48, 40, 49, 2339Jyrtln Bnde\` Emkvnktimk Enktnr

## [489652023#2] Effective Strategies for Pick and Roll Defense
url: https://www.scribd.com/document/489652023/ettore-messina-pick-and-roll-defense | bucket: analytics_coaching_injury | score: 0.5 | formula_density: 0.34 | master_overlap: 0.0

Oc sarkkd os agjodl crgj tnk fmskiodk wk wmdt tg Hgwd/Oak (Hkdy Maakss). \\k wmdt tg ekkp gur fol prgtkatodl tnk pmodt. \\otn gur 8-jmd wk wmdt tg pusn hgwd mdh swotan.Oc wk oakh/hgwdkh tnk sohk poae mdh rgii wotn 8 (snggtkr) skttodl tnk sarkkd... Mdh wk rgtmtk gvkr wkme-sohk hkckdhkr (tmllodl), O wgrry fkamusk dgw wk mrk od pggr rkfgudhodl pgsotogd oc sngt lgks up... Mdgtnkr rkmsgd wny wk swotan mlmodst poae mdh pgp.\\k cgrak ms juan ms pgssofik tg pimy 6gd6 hkckdsovkiy.

Dgtks prgvohkh fy @gd Loksfrkant ‘ Kjmoi0 AgmanLoksfrkantBljmoi.agjCgiigw Agman Loksfrkant gd Xwottkr! BAgmanLoksfrkant

Oc sarkkd os agjodl crgj tnk tgp (fmii rkvkrsmi fol cgiigwodl wotn poae mdh rgii) wk wmdt tg swotan (= tnrguln ;). \*\*\*Rimykrs just edgw wnkd tg swotan - oc wk hg gur wgre kmriy mdh cgrak amtan jktkr gr twg gcc 1pt iodk, wk cmek tnk swotan mdh lg udhkr. Ojpgrtmdt tnmt oc wk swotan, wk hg dgt swotan ﬆmt mdh maakpt tnk josjmtan... \\k swotan vkrtoamiiy (\`ujp-swotan) wotn ckkt pgodtodl tg tnk sohkiodk... Oc tnk gcckdsovk fmii-nmdhikr tmeks hroffik fmae tg arkmtk spmak, wk swotan fmae.1gd1 Roae mdh Vgii Hroii... Rurpgsk gc tnk hroii os tg rkagldozk ngw tg lumrh/mttmae hocckrkdt pkrsgddki. Rimykrs mrk iodkh up od tnrkk iodks (Xnky mrk dgt hovohkh lumrhs mdh fols, tnky mrk rmdhgjiy iodkh up). Rimykr wotn tnk fmii od tnk johhik jmeks m wodl kdtry, nk auts tnrguln. Xnk gppgsotk wodl tnkd sprodts odtg m sohk poae mdh rgii. Just rkagldozk smjk pgsotogd mdh swotan, just rkagldozk oc tnky nmvk m josjmtan, kta. Fol hocckrkdak od poae mdh rgii hkckdsk... Kmriy agjjudoamtogd, kmriy wgre od jmeodl tnk gcckdsovk pimykr amtan gut gc pgsotogd.

Dgtks prgvohkh fy @gd Loksfrkant ‘ Kjmoi0 AgmanLoksfrkantBljmoi.agjCgiigw Agman Loksfrkant gd Xwottkr! BAgmanLoksfrkant

Nmdhgccs (Qmjk cgr Hroffik Nmdhgccs)0

## [194600163#2] Match-Up Zone Defense Strategies
url: https://www.scribd.com/document/194600163/Match-Up-Zone-Defense-Basketball | bucket: analytics_coaching_injury | score: 0.0 | formula_density: 0.0 | master_overlap: 0.458

If the player with the ball tries to dribble to-wards an empty corner (diagr. 3), the defen-sive player must follow him. However, if the player dribbles towards the “full” corner (occupied by a teammate) and there is a possible cut on the opposite side of the player positioned in that zone of the court, we follow both the man with the ball and  the player, who cut (diagr. 4 and 5).In case of dribble from the guard position  towards the corner, instead, we will make an adjustment and we will change the guard on all the cuts done from the low po-sitions to the top positions. All of the high or low cuts, which are done out of the area, will be climbed towards the ball, it means slide diagonally towards the ball/basket (diagr. 6).The most important thing for each defen-sive player to do is to communicate with  teammates. For example, if there is a cut in-side, the player yells, “CUT!” If the defen-sive player stays with his man, he yells out, “STAY!” In addition, if a defensive player wants to switch defensive assignments, he yells “CHANGE!”The internal players collaborate with each other and protect the low-post and post-upareas. They must cover the passing line(diagr. 7, 8, 9, and 10) and anticipate the cut of the post when he goes towards the ball (diagr. 11). When you are running a match-up defense, you must consider some basic movements. These movements are usually performed by following the game situation development.If the opposing player with the ball is mov-

D.

22

D.

21

D.

23

D.

24

Fiba Assist Magazine

\| 36 2009 \| P

age 23

## [1043010457#1] Sports Tactics Basketball
url: https://www.scribd.com/document/1043010457/Sports-Tactics-Basketball | bucket: analytics_coaching_injury | score: 0.0 | formula_density: 0.0 | master_overlap: 0.354

- Mastering Pick & Roll Spacing Techniques

76 views

Mastering Pick & Roll Spacing Techniques

- History 5

14 views

History 5

- Pick and Roll Defense Strategies

171 views

Pick and Roll Defense Strategies

- Break a Zone Press: Key Strategies

18 views

Break a Zone Press: Key Strategies

- Basketball Shooting and Passing Techniques

36 views

Basketball Shooting and Passing Techniques

- Defending the Pick-and-Roll Techniques

153 views

Defending the Pick-and-Roll Techniques

- Overview of Basketball Rules and Gameplay

188 views

Overview of Basketball Rules and Gameplay

- 1-2-1-1 Full-Court Press Strategy

195 views

1-2-1-1 Full-Court Press Strategy

- Basketball Techniques and Positions Guide

146 views

Basketball Techniques and Positions Guide

- Ball Screen Offense Strategies

267 views

Ball Screen Offense Strategies

- Basketball P.E 12

11 views

Basketball P.E 12

- Arkansas Full Court Pressing System Playbook Final Cut

95 views

Arkansas Full Court Pressing System Playbook Final Cut

- Basketball Defensive Theory v1

Basketball Defensive Theory v1

- Essential Basketball Skills and Moves

73 views

Essential Basketball Skills and Moves

- Basketball Defensive Strategies Explained

47 views

Basketball Defensive Strategies Explained

- Boost Your Basketball IQ: Shot Strategies

175 views

Boost Your Basketball IQ: Shot Strategies

- Basketball Guide

Basketball Guide

- Documents Corporate Wabc Coaching Level Manuals Level 1 Eng

13 views

Documents Corporate Wabc Coaching Level Manuals Level 1 Eng

- Basketball Skills for Fitness Training

27 views

Basketball Skills for Fitness Training

- Run and Jump Press Strategy Guide

468 views

Run and Jump Press Strategy Guide

- Dribble Drive Motion Offense Guide

191 views

Dribble Drive Motion Offense Guide

- Top 10 Basketball Plays of 2016

22 views

Top 10 Basketball Plays of 2016

- Jump Stop and Pivot Techniques

185 views

Jump Stop and Pivot Techniques

- Euro Ball Screen Offense Guide

154 views

Euro Ball Screen Offense Guide

- Bryan Gates Ball Screen Defense

75 views

Bryan Gates Ball Screen Defense

- High Post Spread Offense Breakdown

292 views

High Post Spread Offense Breakdown

- Essential Basketball Skills Guide

19 views

Essential Basketball Skills Guide

- Strategies for Hurry-Up Offense

102 views

Strategies for Hurry-Up Offense

- FIBA Assist 26

192 views

FIBA Assist 26

- 5outoffenses 356

5outoffenses 356

- Offensive Strategies for Basketball Success

37 views

Offensive Strategies for Basketball Success

- Comprehensive Out-of-Bounds Drills

80 views

Comprehensive Out-of-Bounds Drills

- Basic Basketball Skills and Rules

234 views

Basic Basketball Skills and Rules

- Screen and Roll Basketball Drill Guide

60 views

Screen and Roll Basketball Drill Guide

- how tobreak any press.pdf

how tobreak any press.pdf

- Mike-Jagacki-Defense.pdf

Mike-Jagacki-Defense.pdf

- Liam\_Flynn\_Euro\_Ball\_Screen\_Offense.pdf

Liam\_Flynn\_Euro\_Ball\_Screen\_Offense.pdf

- Pick and roll - Wikipedia.pdf

Pick and roll - Wikipedia.pdf

## [1105859695#0] CSE490D\_Lecture\_5.pdf
url: https://www.scribd.com/document/1105859695/CSE490D-Lecture-5-pdf | bucket: advanced_stats | score: 0.0 | formula_density: 0.0 | master_overlap: 0.212

# CSE490D\_Lecture\_5.pdf

Introduction to Football Data & Analytics

CSE490 (D) \| Lecture 5Tasneem Mazhar

Lecturer, Department o Computer Science and EngineeringBRAC University

Fall 2026

Millions of documents at your fingertips, ad-free Subscribe with a free trial

Spreadsheet Scouting

•

Scouting players based on certain attributes

•

Sort rom the best to worst

•

Does not always guarantee success

•

Need to combine ootball, analytics and psychology.

Tasneem Mazhar (BRAC University)Football Data & AnalyticsFall 2026 2/22

Millions of documents at your fingertips, ad-free Subscribe with a free trial

Spreadsheet Scouting

•

No. 1 in tackling and interception in league1.

•

Brought by Leicester

•

Leicester won the Premier League.

•

No. 2 in tackling and interception in league1.

•

Brought by Aston Villa

•

Aston Villa was relegated

Discuss

Both were undervalued beore signing. Why the contrast in terms o result?

Tasneem Mazhar (BRAC University)Football Data & AnalyticsFall 2026 3/22

Millions of documents at your fingertips, ad-free Subscribe with a free trial

Scouting

•

Recruitment oten initiated by the agents!

•

Clubs should choose a style o playing, set up their system, build an algorithm toautomatically identiy candidates t or the system.

•

Player psychology & communication is important too!

•

One optimal way:

Search using statSend scoutAnalyze video data

Question

Can we nd a way to calculate the individual contribution o a player?

Tasneem Mazhar (BRAC University)Football Data & AnalyticsFall 2026 4/22

Millions of documents at your fingertips, ad-free Subscribe with a free trial

Data-Driven Recruitment: Brighton

Player Bought Sold To

Caicedo £4.5m £115m ChelseaMac Allister £6.9m £35m LiverpoolCucurella £15m £62m ChelseaBissouma £15m £25m Spurs

Idea

Owner Tony Bloom

→

Starlizard (analytics).Find undervalued players abroad, develop them,sell at a prot.

Result

Ater-tax prot o £122.8m in 2022–23, helpedby these sales.

Tasneem Mazhar (BRAC University)Football Data & AnalyticsFall 2026 5/22

Millions of documents at your fingertips, ad-free Subscribe with a free trial

Data-Driven Recruitment: Brentord

Player Outcome

Toney Bought or £5m, valued at about £35mBenrahma About £27m prot (sold to West Ham)Watkins About £26m prot (sold to Aston Villa)

Idea

Owner Matthew Benham

→

Smartodds(analytics). “Moneyball”: buy what the marketundervalues, sell at a prot.

Process

Recruitment committee: owner, director o ootball, technical director

and

head coach.

Tasneem Mazhar (BRAC University)Football Data & AnalyticsFall 2026 6/22

Millions of documents at your fingertips, ad-free Subscribe with a free trial

What Brighton & Brentord Got Right

Lessons

•

Stats build the shortlist; scouts and coachesdecide.

•

Analysts and coaching staf work as oneteam (Leicester, not Villa).

•

Players need time: Caicedo and Mac Allisterwent out on loan rst.

•

The system survives when individuals leave.

Risks

•

Prot depends on a constant supply o goodsignings.

•

Every sale demands near-perectreplacements.

Discuss

## [336496748#1] Binary Options Trading Strategies Guide
url: https://www.scribd.com/document/336496748/Binary-Options-Strategy-pdf | bucket: quant_trading | score: 0.0 | formula_density: 0.0 | master_overlap: 0.476

Binary Options are also called all-or-nothing options, while trading binary options trader has two positions to decide i.e. will the value of an asset appreciate or will it go down over a set period of time? Depending on trade outcome the payout is a predetermined percentage or nothing. For Example, if a trader anticipates that the value of gold will appreciate in a given period of, and is correct, then he profits a fixed amount. If the value of gold drops however, the trader loses the entire amount of the investment. It does not matter if the asset exceeds the original price, the strike price, by $1 or $100: the payout is the same. Two possible outcomes when trading options make is simpler to trade. Apart from being simpler than traditional investment binary options are shorter term, sometimes as quick as just 60 seconds, allowing for repeated trade and successes. Furthermore it enables investors to take advantage of both bull (upwards) and bear (downwards) market trends.

Trading itself is simple. Once you’ve opened your account, go to the trading platform. Select the

asset you wish to trade, the expiry time, whether the value will go up (Call option) or down (Put option), and then enter the amount you wish to invest. You are in control of your investment at every stage. At the expiry time, the set payout will be automatically added to your account if you traded successfully, or the investment amount deducted if not.

Millions of documents at your fingertips, ad-free Subscribe with a free trial

Binary Options Strategy Introduction

Fibonacci Binary Options is a robust and profitable trading strategy that uses MetaTrader4 platform Charting inorder to identify binary options trade opportunities. The strategy has proved to be profitable over multiple pairs however when starting out with this strategy it is recommended that you limit to 3-4 Currency pairs. Each currency has different peculiarities therefore once you get to know major currency pairs, i.e. (EURUSD, GPBUSD, USDCHF, USDJPY) you can then branch out to other pairs.

Millions of documents at your fingertips, ad-free Subscribe with a free trial

Binary Options Trading Logic

This section is the most important section of the trading strategy it outlines the trading rules, entry/exit criteria and indicators confirmation. There is always possibility in the market that the price might move against you, so be sure that there is possibility of losing trades; therefore money management comes into play. Following are the logic step we must follow:

Form a daily trading bias.

Every day you have to have a bias, bias is what direction you expect the market to go (bullish or bearish). You can be bull is

## [367970831#3] Advanced Basketball Playbook
url: https://www.scribd.com/document/367970831/Basketball-Playbook-Advanced-Fundamentals- | bucket: analytics_coaching_injury | score: -3.0 | formula_density: 0.0 | master_overlap: 0.333

Offensive player hits the post man on the block with thepass. Defender is outside the lane on the opposite block.On the pass defender sprints toward the post player.

Defending the power move

15

x1

On the dribble the defender is to strip the ball and makesure the offensive player does not get the ball above hisshoulders. Perimeter players in the paint strip the ball hardand if they don’t get all the ball they can not give up a threepoint play.( )

Defending the power move

15

x1

Post player goes to the middle with the power move.Defender’s rules are the same. They must sprint fromoutside the lane and get there before the offensive playerhas a chance to get the ball toward the rim.

pg. 15

D e f e n s e

Devoe 1 on 1 1 1

x1

11

Defender (X1) starts with the ball on the block. Sprints out to thewing and sets the ball down on 3 point line. After putting theball on the ground X1 gets into defensive position. Offensiveplayer follows behind ready to pick up theball.

Devoe 1 on 1 1 1

x1

1

Offense is limited to three dribbles. Defender tries to keep theball out of the middle of the floor. Key is to not let offensiveplayer get angles around for drive to the basket. Keep ball infront and make offensive player take jump shot and not get beatondrive.

Devoe 1 on 1 1 1

x1

1

Play is not over until defense gets the ball or the offense scores.Defender stays on defense if there is a score or offensiverebound.

Devoe 1 on 1 1 1

x1

1

Work both sides of the floor.

pg. 16

D e f e n s e

Zigzag d r i l l s

1

x2

Defensive Zigzag drill. Offense with the ball tries to get to lane line or sideline asquickly as possible. Defender stays low, back straight and slide quickly acrossthe floor. Do not cross the legs over one another. Offense works on ballhandlingduring the drill. When going right, dribble right. When going left, dribbleleft.

Zigzag d r i l l s

2

x1

Defender starts the drill facing the baseline. Defensive slide up and down thefloor. Have players slap the floor each time they get to the end of the slide.Slide-slap the floor-dropstep-slide. — — —

pg. 17

D e f e n s e

Interceptions out of a trap

Coach

x1x2x3

Interceptions out of a trap. Two defenders put a trap on a coach orplayer with the ball. Offensive player throws the ball high out of thetrap. Other defender comes after the ball to get the steal and make thebasket.

