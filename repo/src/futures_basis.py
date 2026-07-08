# -*- coding: utf-8 -*-
"""futures_basis.py — IC/IM/IF/IH 年化基差(贴水)计算与作图
基差口径: (F_close/S_close - 1) × 365/剩余天数; 到期日=合约月第三个周五.
近月: 剩余≥5天的最近合约; 季月: 剩余60~150天的最近合约."""
import subprocess, glob, os, io, zipfile
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = "out_fut"; os.makedirs(OUT, exist_ok=True)
CSVDIR = "/tmp/fut7z"

if not glob.glob(f"{CSVDIR}/**/*.txt", recursive=True):
    os.makedirs(CSVDIR, exist_ok=True)
    for r in glob.glob("/tmp/fut_all/**/*.rar", recursive=True):
        sub = os.path.join(CSVDIR, os.path.basename(r)[:-4])
        subprocess.run(["7z", "x", "-y", "-petradeData", f"-o{sub}", r],
                       capture_output=True)

rows = []
for f in glob.glob(f"{CSVDIR}/**/*.txt", recursive=True):
    try:
        d = pd.read_csv(f, header=None,
                        names=["contract", "date", "open", "close", "high",
                               "low", "volume", "amount", "oi"])
        rows.append(d)
    except Exception as e:
        print("skip", f, e)
fut = pd.concat(rows, ignore_index=True)
fut["date"] = pd.to_datetime(fut["date"], format="%Y%m%d")
before = len(fut)
fut = fut.drop_duplicates(["contract", "date"]).reset_index(drop=True)
fut["product"] = fut["contract"].str[:2]
print(f"[QA] 期货行数 {before} -> 去重后 {len(fut)}, 合约数 "
      f"{fut['contract'].nunique()}, 日期 {fut['date'].min().date()} ~ "
      f"{fut['date'].max().date()}")
print(fut.groupby("product")["contract"].nunique().to_string())


def third_friday(ym):
    y, m = 2000 + int(ym[:2]), int(ym[2:])
    d = pd.Timestamp(y, m, 1)
    fridays = pd.date_range(d, d + pd.offsets.MonthEnd(0), freq="W-FRI")
    return fridays[2]


fut["expiry"] = fut["contract"].str[2:].map(third_friday)
fut["dte"] = (fut["expiry"] - fut["date"]).dt.days
fut = fut[fut["dte"] >= 0]

# ---- 现货指数 ----
SPOT = {"IC": "000905", "IM": "000852", "IF": "000300", "IH": "000016"}
zi = zipfile.ZipFile("" + __import__("os").environ.get("RAW_DIR","raw_data") + "/1783193403493_指数_日_kline.zip")
spots = {}
for prod, code in SPOT.items():
    s = pd.read_csv(io.BytesIO(zi.read(f"{code}_日.csv")), encoding="utf-8-sig")
    s["date"] = pd.to_datetime(s["日期"])
    spots[prod] = s.set_index("date")["收盘"]

fut["spot"] = [spots[p].get(d, np.nan) for p, d in zip(fut["product"], fut["date"])]
fut = fut.dropna(subset=["spot"])
fut["basis_ann"] = (fut["close"] / fut["spot"] - 1) * 365 / fut["dte"].clip(lower=1)


def pick(df, lo, hi):
    c = df[(df["dte"] >= lo) & (df["dte"] <= hi)]
    if c.empty:
        return np.nan
    return c.sort_values("dte").iloc[0]["basis_ann"]


res = {}
for prod in ["IC", "IM", "IF", "IH"]:
    g = fut[fut["product"] == prod]
    near = g.groupby("date").apply(lambda d: pick(d, 5, 40))
    qtr = g.groupby("date").apply(lambda d: pick(d, 60, 200))
    res[prod] = pd.DataFrame({"near": near, "qtr": qtr})
    res[prod].to_csv(f"{OUT}/basis_{prod}.csv")

EVENTS = {"2024-02-05": "2/5 微盘崩盘", "2024-02-06": "2/6 汇金扩容",
          "2024-04-15": "4/15 新规冲击"}
fig, axes = plt.subplots(2, 1, figsize=(12, 9), sharex=True)
for ax, leg, ttl in [(axes[0], "qtr", "Quarterly-contract annualized basis"),
                     (axes[1], "near", "Near-month annualized basis")]:
    for prod, col in zip(["IC", "IM", "IF", "IH"],
                         ["tab:red", "tab:purple", "tab:blue", "tab:green"]):
        s = res[prod][leg].dropna()
        s = s[s.index >= "2021-09-01"]
        ax.plot(s.index, s * 100, label=prod, color=col,
                lw=1.8 if prod in ("IC", "IM") else 1.0,
                alpha=1.0 if prod in ("IC", "IM") else 0.55)
    for e in EVENTS:
        ax.axvline(pd.Timestamp(e), color="grey", ls="--", lw=.8)
    ax.axhline(0, color="k", lw=.6)
    ax.set_title(ttl); ax.set_ylabel("annualized basis (%)")
    ax.legend(ncol=4, fontsize=9)
fig.suptitle("Index futures annualized basis — snowball knock-in & neutral-strategy"
             " deleveraging left fingerprints in IC/IM discounts", fontsize=12)
fig.autofmt_xdate(); fig.tight_layout()
fig.savefig(f"{OUT}/basis_timeline.png", dpi=130)

jan_feb = {p: res[p]["qtr"]["2024-01-15":"2024-02-08"].min() * 100
           for p in ["IC", "IM", "IF", "IH"]}
base = {p: res[p]["qtr"]["2023-01-01":"2023-12-29"].median() * 100
        for p in ["IC", "IM", "IF", "IH"]}
print("\n季月合约年化基差: 2023基线(中位) vs 2024/1/15-2/8最深:")
for p in ["IC", "IM", "IF", "IH"]:
    print(f"  {p}: 基线 {base[p]:+.1f}% -> 最深 {jan_feb[p]:+.1f}%")
