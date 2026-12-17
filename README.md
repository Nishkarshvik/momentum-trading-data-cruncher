# Momentum Trading Data Cruncher

An open-source quantitative equity screening, fundamental verification, VCP/base analysis, and position-sizing tool built around **Mark Minervini's SEPA (Specific Entry Point Analysis)** and **8-Point Trend Template** strategy.

## Core Strategy Pillars

1. **8-Point Trend Template (`TT1`–`TT8`)**
   - Stage 2 uptrend verification using 50-DMA, 150-DMA, 200-DMA, 200-DMA 1-month slope, 52-week high/low proximity, and Relative Strength vs. market benchmarks (`Nifty 50` / `S&P 500`).
2. **VCP & Supply Dry-Up Analytics**
   - 10-day and 20-day price range tightness, 14-day ATR%, and 5D/50D volume ratio checks near breakout pivots.
3. **Multi-Quarter Growth & Margin Inflection**
   - Revenue & EPS YoY acceleration (`Q-2 → Q-1 → Q0`), annual/TTM growth, OPM/NPM expansion (bps), ROCE, and institutional shareholding flows.
4. **Risk-Managed Position Sizing**
   - Automated stop-loss placement (tighter of 10-day swing low and 50-DMA buffers, capped at max loss threshold), risk-based & weight-capped share sizing, and `1R` / `2R` / `3R` trade management targets.

## Status

Initial repository setup. Tool architecture and modules are currently being built.
