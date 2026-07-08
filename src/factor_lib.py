# -*- coding: utf-8 -*-
"""
factor_lib.py — A股风格因子研究核心库
统一数据格式: 一张长表 panel (parquet), 每行 = (date, code) 一个股票日:
    date, code, ret, close, turnover, amount,
    total_mv, float_mv, pb, pe_ttm, dv_ttm,
    is_st, is_suspended, industry, list_date,
    roe, debt_to_assets, is_loss
真实数据由 download_tushare.py / download_akshare.py 生成同样的 schema;
模拟数据由 simulate_data.py 生成。
"""
import numpy as np
import pandas as pd

FACTORS = ["size", "value", "dividend", "momentum",
           "reversal", "volatility", "liquidity", "quality"]

# 因子方向已统一为: Q5 为多头腿, LS = Q5 - Q1
#   size      = +log(float_mv)          -> LS = 大盘 - 小盘
#   value     = +(BP, EP 复合)          -> LS = 便宜 - 贵
#   dividend  = +股息率                 -> LS = 高股息 - 低股息
#   momentum  = +(20d, 60d 复合)        -> LS = 强动量 - 弱动量
#   reversal  = -(5d, 20d 复合)         -> LS = 近期跌 - 近期涨 (反转收益)
#   volatility= -(20d, 60d 波动复合)    -> LS = 低波 - 高波
#   liquidity = +(换手/额/-Amihud 复合) -> LS = 高流动性 - 低流动性
#   quality   = +(ROE, -负债率, -亏损)  -> LS = 高质量 - 低质量


# ---------------------------------------------------------------- 原始因子
def build_raw_factors(panel: pd.DataFrame, include_st_in_quality: bool = False
                      ) -> pd.DataFrame:
    """从 panel 长表构造 8 个原始(未标准化)因子, 全部只用 t 日及之前的信息."""
    df = panel.sort_values(["code", "date"]).copy()
    g = df.groupby("code", sort=False)

    # --- 滚动收益 / 波动 (log收益累加避免 cumprod 开销) ---
    lr = np.log1p(df["ret"].fillna(0.0))
    df["_lr"] = lr
    for w in (5, 20, 60):
        df[f"cum{w}"] = g["_lr"].transform(
            lambda s, w=w: s.rolling(w, min_periods=w).sum())
    for w in (20, 60):
        df[f"vol{w}"] = g["ret"].transform(
            lambda s, w=w: s.rolling(w, min_periods=15 if w == 20 else 40).std())

    # --- 流动性: 20日均换手 / log(20日均成交额) / Amihud ---
    df["_absret_amt"] = df["ret"].abs() / df["amount"].replace(0, np.nan) * 1e8
    df["turn20"] = g["turnover"].transform(lambda s: s.rolling(20, min_periods=10).mean())
    df["amt20"] = g["amount"].transform(lambda s: s.rolling(20, min_periods=10).mean())
    df["amihud20"] = g["_absret_amt"].transform(lambda s: s.rolling(20, min_periods=10).mean())

    out = df[["date", "code", "industry"]].copy()

    # 1. 规模
    out["size"] = np.log(df["float_mv"].where(df["float_mv"] > 0))
    # 2. 价值: BP = 1/PB; EP = 1/PE(TTM, 亏损时 PE 缺失则只用 BP)
    out["_bp"] = 1.0 / df["pb"].where(df["pb"] > 0)
    out["_ep"] = 1.0 / df["pe_ttm"].where(df["pe_ttm"].abs() > 1e-6)
    # 3. 红利
    out["dividend"] = df["dv_ttm"].fillna(0.0)  # 无分红视为 0 股息率
    # 4/5. 动量、反转
    out["_mom20"], out["_mom60"] = df["cum20"], df["cum60"]
    out["_rev5"], out["_rev20"] = -df["cum5"], -df["cum20"]
    # 6. 波动 (取负 -> 低波为高分)
    out["_lv20"], out["_lv60"] = -df["vol20"], -df["vol60"]
    # 7. 流动性
    out["_turn"] = df["turn20"]
    out["_lamt"] = np.log(df["amt20"].where(df["amt20"] > 0))
    out["_illiq"] = -df["amihud20"]          # 取负: 高流动性为高分
    # 8. 质量
    out["_nodiv"] = -(df["dv_ttm"].fillna(0) <= 0).astype(float)
    out["_roe"] = df["roe"]
    out["_lev"] = -df["debt_to_assets"]
    out["_loss"] = -df["is_loss"].astype(float)
    if include_st_in_quality:
        out["_nonst"] = -df["is_st"].astype(float)
    return out


# ------------------------------------------------- 截面处理: 去极值/标准化/中性化
def _winsor_z_vec(df: pd.DataFrame, cols, key="date"):
    """按 key 分组: 1%/99% winsorize 后 zscore (全向量化)."""
    for c in cols:
        g = df.groupby(key, sort=False)[c]
        df[c] = df[c].clip(g.transform("quantile", 0.01),
                           g.transform("quantile", 0.99))
        g = df.groupby(key, sort=False)[c]
        sd = g.transform("std").replace(0, np.nan)
        df[c] = (df[c] - g.transform("mean")) / sd
    return df


def _z_vec(df, cols, key="date"):
    for c in cols:
        g = df.groupby(key, sort=False)[c]
        sd = g.transform("std").replace(0, np.nan)
        df[c] = (df[c] - g.transform("mean")) / sd
    return df


def cross_sectional_process(raw: pd.DataFrame, neutralize_industry=True
                            ) -> pd.DataFrame:
    """对每个交易日: winsorize(1%,99%) -> zscore -> 行业内去均值 -> 复合."""
    df = raw.copy()
    sub_cols = [c for c in df.columns if c.startswith("_")] + ["size", "dividend"]
    df = _winsor_z_vec(df, sub_cols)

    comp = {
        "size": ["size"],
        "value": ["_bp", "_ep"],
        "dividend": ["dividend"],
        "momentum": ["_mom20", "_mom60"],
        "reversal": ["_rev5", "_rev20"],
        "volatility": ["_lv20", "_lv60"],
        "liquidity": ["_turn", "_lamt", "_illiq"],
        "quality": [c for c in ("_roe", "_lev", "_loss", "_nonst", "_nodiv")
                    if c in df],
    }
    res = df[["date", "code", "industry"]].copy()
    for f, cols in comp.items():
        res[f] = df[cols].mean(axis=1)

    res = _z_vec(res, FACTORS)  # 复合后再次标准化

    if neutralize_industry and res["industry"].notna().any():
        for f in FACTORS:  # 行业内去均值
            res[f] = res[f] - res.groupby(["date", "industry"], sort=False
                                          )[f].transform("mean")
        res = _z_vec(res, FACTORS)
    return res


# ------------------------------------------------------------- 分组与多空收益
def quintile_ls_returns(factors: pd.DataFrame, next_ret: pd.DataFrame,
                        n_q: int = 5):
    """factors: date/code/8因子; next_ret: date/code/next_ret (t+1 日收益).
    返回 (ls_df: date x factor 多空日收益, q_rets: dict factor -> date x Q1..Q5)."""
    m = factors.merge(next_ret, on=["date", "code"], how="inner")
    m = m.dropna(subset=["next_ret"])
    ls, qtabs = {}, {}
    for f in FACTORS:
        sub = m.dropna(subset=[f])[["date", f, "next_ret"]]
        pct = sub.groupby("date", sort=False)[f].rank(pct=True)
        sub = sub.assign(q=np.minimum(np.ceil(pct * n_q), n_q).astype(int))
        tab = (sub.groupby(["date", "q"], sort=False)["next_ret"]
                  .mean().unstack("q").sort_index())
        qtabs[f] = tab
        if n_q in tab.columns and 1 in tab.columns:
            ls[f] = tab[n_q] - tab[1]
    return pd.DataFrame(ls).sort_index(), qtabs


def perf_stats(ls: pd.DataFrame) -> pd.DataFrame:
    """年化收益 / 年化波动 / IR / t 值 / 胜率."""
    out = {}
    for f in ls.columns:
        s = ls[f].dropna()
        mu, sd, n = s.mean(), s.std(), len(s)
        out[f] = {"ann_ret": mu * 252, "ann_vol": sd * np.sqrt(252),
                  "IR": mu / sd * np.sqrt(252) if sd > 0 else np.nan,
                  "t_stat": mu / sd * np.sqrt(n) if sd > 0 else np.nan,
                  "win_rate": (s > 0).mean(), "n_days": n}
    return pd.DataFrame(out).T.round(3)
