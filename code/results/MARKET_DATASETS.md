# Hong Kong racing market datasets: comparison

The current backtest uses `gdaley/hkracing` (1997–2005). Its win odds are capped at 99. To test the longshot effect without that cap, other sources were compared.

| Dataset | Period | Runners | Odds | Max odds | Share at ≥99 | Licence |
|---|---|---|---|---|---|---|
| gdaley/hkracing (current) | 1997–2005 | 79,445 | final | 99 | 9.4% | CC0 |
| jeffreymuller/hong-kong-horse-races-from-2013-to-2020 | 2013–2020 | 78,573 | final (unconfirmed) | 693 | 11.0% | CC-BY-SA-4.0 |
| bogdandoicin/horse-racing-results-2017-2020 | 2017–2020 | 27,008 | final | 693 | 10.8% | Apache-2.0 |
| lantanacamara/hong-kong-horse-racing | 2014–2017 | 29,598 | final | 99 | 11.4% | unknown |
| roboticx/recent-hk-horse-racing-win-odds-250-hkjc-races | Apr–Jul 2026 | 3,125 | final | 440 | 8.2% | Apache-2.0 |

No source has pre-off or timestamped odds.

## Longshot check on uncapped odds (jeffreymuller, 2013–2020)

Win rate divided by normalised implied probability:

| Odds | Runners | Ratio |
|---|---|---|
| 1–3 | 3,660 | 1.04 |
| 3–6 | 10,838 | 1.04 |
| 6–12 | 19,463 | 0.98 |
| 12–25 | 16,429 | 0.95 |
| 25–50 | 11,855 | 0.94 |
| 50–100 | 10,533 | 0.82 |
| 100+ | 5,791 | 0.49 |

Longshots at 100/1 and longer win about half as often as their odds imply. The 99-capped dataset understated this, because all longshots at 99 or more fall into one bucket.

Caveat: 3.5% of jeffreymuller's odds are exactly 99.0. That spike is suspicious and may be a placeholder. The 99 spike should be checked against the source before the bias figure is quoted.

## Reproduce

`longshot_check.py` runs the check on any file with one row per runner. The raw downloads are in `data/candidates/` and are not committed, because `data/` is git-ignored.
