"""Walk-forward test of HK win-market efficiency: market vs. fundamentals vs. market+fundamentals blend.

Data: Kaggle gdaley/hkracing (CC0), extracted to data/raw_hkracing (races.csv, runs.csv), 1997-2005.

Protocol
- A HK racing season runs Sep-Jul. Season key = the calendar year the season starts
  (Jun-Aug races belong to the previous key).
- For each test season s in TEST_SEASONS: fit on every season < s, predict season s, then move on.
  No model sees a race from its own test season or later.
- Features use only earlier race dates (smoothed prior win rates, shifted by one date).

Models (each gives a probability per runner, normalised to sum to 1 within the race)
- market       : win odds converted to implied probability, normalised (removes the takeout).
- fundamentals : logistic regression on form/draw/weight/rating features, no market input.
- blend        : logistic regression on fundamentals + log(market prob). Benter-style log-space blend.

Caveat: a pointwise logistic regression, renormalised within each race, approximates a true
conditional logit. Fine for this comparison; it is not a conditional logit.

Betting: fractional Kelly on the win pool at the final odds, settled at the actual win dividend
(which already contains the takeout). Bootstrap CIs resample races.
"""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.calibration import calibration_curve  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import brier_score_loss, log_loss  # noqa: E402
from sklearn.pipeline import make_pipeline  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw_hkracing"
OUT = ROOT / "results"
OUT.mkdir(exist_ok=True)

TEST_SEASONS = list(range(1999, 2005))  # 1999/00 .. 2004/05 (2004/05 runs to Aug 2005)
KELLY_FRAC = 0.25  # quarter Kelly
MAX_STAKE = 0.05   # max 5% of bankroll on one horse
MAX_RACE_EXPOSURE = 0.10  # max 10% of bankroll across one race
N_BOOT = 2000
SEED = 7
rng = np.random.default_rng(SEED)

FUND = ["rating_dev", "wt_dev", "draw", "horse_age", "distance", "race_class",
        "horse_id_wr", "horse_id_runs", "jockey_id_wr", "trainer_id_wr"]
MODELS = {"market": "p_market", "fundamentals": "p_fund", "blend": "p_blend"}


def prior_rate(df, key, prior_n=20, prior_p=0.08):
    """Smoothed win rate and run count from earlier DATES only (same-day results excluded)."""
    agg = df.groupby([key, "date"]).agg(w=("won", "sum"), n=("won", "size")).reset_index()
    agg = agg.sort_values([key, "date"])
    grp = agg.groupby(key)
    agg["cw"] = grp["w"].cumsum() - agg["w"]
    agg["cn"] = grp["n"].cumsum() - agg["n"]
    agg[f"{key}_wr"] = (agg["cw"] + prior_p * prior_n) / (agg["cn"] + prior_n)
    agg[f"{key}_runs"] = agg["cn"]
    out = df[[key, "date"]].merge(agg[[key, "date", f"{key}_wr", f"{key}_runs"]],
                                  on=[key, "date"], how="left")
    return out[[f"{key}_wr", f"{key}_runs"]]


def load():
    races = pd.read_csv(RAW / "races.csv", parse_dates=["date"])
    runs = pd.read_csv(RAW / "runs.csv")
    keep = ["race_id", "date", "distance", "race_class",
            "win_combination1", "win_combination2", "win_dividend1", "win_dividend2"]
    df = runs.merge(races[keep], on="race_id", how="left")
    df = df[df.win_odds > 1.0].copy()  # drop rows with no usable price
    df["season"] = np.where(df.date.dt.month >= 9, df.date.dt.year, df.date.dt.year - 1)
    df = df.sort_values(["date", "race_id", "horse_no"]).reset_index(drop=True)

    inv = 1.0 / df.win_odds
    df["mkt"] = inv / inv.groupby(df.race_id).transform("sum")
    df["lmkt"] = np.log(df.mkt)
    g = df.groupby("race_id")
    df["rating_dev"] = df.horse_rating - g.horse_rating.transform("mean")
    df["wt_dev"] = df.actual_weight - g.actual_weight.transform("mean")

    for key in ["horse_id", "jockey_id", "trainer_id"]:
        r = prior_rate(df, key)
        for c in r.columns:
            df[c] = r[c].values

    df["payout"] = np.where(
        df.won == 1,
        np.where(df.horse_no == df.win_combination1, df.win_dividend1,
                 np.where(df.horse_no == df.win_combination2, df.win_dividend2, 0.0)) / 10.0,
        0.0,
    )  # HK dividends are quoted per $10, so this is the return per $1 staked
    return df


def fit_predict(train, test, cols):
    m = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=2000))
    m.fit(train[cols], train["won"])
    s = pd.Series(m.predict_proba(test[cols])[:, 1], index=test.index)
    return s / s.groupby(test["race_id"]).transform("sum")


def walk_forward(df):
    parts = []
    for s in TEST_SEASONS:
        tr = df[df.season < s]
        te = df[df.season == s].copy()
        if te.empty or tr.empty:
            continue
        te["p_market"] = te["mkt"]
        te["p_fund"] = fit_predict(tr, te, FUND)
        te["p_blend"] = fit_predict(tr, te, FUND + ["lmkt"])
        parts.append(te)
        print(f"season {s}/{str(s + 1)[-2:]}: train {len(tr):,} runners, test {len(te):,}")
    return pd.concat(parts)


def metrics(P):
    rows = []
    for label, grp in [("all", P)] + [(int(s), g) for s, g in P.groupby("season")]:
        for name, col in MODELS.items():
            rows.append(dict(season=label, model=name, runners=len(grp),
                             logloss=log_loss(grp["won"], grp[col].clip(1e-6, 1 - 1e-6)),
                             brier=brier_score_loss(grp["won"], grp[col])))
    return pd.DataFrame(rows)


def reliability_plot(P):
    fig, ax = plt.subplots(figsize=(6, 6))
    ax.plot([0, 0.4], [0, 0.4], "k--", label="perfect")
    for name, col in MODELS.items():
        frac, mean = calibration_curve(P["won"], P[col], n_bins=10, strategy="quantile")
        ax.plot(mean, frac, marker="o", label=name)
    ax.set_xlabel("predicted win probability")
    ax.set_ylabel("observed win frequency")
    ax.set_title("Reliability, pooled test seasons (1999/00-2004/05)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUT / "reliability.png", dpi=120)
    plt.close(fig)


def kelly_bets(P, col):
    """Quarter-Kelly staking. Edge = p*odds - 1. Stakes settle at actual dividends."""
    B = P[["race_id", "date", "horse_no", "won", "win_odds", "payout", col]].rename(columns={col: "p"})
    B["kelly"] = ((B["p"] * B["win_odds"] - 1) / (B["win_odds"] - 1)).clip(lower=0)
    B["edge"] = B["p"] * B["win_odds"] - 1
    bankroll, path, race_stake, race_profit, bets = 1.0, [], [], [], []
    for rid, g in B[B.kelly > 0].groupby("race_id", sort=False):
        b0 = bankroll
        stakes = np.minimum(KELLY_FRAC * g["kelly"].values, MAX_STAKE) * b0
        if stakes.sum() > MAX_RACE_EXPOSURE * b0:
            stakes *= MAX_RACE_EXPOSURE * b0 / stakes.sum()
        profit = float((stakes * g["payout"].values).sum() - stakes.sum())
        bankroll = b0 + profit
        path.append(bankroll)
        race_stake.append(float(stakes.sum()))
        race_profit.append(profit)
        bets.append(g.assign(stake=stakes, profit=stakes * (g["payout"].values - 1)))
    bets_df = pd.concat(bets) if bets else pd.DataFrame()
    return dict(bankroll_final=bankroll, path=np.array(path), stake=np.array(race_stake),
                profit=np.array(race_profit), bets=bets_df)


def flat_bets(P, col):
    """One unit on every horse with positive edge (the same bet rule, flat staking)."""
    B = P.assign(edge=P[col] * P["win_odds"] - 1)
    B = B[B.edge > 0]
    per_race = B.groupby("race_id").apply(lambda g: pd.Series({
        "stake": len(g), "profit": float((g["payout"] - 1).sum())}), include_groups=False)
    return per_race["stake"].values.astype(float), per_race["profit"].values.astype(float), len(B)


def bootstrap_roi(stake, profit, n=N_BOOT):
    if len(stake) == 0 or stake.sum() == 0:
        return dict(roi=np.nan, lo=np.nan, hi=np.nan)
    R = len(stake)
    idx = rng.integers(0, R, size=(n, R))
    rois = profit[idx].sum(axis=1) / stake[idx].sum(axis=1)
    return dict(roi=float(profit.sum() / stake.sum()),
                lo=float(np.percentile(rois, 2.5)), hi=float(np.percentile(rois, 97.5)))


def paired_diff_ci(P, col_a, col_b, metric):
    """Race-level paired bootstrap of (B - A) loss. Negative means B is better than A."""
    y = P["won"].values
    pa, pb = P[col_a].values, P[col_b].values
    if metric == "logloss":
        def loss(p):
            p = np.clip(p, 1e-6, 1 - 1e-6)
            return -(y * np.log(p) + (1 - y) * np.log(1 - p))
    else:
        def loss(p):
            return (p - y) ** 2
    d = loss(pb) - loss(pa)
    _, inv = np.unique(P["race_id"].values, return_inverse=True)
    sums, cnt = np.bincount(inv, weights=d), np.bincount(inv).astype(float)
    R = len(sums)
    idx = rng.integers(0, R, size=(N_BOOT, R))
    boots = sums[idx].sum(1) / cnt[idx].sum(1)
    return dict(diff=float(sums.sum() / cnt.sum()),
                lo=float(np.percentile(boots, 2.5)), hi=float(np.percentile(boots, 97.5)))


def max_drawdown(path):
    if len(path) == 0:
        return np.nan
    peak = np.maximum.accumulate(np.concatenate([[1.0], path]))
    return float(np.min(np.concatenate([[1.0], path]) / peak - 1))


def main():
    df = load()
    print(f"runners with usable odds: {len(df):,}; races: {df.race_id.nunique():,}")
    # Sanity: dividend per $1 should track final win odds for winners.
    w = df[df.won == 1]
    ratio = (w["payout"] / w["win_odds"]).replace([np.inf], np.nan).dropna()
    print(f"winner payout / win_odds: median {ratio.median():.3f} (1.0 = dividend matches final odds)")

    P = walk_forward(df)
    P.to_csv(OUT / "test_predictions.csv", index=False)

    m = metrics(P)
    m.to_csv(OUT / "season_metrics.csv", index=False)
    pooled = m[m.season == "all"].set_index("model")
    print("\nPooled out-of-sample (lower is better):")
    print(pooled[["runners", "logloss", "brier"]].round(5).to_string())

    reliability_plot(P)

    summary = {"pooled_metrics": pooled.reset_index().to_dict(orient="records"), "betting": {},
               "paired_vs_market": {}}
    print("\nPaired difference vs market (negative = better than market), 95% race bootstrap:")
    for name in ["fundamentals", "blend"]:
        for metric in ["logloss", "brier"]:
            r = paired_diff_ci(P, "p_market", MODELS[name], metric)
            summary["paired_vs_market"][f"{name}_{metric}"] = r
            print(f"  {name:13s} {metric:8s} {r['diff']:+.5f} [{r['lo']:+.5f}, {r['hi']:+.5f}]")
    # Baseline: bet every runner at one unit. Expected ROI is roughly minus the takeout.
    all_roi = float(P["payout"].sub(1).sum() / len(P))
    summary["bet_every_runner_flat_roi"] = all_roi
    print(f"  bet every runner flat: ROI {all_roi:+.3f} (takeout benchmark, expected near -0.175)")
    print("\nBetting, 95% bootstrap CI over races (ROI = profit / stake):")
    for name, col in MODELS.items():
        k = kelly_bets(P, col)
        fs, fp, nbets = flat_bets(P, col)
        kci = bootstrap_roi(k["stake"], k["profit"])
        fci = bootstrap_roi(fs, fp)
        summary["betting"][name] = {
            "kelly_quarter": {**kci, "bankroll_final": k["bankroll_final"],
                              "max_drawdown": max_drawdown(k["path"]),
                              "bets": int(len(k["bets"])),
                              "races_bet": int(len(k["stake"]))},
            "flat_unit": {**fci, "bets": int(nbets), "profit_units": float(fp.sum())},
        }
        if len(k["bets"]):
            k["bets"].to_csv(OUT / f"bets_kelly_{name}.csv", index=False)
        print(f"  {name:13s} kelly ROI {kci['roi']:+.3f} [{kci['lo']:+.3f}, {kci['hi']:+.3f}] "
              f"bankroll {k['bankroll_final']:.3f} bets {len(k['bets'])} | "
              f"flat ROI {fci['roi']:+.3f} [{fci['lo']:+.3f}, {fci['hi']:+.3f}] bets {nbets}")

    (OUT / "summary.json").write_text(json.dumps(summary, indent=2, default=float), encoding="utf-8")
    print(f"\nWrote results to {OUT}")


if __name__ == "__main__":
    main()
