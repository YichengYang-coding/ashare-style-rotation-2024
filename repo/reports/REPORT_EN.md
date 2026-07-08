# From Micro-Caps to Dividends: A Factor-Level Forensic Study of the 2024H1 A-Share Style Rotation

*Retrospective analysis on full-market daily data · Signal window 2021-09 to 2023-12 · Event window 2024-01 to 2024-06*

---

## Executive summary

In the first half of 2024, the A-share market rotated violently from a three-year micro-cap regime into a dividend / large-cap-value regime. Using a panel of 5,470 stocks (3.5m stock-days, delisted names included), 141 index-futures contracts, and point-in-time quarterly financials, we reconstruct the rotation at the factor level and show that it was not one event but **three distinct forces operating on two different clocks**:

1. **A crowded trade unwound (fast clock, February).** The equal-weight small-minus-big premium had returned +23.5%, +26.2% and **+51.0% (IR 4.1)** in 2021, 2022 and 2023 — a Sharpe too good to remain uncrowded. When CSI-500/1000-linked snowball products hit knock-in levels and levered market-neutral (DMA) books deleveraged, the hedge pressure appeared exactly where the theory says it should: the annualized discount of quarterly IC/IM futures tore from a 2023 baseline of −2.6%/−3.9% to **−18.3%/−23.0%** between Jan 15 and Feb 8, while IF/IH were only mildly affected. The micro-cap 400 portfolio lost **−42.0%** from Jan 2 to Feb 7, then rebounded **+27.2%** by mid-March once forced selling ended — the V-shape signature of a positioning event, not a repricing.
2. **A pricing rule changed (fast clock, April).** The State Council's "Nine-Point Guideline" (published after close on Friday, Apr 12) tightened delisting and dividend requirements. Factor returns on Apr 12 itself were ≈0 across the board — confirming both the news timeline and the absence of look-ahead in our pipeline — and the shock arrived Monday. Unlike February, the April selloff was targeted: the cross-sectional penalty on the **loss-making & non-dividend-paying ("shell") flag doubled to −2.10% per day (t = −15.5)** while the illiquidity penalty halved, and a **+1.00% (t = 9.6) same-day SOE premium appeared** that had been exactly zero (t = 0.3) in February. Micro-caps fell another −14.8% over Apr 12–16 and, unlike February, did not fully recover.
3. **A slow re-rating of dividend/value/quality ran underneath both.** The dividend long-short earned **+17.5%** in 2024H1 (value +14.3%, quality +13.4%) and had already turned positive month after month from November 2023. It survives every de-confounding test we throw at it: within the top-1000 caps alone (+13.4%, IR 2.7 over the full year), after orthogonalization to size (+15.7%), and with ST stocks included (+18.4%). Low-volatility, by contrast, loses two-thirds of its 2024H1 return once size is removed (+11.8% → +3.6%): the "low-vol rally" was largely the small-cap crash wearing a different label; the dividend re-rating was not.

The answer to the original question — *why did the style flip from small-caps to dividends?* — is therefore: a leverage-and-derivatives unwind destroyed the small-cap trade in days; a regulatory regime change repriced shell value permanently in April; and a policy-plus-macro tailwind (SOE market-value management assessments, Central Huijin's estimated ¥310bn+ of predominantly large-cap ETF purchases in Q1, and bond-proxy demand for stable cash flows in a low-rate, asset-scarce economy) had been re-rating dividend payers since late 2023. The crashes accelerated a rotation that was already underway; they did not create it.

---

## 1. Data and methodology

**Universe & window.** All A-shares including 180 names that delisted inside the window (survivorship bias addressed); daily data 2021-08 to 2024-06 for the core study, extended to 2016 for the crowding analysis (8.2m stock-days). Baseline filters: suspended days, ST names and stocks listed <60 trading days excluded; robustness runs include ST.

**Factors.** Eight standard factors — size, value (BP/EP), dividend (trailing yield), momentum (20d/60d), reversal (−5d/−20d), volatility (−σ20/−σ60), liquidity (turnover, log-amount, −Amihud), quality (ROE, −leverage, −loss flag, −no-dividend flag; −ST flag in the with-ST runs) — winsorized at 1/99%, z-scored and industry-demeaned daily, sorted into quintiles at close of day *t* with equal-weight returns measured on day *t+1*, long-short defined so Q5 is the conventional long leg (size = large−small; volatility = low−high; etc.). All long-short series are indexed by realization date, so event studies are alignment-exact.

**Point-in-time financials.** Quarterly fundamentals enter on precise annual-report announcement dates (97–100% coverage) plus statutory deadlines (+1 day) for interim reports; coverage 95%+ of stock-days.

**Data hygiene worth disclosing.** The vendor's raw daily returns are naïve close/close (no corporate-action adjustment) and its "hfq" series uses additive adjustment that distorts daily returns of high-dividend and low-priced names. We therefore use the raw exchange percentage change as the primary return, repair 1,141 stock-split artifact days using the adjusted series, and accept that **cash dividends are not added back on ex-dividend days — which biases our dividend factor *downward*; the true dividend long-short in 2024H1 is somewhat stronger than reported here.** Remaining approximations: ST status proxied by current security names; industry classification is current membership; quintile close-to-close returns overstate implementability on limit-down days (the series is a style measure, not a tradable P&L).

---

## 2. The setup: how the crowding built (2016–2023)

The small-cap premium is not new, and it has crashed before. Annual equal-weight Q1−Q5 premium (ex-ST, ex-new):

| Year | Premium | IR | Regime |
|---|---|---|---|
| 2016 | +44.1% | 3.8 | shell-speculation era |
| **2017** | **−32.3%** | −2.3 | "Nifty-50" blue-chip year — precedent for violent reversal |
| 2018–2020 | +15% / +4% / −8% | weak | institutionalization, core-asset era |
| 2021 | +23.5% | 1.3 | quant expansion begins |
| 2022 | +26.2% | 1.7 | DMA leverage builds |
| **2023** | **+51.0%** | **4.1** | peak crowding |
| 2024H1 | −16.5% | — | the unwind |

A premium delivering IR 4 on two thousand liquid-ish names is itself the strongest crowding signal available: it attracts exactly the levered, homogeneous strategies (index-enhanced, market-neutral, DMA) whose forced exit later defined February. The 2017 episode shows the reversal risk was not hypothetical — when the policy/flow regime flips, this premium can lose 30%+ in a year.

## 3. What was knowable on 2023-12-29 — and what was not

We froze all information at 2023-12-29 and computed the dashboard specified ex-ante: recent 20/60/120-day factor returns, 1-year percentiles, drawdowns, cross-correlations of the risky legs, trend flags and IC dynamics. The honest scorecard:

**What the dashboard saw.** The dividend and value 60-day trends had already turned positive (the defensive rotation was underway since November); the size leg was in a historic stretch (60-day −21.6% for large-minus-small, i.e., small-caps still accelerating); and the 2016–2023 record above marked the trade as crowded.

**What it could not do.** A composite "fragility score" as specified — dominated by mean-reversion terms — ranked the 2024H1 winners **backwards** (Spearman −0.76 vs realized): it scored dividend/value last precisely because they had already run, and momentum/liquidity first because they were beaten down. No single price-based component achieved reliable ranking power either (best: raw 120-day factor momentum at +0.38, with n = 8). The February trigger — knock-ins, DMA margin calls, Huijin's intervention — lived outside price data entirely. **The correct claim is therefore risk identification, not point forecasting:** the dashboard could say "this trade is crowded, stretched, and a defensive rotation has begun," but not "it breaks on February 5th."

## 4. February: the liquidity spiral

Three independent instruments agree on the mechanism.

**The derivatives fingerprint.** Annualized basis of quarterly contracts, 2023 median vs deepest print in Jan 15–Feb 8: IM **−3.9% → −23.0%**, IC **−2.6% → −18.3%**, versus IF −8.5% and IH −4.4%. The stress concentrated precisely on the CSI-500/1000 contracts where snowball hedging and neutral-strategy shorts live. A generic panic would have widened all four together.

**The cross-sectional fingerprint.** OLS of Feb 5 stock returns (ex-ST, ex-new) on standardized characteristics: size **+3.67%/σ (t = 48)**, Amihud illiquidity **+1.04%/σ (t = 14)**, shell flag only −1.08%, dividend yield +0.40%/σ, and SOE status **+0.04% (t = 0.3) — exactly zero**. Forced sellers did not ask about ownership or fundamentals; they sold what was small and hard to sell. The reversal factor's −8.30% on Feb 5 (past losers crushed further) is the classic momentum-crash signature of a margin cascade.

**The breadth fingerprint.** 1,515 stocks hit limit-down on Feb 5, spreading into the *middle* capitalization quintiles (Q2: 491, Q3: 416 — more than the smallest quintile's 368): the contagion of "sell what you still can." The micro-cap 400 portfolio fell −42.0% from Jan 2 to Feb 7 and rebounded +27.2% by Mar 15 once Huijin's Feb 6 announcement (extending ETF purchases beyond CSI-300) and the end of forced deleveraging removed the seller. A V-shape of this speed is the signature of positioning, not valuation.

## 5. April: the repricing

The Nine-Point Guideline changed what small-cap equity *is*: with stricter delisting and dividend requirements, the embedded option value of shells (reverse-merger potential, speculative floats) shrank permanently. The data records this as a change in *who* got sold. Versus February, the same regression on Apr 15 shows the illiquidity coefficient halved (+0.54), the **shell-flag penalty doubled (−2.10%, t = −15.5)**, and an SOE premium of **+1.00% (t = 9.6)** appeared from nothing — the market simultaneously punishing policy-targeted shells and sheltering under the SOE market-value-management umbrella. Limit-downs numbered only 361 and 96% sat in the two smallest quintiles: targeted, not contagious. The regulator's Apr 16 clarification ("delisting criteria do not target small-caps per se") stabilized prices, but the micro-cap index did not round-trip the way it had in March — consistent with a permanent risk-premium reset rather than a temporary dislocation. Notably, our factor system dates the shock to Apr 15/16 with Apr 12 flat — the announcement landed after Friday's close, and the repricing waited for Monday's open.

## 6. The dividend re-rating: the slow variable

Dividend's +17.5% in 2024H1 was not manufactured by the crashes. Its monthly long-short had been positive continuously from Nov 2023 and it accelerated after the Nine Points (Apr: +4.2%). It survives every de-confounding test: within top-1000 caps (+13.4% H1; IR 2.7 over the full year), after size-orthogonalization (+15.7%), and with ST included (+18.4%). Volatility fails the same tests (+11.8% → +3.6% orthogonalized), identifying "low-vol" as mostly a size shadow in this episode. The economics behind the slow clock, from public information: Central Huijin's estimated ¥310bn+ Q1 ETF purchases concentrated in CSI-300/SSE-50 vehicles; the SASAC market-value-management assessment giving central SOEs a standing incentive to deliver shareholder returns; and a low-rate, asset-scarce macro in which stable-cash-flow equities (banks, coal, utilities, telecoms) trade as bond proxies. Wind's H1 style tallies (large-value +13.7%, small-growth −14.6%, banks +19.7%) are the index-level shadow of the same factor movements.

## 7. Robustness

Including ST stocks changes no conclusion and strengthens quality (H1 +13.4% → +17.4%; in the bottom-1000 pool quality IR roughly doubles) — consistent with the policy shock loading on the lowest-quality tail. Real point-in-time fundamentals raise the quality factor's full-window IR from 0.69 (proxy) to 1.04 without moving any other factor (a useful pipeline cross-check). Size-orthogonalization preserves dividend/value/quality and reversal while halving momentum and volatility — the rotation's core is a quality-yield repricing, not merely the inverse of the size crash.

## 8. Conclusions and limitations

**Conclusion.** The 2024H1 rotation = (i) the fast, violent liquidation of a three-year crowded small-cap complex, triggered through the derivatives channel and resolved within weeks; (ii) a fast, permanent regulatory repricing of shell value in April; and (iii) a slow, policy-and-macro-driven re-rating of dividend/quality assets that predated both shocks and outlived them. Ex ante, the crowding and the defensive turn were visible in the data by end-2023; the timing and the triggers were not — they arrived through derivatives mechanics and policy, which is precisely where price-based dashboards go blind.

**Limitations.** Dividend add-back is omitted on ex-div days (dividend results conservative); ST history proxied by current names; industry membership is current; equal-weight quintile returns assume execution at limit prices; interim fundamentals use statutory-deadline lags; the fragility-score inference rests on n = 8 factors and is treated qualitatively; ETF share flows and OTC-derivative outstanding are cited from public reporting rather than recomputed.

*Appendix: all figures (`smb_long_history`, `basis_timeline`, `cum_ls_*`, `heatmap_*`, `rolling20_full`, `event_day_bars`, `event_attribution`, `limit_down_waves`, `microcap_vs_benchmarks`, `fragility_dashboard`, `oos_validation`), daily long-short CSVs for every configuration, event-window and regression tables, and the full pipeline code accompany this report.*
