"""Longshot calibration check: win rate divided by market-implied probability, by odds bucket.

Works on any source with one row per runner: final win odds, a won flag and a race id.
Usage: python longshot_check.py <performances.csv> <odds_col> <won_col> <race_col>
Example (jeffreymuller dataset, uncapped odds):
    python longshot_check.py data/candidates/jeffreymuller_*/x/performances.csv win_odds won race_id

Implied probability is 1/odds, normalised to sum to one within each race (removes the takeout).
Rows with odds <= 1 are dropped. Odds exactly at 99 are flagged, because the gdaley dataset caps at 99.
"""
import sys

import numpy as np
import pandas as pd


def main(path, odds_col, won_col, race_col):
    d = pd.read_csv(path)
    d = d.dropna(subset=[odds_col, won_col, race_col])
    d = d[d[odds_col] > 1].copy()
    inv = 1.0 / d[odds_col]
    d["mkt"] = inv / inv.groupby(d[race_col]).transform("sum")
    d["bucket"] = pd.cut(d[odds_col], [1, 3, 6, 12, 25, 50, 100, np.inf])
    g = d.groupby("bucket", observed=True).agg(
        runners=(won_col, "size"), win_rate=(won_col, "mean"), implied=("mkt", "mean"))
    g["win_rate_over_implied"] = (g["win_rate"] / g["implied"]).round(3)
    print(g.round(4).to_string())
    spike = (d[odds_col] == 99).mean()
    print(f"\nshare of runners at exactly 99.0: {spike:.3f} (a spike here suggests a placeholder or cap)")


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    main(*sys.argv[1:])
