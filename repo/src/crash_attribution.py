# -*- coding: utf-8 -*-
"""crash_attribution.py — 2月 vs 4月崩盘的截面归因
A) 事件日截面回归: ret_i = b1·规模z + b2·Amihud z + b3·(亏损且不分红) + b4·低价股
                    + b5·股息率z + b6·央国企 + e   (系数=每1σ/每flag的当日超额, %)
B) 分市值组每日跌停家数(2024年)
C) 微盘组合(市值最小400, 剔ST/停牌/次新) vs 沪深300/中证2000/中证红利
"""
import io, os, zipfile
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = "out_attr"; os.makedirs(OUT, exist_ok=True)
UP = os.environ.get("RAW_DIR", "raw_data")
EVDAYS = ["2024-02-05", "2024-02-06", "2024-02-07", "2024-02-08",
          "2024-04-15", "2024-04-16", "2024-04-17"]

cols = ["date", "code", "ret", "pct_raw", "close", "amount", "total_mv",
        "dv_ttm", "is_st", "is_suspended", "list_date", "ownership",
        "is_loss", "roe"]
p = pd.read_parquet("data/panel_B.parquet", columns=cols)
p = p[p["date"] >= "2023-01-01"].sort_values(["code", "date"]).reset_index(drop=True)

# ---- Amihud 20日 (只算2023-12后需要的, 用60日缓冲) ----
w = p[p["date"] >= "2023-10-01"].copy()
w["ai"] = w["ret"].abs() / w["amount"].replace(0, np.nan) * 1e8
w["amihud20"] = w.groupby("code", sort=False)["ai"].transform(
    lambda s: s.rolling(20, min_periods=10).mean())
ami = w[["date", "code", "amihud20"]]

# ============ A) 事件日截面回归 ============
res_rows = []
for ev in EVDAYS:
    d = p[p["date"] == ev].merge(ami[ami["date"] == ev], on=["date", "code"])
    d = d[(d["is_suspended"] == 0) & (d["is_st"] == 0)]
    d = d[d["date"] >= d["list_date"] + pd.Timedelta(days=90)]
    d = d.dropna(subset=["ret", "total_mv", "amihud20"])
    X = pd.DataFrame(index=d.index)
    z = lambda s: (s - s.mean()) / s.std()
    X["size_z"] = z(np.log(d["total_mv"]))
    X["amihud_z"] = z(d["amihud20"].clip(upper=d["amihud20"].quantile(0.99)))
    X["loss_nodiv"] = ((d["is_loss"] == 1) &
                       (d["dv_ttm"].fillna(0) <= 0)).astype(float)
    X["low_price"] = (d["close"] < 2.0).astype(float)
    X["dv_z"] = z(d["dv_ttm"].fillna(0))
    X["soe"] = d["ownership"].astype(str).str.contains("国企", na=False).astype(float)
    X["const"] = 1.0
    y = d["ret"].values * 100
    XX = X.values
    beta, _, _, _ = np.linalg.lstsq(XX, y, rcond=None)
    resid = y - XX @ beta
    dof = len(y) - XX.shape[1]
    covb = np.linalg.inv(XX.T @ XX) * (resid @ resid) / dof
    tstat = beta / np.sqrt(np.diag(covb))
    for name, b, t in zip(X.columns, beta, tstat):
        res_rows.append({"event": ev, "var": name, "coef_pct": b, "t": t,
                         "n": len(y)})
attr = pd.DataFrame(res_rows)
attr.round(3).to_csv(f"{OUT}/event_regressions.csv", index=False)

key = attr[attr["var"] != "const"].pivot(index="var", columns="event",
                                         values="coef_pct")
order = ["size_z", "amihud_z", "loss_nodiv", "low_price", "dv_z", "soe"]
key = key.loc[order]
fig, axes = plt.subplots(1, 2, figsize=(13, 5), sharey=True)
for ax, evs, ttl in [(axes[0], ["2024-02-05", "2024-02-06", "2024-02-07",
                                "2024-02-08"], "Feb: liquidity spiral"),
                     (axes[1], ["2024-04-15", "2024-04-16", "2024-04-17"],
                      "Apr: delisting-rule repricing")]:
    x = np.arange(len(order))
    wd = 0.8 / len(evs)
    for i, e in enumerate(evs):
        ax.bar(x + (i - len(evs) / 2 + .5) * wd, key[e], wd, label=e[5:])
    ax.set_xticks(x, ["size(1σ)", "Amihud(1σ)", "loss&no-div", "price<2",
                      "div-yield(1σ)", "SOE"], rotation=30, fontsize=9)
    ax.axhline(0, color="k", lw=.6); ax.set_title(ttl); ax.legend(fontsize=8)
axes[0].set_ylabel("same-day excess return (%, per 1σ / per flag)")
fig.suptitle("Cross-sectional attribution of crash-day returns "
             "(universe ex-ST ex-new, OLS)")
fig.tight_layout(); fig.savefig(f"{OUT}/event_attribution.png", dpi=130)
plt.close(fig)

# ============ B) 分市值跌停潮 ============
d24 = p[p["date"] >= "2024-01-02"].copy()
d24 = d24[d24["is_suspended"] == 0].dropna(subset=["pct_raw", "total_mv"])
bj = d24["code"].str.endswith(".BJ")
gem = d24["code"].str.startswith(("300", "301", "688", "689"))
lim = np.where(bj, 29.5, np.where(gem, 19.5,
               np.where(d24["is_st"] == 1, 4.7, 9.7)))
d24["limit_down"] = d24["pct_raw"] <= -lim
d24["size_q"] = d24.groupby("date")["total_mv"].transform(
    lambda s: pd.qcut(s, 5, labels=["Q1 smallest", "Q2", "Q3", "Q4", "Q5 largest"]))
ld = d24.groupby(["date", "size_q"], observed=True)["limit_down"].sum().unstack()
ld.to_csv(f"{OUT}/limit_down_by_size.csv")
fig, ax = plt.subplots(figsize=(12, 5))
for c, col in zip(ld.columns, ["darkred", "red", "orange", "steelblue", "green"]):
    ax.plot(ld.index, ld[c], label=c, color=col,
            lw=1.8 if "Q1" in str(c) else 1.0)
for e in ["2024-02-05", "2024-04-15"]:
    ax.axvline(pd.Timestamp(e), color="grey", ls="--", lw=.8)
ax.set_title("Daily limit-down counts by market-cap quintile (2024)")
ax.set_ylabel("# stocks at limit-down"); ax.legend(fontsize=9)
fig.autofmt_xdate(); fig.tight_layout()
fig.savefig(f"{OUT}/limit_down_waves.png", dpi=130); plt.close(fig)
print("2/5 各市值组跌停家数:", ld.loc["2024-02-05"].astype(int).to_dict())
print("4/15 各市值组跌停家数:", ld.loc["2024-04-15"].astype(int).to_dict())

# ============ C) 微盘组合 vs 基准 ============
mc = p[(p["is_st"] == 0) & (p["is_suspended"] == 0)].dropna(
    subset=["ret", "total_mv"])
mc = mc[mc["date"] >= mc["list_date"] + pd.Timedelta(days=180)]
mc["rk"] = mc.groupby("date")["total_mv"].rank()
micro = mc[mc["rk"] <= 400].groupby("date")["ret"].mean()
micro = micro[micro.index >= "2023-07-01"]

zi1 = zipfile.ZipFile(f"{UP}/1783193403493_指数_日_kline.zip")
zi2 = zipfile.ZipFile(f"{UP}/1783193397919_中证指数_日_kline.zip")
def idx_ret(z, name, col="收盘"):
    s = pd.read_csv(io.BytesIO(z.read(name)), encoding="utf-8-sig")
    s["date"] = pd.to_datetime(s["日期"])
    s = s.set_index("date")
    c = [x for x in s.columns if "收盘" in x][0]
    return s[c].pct_change()

bench = {"Micro-cap 400 (ours)": micro,
         "CSI 300": idx_ret(zi1, "000300_日.csv"),
         "CSI 2000": idx_ret(zi2, "932000.CSI.csv"),
         "CSI Dividend": idx_ret(zi2, "000922.CSI.csv")}
fig, ax = plt.subplots(figsize=(12, 5.5))
for (nm, s), col in zip(bench.items(),
                        ["darkred", "steelblue", "orange", "green"]):
    s = s[(s.index >= "2023-07-03") & (s.index <= "2024-06-28")].fillna(0)
    ax.plot(s.index, (1 + s).cumprod() * 100 - 100, label=nm, color=col,
            lw=2 if "Micro" in nm else 1.2)
for e in ["2024-02-05", "2024-02-06", "2024-04-12", "2024-04-15"]:
    ax.axvline(pd.Timestamp(e), color="grey", ls="--", lw=.7)
ax.axhline(0, color="k", lw=.5)
ax.set_title("Micro-cap 400 portfolio vs benchmarks (2023-07 = 0%)")
ax.set_ylabel("cumulative return (%)"); ax.legend(fontsize=9)
fig.autofmt_xdate(); fig.tight_layout()
fig.savefig(f"{OUT}/microcap_vs_benchmarks.png", dpi=130)
mm = (1 + micro.fillna(0)).cumprod()
print(f"微盘400: 2024-01-02至2024-02-07累计 "
      f"{(mm['2024-02-07']/mm['2024-01-02']-1)*100:.1f}%, "
      f"2/8-3/15反弹 {(mm['2024-03-15']/mm['2024-02-07']-1)*100:.1f}%, "
      f"4/12-4/16 {(mm['2024-04-16']/mm['2024-04-12']-1)*100:.1f}%")
