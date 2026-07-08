# -*- coding: utf-8 -*-
"""
build_long.py — 长历史轻量面板 (小盘溢价拥挤图专用)
  python build_long.py shard     # 反复调用直到 [完成]
  python build_long.py finalize  # 合并 + 计算小盘溢价 + 作图
字段: date, code, ret(裸涨跌幅, 截尾防送转伪值), volume>0, total_mv
"""
import zipfile, io, re, gc, os, sys, time, glob
import numpy as np
import pandas as pd

MODE = sys.argv[1] if len(sys.argv) > 1 else "shard"
UP = os.environ.get("RAW_DIR", "raw_data")
START, END = "2015-12-01", "2024-06-30"
SH = "data/shards_long"
os.makedirs(SH, exist_ok=True)

zd = zipfile.ZipFile(f"{UP}/1783193416163_daily.zip")
zb1 = zipfile.ZipFile(f"{UP}/daily_basic.zip")
zb2 = zipfile.ZipFile(f"{UP}/daily_basic2.zip")
members_b = {}
for z in (zb1, zb2):
    for n in z.namelist():
        m = re.search(r"(\d{6}\.[A-Z]{2})\.csv$", n)
        if m:
            members_b[m.group(1)] = (z, n)
members_d = {}
for n in zd.namelist():
    m = re.search(r"(\d{6})_daily\.csv$", n)
    if m:
        members_d[m.group(1)] = n


def nd(s):
    return pd.to_datetime(s.astype(str).str.strip(), errors="coerce",
                          format="mixed").dt.strftime("%Y-%m-%d")


if MODE == "shard":
    T0, BUDGET, BLOCK = time.time(), 215, 500
    items = sorted(members_b.items())
    done = True
    for k in range(0, len(items), BLOCK):
        fp = f"{SH}/l_{k:05d}.parquet"
        if os.path.exists(fp):
            continue
        if time.time() - T0 > BUDGET:
            print(f"[budget] block {k} 前退出, 再调用继续"); done = False; break
        frames = []
        for ts, (z, n) in items[k:k + BLOCK]:
            c6 = ts[:6]
            if c6 not in members_d:
                continue
            try:
                b = pd.read_csv(io.BytesIO(z.read(n)), encoding="utf-8-sig",
                                usecols=[1, 16], names=None)
                b.columns = ["date", "total_mv"]
                b["date"] = nd(b["date"])
                b = b[(b["date"] >= START) & (b["date"] <= END)]
                if b.empty:
                    continue
                d = pd.read_csv(io.BytesIO(zd.read(members_d[c6])),
                                encoding="utf-8-sig",
                                usecols=["日期", "成交量", "涨跌幅"])
                d.columns = ["date", "volume", "pct"]
                d["date"] = nd(d["date"])
                d = d[(d["date"] >= START) & (d["date"] <= END)]
                m = d.merge(b, on="date", how="inner")
                for c in ("volume", "pct", "total_mv"):
                    m[c] = pd.to_numeric(m[c], errors="coerce").astype("float32")
                m["code"] = ts
                frames.append(m)
            except Exception as e:
                print("skip", ts, e)
        if frames:
            s = pd.concat(frames, ignore_index=True)
            s.to_parquet(fp + ".tmp", index=False)
            os.replace(fp + ".tmp", fp)
            print(f"[l_{k:05d}] rows={len(s):,}", flush=True)
        gc.collect()
    if done:
        print("[完成]")
    sys.exit(0)

# ---------------- finalize ----------------
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sh = sorted(glob.glob(f"{SH}/l_*.parquet"))
panel = pd.concat([pd.read_parquet(x) for x in sh], ignore_index=True)
print(f"[QA] {len(sh)} shards, rows={len(panel):,}, "
      f"codes={panel['code'].nunique()}, "
      f"{panel['date'].min()} ~ {panel['date'].max()}")
dup = panel.duplicated(["code", "date"]).sum()
print(f"[QA] 重复: {dup}")

sb = pd.read_csv(f"{UP}/stock_basic.csv", encoding="utf-8-sig")
sb = sb.rename(columns={"股票代码": "code", "股票名称": "name",
                        "上市日期": "list_date"})
sb["list_date"] = pd.to_datetime(sb["list_date"].astype(str).str[:10],
                                 errors="coerce")
sb["is_st_now"] = sb["name"].astype(str).str.upper().str.contains("ST")
panel = panel.merge(sb[["code", "list_date", "is_st_now"]], on="code", how="left")
panel["date"] = pd.to_datetime(panel["date"])
panel["ret"] = (panel["pct"] / 100).clip(-0.25, 0.45)  # 截尾防送转伪值(已披露)
panel = panel[(panel["volume"] > 0) & (~panel["is_st_now"].fillna(False))]
panel = panel[panel["date"] >= panel["list_date"] + pd.Timedelta(days=180)]
panel = panel.sort_values(["code", "date"]).reset_index(drop=True)
panel["next_ret"] = panel.groupby("code", sort=False)["ret"].shift(-1)
panel = panel.dropna(subset=["next_ret", "total_mv"])
print(f"[QA] 过滤后 rows={len(panel):,}")

# ---- 每日按市值五分组: 小盘溢价 = Q1 - Q5 (t日分组, t+1收益) ----
rk = panel.groupby("date")["total_mv"].rank(pct=True)
panel["q"] = np.minimum(np.ceil(rk * 5), 5).astype(int)
tab = panel.groupby(["date", "q"], observed=True)["next_ret"].mean().unstack()
days = tab.index.sort_values()
smb = (tab[1] - tab[5]).dropna()
smb.index = list(days[1:]) + [days[-1]]  # 平移到收益实现日
smb = smb.iloc[:-1]
smb.to_csv("out_attr/smb_long_daily.csv")

roll_ret = smb.rolling(252).sum()
roll_ir = smb.rolling(252).mean() / smb.rolling(252).std() * np.sqrt(252)
fig, axes = plt.subplots(3, 1, figsize=(12, 11), sharex=True)
axes[0].plot(smb.index, smb.cumsum() * 100, color="darkred", lw=1.6)
axes[0].set_title("Cumulative small-minus-big premium (Q1−Q5, equal-weight, "
                  "ex-ST ex-new), 2016–2024H1")
axes[0].set_ylabel("cum return (%)")
axes[1].plot(roll_ret.index, roll_ret * 100, color="steelblue", lw=1.4)
axes[1].axhline(0, color="k", lw=.6)
axes[1].set_title("Rolling 1-year small-cap premium (%)")
axes[2].plot(roll_ir.index, roll_ir, color="purple", lw=1.4)
axes[2].axhline(0, color="k", lw=.6)
axes[2].axhline(2, color="red", ls=":", lw=1)
axes[2].set_title("Rolling 1-year IR of the premium (red dotted = IR 2, "
                  "'too good' zone)")
for ax in axes:
    for e in ["2024-02-05", "2024-04-15"]:
        ax.axvline(pd.Timestamp(e), color="grey", ls="--", lw=.8)
fig.autofmt_xdate(); fig.tight_layout()
fig.savefig("out_attr/smb_long_history.png", dpi=130)
print("图已保存 out_attr/smb_long_history.png")
for y in range(2016, 2025):
    s = smb[f"{y}"]
    if len(s) > 60:
        print(f"  {y}: 溢价 {s.sum()*100:+6.1f}%  IR "
              f"{s.mean()/s.std()*np.sqrt(252):+5.2f}")
