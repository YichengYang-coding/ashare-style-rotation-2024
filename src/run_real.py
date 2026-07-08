# -*- coding: utf-8 -*-
"""
run_real.py — 真实面板执行器 (断点式)
  python run_real.py ls full|top1000|bottom1000 [--with-st]  # 逐池算全期多空
  python run_real.py ic                                       # 全池 rank IC
  python run_real.py report                                   # 第一步全部图表
产物: out_real/ls_full_{uni}{tag}.csv (2021-09~2024-06 全期, 供仪表盘复用)
"""
import sys, os, gc
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
from factor_lib import (FACTORS, build_raw_factors, cross_sectional_process,
                        quintile_ls_returns, perf_stats)

OUT = "out_real"
os.makedirs(OUT, exist_ok=True)
P1_START, P1_END = "2023-07-01", "2024-06-30"
COLS = ["date", "code", "ret", "amount", "turnover", "total_mv", "float_mv",
        "pb", "pe_ttm", "dv_ttm", "is_st", "is_suspended", "industry",
        "list_date"]


PANEL_PATH = os.environ.get("PANEL", "data/panel_A.parquet")
TAGX = os.environ.get("TAGX", "")

def load_panel():
    if "panel_B" in PANEL_PATH:
        p = pd.read_parquet(PANEL_PATH,
                            columns=COLS + ["roe", "debt_to_assets", "is_loss"])
        p["is_loss"] = p["is_loss"].fillna(p["pe_ttm"].isna()).astype("int8")
    else:
        p = pd.read_parquet(PANEL_PATH, columns=COLS)
        p["is_loss"] = p["pe_ttm"].isna().astype("int8")
        p["roe"] = np.nan
        p["debt_to_assets"] = np.nan
    return p.sort_values(["code", "date"]).reset_index(drop=True)


def eligibility(df, include_st):
    df["trade_age"] = df.groupby("code", sort=False).cumcount() + 1
    ok = (df["is_suspended"] == 0) & (df["trade_age"] >= 60)
    ok &= df["date"] >= df["list_date"] + pd.Timedelta(days=90)
    if not include_st:
        ok &= df["is_st"] == 0
    return ok


def next_ret_frame(panel):
    nxt = panel[["date", "code", "ret"]].copy()
    nxt["next_ret"] = nxt.groupby("code", sort=False)["ret"].shift(-1)
    susp_next = panel["is_suspended"].groupby(panel["code"]).shift(-1)
    nxt.loc[susp_next.fillna(1).astype(bool).values, "next_ret"] = np.nan
    return nxt[["date", "code", "next_ret"]]


def realization_index(ls, panel):
    days = np.sort(panel["date"].unique())
    mp = dict(zip(days[:-1], days[1:]))
    ls.index = pd.DatetimeIndex([mp.get(d, d) for d in ls.index], name="date")
    return ls.sort_index()


def compute_factors(panel, elig, uni, include_st):
    mask = elig.copy()
    if uni != "full":
        rk = panel["total_mv"].groupby(panel["date"]).rank(ascending=False)
        cnt = panel.groupby("date")["total_mv"].transform("count")
        mask &= (rk <= 1000) if uni == "top1000" else (rk > cnt - 1000)
    sub = panel[mask]
    raw = build_raw_factors(sub, include_st_in_quality=include_st)
    del sub; gc.collect()
    fac = cross_sectional_process(raw, neutralize_industry=True)
    del raw; gc.collect()
    if os.environ.get("ORTHO") == "1":   # 对size正交化其余7因子
        from factor_lib import FACTORS as _F
        g = fac.groupby("date", sort=False)
        s = fac["size"]
        s_dm = s - g["size"].transform("mean")
        var = g["size"].transform("var").replace(0, np.nan)
        for f in _F:
            if f == "size":
                continue
            f_dm = fac[f] - fac.groupby("date", sort=False)[f].transform("mean")
            cov = (f_dm * s_dm).groupby(fac["date"]).transform("mean")
            fac[f] = fac[f] - (cov / var) * s
            gg = fac.groupby("date", sort=False)[f]
            fac[f] = (fac[f] - gg.transform("mean")) / gg.transform("std")
    return fac


def main():
    mode = sys.argv[1]
    include_st = "--with-st" in sys.argv
    tag = ("_withst" if include_st else "") + TAGX
    panel = load_panel()
    elig = eligibility(panel, include_st)

    if mode == "ls":
        uni = sys.argv[2]
        fp = f"{OUT}/ls_full_{uni}{tag}.csv"
        if os.path.exists(fp):
            print("已存在, 跳过:", fp); return
        fac = compute_factors(panel, elig, uni, include_st)
        ls, _ = quintile_ls_returns(fac, next_ret_frame(panel))
        del fac; gc.collect()
        ls = realization_index(ls, panel)
        ls = ls.loc[ls.index >= "2021-09-01"]
        ls.to_csv(fp)
        print(f"[{uni}{tag}] LS 保存 {ls.shape}, 范围 {ls.index.min().date()} "
              f"~ {ls.index.max().date()}")
        print(perf_stats(ls.loc[ls.index >= P1_START]).to_string())

    elif mode == "ic":
        fp = f"{OUT}/ic_full.csv"
        if os.path.exists(fp):
            print("已存在"); return
        fac = compute_factors(panel, elig, "full", include_st)
        m = fac.merge(next_ret_frame(panel), on=["date", "code"])
        del fac; gc.collect()
        m = m.dropna(subset=["next_ret"])
        gb = m.groupby("date", sort=False)
        m["_rr"] = gb["next_ret"].rank(pct=True)
        ics = {}
        for f in FACTORS:
            m["_rf"] = m.groupby("date", sort=False)[f].rank(pct=True)
            sub = m.dropna(subset=["_rf"])
            g = sub.groupby("date", sort=False)
            # rank相关 = 皮尔逊(排名): 向量化计算
            mu_f = g["_rf"].transform("mean"); mu_r = g["_rr"].transform("mean")
            num = ((sub["_rf"] - mu_f) * (sub["_rr"] - mu_r)).groupby(sub["date"]).sum()
            den = (np.sqrt(((sub["_rf"] - mu_f) ** 2).groupby(sub["date"]).sum())
                   * np.sqrt(((sub["_rr"] - mu_r) ** 2).groupby(sub["date"]).sum()))
            ics[f] = num / den
        ic = realization_index(pd.DataFrame(ics), panel)
        ic.to_csv(fp)
        print("IC 保存", ic.shape, "| 近60日均值:")
        print(ic.iloc[-60:].mean().round(4).to_string())

    elif mode == "report":
        from run_analysis import plot_cum, plot_rolling, monthly_table, \
            plot_heatmap, event_windows
        results = {}
        for uni in ["full", "top1000", "bottom1000"]:
            ls = pd.read_csv(f"{OUT}/ls_full_{uni}.csv",
                             index_col=0, parse_dates=True)
            sl = ls.loc[(ls.index >= P1_START) & (ls.index <= P1_END)]
            results[uni] = sl
            plot_cum(sl, f"Cumulative factor L-S — {uni} (real data)",
                     f"{OUT}/cum_ls_{uni}.png")
            mt = monthly_table(sl)
            mt.to_csv(f"{OUT}/monthly_{uni}.csv")
            plot_heatmap(mt, f"Monthly L-S (%) — {uni}", f"{OUT}/heatmap_{uni}.png")
            perf_stats(sl).to_csv(f"{OUT}/perf_{uni}.csv")
        plot_rolling(results["full"], "Rolling 20d L-S (%) — full (real)",
                     f"{OUT}/rolling20_full.png")
        ev = event_windows(results["full"], OUT, "")
        print("report 完成; 事件日(rel_day=0)因子收益(%):")
        print(ev[ev["rel_day"] == 0].round(2).to_string())


if __name__ == "__main__":
    main()
