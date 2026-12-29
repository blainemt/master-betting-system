[Sitemap](https://medium.com/sitemap/sitemap.xml)

[Open in app](https://play.google.com/store/apps/details?id=com.medium.reader&referrer=utm_source%3DmobileNavBar&source=---top_nav_layout_nav-------------------------------------------)

Sign up

[Sign in](https://medium.com/m/signin?operation=login&redirect=https%3A%2F%2Fmedium.com%2F%40jriordan1%2Fanalyzing-volatility-and-the-efficiency-of-sportsbooks-725b1e958575&source=post_page---top_nav_layout_nav-----------------------global_nav--------------------)

[Medium Logo](https://medium.com/?source=---top_nav_layout_nav-------------------------------------------)

Get app

[Write](https://medium.com/m/signin?operation=register&redirect=https%3A%2F%2Fmedium.com%2Fnew-story&source=---top_nav_layout_nav-----------------------new_post_topnav--------------------)

[Search](https://medium.com/search?source=---top_nav_layout_nav-------------------------------------------)

Sign up

[Sign in](https://medium.com/m/signin?operation=login&redirect=https%3A%2F%2Fmedium.com%2F%40jriordan1%2Fanalyzing-volatility-and-the-efficiency-of-sportsbooks-725b1e958575&source=post_page---top_nav_layout_nav-----------------------global_nav--------------------)

![Unknown user](https://miro.medium.com/v2/resize:fill:32:32/1*dmbNkD5D-u45r44go_cf0g.png)

# Analyzing Volatility and the Efficiency of Sportsbooks

[![Jonathan Riordan](https://miro.medium.com/v2/resize:fill:32:32/1*OL0vPd3g2av-UxLXbyFdcA@2x.jpeg)](https://medium.com/@jriordan1?source=post_page---byline--725b1e958575-----------------------------------------)

[Jonathan Riordan](https://medium.com/@jriordan1?source=post_page---byline--725b1e958575-----------------------------------------)

Follow

5 min read

·

May 9, 2025

2

[Listen](https://medium.com/m/signin?actionUrl=https%3A%2F%2Fmedium.com%2Fplans%3Fdimension%3Dpost_audio_button%26postId%3D725b1e958575&operation=register&redirect=https%3A%2F%2Fmedium.com%2F%40jriordan1%2Fanalyzing-volatility-and-the-efficiency-of-sportsbooks-725b1e958575&source=---header_actions--725b1e958575---------------------post_audio_button--------------------)

Share

Press enter or click to view image in full size

![](https://miro.medium.com/v2/resize:fit:700/0*jm_88oBs-NMoIS3O.jpg)

Recently, I’ve been building a historical dataset focused on a wide range of bet types across multiple sports. For my first project using this data, I decided to explore sportsbook efficiency, narrowing my focus specifically to NBA prop bets.

I analyzed 807,720 betting lines from 13 different sportsbooks, covering over/under markets in points, rebounds, assists, and three-pointers. After extensive data wrangling, I concentrated on four core metrics to assess efficiency: expected vig, Brier Score, Log Loss, and RMSE. You can find a brief summary of my findings on my [LinkedIn](https://www.linkedin.com/feed/update/urn:li:activity:7324136527188418560/).

In this post, I want to dive deeper into the concept of volatility and how it plays a significant role in assessing sportsbook efficiency. Volatility is a key factor in understanding the accuracy and reliability of sportsbook lines, and analyzing it closely can help uncover potential edges for bettors. By focusing on how a player’s performance fluctuates over time, we can better gauge whether sportsbooks are appropriately pricing these fluctuations into their odds

## Prop Volatility

Press enter or click to view image in full size

![](https://miro.medium.com/v2/resize:fit:700/1*6ylT2uu3ee5SETr1Ws8zYA.jpeg)

When you’re looking at how unpredictable a player’s performance is compared to their projected stats, standard deviation is often the first thing people look at. It measures how far off the actual results tend to be from the expected numbers. But using standard deviation by itself can be misleading, especially when you’re comparing players with very different average stat lines. For example, a star player like Luka Doncic might have a points prop around 30. If he scores 25 or 35, that feels like a big swing. On the other hand, a role player might have a points prop around 10 and only swing by 2 or 3 points. Even though Luka’s standard deviation is higher, it does not necessarily mean he is more volatile relative to his expected performance.

This is where the coefficient of variation, or CV, becomes much more helpful. CV takes the standard deviation and divides it by the average error. That gives you a number that reflects how big the typical miss is compared to what is expected. It makes things fairer when you want to compare volatility across players or across different market types like points, assists, or rebounds. Since those props naturally have different ranges, using CV helps level the playing field.

## Get Jonathan Riordan’s stories in your inbox

Join Medium for free to get updates from this writer.

Subscribe

Subscribe

Remember me for faster sign in

CV is also helpful for identifying edges in betting. If a player has a high CV and sportsbooks are not adjusting their lines accordingly, that could be a sign of mispricing. It might mean the books are not fully accounting for how inconsistent that player’s performance is. Bettors who catch these patterns might find value, especially in markets like alternates or escalator props where volatility can really matter. CV gives you a clearer picture of which players or markets have potential gaps between perception and reality.

## Sportsbook Volatility

Press enter or click to view image in full size

![](https://miro.medium.com/v2/resize:fit:700/1*FbnnWAxbDsYkYFHb7m6uCw.jpeg)

We can get a clearer picture of not just how far off a sportsbook’s projections tend to be, but also how consistently inaccurate or variable they are relative to the average miss. BetMGM’s Assist lines show the highest relative volatility, with a CV of approximately 0.842. This means that even though their average miss is moderate, the variation in those misses is quite large. As a result, their Assist lines are less predictable and could present opportunities for sharp bettors.

Hard Rock Bet and FanDuel also stand out, particularly in the Assists and Rebounds markets. They both have high CVs, which points to a notable inconsistency in how well their projections align with actual player performances. This inconsistency might indicate areas where their models are struggling to keep up with variability in outcomes.

One interesting case is Hard Rock Bet’s Points props. These have one of the lowest CVs in the sample, around 0.801, but also show one of the highest average differences between expected and actual outcomes, more than 5 points on average. This suggests that while their projections are consistently inaccurate, the size of the error does not change much. In other words, they miss often, and by a lot, but in a way that is relatively stable.

Looking at the Rebounds market, sportsbooks like FanDuel, BetRivers, BetMGM, and Bally Bet all have CV values between 0.807 and 0.813. This range indicates more stable lines with less unpredictable variation. That consistency can make the lines more difficult to exploit, but it also provides a dependable baseline for modeling player performance.

Bally Bet appears more than once, both in the Assists and Rebounds categories. In each case, the sportsbook shows relatively high average misses and moderately high CVs. This pattern could reflect a broader looseness in how Bally Bet prices different player prop types.

## Comparing Volatility to Vigorish

Press enter or click to view image in full size

![](https://miro.medium.com/v2/resize:fit:700/1*tjfwYLWS2wsy0zVWORXobg.jpeg)

If there’s no strong correlation between a player’s volatility and the vigorish (vig), it suggests a major inefficiency in how sportsbooks are setting their lines. This likely means sportsbooks are not taking a player’s historical volatility into account when determining odds. In practical terms, players with performances that fluctuate significantly, are not seeing lines that reflect this unpredictability. Instead, sportsbooks seem to focus too much on recent performance or average outcomes, without adjusting for how erratic a player’s performance can be. This creates a systemic flaw, particularly in prop markets, where high-volatility players are often mispriced, giving bettors the chance to place value bets. Meanwhile, low-volatility players may have overly cautious lines, creating opportunities for bettors when conditions shift.

For bettors, this presents clear opportunities. Focusing on high-volatility players whose lines remain relatively static over time could lead to profitable bets, as sportsbooks may be underestimating the extent of their performance swings. Another strategy is to capitalize on public overreaction, especially after volatile players have strong or poor recent performances, as recency bias often impacts line movement. Volatility can also be used as a screening tool to help identify players whose line stability doesn’t align with their historical unpredictability, opening up further betting opportunities.

[![Jonathan Riordan](https://miro.medium.com/v2/resize:fill:48:48/1*OL0vPd3g2av-UxLXbyFdcA@2x.jpeg)](https://medium.com/@jriordan1?source=post_page---post_author_info--725b1e958575-----------------------------------------)

[![Jonathan Riordan](https://miro.medium.com/v2/resize:fill:64:64/1*OL0vPd3g2av-UxLXbyFdcA@2x.jpeg)](https://medium.com/@jriordan1?source=post_page---post_author_info--725b1e958575-----------------------------------------)

Follow

[**Written by Jonathan Riordan**](https://medium.com/@jriordan1?source=post_page---post_author_info--725b1e958575-----------------------------------------)

[21 followers](https://medium.com/@jriordan1/followers?source=post_page---post_author_info--725b1e958575-----------------------------------------)

· [1 following](https://medium.com/@jriordan1/following?source=post_page---post_author_info--725b1e958575-----------------------------------------)

Aspiring data scientist writing articles about the sports analytics world.

Follow

[Help](https://help.medium.com/hc/en-us?source=post_page-----725b1e958575-----------------------------------------)

[Status](https://status.medium.com/?source=post_page-----725b1e958575-----------------------------------------)

[About](https://medium.com/about?autoplay=1&source=post_page-----725b1e958575-----------------------------------------)

[Careers](https://medium.com/jobs-at-medium/work-at-medium-959d1a85284e?source=post_page-----725b1e958575-----------------------------------------)

[Press](mailto:pressinquiries@medium.com)

[Blog](https://blog.medium.com/?source=post_page-----725b1e958575-----------------------------------------)

[Store](https://medium.com/store)

[Privacy](https://policy.medium.com/medium-privacy-policy-f03bf92035c9?source=post_page-----725b1e958575-----------------------------------------)

[Rules](https://policy.medium.com/medium-rules-30e5502c4eb4?source=post_page-----725b1e958575-----------------------------------------)

[Terms](https://policy.medium.com/medium-terms-of-service-9db0094a1e0f?source=post_page-----725b1e958575-----------------------------------------)

[Text to speech](https://speechify.com/medium?source=post_page-----725b1e958575-----------------------------------------)