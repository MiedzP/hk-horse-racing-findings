# Hong Kong horse racing: can public data beat the market? No.

**Null result:** no variable, model or betting rule beat the market's final win odds on data it wasn't tuned on. Betting lost money or showed no profit distinguishable from zero.

## One test you can rerun
Walk-forward over six out-of-sample seasons (1999/00 to 2004/05, 57,906 runners), each predicted from earlier seasons only. Public CC0 data.

| Model | Log loss | vs market (95% race bootstrap) |
|---|---|---|
| Market odds, takeout removed | 0.23595 | reference |
| Fundamentals only | 0.26459 | +0.0286 [+0.0269, +0.0305], clearly worse |
| Fundamentals + market blend | 0.23573 | -0.0002 [-0.0005, +0.0001], no significant gain |

(Lower log loss is better.) Blend betting at quarter Kelly: ROI -5% [-24%, +13%]. A market-only Kelly run shows +16% on 188 bets in 18 races, interval -37% to +66%: noise, not an edge. Details in [code/results/REPORT.md](code/results/REPORT.md).

```
cd code
pip install -r requirements.txt
# put races.csv and runs.csv from Kaggle gdaley/hkracing in data/raw_hkracing/
python walkforward_backtest.py
```

## What the code covers, and what it doesn't
| Item | Status |
|---|---|
| `code/walkforward_backtest.py` | Produces the table above |
| `code/longshot_check.py` | Favourite-longshot calibration check, see [MARKET_DATASETS.md](code/results/MARKET_DATASETS.md) |
| `code/hk_race_model.ipynb` | Race-softmax neural network. Committed without outputs; no results here rest on it |
| The wider test table in [FINDINGS.md](FINDINGS.md) | Code for those tests is **not included**. Treat them as a reported log |

## Notes
- See [FINDINGS.md](FINDINGS.md) for every test and the limits of the study. Its datasets overlap in dates (2015-17 and 2016-18 fall inside 2013-2020), so per-dataset race counts should not be added up.
- The raw race datasets are not included. They are third-party files under their own licences.
- Several test windows were reused after first use, so later results are less clean. See the limits section.

## What was and wasn't significant (full study, see FINDINGS.md)
- **Nothing held up as a betting edge.** No variable, model, or rule beat the market's final odds on a test window that held up.
- **Some tests were significant, but in the wrong direction or not reproducible.** The draw-bias test on 2013–2020 and tongue-tie changes were significantly worse than the market. The draw result that looked positive on 1997–2005 failed on the 2016–18 confirmation. The one significant gain, in the 2016 walk-forward year, is one year of six and uses a window that was reused.
- **Betting directly lost money.** Backing the favourite lost 10–23% per unit, and every rule tested, including the Kelly-based ones, lost money on untouched windows.
- **Best reading:** the market was the strongest predictor available. Not betting was the only choice the data supported.
