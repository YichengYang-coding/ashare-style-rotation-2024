# -*- coding: utf-8 -*-
"""dash_real.py — 真实数据脆弱性仪表盘: 复用 out_real/ 的 LS 与 IC,
只需补算 2023-12-29 当日因子截面(暴露相关性用)."""
import pandas as pd, numpy as np, os
import matplotlib; matplotlib.use("Agg")
from run_real import load_panel, eligibility, compute_factors
import fragility_dashboard as FD

OUT = "out_dash_real"; os.makedirs(OUT, exist_ok=True)
ls = pd.read_csv("out_real/ls_full_full.csv", index_col=0, parse_dates=True)
ic = pd.read_csv("out_real/ic_full.csv", index_col=0, parse_dates=True)
print("LS/IC 载入:", ls.shape, ic.shape)

panel = load_panel()
win = panel[(panel["date"] >= "2023-05-15") & (panel["date"] <= "2023-12-29")]
win = win.sort_values(["code", "date"]).reset_index(drop=True)
elig = eligibility(win, include_st=False)
# 注意: trade_age 在切片内重新计数, 60日门槛在7个月切片内近似成立(新股仍被list_date规则拦截)
fac = compute_factors(win, elig, "full", include_st=False)
fac_asof = fac[fac["date"] == fac["date"].max()]
print("as-of 截面:", fac_asof["date"].max(), len(fac_asof), "只")

sig, ce, cr, flags, ich = FD.ex_ante_signals(ls, ic, fac_asof, OUT)
FD.plot_dashboard(sig, ce, ich, OUT)
cmp, rho = FD.oos_evaluation(ls, sig, OUT)
print("\n=== 警示灯 (2023-12-29) ==="); [print(f"  {k}: {v}") for k, v in flags.items()]
print("\n=== 事前 vs 事后 ===")
print(cmp.sort_values("ex_ante_rank").round(3).to_string())
print(f"\nSpearman = {rho:.2f}")
