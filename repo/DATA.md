# Data sources & schema (raw data not redistributed)

Raw inputs are licensed (CSMAR; commercial daily-bar vendors) and are **not** included.
To reproduce, place the following under `raw_data/` (or set env `RAW_DIR`):

1. Per-stock daily bars, unadjusted + hfq (AKShare/EastMoney schema: 日期,股票代码,开盘,收盘,...,涨跌幅,换手率)
2. Per-stock daily_basic (Tushare schema: 交易日期, 市盈率TTM, 市净率, 股息率TTM, 总股本, 总市值, 流通市值 ...)
3. stock_basic.csv (代码/名称/行业/上市状态/上市日期/企业性质), 退市股票列表.csv
4. CSMAR: FI_T2.dta, FS_Combas.dta, FAR_Finidx.dta (含 Annodt)
5. Index daily klines (000300/000905/000852/000016; 000922.CSI/932000.CSI)
6. CFFEX daily bars per contract: IC/IF/IH/IM (contract,date,open,close,high,low,volume,amount,oi)

Pipeline order: build_real_panel.py (shard→finalize) → build_quality.py →
run_real.py (ls/ic/report) → dash_real.py → futures_basis.py → crash_attribution.py → build_long.py
