# From Micro-Caps to Dividends
### A factor-level forensic study of the 2024H1 A-share style rotation

*Re-execution & extension of my 2024 quant internship project — the question my PM asked that I couldn't fully answer then, answered now with 3.5M stock-days of data.*

**TL;DR.** In 2024H1 the A-share market rotated violently from a three-year micro-cap regime to a dividend/large-value regime. I rebuilt the episode from raw data and show it was **three forces on two clocks**: (1) a crowded small-cap complex (2023 premium **+51%, IR 4.1**) force-liquidated in February through a derivatives channel; (2) a **permanent regulatory repricing of shell value** in April; (3) a **slow dividend re-rating** running since Nov-2023 that both shocks accelerated but neither created.
**→ [Read the full report](reports/REPORT_EN.md)**

![Long-history small-cap premium](figures/smb_long_history.png)

## The three fingerprints

**February = positioning, not valuation.** Quarterly IC/IM futures basis tore from −2.6%/−3.9% (2023 median) to **−18.3%/−23.0%** while IF/IH barely moved — hedging stress sat exactly where snowball knock-ins and levered market-neutral (DMA) books lived. Cross-sectionally, Feb-5 losses loaded on size (+3.7%/σ, t=48) and **Amihud illiquidity (+1.0%/σ, t=14)** with a *zero* SOE effect (t=0.3). 1,515 limit-downs spread into mid-caps; the micro-cap-400 portfolio fell **−42% in 26 days then rebounded +27%** — the V-shape only forced selling produces.

**April = a pricing-rule change.** After the "Nine-Point Guideline" (published Fri 4/12 after close — all eight factors read ≈0 that day, confirming both the news timeline and zero look-ahead in the pipeline), the same regression flipped: the illiquidity coefficient halved while the **loss-making & non-dividend "shell" penalty doubled to −2.1%/day (t=−15.5)** and a **+1.0% SOE premium (t=9.6) appeared from nothing**. Only 361 limit-downs, 96% in the two smallest quintiles. No full recovery — a permanent risk-premium reset.

![Crash-day attribution](figures/event_attribution.png)

**The dividend re-rating was the slow variable.** +17.5% in H1, positive every month since Nov-2023, and it survives three de-confounding tests: top-1000-caps only (+13.4%, IR 2.7), **size-orthogonalized (+15.7%)**, with-ST (+18.4%). "Low-vol" fails the same test (+11.8% → +3.6% after removing size): mostly a size shadow. Behind the slow clock: Huijin's ~¥310bn+ Q1 large-cap ETF buying, the SASAC market-value-management assessment for SOEs, and bond-proxy demand for stable cash flows in a low-rate, asset-scarce macro.

## An honest negative result

A mean-reversion-weighted "fragility score" frozen at 2023-12-29 **anti-predicted** realized H1 factor returns (Spearman **−0.76**, n=8; best single component +0.38). I kept it rather than re-weighting: its failure is itself diagnostic — the rotation was **regime change, not a pendulum swing** — and it marks the honest boundary of price-based dashboards: crowding and the defensive turn were identifiable ex ante; the triggers (knock-ins, state ETF flows, regulation) were not in price data.

## Engineering notes

Survivorship-bias-free panel (5,470 stocks incl. 180 delisted; 682 days; zero duplicate keys) built from ~4GB heterogeneous vendor dumps under a 3GB-RAM constraint with resumable checkpointed ingestion and full QA reconciliation. **Two undocumented vendor defects found and repaired**: additive-style "hfq" adjustment distorting daily returns of high-dividend/low-priced names, and −50%~−75% stock-split artifacts in raw returns (1,141 days repaired). Point-in-time quarterly fundamentals on exact annual announcement dates (95%+ coverage). Residual ex-dividend bias is disclosed and biases the dividend factor **against** my thesis.

## Repository map

| Path | Contents |
|---|---|
| `reports/` | Full report (EN) + companion explainer (CN) |
| `figures/` | All 13 figures |
| `results/` | Daily long-short series (all universes/variants), monthly tables, event windows, crash-day regressions, basis series, dashboard signals |
| `src/` | Reproducible pipeline: panel builders → factor engine → dashboard → futures basis → attribution |

Raw vendor data is licensed and not redistributed — see `DATA.md` for sources and schema. Style measure only, not tradable P&L (close-to-close quintiles overstate implementability on limit days). Not investment advice.
