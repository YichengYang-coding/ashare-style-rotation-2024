# -*- coding: utf-8 -*-
"""
build_real_panel.py — 流式构建研究面板 (断点续跑版)
用法:
  python build_real_panel.py shard      # 反复调用直至打印 [shard] 全部完成
  python build_real_panel.py finalize   # 合并 + 静态信息 + 体检
每 400 只股票一个 checkpoint 块, 原子写入, 任何中断不丢进度.
"""
import zipfile, io, re, gc, os, sys, time, glob
import numpy as np
import pandas as pd

MODE = sys.argv[1] if len(sys.argv) > 1 else "shard"
UP = os.environ.get("RAW_DIR", "raw_data")
START, END = "2021-08-01", "2024-06-30"
os.makedirs("data/shards", exist_ok=True)

zd = zipfile.ZipFile(f"{UP}/1783193416163_daily.zip")
zh = zipfile.ZipFile(f"{UP}/1783193423596_daily_hfq.zip")
zb1 = zipfile.ZipFile(f"{UP}/daily_basic.zip")
zb2 = zipfile.ZipFile(f"{UP}/daily_basic2.zip")

members_b = {}
for z in (zb1, zb2):
    for n in z.namelist():
        m = re.search(r"(\d{6}\.[A-Z]{2})\.csv$", n)
        if m:
            members_b[m.group(1)] = (z, n)


def _index(z, pat):
    out = {}
    for n in z.namelist():
        m = re.search(pat, n)
        if m:
            out[m.group(1)] = n
    return out


members_d = _index(zd, r"(\d{6})_daily\.csv$")
members_h = _index(zh, r"(\d{6})_daily_hfq\.csv$")

D_COLS = ["收盘", "成交量", "成交额", "涨跌幅"]
B_IDX = {2: "close_b", 3: "turnover", 6: "pe_ttm", 8: "pb",
         12: "dv_ttm", 13: "total_share", 16: "total_mv", 17: "float_mv"}


def _norm_date(s):
    s = pd.to_datetime(s.astype(str).str.strip(), errors="coerce", format="mixed")
    return s.dt.strftime("%Y-%m-%d")


def read_member(z, n):
    df = pd.read_csv(io.BytesIO(z.read(n)), encoding="utf-8-sig", dtype={0: str})
    df = df.rename(columns={df.columns[0]: "date"})
    df["date"] = _norm_date(df["date"])
    return df[(df["date"] >= START) & (df["date"] <= END)]


def process_one(ts, z, n, frames, skipped, qa):
    c6 = ts[:6]
    qa["files_attempted"] += 1
    if c6 not in members_d or c6 not in members_h:
        skipped.append(ts)
        return
    try:
        b = pd.read_csv(io.BytesIO(z.read(n)), encoding="utf-8-sig")
        qa["rows_read_raw"] += len(b)
        b = b.rename(columns={b.columns[1]: "date"})
        b["date"] = _norm_date(b["date"])
        b = b[(b["date"] >= START) & (b["date"] <= END)]
        if b.empty:
            return
        assert len(b.columns) == 18, "daily_basic列数异常"
        b = b.rename(columns={b.columns[k]: v for k, v in B_IDX.items()})
        b = b[["date"] + list(B_IDX.values())]

        d = read_member(zd, members_d[c6])
        d = d.rename(columns={"收盘": "close", "成交量": "volume",
                              "成交额": "amount", "涨跌幅": "pct_raw"})
        d = d[["date", "close", "volume", "amount", "pct_raw"]]
        h = read_member(zh, members_h[c6])[["date", "涨跌幅"]]
        h = h.rename(columns={"涨跌幅": "pct_hfq"})

        m = d.merge(h, on="date", how="left").merge(b, on="date", how="left")
        for c in m.columns:
            if c != "date":
                m[c] = pd.to_numeric(m[c], errors="coerce").astype("float32")
        m["code"] = ts
        qa["rows_kept"] += len(m)
        qa["files_ok"] += 1
        frames.append(m)
    except Exception as e:
        skipped.append(f"{ts}:{e}")


if MODE == "shard":
    T0, BUDGET, BLOCK = time.time(), 220, 400
    all_items = sorted(members_b.items())
    done_all = True
    for k in range(0, len(all_items), BLOCK):
        fp = f"data/shards/shard_{k:05d}.parquet"
        if os.path.exists(fp):
            continue
        if time.time() - T0 > BUDGET:
            print(f"[time-budget] 优雅退出于 block {k}, 再次调用继续")
            done_all = False
            break
        frames, skipped = [], []
        qa = {"files_attempted": 0, "files_ok": 0,
              "rows_read_raw": 0, "rows_kept": 0}
        for ts, (z, n) in all_items[k:k + BLOCK]:
            process_one(ts, z, n, frames, skipped, qa)
        if frames:
            shard = pd.concat(frames, ignore_index=True)
            shard.to_parquet(fp + ".tmp", index=False)
            os.replace(fp + ".tmp", fp)
            print(f"[block {k:05d}] rows={len(shard):,} ok={qa['files_ok']}"
                  f"/{qa['files_attempted']} skip={len(skipped)} "
                  f"raw={qa['rows_read_raw']:,}", flush=True)
        gc.collect()
    if done_all:
        print("[shard] 全部完成")
    sys.exit(0)

# ================= finalize =================
sh = sorted(glob.glob("data/shards/shard_*.parquet"))
print("[finalize] shards:", len(sh))
panel = pd.concat([pd.read_parquet(p) for p in sh], ignore_index=True)
gc.collect()
print(f"[QA] 合并后行数 {len(panel):,}, 股票数 {panel['code'].nunique()}")
dup = panel.duplicated(["code", "date"]).sum()
print(f"[QA] 重复(code,date): {dup} 条", "<-- 异常!" if dup else "(干净)")
if dup:
    panel = panel.drop_duplicates(["code", "date"], keep="last")
print(f"[QA] 日期范围: {panel['date'].min()} -> {panel['date'].max()}")

panel["ret"] = panel["pct_hfq"] / 100.0
fb = panel["ret"].isna()
panel.loc[fb, "ret"] = panel.loc[fb, "pct_raw"] / 100.0
panel["is_suspended"] = (panel["volume"].fillna(0) <= 0).astype("int8")

sb = pd.read_csv(f"{UP}/stock_basic.csv", encoding="utf-8-sig")
sb = sb.rename(columns={"股票代码": "code", "股票名称": "name", "行业": "industry",
                        "上市状态": "list_status", "上市日期": "list_date",
                        "企业性质": "ownership"})
sb["list_date"] = pd.to_datetime(sb["list_date"].astype(str).str[:10],
                                 errors="coerce")
sb["is_st"] = sb["name"].astype(str).str.upper().str.contains("ST").astype("int8")
sb["industry"] = sb["industry"].fillna("未知")
panel = panel.merge(sb[["code", "name", "industry", "list_status", "list_date",
                        "ownership", "is_st"]], on="code", how="left")
panel["date"] = pd.to_datetime(panel["date"])
panel = panel.sort_values(["code", "date"]).reset_index(drop=True)
panel.to_parquet("data/panel_A.parquet", index=False)
print("已保存 data/panel_A.parquet:", panel.shape)

# ---------------- 体检 ----------------
print("\n" + "=" * 28, "体检报告 (A档)", "=" * 28)
w = panel[panel["date"] >= "2021-09-01"]
by_day = w.groupby("date")["code"].count()
print(f"[1] 截面覆盖: 日均 {by_day.mean():.0f} 只, 范围 {by_day.min()}~{by_day.max()}, "
      f"交易日数 {len(by_day)}")

dl = set(sb.loc[sb["list_status"] == "退市", "code"]) | \
     set(sb.loc[sb["list_status"] == "D", "code"])
print(f"[2] 退市股: 名单 {len(dl)} 只, 窗口内有数据 "
      f"{w[w['code'].isin(dl)]['code'].nunique()} 只")

both = w.dropna(subset=["pct_raw", "pct_hfq"])
diff = (both["pct_raw"] - both["pct_hfq"]).abs()
print(f"[3] 涨跌幅互验(不复权vs后复权): 一致率 {(diff < 0.01).mean():.2%}, "
      f"不一致 {(diff >= 0.01).sum():,} 条(除权除息日属正常)")

cb = w.dropna(subset=["close", "close_b"])
cd = (cb["close"] - cb["close_b"]).abs() / cb["close_b"]
print(f"[4] 两源收盘价互验: 一致率(<0.1%) {(cd < 0.001).mean():.4%}")

miss = w[["ret", "turnover", "amount", "total_mv", "float_mv", "pb",
          "pe_ttm", "dv_ttm", "industry"]].isna().mean()
print("[5] 缺失率:", {k: round(v, 4) for k, v in miss.items()})

x = w.dropna(subset=["ret"])
print(f"[6] 收益极值: [{x['ret'].min():.3f}, {x['ret'].max():.3f}], "
      f"|ret|>21%: {(x['ret'].abs() > 0.21).sum()} 条")

idxz = zipfile.ZipFile(f"{UP}/1783193403493_指数_日_kline.zip")
idx = pd.read_csv(io.BytesIO(idxz.read("000300_日.csv")), encoding="utf-8-sig")
idx["date"] = pd.to_datetime(idx["日期"])
idx = idx[(idx["date"] >= "2021-09-01") &
          (idx["date"] <= END)].set_index("date")["收盘"].pct_change()
big = x[x["total_mv"].notna()].copy()
big["rk"] = big.groupby("date")["total_mv"].rank(ascending=False)
g = big[big["rk"] <= 300]
cap = g.groupby("date").apply(lambda d: np.average(d["ret"], weights=d["total_mv"]))
common = cap.index.intersection(idx.index)
corr = np.corrcoef(cap.loc[common].values[1:], idx.loc[common].values[1:])[0, 1]
print(f"[7] 市值前300加权 vs 沪深300指数: 日收益相关 {corr:.4f} (应>0.97)")

for evt in ["2024-02-05", "2024-02-06", "2024-04-15", "2024-04-16"]:
    dd = x[x["date"] == evt]
    if len(dd):
        print(f"[8] {evt}: 市值后1000等权 "
              f"{dd.nsmallest(1000, 'total_mv')['ret'].mean()*100:+.2f}%  "
              f"前300等权 {dd.nlargest(300, 'total_mv')['ret'].mean()*100:+.2f}%")
