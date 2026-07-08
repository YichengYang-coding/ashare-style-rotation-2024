# -*- coding: utf-8 -*-
"""
build_quality.py — B档: point-in-time 财务特征
  FI_T2 (扣非净利/加权ROE, 季频) + FS_Combas (资产负债率, 季频, 合并报表)
  生效日: 年报=Annodt+1 (FAR_Finidx, 缺失回退4/30+1); Q1=5/1; 半年=9/1; Q3=11/1
产出: data/fin_pit.parquet [code, eff_date, roe, debt_to_assets, is_loss]
并合并生成 data/panel_B.parquet
"""
import zipfile, io, os, gc
import numpy as np
import pandas as pd

UP = os.environ.get("RAW_DIR", "raw_data")
os.makedirs("data", exist_ok=True)

# ---- code 映射: 6位数字 -> 面板代码 ----
codes = pd.read_parquet("data/panel_A.parquet", columns=["code"])["code"].unique()
c6map = {c[:6]: c for c in codes}

def to_code(stk):
    return pd.Series(stk).astype(str).str.replace(r"\.0$", "", regex=True)\
             .str.zfill(6).map(c6map)

# ---- FI_T2: 扣非净利/ROE ----
with zipfile.ZipFile(f"{UP}/披露财务指标.zip") as z:
    z.extract("FI_T2.dta", "/tmp/finq")
t2 = pd.read_stata("/tmp/finq/FI_T2.dta",
                   columns=["Stkcd", "Accper", "F020102", "F020103"])
t2["Accper"] = pd.to_datetime(t2["Accper"])
t2 = t2[t2["Accper"] >= "2020-12-31"]
t2["code"] = to_code(t2["Stkcd"])
t2 = t2.dropna(subset=["code"])
print("FI_T2 窗口内:", len(t2), "| 覆盖股票:", t2["code"].nunique())

# ---- FS_Combas: 负债/资产 (分块) ----
with zipfile.ZipFile(f"{UP}/资产负债表.zip") as z:
    z.extract("FS_Combas.dta", "/tmp/finq")
chunks = []
rdr = pd.read_stata("/tmp/finq/FS_Combas.dta", chunksize=150000,
                    columns=["Stkcd", "Accper", "Typrep",
                             "A001000000", "A002000000"])
for ch in rdr:
    ch["Accper"] = pd.to_datetime(ch["Accper"])
    ch = ch[(ch["Accper"] >= "2020-12-31") & (ch["Typrep"] == "A")]
    if len(ch):
        chunks.append(ch)
bs = pd.concat(chunks, ignore_index=True)
del chunks; gc.collect()
bs["code"] = to_code(bs["Stkcd"])
bs = bs.dropna(subset=["code"])
bs["debt_to_assets"] = bs["A002000000"] / bs["A001000000"].replace(0, np.nan)
print("FS_Combas 窗口内(合并报表):", len(bs), "| 覆盖:", bs["code"].nunique())

# ---- 年报公告日 ----
with zipfile.ZipFile(f"{UP}/财务指标文件_年度_.zip") as z:
    z.extract("FAR_Finidx.dta", "/tmp/finq")
ann = pd.read_stata("/tmp/finq/FAR_Finidx.dta",
                    columns=["Stkcd", "Accper", "Annodt"])
ann["Accper"] = pd.to_datetime(ann["Accper"])
ann = ann[ann["Accper"] >= "2020-12-31"]
ann["Annodt"] = pd.to_datetime(ann["Annodt"], errors="coerce")
ann["code"] = to_code(ann["Stkcd"])
ann = ann.dropna(subset=["code"])[["code", "Accper", "Annodt"]]

# ---- 合并 + 生效日 ----
fin = t2.merge(bs[["code", "Accper", "debt_to_assets"]],
               on=["code", "Accper"], how="outer")
fin = fin.merge(ann, on=["code", "Accper"], how="left")
fin = fin.rename(columns={"F020103": "roe", "F020102": "profit_dedt"})
fin["is_loss"] = (fin["profit_dedt"] < 0).astype("int8")

fin = fin[fin["Accper"].dt.month.isin([3, 6, 9, 12])]
m, y = fin["Accper"].dt.month, fin["Accper"].dt.year
eff = pd.Series(pd.NaT, index=fin.index)
eff[m == 3] = pd.to_datetime(dict(year=y[m == 3], month=5, day=1))
eff[m == 6] = pd.to_datetime(dict(year=y[m == 6], month=9, day=1))
eff[m == 9] = pd.to_datetime(dict(year=y[m == 9], month=11, day=1))
ann_eff = fin["Annodt"] + pd.Timedelta(days=1)
ann_fb = pd.to_datetime(dict(year=y + 1, month=5, day=1))
eff[m == 12] = ann_eff.fillna(ann_fb)[m == 12]
fin["eff_date"] = eff
fin = fin.sort_values(["code", "eff_date", "Accper"])
fin = fin.drop_duplicates(["code", "eff_date"], keep="last")
fin[["code", "eff_date", "Accper", "roe", "debt_to_assets", "is_loss"]]\
    .to_parquet("data/fin_pit.parquet", index=False)
print("fin_pit 保存:", fin.shape,
      f"| 生效日范围 {fin['eff_date'].min().date()} ~ {fin['eff_date'].max().date()}")

# ---- merge_asof 进面板 ----
panel = pd.read_parquet("data/panel_A.parquet")
panel = panel.drop(columns=[c for c in ("roe", "debt_to_assets", "is_loss")
                            if c in panel.columns])
panel = panel.sort_values("date")
panel["date"] = panel["date"].astype("datetime64[ns]")
fin2 = fin.sort_values("eff_date")
fin2["eff_date"] = fin2["eff_date"].astype("datetime64[ns]")
merged = pd.merge_asof(panel, 
    fin2[["code", "eff_date", "roe", "debt_to_assets", "is_loss"]],
    left_on="date", right_on="eff_date", by="code")
merged = merged.sort_values(["code", "date"]).reset_index(drop=True)
w = merged[merged["date"] >= "2021-09-01"]
print(f"[QA] 合并后行数 {len(merged):,} (应与panel_A一致)")
print(f"[QA] 财务字段覆盖率: roe {w['roe'].notna().mean():.2%}, "
      f"debt {w['debt_to_assets'].notna().mean():.2%}, "
      f"is_loss {w['is_loss'].notna().mean():.2%}")
print(f"[QA] 亏损股占比(日均): {w['is_loss'].fillna(0).mean():.2%}")
merged.to_parquet("data/panel_B.parquet", index=False)
print("panel_B 保存完成")
