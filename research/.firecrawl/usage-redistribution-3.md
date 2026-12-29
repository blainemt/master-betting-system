URL: https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/
TITLE: Computational Analysis of NBA Players with Machine and Deep ...

back to top

[View all journals→](https://nhsjs.com/journals/)

- [Explore Content](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/#)
  - [Research Articles](https://nhsjs.com/nhsjs/research-articles/)
  - [Browse Subjects](https://nhsjs.com/nhsjs/browse-subjects/)
- [About the Journal](https://nhsjs.com/about/)
  - [Announcements](https://nhsjs.com/announcements/)
  - [Peer Review Process](https://nhsjs.com/about/peer-review-process/)
  - [The NHSJS Advantage](https://nhsjs.com/the-nhsjs-advantage/)
  - [Contact](https://nhsjs.com/contact/)
- [Submit](https://nhsjs.com/submit-your-work/)
  - [Submission Guidelines](https://nhsjs.com/submission-guidelines/)
  - [Submission Types](https://nhsjs.com/submit-your-work/submission-types/)
  - [Submit Your Research](https://nhsjs.com/submit-your-work/submit-original-research/)
  - [AI Usage Policy](https://nhsjs.com/ai-usage-policy/)
- [Resources](https://nhsjs.com/?page_id=626)
  - [STEM Programs](https://nhsjs.com/stem-programs-of-interest/)

Search

[![](https://nhsjs.com/wp-content/uploads/2026/04/nhsjs-flagship-logo-2026-04-scaled.jpg)NHSJS](https://nhsjs.com/)

[Menu](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/#)

[![](https://nhsjs.com/wp-content/uploads/2026/04/nhsjs-flagship-logo-2026-04-scaled.jpg)](https://nhsjs.com/)[![](https://nhsjs.com/wp-content/uploads/2026/04/nhsjs-flagship-logo-2026-04-scaled.jpg)](https://nhsjs.com/)

- [Explore Content](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/#)
  - [Research Articles](https://nhsjs.com/nhsjs/research-articles/)
  - [Browse Subjects](https://nhsjs.com/nhsjs/browse-subjects/)
- [About the Journal](https://nhsjs.com/about/)
  - [Announcements](https://nhsjs.com/announcements/)
  - [Peer Review Process](https://nhsjs.com/about/peer-review-process/)
  - [The NHSJS Advantage](https://nhsjs.com/the-nhsjs-advantage/)
  - [Contact](https://nhsjs.com/contact/)
- [Submit](https://nhsjs.com/submit-your-work/)
  - [Submission Guidelines](https://nhsjs.com/submission-guidelines/)
  - [Submission Types](https://nhsjs.com/submit-your-work/submission-types/)
  - [Submit Your Research](https://nhsjs.com/submit-your-work/submit-original-research/)
  - [AI Usage Policy](https://nhsjs.com/ai-usage-policy/)
- [Resources](https://nhsjs.com/?page_id=626)
  - [STEM Programs](https://nhsjs.com/stem-programs-of-interest/)

[Search](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/#)[Search](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/#)

[View all journals→](https://nhsjs.com/journals/)

[Home](https://nhsjs.com/ "")[NHSJS](https://nhsjs.com/category/nhsjs/ "View all posts in NHSJS")Computational Analysis of NBA Players with Machine and Deep Learning

- [NHSJS](https://nhsjs.com/category/nhsjs/)

[Computing, Data & AI](https://nhsjs.com/subject/computing-data-ai/nhsjs/) \| [AI & Machine Learning](https://nhsjs.com/subject/ai-machine-learning/nhsjs/)

[![](https://nhsjs.com/wp-content/uploads/2025/05/ricardo-resende-HVOwuodWbu0-unsplash-696x475.jpg)](https://nhsjs.com/wp-content/uploads/2025/05/ricardo-resende-HVOwuodWbu0-unsplash-scaled.jpg)

[Read the full article as a PDF](https://nhsjs.com/wp-content/uploads/2025/05/Computational-Analysis-of-NBA-Players-with-Machine-and-Deep-Learning.pdf) [Download](https://nhsjs.com/wp-content/uploads/2025/05/Computational-Analysis-of-NBA-Players-with-Machine-and-Deep-Learning.pdf)

## Abstract

This paper analyzes the relationship between NBA (National Basketball Association) players’ performance statistics and salaries. It uses machine learning (ML) and deep learning (DL) models to discover the impact of each player’s statistics. The NBA stats are comprised of 384 players in the 2023-2024 NBA season, with 64 different performance statistics and injuries. The machine learning model resulted best with the Random Forest model. The model discovered the five key contributing statistics that align with the salaries: Point Per Game (PPG), Minutes Per Game (MPG), Field Goals Made Per Game (FGM/G), Country, and Age. The model discovered two subjective values: Country and Age, the stats that are not related to players’ performances. Through the SHAP Plot, we found the percentage errors of key players to find if they are overpaid or underpaid due to other contributing factors.

## Introduction

The National Basketball Association (NBA) is among the most successful and profitable sports franchises[1](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/#footnote_1_20916 "Măiţă, D. N., et al. “Salary cap model-Influence of sports leagues competitiveness national basketball association VS national hockey league in North America.” Proceedings of the International Management Conference. 2022. https://doi.org/10.24818/IMC/2021/01.18").  With its high-profit businesses, thirty different teams are also money-makers. The Golden State Warriors, a team in California, earns an annual revenue of 800 million dollars. Followingly, the New York Knicks produce 278 million dollars per year. As the yearly revenues of teams are skyrocketing, the players’ salaries reflect the notion. Jayson Tatum, a player in the Boston Celtics, contributed to the 2024 NBA Championship and signed a five-year contract extension this July, about 314 million dollars, which is higher than some franchises’ annual revenues. In professional sports, salary negotiations are one of the most critical factors for both team management and individual players, often involving major agencies and reflecting significant economic value. Therefore, predicting player salaries is not only a challenging task but also an increasingly important issue in the NBA[2](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/#footnote_2_20916 "Zhang, Jiahe. “National Basketball Association Salary Prediction: A Data-Driven Linear Regression Analysis.” Highlights in Business, Economics and Management 24 (2024): 1059-1064. https://doi.org/10.54097/c966f539") and various other professional sports leagues[3](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/#footnote_3_20916 "Park, Juho, et al. “Machine learning prediction of factors affecting Major League Baseball (MLB) game attendance: algorithm comparisons and macroeconomic factor of unemployment.” International Journal of Sports Marketing and Sponsorship 25.2 (2024): 382-395. https://doi.org/10.1108/IJSMS-06-2023-0129"). While traditional statistical methods have been widely used in the past, recent advancements in machine learning have led to more sophisticated approaches being actively applied to salary prediction[4](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/#footnote_4_20916 "Lautier, Jackson P. “A New Framework to Estimate Return on Investment for Player Salaries in the National Basketball Association.” arXiv preprint arXiv:2309.05783 (2023). https://doi.org/10.48550/arXiv.2309.05783").

In past NBA salary prediction studies, multiple regression models were used to predict salaries based on player statistical data. Additionally, statistical techniques such as ANOVA (Analysis of Variance) were employed to demonstrate that salary differences exist across different player positions[5](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/#footnote_5_20916 "Xiong, Rao, et al. “Research on the relationship between salary and performance of professional basketball team (nba).” Proceedings of the 8th International Conference on E-business, Management and Economics. 2017. https://doi.org/10.1145/3157754.3157765"). Subsequently, machine learning-based algorithms, such as K-Nearest Neighbors (KNN), were introduced, leading to the adoption of various machine learning techniques for NBA salary prediction[6](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/#footnote_6_20916 "Wu, William, et al. “Classification of NBA salaries through player statistics.” Sports Analytics Group at Berkeley, https://sportsanalytics. berkeley. edu/projects/nba-salaries-stats. pdf [19.09. 2020] (2018). https://sportsanalytics.berkeley.edu/projects/nba-salaries-stats.pdf"). With the advancement of various algorithms[7](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/#footnote_7_20916 "Özbalta, Emirhan, Mücahit Yavuz, and Tolga Kaya. “National Basketball Association Player Salary Prediction Using Supervised Machine Learning Methods.” Intelligent and Fuzzy Techniques for Emerging Conditions and Digital Transformation: Proceedings of the INFUS 2021 Conference, held August 24-26, 2021. Volume 2. Springer International Publishing, 2022. https://doi.org/10.1007/978-3-030-85577-2"), new models have been applied to similar datasets based on player statistics. However, it is important to recognize that player salaries are not solely determined by statistical performance but can be influenced by a wide range of external factors.

This research will explore the factors contributing to players signing major contract deals. Teams invest in players to have the best players in the league to ensure their winning percentages, and, as a result, players receive salaries to maximize the team’s revenue. Players’ performance and skills are crucial to the team and the game. They are considered a production factor in the professional sports industry, as fans and teams heavily invest in them, and their salaries are affected by these factors. Players continue to enhance their skills as the teams aim to recruit the best players in the league.  As their performance and skills increase, it correlates to positive results in their salaries. With the development of machine learning, this research will use Random Forest, k-nearest Neighbor, AdaBoost, Gradient Boost, Linear Regression, and Lasso Regression to present several visual charts and tables of how the variables affect players’ salaries. Data were collected from analyzing players’ biographies and statistics from the NBA, Fox Sports, and ESPN. Despite similarities with previous research \[5-7\], this research sets itself apart by adding injuries, ages, and international or United States players to dive deeper into the fairness and difference that stats make.

This research aims to find the relationship between players’ performance and NBA salaries and visualize fairness in the sports industry. To do so, we looked into statistical and biological variables affecting the wages players receive, finding the most impactful variable through Feature Importance. We also measured how valuable variables are to salaries using the SHAP value. As international players compete with the highly-prospected United States for sports in the league, the influx of diverse players continues to increase. Understanding how dynamics influence fairness is essential, with factors such as geographic origin and individual achievements contributing to variations in player contracts and opportunities.

## Method

### Data Collection

In the process of collecting statistics for players. This research used Selenium, an open-source tool that automates web browsers. We used credible sports analytics sources like Fox Sports and ESPN to collect reliable and valuable data sets. For gathering information on salaries, we used Hoopshype to get access to 2023 ~ 2024 NBA Players’ salaries. To represent the best values that would contribute to the salaries of the NBA players. In total, we found that there are currently 387 active players and chose 64 variables that contribute to their salaries. These are essential variables to notice:

|     |     |
| --- | --- |
| **Variable** | **Detail** |
| **PPG** | Points Per Game =  ![\frac{\text{Total Points Scored}}{\text{Number of Games Played}}](https://nhsjs.com/wp-content/ql-cache/quicklatex.com-ac9c46bba0c0ec29c6239f3da7e650ba_l3.png) |
| **MPG** | Minutes Per Game = ![\frac{\text{Total Minutes Played}}{\text{Number of Games Played}}](https://nhsjs.com/wp-content/ql-cache/quicklatex.com-b0701c56386cfd12f694c65b02448b51_l3.png) |
| **FGM/G** | Field Goals Made Per Game = ![\frac{\text{Total Field Goals Made}}{\text{Number of Games Played}}](https://nhsjs.com/wp-content/ql-cache/quicklatex.com-38f5c6fe3f13ea9f13004075f377d3a2_l3.png) |
| **Age** | Age of Players from the data set |
| **Country** | Determining whether the player is from the United States or the International |
| **PTS/48** | Points Per 48 Minutes = ![\frac{\text{Total Points}}{\text{Total Minutes Played}} \times 48](https://nhsjs.com/wp-content/ql-cache/quicklatex.com-f87ff7e9cee2cda7c937a1e0966663b6_l3.png) |
| **TS%** | True Shooting = ![\frac{\text{Total Points}}{2 \times (\text{Field Goals Attempted} + 0.44 \times \text{Free Throws Attempted})}](https://nhsjs.com/wp-content/ql-cache/quicklatex.com-15b93a840f7ed14b43827b4302dc521d_l3.png) |
| **TPG** | Turnovers Per Game = ![\frac{\text{Total Turnovers}}{\text{Number of Games Played}}](https://nhsjs.com/wp-content/ql-cache/quicklatex.com-eac6adb75071a35a531df9948c0317c6_l3.png) |
| **PPS** | Points Per Shot = ![\frac{\text{Total Points}}{\text{Total Field Goals Attempted (FGA)}}](https://nhsjs.com/wp-content/ql-cache/quicklatex.com-ac9655b7083cf8b2ac337a4beee945d0_l3.png) |

Table 1. List of variables collected contributing to the salary of players

![](https://nhsjs.com/wp-content/uploads/2025/05/image-15.png) Figure 1 presents the correlation plot of the collected data. The variable with the strongest correlation to Salary in this study is PPG (Points Per Game), which shows a high correlation coefficient of 0.77, indicating a strong positive relationship with salary

### Injury Data Collection and Embedding

To collect the injury histories of NBA players, we used Selenium to gather each player’s—384 players in total—injury types and number of injuries. Analyzing injuries is crucial in predicting NBA salaries, as they can lead to a player’s physical ability decline. Therefore, they can affect their performance on the court, which may reduce their overall value to a team in our analysis. We first transform injury data into a multidimensional vector that captures the various injury types and their frequencies. The injury data for players was collected based on when the injury occurred during the season and the type of injury sustained, as shown in Table 2. If a player had no injuries, the corresponding value was replaced with 0.

|     |     |
| --- | --- |
| **Injury Type** | **Frequency** |
| **Illness** | 1 |
| **Ankle** | 8 |
| **Knee** | 15 |
| **Back** | 1 |
| **Hip** | 2 |
| **Quad** | 2 |
| **Rest** | 2 |
| **Conditioning** | 1 |
| **Hamstring** | 9 |
| **Right Ankle** | 1 |
| **Right Knee** | 1 |
| **Foot** | 1 |
| **Sore left hamstring** | 1 |
| **Sore right ankle** | 1 |

Table 2. Types and Frequency of Injuries of Bogdan Bogdanovic

These injury types will turn into an injury vector: \[15,8,7,2,2,1,1,2,1,1,1,1,1\]. Afterward, we used the Deep Learning Embedded Layer to reduce the dimensionality of the vectors’ components and maximize the variance in both positive and negative directions, resulting in an example of Bogdan Bogdanovic: -0.0238670. This embedded output would contribute to salary prediction by providing a summarized, lower-dimensional feature that covers the player’s injury history.

## Exploratory Data Analysis (EDA) and Correlations between different variables

In NBA games, the most contributed variable in determining the Most Valuable Player is their statistics, which include Point Per Game (PPG), Minute Per Game (MPG), Assist Per Game (APG), Rebound Per Game (RPG), Games Played (GP), and other contributions to the game. In addition, the most-paid player in the NBA in the 2023 ~ 2024 season was Stephen Curry from the Golden States Warriors, who showed outstanding performance by GP of 79 out of 82 games. His MPG was 32.7 in 48-minute games, PPG was 26.4, APG of 5.1, and  RPG of 4.5. In total, Stephen Curry received $55,761,216.

## Data Preprocessing

### Min-Max Normalization

Variables like salary consist of large numerical values, which would be hard to interpret. Normalization makes comparability across different player salaries easier. This helps prevent higher salary values from unfairly disproportionally influencing the analysis, which might lead to a biased approach in models relying on numerical inputs. Especially in the dataset collected for this study, certain star players receive exceptionally high salaries, which could be considered outliers. However, instead of removing these outliers, we chose to retain them to analyze their impact while mitigating their influence by applying Min-Max Normalization. Min-Max Normalization scales all values within a range of 0 to 1, making it easier to compare different variables and reducing the effect of extreme values (outliers). This method is particularly effective for variables with a wide range of values, such as salaries. By using Min-Max Normalization, we prevent the model from being overly influenced by high-salary players, ensuring a more balanced learning process.

## Categorization of Player Country using Rule-Based Encoding

To collect the country data to determine any biases against being players from the United States or internationally, we used the Selenium tool to extract the country information from Fox Sports. In the raw dataset, countries and regions were represented by the state or government acronyms. If all country codes were used, countries with a small number of players would have minimal impact on the model during the variable transformation process. Nevertheless, to incorporate demographic information, we categorized the data into two broad groups to ensure meaningful analysis. To simplify these data, we implemented a rule-based approach to categorize entries as either U.S. or international:

- U.S. Entries: Players identified by a common state code, such as California, are assigned a binary label of 0.
- International Entries: For example, Spain was recognized as ESP and assigned a binary label of 1.

## One-Hot Encoding Representation of Player Positions

![](https://nhsjs.com/wp-content/uploads/2025/05/image-16.png) Figure 2. Scatter Plot Height vs Weight by Basketball Position

In team sports, certain positions, such as goalkeepers in soccer or pitchers and catchers in baseball, are designated for specific tasks. In basketball, players are classified into five distinct positions, but in the dynamic nature of the game, strict positional boundaries can be difficult to maintain. Through pseudo-positioning or switching positions, players can strategically shift their roles during the game, making positional classifications more fluid. Figure 2 illustrates the distribution of height and weight based on player positions. The graph clearly shows that centers (yellow) tend to be taller and heavier than point guards (red). This suggests that in basketball, a player’s physical attributes significantly influence their position.

![](https://nhsjs.com/wp-content/uploads/2025/05/image-17.png) Figure 3. Box Plot for Salary Distribution by Position

Figure 3 presents a box plot of salaries by position, revealing that point guards generally receive higher salaries compared to other positions. To train a machine learning model, all prepared data must be converted into numerical values. There are two main methods for converting categorical text data into numerical values. One approach is to assign numerical values to each class, which is useful for binary classification or when classes have a natural order, allowing numbers to be assigned accordingly. However, there are five positions in basketball: Point Guard, Shooting Guard, Small Forward, Power Forward, and Center. As the positions are represented by string variables in the data table, we would need more than this to create and analyze the data. Therefore, we used one-hot encoding to transform the string variable into a binary vector that machine learning algorithms can interpret. This ensures that no ordinal relationship is assumed between the categories, which is essential when dealing with no-numerical data. So, the variable position was defined like the binary vectors below:

|     |     |     |
| --- | --- | --- |
| **Player Name** | **Position** | **Transformed Vector** |
| **Stephen Curry** | Point Guard | \[1,0,0,0,0\] |
| **Klay Thompson** | Shooting Guard | \[0,1,0,0,0\] |
| **Andrew Wiggins** | Small Forward | \[0,0,1,0,0\] |
| **Draymond Green** | Power Forward | \[0,0,0,1,0\] |
| **Trayce Jackson Davis** | Center | \[0,0,0,0,1\] |

Table 3. One-hot encoded table of Golden State Warriors starting roster

## Modeling with Machine and Deep Learning

Machine Learning (ML) model is a subset of Artificial Intelligence (AI) focused on building algorithms that allow computers to learn from and make decisions based on data to find patterns and make predictions. Deep learning is a subset of machine learning that focuses on algorithms inspired by the structure and function of neural networks. These algorithms use multiple layers to extract higher-level features from raw data involving images, text, and speech.

### Model with Machine Learning

We employed five machine learning models: Linear Regression, AdaBoosting Generator, Random Forest Generator, Lasso Regression, and k-Nearest Neighbors. Each model was evaluated using the PyCaret Regression Module to determine the performance metric that best represents the correlation between the variables and player salaries.

#### Linear Regression

![](https://nhsjs.com/wp-content/uploads/2025/05/image-19.png) Figure 4. Linear Regression Model between Salary and Minutes Per Game (MPG)

![\[\hat{y} = \beta_{0} + \beta_{1}x_{1} + \beta_{2}x_{2} + \ldots + \beta_{p}x_{p}\]](https://nhsjs.com/wp-content/ql-cache/quicklatex.com-927163f94cec34a654fae51e4465fd44_l3.png)

\\noindent ![\hat{y}](https://nhsjs.com/wp-content/ql-cache/quicklatex.com-67dd556b20ac99a7e1554bedaf3edb7a_l3.png) : Predicted value (e.g., player’s salary)

![\beta_0](https://nhsjs.com/wp-content/ql-cache/quicklatex.com-13b4bf04576a1c6dd38477f279efbc2e_l3.png) : Intercept (the salary when all features are zero)

![\beta_1, \beta_2, \ldots, \beta_p](https://nhsjs.com/wp-content/ql-cache/quicklatex.com-a7acfbf0a98f3af7ce6e0566b4d6200b_l3.png) : \\text{Coefficients (weights) for each feature}

![x_1, x_2, \ldots, x_p](https://nhsjs.com/wp-content/ql-cache/quicklatex.com-b8d394ceed9ff8917acaac105a14f8a6_l3.png) : Values of the independent variables (features like points per game, assists, rebounds)

p : Number of features

**Random Forest Regressor**

![\[\hat{y} = \sum_{t=1}^{T}f(t) X\]](https://nhsjs.com/wp-content/ql-cache/quicklatex.com-516526d5a6e9d49226bcfdbe165b0796_l3.png)

Given:

![T](https://nhsjs.com/wp-content/ql-cache/quicklatex.com-93ac3cf23e03331381c3d1b4d574f1be_l3.png) : the number of decision trees in the forest

![f(t)X](https://nhsjs.com/wp-content/ql-cache/quicklatex.com-b124925f8c3e4a76324f44419f6485ae_l3.png) : the prediction from the t-th decision tree

![\hat{y}](https://nhsjs.com/wp-content/ql-cache/quicklatex.com-67dd556b20ac99a7e1554bedaf3edb7a_l3.png) : the final predicted value obtained by averaging all tree outputs

We used a Random Forest model as it handles complex relationships between variables and performs well when interacting with the features. To improve the model’s accuracy, we use the Random Forest’s hyperparameters using PyCaret’s tuning model, optimizing to help the model perform better by finding the ideal number of trees and depths that minimize prediction errors. As a result, we can see the features that contribute highly to players’ salaries.

**K-Nearest Neighbors (KNN)**

To predict a player’s salary, KNN compares the player’s stats to those of similar players. For example, as Jaylen Brown and Jayson Tatum have identical points per game, assists, and rebounds, KNN will predict that their salaries should be similar.

After analyzing the data based on players’ statistics, the KNN model predicted Jayson Tatum’s salary of $42,356,189.20, while he only received $34,848,340.0 0, giving the percent error of 21.54%. Meanwhile, the model predicted Jaylen Brown to be $41,671,999.40, receiving $49,700,000.00, giving a 16.15% percent error.

![\[\text{Percent Error} = \frac{{\text{{ |Predicted Value - Actual Value| }}}}{Actual Value} \times 100\]](https://nhsjs.com/wp-content/ql-cache/quicklatex.com-2300100421128a4e5d17e14c3c9b1e47_l3.png)

**Deep Learning**

To integrate deep learning into our study, we used TensorFlow, an open-source machine learning framework, to build and evaluate. Using TensorFlow enabled us to create a neural network that learned non-linear relationships between the players’ performance and salaries. The TensorFlow neural network was assessed using ![R^{2}](https://nhsjs.com/wp-content/ql-cache/quicklatex.com-ce9e3dcbd39a388d8cecde2979d97645_l3.png), RMSE and MAPE. Despite the neural network capturing complex relationships between variables, it required longer training times than traditional machine learning models.

![](https://nhsjs.com/wp-content/uploads/2025/05/image-21.png) Figure 5. TensorFlow Neural Network Model Architecture

|     |     |     |
| --- | --- | --- |
| **Layer (type)** | **Output Shape** | **Param #** |
| **dense (Dense)** | (None, 64) | 4,160 |
| **dense\_1 (Dense)** | (None, 32) | 2,080 |
| **dense\_2 (Dense)** | (None, 16) | 528 |
| **dense\_3 (Dense)** | (None, 8) | 136 |
| **dense\_4 (Dense)** | (None, 1) | 9 |

Table 4. TensorFlow Neural Network Architecture

We used the input layer as the entry point for our data, receiving various player performance metrics, such as GP (Games Played), PPG (Point Per Game), MPG (Minutes Per Game), and other relevant statistics. The hidden layer is initially composed of 64 neurons that process the input features and begin to extract patterns from the data. With 32 neurons, this layer captures more abstract representations of the data, building on the features identified in the previous layer. The third layer contains 16 neurons to refine the model’s understanding by complex combinations of features. The fourth layer enhances the model’s ability to distinguish subtle patterns, contributing to its predictive power with 8 neurons. The final layer is a single neuron that produces the predicted salary.

## Performance Metric

### ![R^{2}](https://nhsjs.com/wp-content/ql-cache/quicklatex.com-ce9e3dcbd39a388d8cecde2979d97645_l3.png) (Coefficient of Determination)

In our research, we used ![R^{2}](https://nhsjs.com/wp-content/ql-cache/quicklatex.com-ce9e3dcbd39a388d8cecde2979d97645_l3.png) to help understand how well our predictive models explain the variance in player’s salaries based on their performance metrics. A higher ![R^{2}](https://nhsjs.com/wp-content/ql-cache/quicklatex.com-ce9e3dcbd39a388d8cecde2979d97645_l3.png) value indicates that the model effectively describes the relationship between player performance and salary.

![\[R^2 = \frac{SS_{\text{res}}}{SS_{\text{tot}}}\]](https://nhsjs.com/wp-content/ql-cache/quicklatex.com-c4bfcfe1ab3ad4bf0a30132784a8f8ff_l3.png)

![SS_{res}](https://nhsjs.com/wp-content/ql-cache/quicklatex.com-cf9f56cedceb5982ec1349233d81ee2f_l3.png) represents the total squared difference between the observed data and the predicted data. It also ![SS_{tot}](https://nhsjs.com/wp-content/ql-cache/quicklatex.com-8c7bab6e8fb365130b9e3add93b2ec67_l3.png) represents the total squared difference between the observed data and the mean of the observed data, which quantifies the total variability.

### RMSE (Root Mean Squared Error)

When measuring the accuracy of our salary prediction models, RMSE measures the average magnitude of the prediction errors, estimating how far off the machine learning model’s predicted values are from the actual values. A lower RMSE value will indicate that the model’s predictions are more accurate, representing a lower difference between the predicted and actual values.

![\[\text{RMSE} = \sqrt{\frac{1}{n} \sum_{i=1}^{n} (y_i - \hat{y}i)^2}\]](https://nhsjs.com/wp-content/ql-cache/quicklatex.com-948a5ae07852cbf35faf71d6e9a0ac70_l3.png)

![y_i](https://nhsjs.com/wp-content/ql-cache/quicklatex.com-411d5d2951c02c4358783b93b3369957_l3.png) is the actual value for the i-th player’s salary and ![\hat{y}{i}](https://nhsjs.com/wp-content/ql-cache/quicklatex.com-677d92e2af61d0c811d140999da84b37_l3.png) is the predicted value for the i-th player’s salary. n is the number of observations of players.

### MAPE (Mean Absolute Percentage Error)

When using models like Random Forest, k-Nearest Neighbor, and other machine learning models, we applied MAPE to determine the accuracy and the precision of the model between the performance statistics. If we find that a model has a lower MAPE, it indicates that it is more accurate at predicting salaries as a percentage of actual values.

![\[\text{MAPE} = \frac{100}{n} \sum_{i=1}^{n} \left| \frac{y_i - \hat{y}_i}{y_i} \right|\]](https://nhsjs.com/wp-content/ql-cache/quicklatex.com-e5cc5958732c460b60189c02d9b05de9_l3.png)

![y_i](https://nhsjs.com/wp-content/ql-cache/quicklatex.com-411d5d2951c02c4358783b93b3369957_l3.png) is the actual value for the i-th player’s salary and ![\hat{y}_i](https://nhsjs.com/wp-content/ql-cache/quicklatex.com-2113c7321b71cc2a42aec2f8c6da6117_l3.png) is the predicted value for i-th player’s salary. n is the number of observations of the players, and the absolute value will measure the error without regard to positive or negative.

## Results

### Result Table

| **Model** | **R2** | **RMSE** | **MAPE** | **TT (Sec)** |
| --- | --- | --- | --- | --- |
| **Random Forest Regressor** | **0.6704** | **7239099.1461** | 0.8009 | 0.087 |
| --- | --- | --- | --- | --- |
| **AdaBoost Regressor** | 0.6615 | 7372683.4701 | 1.1702 | 0.023 |
| --- | --- | --- | --- | --- |
| **Gradient Boosting Regressor** | 0.6586 | 7392961.4232 | **0.7902** | 0.055 |
| --- | --- | --- | --- | --- |
| **Light Gradient Boosting Machine** | 0.6465 | 7558976.873 | 0.8607 | 0.16 |
| --- | --- | --- | --- | --- |
| **Neural Network** | 0.6265 | 8124748.2397 | 2.408 | 4 |
| **Elastic Net** | 0.5971 | 8198550.0429 | 1.0616 | 0.014 |
| **Ridge Regression** | 0.5805 | 8363087.9138 | 1.0654 | 0.012 |
| **Lasso Regression** | 0.5652 | 8521800.7417 | 1.1254 | 0.014 |
| **Lasso Least Angle Regression** | 0.5526 | 8628420.8196 | 1.149 | **0.01** |
| **Linear Regression** | 0.5526 | 8628476.7663 | 1.1491 | 0.333 |
| **Orthogonal Matching Pursuit** | 0.5381 | 8782784.1752 | 1.1535 | 0.009 |
| **Decision Tree Regressor** | 0.3342 | 10230868.6084 | 0.9179 | 0.013 |
| **K Neighbors Regressor** | 0.1829 | 11593246.1 | 1.2955 | 0.014 |

Table 4. Performance Metrics of Each Machine Learning Model with PyCaret Regression. Bold text represents the best result.

We have evaluated each machine learning model through the PyCaret module. The Random Forest Regressor was the most accurate and reliable model for predicting NBA player salaries. Its combination of high accuracy, training time, and low error metric helps us to determine the best model. While other models like AdaBoost and Gradient Boosting performed well, Neural Network did not deliver the expected results, highlighting the importance of carefully selecting the suitable model for this study.

From Table 4, the Random Forest Regressor demonstrated the best performance in terms of R² and RMSE. However, in terms of MAPE, the Gradient Boosting Regressor achieved the best performance. The TT (Training Time) metric measures the time required to train each model, and the Lasso Least Angle Regression recorded the fastest training speed. In general, there is a trade-off between model accuracy and training time in AI models. Achieving higher performance often requires longer training times. In this experiment, the Neural Network required a relatively long training time. However, since the dataset size was insufficient to fully train a deep learning model, its performance was relatively lower than expected.

Therefore, to compare feature importance, we selected the Tree-based Random Forest Regressor. Although MAPE was the second best for this model, the difference compared to the best-performing Gradient Boosting Regressor was minimal (approximately 0.01). In terms of training time, as expected, training multiple trees requires more computational resources than simple regressors. However, given the relatively small dataset, the model still produced results quickly, even on a standard personal computer. More importantly, the primary objective of this study is to analyze the impact of various features on salary based on a highly interpretable and well-performing model. Considering these factors, we ultimately selected the Random Forest Regressor for further analysis.

### Hyperparameter Tuning and Cross Validation

![](https://nhsjs.com/wp-content/uploads/2025/05/image-23.png) Figure 6. Residual Plot on the performance of Random Forest Regressor model

The Residual Plot shows the performance of the Random Forest Regression model, which includes errors plotted against the predicted salaries. The R2 values for the training are 0.954, and the testing is 0.70. While the model fits the training data well, we cannot generalize its effectiveness to new data.

|     |     |
| --- | --- |
| **Parameter** | **Variables** |
| n\_estimators | \[100, 200, 300, 500\] |
| max\_depth | \[10, 15, 20, None\] |
| max\_features | \[‘sqrt’, ‘log2’\] |
| min\_samples\_split | \[2, 5, 10\] |
| min\_samples\_leaf | \[1, 2, 4\] |

Table 5. Grid Search Parameter Selection for Random Forest Regressor

The residual plot shows a significant performance gap between the training and test data, indicating that the model has overfitted to the training set and lacks generalization. To address this overfitting issue, we fine-tuned the Random Forest model by adjusting its hyperparameters to find the optimal configuration using Grid Search. Grid Search systematically tests each combination of predefined hyperparameter values to determine the best-performing parameters for the model. The hyperparameters used in the Grid Search process are listed in Table 5, and the final selected parameters are: {‘max\_depth’: 10, ‘max\_features’: ‘sqrt’, ‘min\_samples\_leaf’: 1, ‘min\_samples\_split’: 5, ‘n\_estimators’: 100}.

| **Fold** | **R2** | **RMSE** | **MAPE** |
| --- | --- | --- | --- |
| **1** | 0.8201 | 5924263 | 0.7553 |
| --- | --- | --- | --- |
| **2** | 0.698 | 7328756.4 | 0.7991 |
| --- | --- | --- | --- |
| **3** | 0.7782 | 7245229.8 | 1.0099 |
| --- | --- | --- | --- |
| **4** | 0.803 | 5486239.5 | 0.6935 |
| --- | --- | --- | --- |
| **5** | 0.6877 | 7172475.3 | 0.6456 |
| **Mean** | 0.7574 | 6631392.8 | 0.7807 |
| **Standard Deviation** | 0.0609 | 861291.29 | 0.1409 |

Table 6. 5-fold cross-validation results for the Random Forest Regressor

[![](https://nhsjs.com/wp-content/uploads/2025/05/image-24-483x1024.png)](https://nhsjs.com/wp-content/uploads/2025/05/image-24.png) Figure 7. Random Forest Feature Importance Plot on players’ statistics

[![](https://nhsjs.com/wp-content/uploads/2025/05/image-25-810x1024.png)](https://nhsjs.com/wp-content/uploads/2025/05/image-25.png) Figure 8. SHAP Plot on player’s statistics

Since the dataset in this study is relatively small, splitting it into training and testing sets using a fixed ratio may lead to overfitting, particularly if a randomly selected subset contains limited data points. To address this issue, we applied 5-fold cross-validation on the final Random Forest Regressor model. Table 6 presents the results of this process. The mean R² score shows an improvement compared to the model before hyperparameter tuning, indicating better overall performance. Additionally, the lower standard deviation suggests increased stability and consistency across different data splits.

### Feature Importance

We used a Random Forest model as it handles complex relationships between variables and performs well when interacting with the features. To improve the model’s accuracy, we use the Random Forest’s hyperparameters using PyCaret’s tuning model, optimizing to help the model perform better by finding the ideal number of trees and depths that minimize prediction errors. As a result, we can see the features that contribute highly to players’ salaries.

### SHAP Plot

In addition to the Feature Importance plot, we used the tuned model to SHAP Plot from Figure 8 to determine different models’ impacts. The SHAP (SHapley Additive exPlanations) Plot provides insights into how each feature influences the Random Forest model’s salary predictions. It quantifies the magnitude and direction of a feature’s impact on the predicted salary. The x-axis represents the impact of each feature, as the positive values indicate the salary prediction is higher, and the negative will pull the prediction lower. The y-axis represents the players’ performance stats. The four statistics that impact the players’ wages are MPG (Minutes Per Game), PPG (Points Per Game), FGM/G (Field Goals Made Per Game), and Country. In addition, Age and Country influence the wages, indicating that players’ experience and country of origin play an essential role in determining them. As shown in the Feature Importance Plot, MPG, PPG, and FGM/G are critical in determining the salary. Unlike the Feature Importance Plot, the SHAP Plot regarded Age (Years of Experience) as higher, which can be interpreted as younger players who entered the league would get lower wages than veteran players. The country also plays a role in determining the salary, which doesn’t impact on-court performance.

### Player Prediction

![](https://nhsjs.com/wp-content/uploads/2025/05/image-27.png) Figure 9. SHAP Machine Learning Model Results for Stephen Curry

We used SHAP (SHapley Additive expLanations) to interpret how individual features influence the Random Forest model’s salary prediction. The model predicts the salary for a specific player by removing irrelevant columns. It would compare the predicted salary with the actual salary to calculate the percent error and assess prediction accuracy. The overall percent error in the test dataset is 10.2%. For further analysis, we selected Stephen Curry, the player with the highest salary, and Boston Celtics’ Shooting Guard Derrick White, the player with the lowest salary. Stephen Curry (Point Guard for the Golden State Warriors) was evaluated as the highest-paid player in the 2023 ~ 2024 NBA Season and the actual salary was $55,761,216. In our predictive model, his estimated salary was $51,054,933. These two data resulted in a percent error of 8.44%, indicating that our model was relatively close; it slightly underpredicted his actual by this margin. His performance was highly impacted by the Point Per Game (PPG), which was one of the highest-valued characteristics.

![](https://nhsjs.com/wp-content/uploads/2025/05/image-28.png) Figure 10. SHAP Machine Learning Model Results for Derrick White

Boston Celtics’ Shooting Guard Derrick White received a predicted salary of $21,904,074.08, but he only received $20,071,429.0 with a percent error of 8.19%. Unlike Stephen Curry, Derrick White’s statistics showed the dominance of the second most important value: Minute Per Game. His position and PTS/48 (Points Per 48 Minutes) negatively correlated with his salary.

The difference between Stephen Curry’s and Derrick White’s statistics can be found in the part of APG (Assist Per Game) and the position. In our SHAP graph, we could not find Stephen Curry’s APG positively correlating and impacting his salary. Still, in Derrick White’s SHAP graph, we witnessed APG positively correlating to his salary. This distinction is the reason for the players’ position. Stephen Curry is a Point Guard, and Derrick White is a Shooting Guard. Point Guard is a player who tends to have the ball most of the time, and the Warriors’ playmaking is based on Stephen Curry, resulting in Curry with PPG (Point Per Game) contributing to his salary the most. Meanwhile, the Boston Celtics’ playmaking style doesn’t rely on one player’s choice, which results in Derrick White having positive APG statistics.

![](https://nhsjs.com/wp-content/uploads/2025/05/image-30.png) Figure 11. Scatter Plot PPG vs Salary by Basketball Position

![](https://nhsjs.com/wp-content/uploads/2025/05/image-31.png) Figure 12. Scatter Plot MPG vs Salary by Basketball Position

In Figure 10, Derrick White’s results indicate that the Shooting Guard position has a negative impact on salary. However, when analyzing the relationship between PPG (Points Per Game), MPG (Minutes Per Game), and salary across different positions, as shown in Figure 11 and Figure 12, there is no strong correlation between specific positions and these key salary-determining variables. This contrasts with Figure 2, where certain positions had significant differences in height and weight compared to others. Unlike other sports, where positions have fixed roles, basketball allows for greater positional flexibility during games. Therefore, rather than treating position as an independent categorical variable using one-hot encoding, a more advanced approach could be considered. Embedding layers could be used to capture similarities between positions, or Graph-Based Models could be applied to analyze relationships between different positions. These methods could serve as more effective ways to account for positional effects on salary in future research.

![](https://nhsjs.com/wp-content/uploads/2025/05/image-32.png) Figure 13. Average Salary by Age for Each Position

Both Stephen Curry and Derrick White, who are in their 30s, demonstrate that age has had a positive impact on their salaries. Figure 13 illustrates the average salary by age group for each position. While it is difficult to identify a clear pattern, players aged 20–24 consistently have significantly lower salaries across all positions, confirming that rookie players who have just entered the NBA typically earn lower salaries. Among all positions, point guards experienced the fastest salary growth, reaching their career-high average salary around age 25. In contrast, small forwards show a huge salary increase after the age of 32, which appears to be strongly influenced by Stephen Curry’s high salary. This suggests that in the model, age became a key factor due to the contrast between younger and older players, with a notable salary increase around age 25. However, after age 25, there are no consistent salary trends across positions, indicating that salary variations become more position-dependent rather than strictly age-related.

## Ethical Impact Analysis

In this study, demographic variables such as Country were included as potential factors influencing player salaries. However, even if the results indicate that the Country variable is partially correlated with salary, this reflects a complex interaction with multiple variables, making it difficult to establish causation. To address the ethical concerns regarding the inclusion of the Country variable, we conducted an additional experiment. As shown in Table 7, the results demonstrate that removing the Country variable from the dataset did not lead to a significant difference in model performance compared to when it was included. This suggests that Country alone does not have a direct impact on player salaries.

| **Model** | **R2** | **RMSE** | **MAPE** |
| --- | --- | --- | --- |
| **Random Forest with country** | **0.6704** | 7239099.1461 | **0.8009** |
| --- | --- | --- | --- |
| **Random Forest w/o country** | 0.6685 | **7237635.6686** | 0.7923 |

Table 7. Impact of Removing the Country Variable on Salary Predictions

## Discussion

### Lack of Data sets

As this research has only collected players’ statistics from the 2023 ~ 2024 season, players’ performance and salaries would be outdated as the NAB enters a new season. Many contract extensions or signing contracts happen during the off-season, while the data we collected haven’t been updated into the 2024 ~ 2025 season. For example, Stephen Curry, a point guard from the Golden State Warriors, is regarded as the highest-paid player in the 2023 ~ 24 season. Still, recently, Celtics’ power forward Jayson Tatum signed the largest contract ever in the NBA. However, relying on updated stats can also lead to a lack of accuracy since the league’s sponsorships and other factors contributed to the success of the franchises and changes in wages received by the players. Therefore, we seek improvements in collecting updated data and older statistics for more precise and accurate measurements.

In this study, we incorporated variables such as injuries to go beyond traditional performance-based statistics and demographic information, selecting factors that could influence a player’s career longevity and ultimately impact their salary. However, player salaries are not solely determined by individual performance. A team’s financial situation can also play a crucial role, and external factors such as marketing value or external influences may contribute to salary decisions, even for players with lower performance levels. Therefore, future research should consider incorporating a broader range of variables to provide a more comprehensive analysis of salary determinants.

### Number of Fans for each NBA Team

Successful NBA teams, determined through abundant profits, often have large fan bases worldwide. For example, the Golden State Warriors account for a total value of 7.7 billion dollars, recorded as first in the ranking of NBA team values. The Warriors were able to pay Stephen Curry, the highest-paid player in our analysis, which we can interpret as the team’s value can also result in a player’s salary.

### Evaluating WNBA (Women National Basketball Association)

Despite the growing popularity of women’s sports, players in the WNBA often earn substantially less salary than players in the NBA. Adhering to statistics and data in our models will not only help to find the disadvantages associated with gender but also reflect how the disparity in pay in media and sponsorship can contribute to players’ salaries. Additionally, we could find inherent bias associated with how women’s sports are valued and how this can contribute to players’ performance. This would play a significant role in fostering gender equity in sports. Similar to this study, data on female players can be collected to build an integrated dataset that includes both male and female players, allowing for an analysis of how much the gender variable impacts salaries and providing evidence of gender-based bias. Even without explicitly adding the gender variable, we can apply the same model from this study to female players. If no gender bias exists, the predicted salaries for female players—based solely on their performance statistics—should not significantly differ from the actual salaries. However, if there is a large discrepancy between the actual salaries of female players and the model’s predicted values, it would indicate that gender or other external factors are influencing salaries and negatively impacting the model’s accuracy.

## Conclusion

This research used machine learning and deep learning models to identify the relationship between NBA players’ performance statistics and their salaries. Leveraging techniques such as Feature Importance and SHAP plots, the study discovered Point Per Game (PPG), Minute Per Game (MPG), Field Goals Made Per Game (FGM/G), Age, and Country as the top five variables influencing salary prediction. While PPG, MPG, and FGM/G are directly associated with on-court performance, Age and Country reflect subjective factors that raise questions about fairness and bias in salary allocation. After the analysis, injuries considered subjective variables, did not impact the salaries as two latter values. The Random Forest model was the most accurate and effective tool to predict players’ values. It handled non-linear relationships and feature interactions by crucial performance metrics R, RMSE, and MAPE. The model’s interpretability through feature importance of 64 statistics and SHAP plots provided insights into how various factors contribute to salary outcomes.

## References

1. Măiţă, D. N., et al. “Salary cap model-Influence of sports leagues competitiveness national basketball association VS national hockey league in North America.” Proceedings of the International Management Conference. 2022. [https://doi.org/10.24818/IMC/2021/01.18](https://doi.org/10.24818/IMC/2021/01.18) \[ [↩](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/#identifier_1_20916)\]
2. Zhang, Jiahe. “National Basketball Association Salary Prediction: A Data-Driven Linear Regression Analysis.” Highlights in Business, Economics and Management 24 (2024): 1059-1064. [https://doi.org/10.54097/c966f539](https://doi.org/10.54097/c966f539) \[ [↩](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/#identifier_2_20916)\]
3. Park, Juho, et al. “Machine learning prediction of factors affecting Major League Baseball (MLB) game attendance: algorithm comparisons and macroeconomic factor of unemployment.” International Journal of Sports Marketing and Sponsorship 25.2 (2024): 382-395. [https://doi.org/10.1108/IJSMS-06-2023-0129](https://doi.org/10.1108/IJSMS-06-2023-0129) \[ [↩](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/#identifier_3_20916)\]
4. Lautier, Jackson P. “A New Framework to Estimate Return on Investment for Player Salaries in the National Basketball Association.” arXiv preprint arXiv:2309.05783 (2023). [https://doi.org/10.48550/arXiv.2309.05783](https://doi.org/10.48550/arXiv.2309.05783) \[ [↩](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/#identifier_4_20916)\]
5. Xiong, Rao, et al. “Research on the relationship between salary and performance of professional basketball team (nba).” Proceedings of the 8th International Conference on E-business, Management and Economics. 2017. [https://doi.org/10.1145/3157754.3157765](https://doi.org/10.1145/3157754.3157765) \[ [↩](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/#identifier_5_20916)\]
6. Wu, William, et al. “Classification of NBA salaries through player statistics.” Sports Analytics Group at Berkeley, https://sportsanalytics. berkeley. edu/projects/nba-salaries-stats. pdf \[19.09. 2020\] (2018). [https://sportsanalytics.berkeley.edu/projects/nba-salaries-stats.pdf](https://sportsanalytics.berkeley.edu/projects/nba-salaries-stats.pdf) \[ [↩](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/#identifier_6_20916)\]
7. Özbalta, Emirhan, Mücahit Yavuz, and Tolga Kaya. “National Basketball Association Player Salary Prediction Using Supervised Machine Learning Methods.” Intelligent and Fuzzy Techniques for Emerging Conditions and Digital Transformation: Proceedings of the INFUS 2021 Conference, held August 24-26, 2021. Volume 2. Springer International Publishing, 2022. [https://doi.org/10.1007/978-3-030-85577-2](https://doi.org/10.1007/978-3-030-85577-2) \[ [↩](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/#identifier_7_20916)\]

+Show all 7 references

#### [RELATED ARTICLES](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/\#) [MORE FROM AUTHOR](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/\#)

[![](https://nhsjs.com/wp-content/uploads/2026/10/Riverside-Study-Overlooking-Historic-City-218x150.png)](https://nhsjs.com/2026/economic-barriers-to-family-formation-and-demographic-trends-in-smolensk-oblast-a-pilot-survey-of-high-school-students/ "Economic Barriers to Family Formation and Demographic Trends in Smolensk Oblast: A Pilot Survey of High-School Students")

### [Economic Barriers to Family Formation and Demographic Trends in Smolensk Oblast: A Pilot Survey of High-School Students](https://nhsjs.com/2026/economic-barriers-to-family-formation-and-demographic-trends-in-smolensk-oblast-a-pilot-survey-of-high-school-students/ "Economic Barriers to Family Formation and Demographic Trends in Smolensk Oblast: A Pilot Survey of High-School Students")

[![](https://nhsjs.com/wp-content/uploads/2026/10/Precision-Farming-Field-Inspection-218x150.png)](https://nhsjs.com/2026/an-integrated-machine-learning-system-for-crop-stress-diagnosis-combining-convolutional-neural-networks-thermal-stress-mapping-and-hydrological-forecasting/ "An Integrated Machine Learning System for Crop Stress Diagnosis Combining Convolutional Neural Networks, Thermal Stress Mapping, and Hydrological Forecasting")

### [An Integrated Machine Learning System for Crop Stress Diagnosis Combining Convolutional Neural Networks, Thermal Stress Mapping, and Hydrological Forecasting](https://nhsjs.com/2026/an-integrated-machine-learning-system-for-crop-stress-diagnosis-combining-convolutional-neural-networks-thermal-stress-mapping-and-hydrological-forecasting/ "An Integrated Machine Learning System for Crop Stress Diagnosis Combining Convolutional Neural Networks, Thermal Stress Mapping, and Hydrological Forecasting")

[![](https://nhsjs.com/wp-content/uploads/2026/10/Exploring-a-Sustainable-Goods-Market-218x150.png)](https://nhsjs.com/2026/awareness-trust-and-the-value-action-gap-in-sustainable-consumption-a-comparison-of-purchase-frequency-groups-among-urban-indian-consumers/ "Awareness, Trust, and the Value-Action Gap in Sustainable Consumption: A Comparison of Purchase-Frequency Groups Among Urban Indian Consumers")

### [Awareness, Trust, and the Value-Action Gap in Sustainable Consumption: A Comparison of Purchase-Frequency Groups Among Urban Indian Consumers](https://nhsjs.com/2026/awareness-trust-and-the-value-action-gap-in-sustainable-consumption-a-comparison-of-purchase-frequency-groups-among-urban-indian-consumers/ "Awareness, Trust, and the Value-Action Gap in Sustainable Consumption: A Comparison of Purchase-Frequency Groups Among Urban Indian Consumers")

[prev-page](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/#)[next-page](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/#)

### LEAVE A REPLY [Cancel reply](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/\#respond)

Please enter your comment!

Please enter your name here

You have entered an incorrect email address!

Please enter your email address here

Website URL

Δ

Manage Consent

To provide the best experiences, we use technologies like cookies to store and/or access device information. Consenting to these technologies will allow us to process data such as browsing behavior or unique IDs on this site. Not consenting or withdrawing consent, may adversely affect certain features and functions.

FunctionalFunctional
Always active

The technical storage or access is strictly necessary for the legitimate purpose of enabling the use of a specific service explicitly requested by the subscriber or user, or for the sole purpose of carrying out the transmission of a communication over an electronic communications network.

PreferencesPreferences

The technical storage or access is necessary for the legitimate purpose of storing preferences that are not requested by the subscriber or user.

StatisticsStatistics

The technical storage or access that is used exclusively for statistical purposes.The technical storage or access that is used exclusively for anonymous statistical purposes. Without a subpoena, voluntary compliance on the part of your Internet Service Provider, or additional records from a third party, information stored or retrieved for this purpose alone cannot usually be used to identify you.

MarketingMarketing

The technical storage or access is required to create user profiles to send advertising, or to track the user on a website or across several websites for similar marketing purposes.

- [Manage options](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/#)
- [Manage services](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/#)
- [Manage {vendor\_count} vendors](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/#)
- [Read more about these purposes](https://cookiedatabase.org/tcf/purposes/)

AcceptDenyView preferencesSave preferences [View preferences](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/#)

- [{title}](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/#)
- [{title}](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/#)
- [{title}](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/#)

Manage Consent

To provide the best experiences, we use technologies like cookies to store and/or access device information. Consenting to these technologies will allow us to process data such as browsing behavior or unique IDs on this site. Not consenting or withdrawing consent, may adversely affect certain features and functions.

FunctionalFunctional
Always active

The technical storage or access is strictly necessary for the legitimate purpose of enabling the use of a specific service explicitly requested by the subscriber or user, or for the sole purpose of carrying out the transmission of a communication over an electronic communications network.

PreferencesPreferences

The technical storage or access is necessary for the legitimate purpose of storing preferences that are not requested by the subscriber or user.

StatisticsStatistics

The technical storage or access that is used exclusively for statistical purposes.The technical storage or access that is used exclusively for anonymous statistical purposes. Without a subpoena, voluntary compliance on the part of your Internet Service Provider, or additional records from a third party, information stored or retrieved for this purpose alone cannot usually be used to identify you.

MarketingMarketing

The technical storage or access is required to create user profiles to send advertising, or to track the user on a website or across several websites for similar marketing purposes.

- [Manage options](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/#)
- [Manage services](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/#)
- [Manage {vendor\_count} vendors](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/#)
- [Read more about these purposes](https://cookiedatabase.org/tcf/purposes/)

AcceptDenyView preferencesSave preferences [View preferences](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/#)

- [{title}](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/#)
- [{title}](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/#)
- [{title}](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/#)

Manage consentManage consent

CONTENTS

[Back](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/#)

Sign in

Welcome! Log into your account

your username

your password

[Forgot your password? Get help](https://nhsjs.com/2025/computational-analysis-of-nba-players-with-machine-and-deep-learning/#)

Create an account

Create an account

Welcome! Register for an account

your email

your username

A password will be e-mailed to you.

Password recovery

Recover your password

your email

A password will be e-mailed to you.