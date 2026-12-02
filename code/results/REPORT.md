# HK win market: walk-forward test of model vs. odds

**Data:** Kaggle `gdaley/hkracing` (CC0), 6,348 races, 79,445 runners, 1997-2005. Final win odds and win dividends for every runner.
**Test window:** six out-of-sample HK seasons, 1999/00 to 2004/05 (57,906 runners). Each season is predicted by a model fitted only on earlier seasons.
**Script:** `walkforward_backtest.py`. Numbers come from `summary.json`.

## Bottom line

The market is hard to beat. The model adds nothing measurable on top of the odds, and the fundamentals-only model is clearly worse.

| Model | Log loss (pooled) | Brier (pooled) | vs market, log loss (95% CI) |
|---|---|---|---|
| Market (odds, takeout removed) | 0.23595 | 0.06608 | reference |
| Fundamentals only | 0.26459 | 0.07119 | +0.0286 [+0.0269, +0.0305]. Clearly worse |
| Blend: fundamentals + market | 0.23573 | 0.06608 | -0.0002 [-0.0005, +0.0001]. No significant gain |

The blend's log-loss gain is 0.0002 nats per runner. Its confidence interval includes zero, so the result is no evidence of edge. The Brier score is unchanged.

Reliability plot: `reliability.png` (this folder).

## Betting simulation

Quarter-Kelly staking, capped at 5% of bankroll per horse and 10% per race. Bets settle at the actual HK win dividend, so the takeout is included. Confidence intervals resample races (2,000 draws).

| Strategy | Bets | ROI (95% CI) |
|---|---|---|
| Market, Kelly | 188 | +0.16 [-0.37, +0.66] |
| Fundamentals, Kelly | 30,902 | bankroll went to 0.000 |
| Blend, Kelly | 1,745 | -0.05 [-0.24, +0.13] |
| Blend, flat 1 unit | 1,745 | -0.03 [-0.20, +0.15] |

- The market "edge" bets are noise. A market-only model has no real edge, so any positive-edge bets it selects reflect estimation error. Those 188 bets show how wide the intervals are.
- The fundamentals model triggers 30,902 false edges and goes broke. Its probabilities are miscalibrated, which the reliability plot shows.
- Every interval includes zero. None of these strategies shows profit that holds up.

## Why "bet every runner" loses more than the takeout

Betting one unit on every runner returns -23.5% flat. The HK takeout would predict about -17.5%. The shortfall comes from longshots:

| Final odds | Runners | Win rate | Implied prob | Win rate / implied | Flat ROI |
|---|---|---|---|---|---|
| 1-3 | 2,498 | 35.9% | 35.2% | 1.02 | -16% |
| 3-6 | 7,841 | 19.7% | 18.5% | 1.06 | -14% |
| 6-12 | 14,730 | 8.9% | 9.4% | 0.95 | -22% |
| 12-25 | 12,391 | 4.9% | 4.8% | 1.02 | -14% |
| 25-50 | 8,751 | 2.3% | 2.4% | 0.95 | -24% |
| 50-100 | 11,695 | 0.7% | 1.0% | 0.69 | -43% |

The market is roughly calibrated in the middle of the odds range. Horses at 50/1 and longer win about 30% less often than their odds imply, which is a favourite-longshot bias.

**Caveat on the longshot bucket:** 9.4% of runners carry odds of exactly 99, which looks like a cap in the source data. True odds for those horses may be longer, which would change the implied probability. Treat the 0.69 ratio as an upper bound on the bias until the data is checked against the HKJC's uncapped odds.

## Checks that passed

- Winner dividend divided by final win odds has a median of 1.008. Dividends are consistent with the odds.
- All features are point-in-time. Horse, jockey and trainer win rates use only earlier race dates, with same-day results excluded.
- Seasons are split chronologically (Sep-Jul). No test season is used in training.

## Limits

- **Final odds, not pre-off odds.** Real bets are placed as odds move, and large bets shorten the price in HK's pool system. The ROI figures are optimistic.
- **Pointwise logit.** The models are logistic regressions renormalised within each race. This approximates a conditional logit and is not one.
- **Feature set.** The features are basic: rating, draw, weight, age, distance, class, and smoothed prior win rates. The notebook alongside it (`../hk_race_model.ipynb`) uses a richer set and a different dataset schema. It has not been run against this data.
- **Dataset age.** The data ends in 2005. Results may not generalise to modern HK racing.

## Next steps

1. Get pre-off or morning odds, or confirm the source of the 99 cap.
2. Add a conditional-logit fit and a proper Benter log-linear blend with fitted weights.
3. Extend the walk-forward to more recent data if a source is available.
