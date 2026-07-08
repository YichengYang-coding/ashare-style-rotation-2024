# -*- coding: utf-8 -*-
"""
run_analysis.py — 主流程
用法:  python run_analysis.py <panel.parquet> <output_dir> [--with-st] [--tag NAME]

流程: 过滤 -> 因子 -> 截面处理(去极值/标准化/行业中性) -> 五分组 -> 次日等权收益
输出: 累计多空曲线 / 月度收益表 / 滚动20日收益 / 事件窗口 / 月度热力图 /
      全市场 vs 市值前1000 vs 后1000 / 绩效统计
"""
import sys, os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from factor_lib import (FACTORS, build_raw_factors, cross_sectional_process,
                        quintile_ls_returns, perf_stats)

START, END = "2023-07-01", "2024-06-30"
EVENTS = ["2024-02-05", "2024-02-06", "2024-04-12", "2024-04-15", "2024-04-16"]
COLORS = plt.get_cmap("tab10").colors


def load_panel(path):
    p = pd.read_parquet(path)
    p["date"] = pd.to_datetime(p["date"])
    p["list_date"] = pd.to_datetime(p["list_date"])
    return p.sort_values(["code", "date"]).reset_index(drop=True)


def eligibility(panel, include_st=False):
    """剔除: 停牌 / ST(基准) / 上市不足60个交易日."""
    df = panel.copy()
    df["trade_age"] = df.groupby("code", sort=False).cumcount() + 1  # 数据内交易日龄
    ok = (~df["is_suspended"].astype(bool)) & (df["trade_age"] >= 60)
    ok &= df["date"] >= df["list_date"] + pd.Timedelta(days=90)  # 双保险(自然日)
    if not include_st:
        ok &= ~df["is_st"].astype(bool)
    return ok


def sub_universe_mask(panel, which):
    if which == "full":
        return pd.Series(True, index=panel.index)
    r = panel.groupby("date", sort=False)["total_mv"].rank(ascending=False)
    return r <= 1000 if which == "top1000" else r > (
        panel.groupby("date", sort=False)["total_mv"].transform("count") - 1000)


def run_universe(panel, elig, which, include_st, outdir, tag):
    mask = elig & sub_universe_mask(panel, which)
    sub = panel[mask]
    raw = build_raw_factors(sub, include_st_in_quality=include_st)
    fac = cross_sectional_process(raw, neutralize_industry=True)

    # t+1 日收益: 用全 panel 的 shift(-1), 停牌次日收益为 NaN 自动剔除
    nxt = panel[["date", "code", "ret"]].copy()
    nxt["next_ret"] = nxt.groupby("code", sort=False)["ret"].shift(-1)
    nxt.loc[panel["is_suspended"].astype(bool).groupby(
        panel["code"]).shift(-1).fillna(True).values, "next_ret"] = np.nan
    fac = fac[fac["date"] <= END]
    ls, _ = quintile_ls_returns(fac, nxt[["date", "code", "next_ret"]])
    # 索引从"建仓日 t"平移为"收益实现日 t+1", 保证事件日对齐
    all_days = np.sort(panel["date"].unique())
    nxt_map = dict(zip(all_days[:-1], all_days[1:]))
    ls.index = [nxt_map.get(d, d) for d in ls.index]
    ls.index = pd.DatetimeIndex(ls.index, name="date")
    ls = ls.loc[(ls.index >= START) & (ls.index <= END)]
    ls.to_csv(f"{outdir}/ls_daily_{which}{tag}.csv")
    perf_stats(ls).to_csv(f"{outdir}/perf_stats_{which}{tag}.csv")
    return ls


def plot_cum(ls, title, path):
    fig, ax = plt.subplots(figsize=(11, 6))
    for i, f in enumerate(ls.columns):
        ax.plot(ls.index, ls[f].fillna(0).cumsum() * 100, label=f,
                color=COLORS[i % 10], lw=1.6)
    for e in EVENTS:
        ax.axvline(pd.Timestamp(e), color="grey", ls="--", lw=.7, alpha=.6)
    ax.axhline(0, color="k", lw=.5)
    ax.set_title(title); ax.set_ylabel("cumulative L-S return (%)")
    ax.legend(ncol=4, fontsize=8); fig.autofmt_xdate(); fig.tight_layout()
    fig.savefig(path, dpi=130); plt.close(fig)


def plot_rolling(ls, title, path, w=20):
    fig, axes = plt.subplots(4, 2, figsize=(12, 11), sharex=True)
    for i, f in enumerate(ls.columns):
        ax = axes[i // 2, i % 2]
        ax.plot(ls.index, ls[f].rolling(w).sum() * 100, color=COLORS[i % 10], lw=1.2)
        for e in EVENTS:
            ax.axvline(pd.Timestamp(e), color="grey", ls="--", lw=.6, alpha=.6)
        ax.axhline(0, color="k", lw=.5); ax.set_title(f, fontsize=10)
    fig.suptitle(title); fig.autofmt_xdate(); fig.tight_layout()
    fig.savefig(path, dpi=130); plt.close(fig)


def monthly_table(ls):
    return (ls.groupby(ls.index.to_period("M")).sum() * 100).round(2)


def plot_heatmap(mt, title, path):
    fig, ax = plt.subplots(figsize=(10, 4.6))
    v = mt.T.values
    im = ax.imshow(v, cmap="RdYlGn", aspect="auto",
                   vmin=-np.nanmax(abs(v)), vmax=np.nanmax(abs(v)))
    ax.set_xticks(range(mt.shape[0]), [str(p) for p in mt.index], rotation=45)
    ax.set_yticks(range(mt.shape[1]), mt.columns)
    for i in range(v.shape[0]):
        for j in range(v.shape[1]):
            ax.text(j, i, f"{v[i, j]:.1f}", ha="center", va="center", fontsize=7)
    fig.colorbar(im, label="monthly L-S return (%)")
    ax.set_title(title); fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)


def event_windows(ls, outdir, tag, k=3):
    rows, idx = [], ls.index
    for e in EVENTS:
        ts = pd.Timestamp(e)
        if ts not in idx:      # 若事件日非交易日, 取其后第一个交易日
            later = idx[idx >= ts]
            if len(later) == 0:
                continue
            ts = later[0]
        i = idx.get_loc(ts)
        win = ls.iloc[max(0, i - k): i + k + 1] * 100
        w = win.copy(); w.insert(0, "rel_day", range(-min(k, i), len(win) - min(k, i)))
        w.insert(0, "event", e); rows.append(w)
    ev = pd.concat(rows)
    ev.round(2).to_csv(f"{outdir}/event_windows{tag}.csv", index=True)

    d0 = ev[ev["rel_day"] == 0].set_index("event")[list(ls.columns)]
    fig, ax = plt.subplots(figsize=(11, 5))
    x = np.arange(len(d0)); wdt = .09
    for i, f in enumerate(ls.columns):
        ax.bar(x + (i - 3.5) * wdt, d0[f], wdt, label=f, color=COLORS[i % 10])
    ax.set_xticks(x, d0.index); ax.axhline(0, color="k", lw=.6)
    ax.set_ylabel("event-day L-S return (%)")
    ax.set_title(f"Factor L-S returns on event days{tag}")
    ax.legend(ncol=4, fontsize=8); fig.tight_layout()
    fig.savefig(f"{outdir}/event_day_bars{tag}.png", dpi=130); plt.close(fig)
    return ev


def main(panel_path, outdir, include_st=False, tag=""):
    os.makedirs(outdir, exist_ok=True)
    tag = f"_{tag}" if tag else ("_withST" if include_st else "")
    panel = load_panel(panel_path)
    elig = eligibility(panel, include_st=include_st)
    results = {}
    for uni in ["full", "top1000", "bottom1000"]:
        print(f"[{uni}] computing ...", flush=True)
        ls = run_universe(panel, elig, uni, include_st, outdir, tag)
        results[uni] = ls
        plot_cum(ls, f"Cumulative factor L-S returns — {uni}{tag}",
                 f"{outdir}/cum_ls_{uni}{tag}.png")
        mt = monthly_table(ls)
        mt.to_csv(f"{outdir}/monthly_table_{uni}{tag}.csv")
        plot_heatmap(mt, f"Monthly factor L-S returns (%) — {uni}{tag}",
                     f"{outdir}/heatmap_{uni}{tag}.png")
    plot_rolling(results["full"], f"Rolling 20-day factor L-S returns (%) — full{tag}",
                 f"{outdir}/rolling20_full{tag}.png")
    event_windows(results["full"], outdir, tag)
    print("perf (full):\n", perf_stats(results["full"]))
    return results


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    main(args[0], args[1], include_st="--with-st" in sys.argv)
