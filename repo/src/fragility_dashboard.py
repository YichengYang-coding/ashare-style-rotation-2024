# -*- coding: utf-8 -*-
"""
fragility_dashboard.py — 事前(ex-ante)因子脆弱性仪表盘
用法: python fragility_dashboard.py <panel.parquet> <output_dir>

铁律: 所有"信号"只用 AS_OF=2023-12-29 及之前的数据 (多空序列按收益实现日索引,
天然 point-in-time); 2024-01-01 ~ 2024-06-30 仅用于事后检验。

信号 (于 2023-12-29 计算):
  A. 最近 20/60/120 日多空收益
  B. 20日滚动收益在过去1年的分位数 (拥挤/超卖度)
  C. 信号期内最大回撤
  D. 小盘 / 高波 / 低流动性 / 低质量 四个"风险暴露"的相关性
     (截面暴露相关 + 120日多空收益相关) -> 是否是同一笔拥挤交易
  E. 红利/价值/低波 60日趋势是否已转正 (防御转向是否已开始)
  F. 动量 IC 是否恶化 / 反转 IC 是否增强 (rank IC, 近60日 vs 前1年)

事前综合分 (预测 2024 各因子多空方向的强弱):
  score = mean( z(1 - pct_1y(120日收益)),   # 越被压制越可能反抽(unwind)
                z(60日收益),                # 防御趋势延续
                z(IC近60日 - IC前1年) )     # 截面预测力迁移
"""
import sys, os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import stats as sps
from factor_lib import (FACTORS, build_raw_factors, cross_sectional_process,
                        quintile_ls_returns)
from run_analysis import load_panel, eligibility

AS_OF = pd.Timestamp("2023-12-29")
OOS_START, OOS_END = pd.Timestamp("2024-01-01"), pd.Timestamp("2024-06-30")
SIG_START = pd.Timestamp("2022-01-01")
COLORS = plt.get_cmap("tab10").colors
RISK_LEGS = {"small_cap": ("size", -1), "high_vol": ("volatility", -1),
             "low_liquidity": ("liquidity", -1), "low_quality": ("quality", -1)}


def compute_ls_and_ic(panel):
    elig = eligibility(panel, include_st=False)
    sub = panel[elig]
    raw = build_raw_factors(sub)
    fac = cross_sectional_process(raw, neutralize_industry=True)

    nxt = panel[["date", "code", "ret"]].copy()
    nxt["next_ret"] = nxt.groupby("code", sort=False)["ret"].shift(-1)
    susp_next = panel["is_suspended"].astype(bool).groupby(
        panel["code"]).shift(-1).fillna(True).values
    nxt.loc[susp_next, "next_ret"] = np.nan

    ls, _ = quintile_ls_returns(fac, nxt[["date", "code", "next_ret"]])
    all_days = np.sort(panel["date"].unique())
    nxt_map = dict(zip(all_days[:-1], all_days[1:]))
    ls.index = pd.DatetimeIndex([nxt_map.get(d, d) for d in ls.index], name="date")

    # ---- 日频 rank IC (因子值 vs 次日收益, 同样按实现日索引) ----
    m = fac.merge(nxt[["date", "code", "next_ret"]], on=["date", "code"])
    m = m.dropna(subset=["next_ret"])
    gb = m.groupby("date", sort=False)
    m["_rr"] = gb["next_ret"].rank(pct=True)
    ics = {}
    for f in FACTORS:
        m["_rf"] = gb[f].rank(pct=True)
        g2 = m.dropna(subset=["_rf"]).groupby("date", sort=False)
        ics[f] = g2.apply(lambda d: d["_rf"].corr(d["_rr"]))
    ic = pd.DataFrame(ics)
    ic.index = pd.DatetimeIndex([nxt_map.get(d, d) for d in ic.index], name="date")
    return ls.sort_index(), ic.sort_index(), fac


def ex_ante_signals(ls, ic, fac, outdir):
    """全部只用 <= AS_OF 的数据."""
    h = ls.loc[(ls.index >= SIG_START) & (ls.index <= AS_OF)]
    ich = ic.loc[ic.index <= AS_OF]
    rows = {}
    for f in FACTORS:
        s = h[f].dropna()
        r20 = s.rolling(20).sum()
        rows[f] = {
            "ret_20d": s.iloc[-20:].sum(), "ret_60d": s.iloc[-60:].sum(),
            "ret_120d": s.iloc[-120:].sum(),
            "pct_1y_of_20d": sps.percentileofscore(
                r20.iloc[-252:].dropna(), r20.iloc[-1]) / 100,
            "max_dd": (s.cumsum() - s.cumsum().cummax()).min(),
            "ic_60d": ich[f].iloc[-60:].mean(),
            "ic_prior_1y": ich[f].iloc[-312:-60].mean(),
        }
    sig = pd.DataFrame(rows).T
    sig["ic_shift"] = sig["ic_60d"] - sig["ic_prior_1y"]
    sig["trend60_positive"] = sig["ret_60d"] > 0

    def z(x):
        return (x - x.mean()) / x.std()
    # 四分量: 20日分位反转 + 120日拉伸反转 + 60日趋势延续 + IC迁移
    sig["score"] = (z(1 - sig["pct_1y_of_20d"].rank(pct=True))
                    + z(-sig["ret_120d"]) + z(sig["ret_60d"])
                    + z(sig["ic_shift"])) / 4
    sig["ex_ante_rank"] = sig["score"].rank(ascending=False).astype(int)

    # ---- D. 风险腿相关性 ----
    cs = fac[fac["date"] == fac.loc[fac["date"] <= AS_OF, "date"].max()].copy()
    expo = pd.DataFrame({k: cs[fname] * sgn for k, (fname, sgn) in RISK_LEGS.items()})
    corr_expo = expo.corr()
    rets = pd.DataFrame({k: h[fname] * sgn for k, (fname, sgn) in RISK_LEGS.items()})
    corr_ret = rets.iloc[-120:].corr()
    corr_expo.round(3).to_csv(f"{outdir}/corr_risk_exposures_asof.csv")
    corr_ret.round(3).to_csv(f"{outdir}/corr_risk_ls120d_asof.csv")

    flags = {
        "dividend_60d_trend_positive": bool(sig.loc["dividend", "trend60_positive"]),
        "value_60d_trend_positive": bool(sig.loc["value", "trend60_positive"]),
        "lowvol_60d_trend_positive": bool(sig.loc["volatility", "trend60_positive"]),
        "momentum_ic_deteriorated": bool(sig.loc["momentum", "ic_shift"] < 0),
        "reversal_ic_strengthened": bool(sig.loc["reversal", "ic_shift"] > 0),
        "risk_legs_avg_expo_corr": float(
            corr_expo.values[np.triu_indices(4, 1)].mean()),
        "risk_legs_avg_ret_corr": float(
            corr_ret.values[np.triu_indices(4, 1)].mean()),
    }
    sig.round(4).to_csv(f"{outdir}/fragility_signals_asof_20231229.csv")
    pd.Series(flags).to_csv(f"{outdir}/fragility_flags_asof_20231229.csv")
    return sig, corr_expo, corr_ret, flags, ich


def plot_dashboard(sig, corr_expo, ich, outdir):
    fig, axes = plt.subplots(2, 3, figsize=(16, 9))
    x = np.arange(len(FACTORS))

    ax = axes[0, 0]
    for i, (c, lb) in enumerate([("ret_20d", "20d"), ("ret_60d", "60d"),
                                 ("ret_120d", "120d")]):
        ax.bar(x + (i - 1) * .26, sig[c] * 100, .26, label=lb)
    ax.set_xticks(x, FACTORS, rotation=45, fontsize=8)
    ax.axhline(0, color="k", lw=.6); ax.legend(fontsize=8)
    ax.set_title("Recent L-S returns as of 2023-12-29 (%)")

    ax = axes[0, 1]
    ax.bar(x, sig["pct_1y_of_20d"] * 100, color=COLORS[1])
    ax.axhline(90, color="r", ls="--", lw=.8); ax.axhline(10, color="r", ls="--", lw=.8)
    ax.set_xticks(x, FACTORS, rotation=45, fontsize=8)
    ax.set_title("1y percentile of latest 20d L-S return")

    ax = axes[0, 2]
    ax.bar(x, sig["max_dd"] * 100, color=COLORS[3])
    ax.set_xticks(x, FACTORS, rotation=45, fontsize=8)
    ax.set_title("Max drawdown over signal window (%)")

    ax = axes[1, 0]
    im = ax.imshow(corr_expo.values, cmap="RdYlGn_r", vmin=-1, vmax=1)
    ax.set_xticks(range(4), corr_expo.columns, rotation=45, fontsize=8)
    ax.set_yticks(range(4), corr_expo.columns, fontsize=8)
    for i in range(4):
        for j in range(4):
            ax.text(j, i, f"{corr_expo.values[i, j]:.2f}", ha="center",
                    va="center", fontsize=8)
    fig.colorbar(im, ax=ax, fraction=.046)
    ax.set_title("Risk-leg exposure correlations (as-of cross-section)")

    ax = axes[1, 1]
    for f, c in [("momentum", COLORS[3]), ("reversal", COLORS[4])]:
        ax.plot(ich.index, ich[f].rolling(60).mean(), label=f"{f} IC(60d)", color=c)
    ax.axhline(0, color="k", lw=.6); ax.legend(fontsize=8)
    ax.set_title("Rolling 60d rank IC (through 2023-12-29)")

    ax = axes[1, 2]
    order = sig.sort_values("score", ascending=False)
    ax.barh(range(len(order)), order["score"],
            color=[COLORS[FACTORS.index(f) % 10] for f in order.index])
    ax.set_yticks(range(len(order)), order.index, fontsize=9)
    ax.invert_yaxis(); ax.axvline(0, color="k", lw=.6)
    ax.set_title("Ex-ante fragility/opportunity score")
    fig.suptitle("Factor Fragility Dashboard — signals use data ≤ 2023-12-29 only",
                 fontsize=13)
    fig.tight_layout()
    fig.savefig(f"{outdir}/fragility_dashboard.png", dpi=130); plt.close(fig)


def oos_evaluation(ls, sig, outdir):
    oos = ls.loc[(ls.index >= OOS_START) & (ls.index <= OOS_END)]
    fig, axes = plt.subplots(1, 2, figsize=(14, 5.5))
    ax = axes[0]
    for i, f in enumerate(FACTORS):
        ax.plot(oos.index, oos[f].fillna(0).cumsum() * 100, label=f,
                color=COLORS[i % 10], lw=1.5)
    ax.axhline(0, color="k", lw=.5); ax.legend(ncol=2, fontsize=8)
    ax.set_title("OOS: cumulative factor L-S returns, 2024H1 (%)")

    realized = oos.sum() * 100
    cmp = pd.DataFrame({"ex_ante_score": sig["score"],
                        "ex_ante_rank": sig["ex_ante_rank"],
                        "realized_2024H1_%": realized.round(2)})
    cmp["realized_rank"] = cmp["realized_2024H1_%"].rank(ascending=False).astype(int)
    rho, pv = sps.spearmanr(cmp["ex_ante_score"], cmp["realized_2024H1_%"])
    cmp.round(3).to_csv(f"{outdir}/ex_ante_vs_realized.csv")

    ax = axes[1]
    ax.scatter(cmp["ex_ante_score"], cmp["realized_2024H1_%"], s=60,
               c=[COLORS[i % 10] for i in range(len(cmp))])
    for f, r in cmp.iterrows():
        ax.annotate(f, (r["ex_ante_score"], r["realized_2024H1_%"]),
                    fontsize=9, xytext=(4, 4), textcoords="offset points")
    ax.axhline(0, color="k", lw=.5); ax.axvline(0, color="k", lw=.5)
    ax.set_xlabel("ex-ante score (2023-12-29)")
    ax.set_ylabel("realized 2024H1 L-S return (%)")
    ax.set_title(f"Did 2023 signals predict 2024?  Spearman ρ={rho:.2f} (p={pv:.3f})")
    fig.tight_layout()
    fig.savefig(f"{outdir}/oos_validation.png", dpi=130); plt.close(fig)
    return cmp, rho


def main(panel_path, outdir):
    os.makedirs(outdir, exist_ok=True)
    panel = load_panel(panel_path)
    ls, ic, fac = compute_ls_and_ic(panel)
    ls.to_csv(f"{outdir}/ls_daily_fullperiod.csv")
    ic.to_csv(f"{outdir}/rank_ic_daily.csv")
    sig, ce, cr, flags, ich = ex_ante_signals(ls, ic, fac, outdir)
    plot_dashboard(sig, ce, ich, outdir)
    cmp, rho = oos_evaluation(ls, sig, outdir)
    print("=== flags (as of 2023-12-29) ==="); [print(f"{k}: {v}") for k, v in flags.items()]
    print("\n=== ex-ante vs realized ===\n", cmp.sort_values("ex_ante_rank"))
    print(f"\nSpearman(ex-ante score, realized H1) = {rho:.2f}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
