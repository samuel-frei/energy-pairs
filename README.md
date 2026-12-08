# Intraday pairs trading in US energy stocks

A backtest of an intraday pairs-trading rule on US-listed energy stocks, using WRDS TAQ quotes for January 2026. Nothing here places orders. The results are a backtest on one month of data, not a forecast.

**Result.** The rule finds real mean reversion: over the 18 test days the chosen pairs made money before costs. But the edge, about 2 bps a trade, is smaller than the bid-ask spread a trade pays, about 4 bps, so the portfolio lost money after costs.

## The rule

For a pair of stocks A and B, checked every second (following the pairs-trading procedure in Aldridge 2013, ch. 8):

1. **Hedge ratio.** β is the slope of A's 1-minute log returns on B's, fitted on 2 January and held for the month.
2. **Signal.** z is the spread, log mid(A) − β · log mid(B), against its mean and standard deviation over the trailing 30 minutes.
3. **Entry.** When z > 2, sell A and buy B; when z < −2, buy A and sell B. Leg A is $10,000 and leg B is β × $10,000.
4. **Exit.** When z reaches or crosses 0. No decisions before 09:35, no entries after 15:45, and anything open at 15:55 is closed.
5. **Fills.** One second after each decision, buying at the ask and selling at the bid.

**Choosing the pairs.** The rule runs on all 435 pairs of 30 energy stocks on 2 and 5 January, and the 10 with the highest net profit are kept. They are then tested on the other 18 trading days of January (6–30 January), which played no part in choosing them.

## Results

From `notebooks/pairs.ipynb`. Profits are in basis points of the capital in both legs.

| | Before costs (midquote) | After costs (bid and ask) |
|---|---|---|
| Pairs profitable on 2 and 5 January, of 435 | 168 | 13 |
| 10 chosen pairs, test total (equal capital) | +529 bps | −416 bps |
| Per trade, test (2,414 trades) | +2.19 bps | −1.72 bps |
| Test days positive | | 5 of 18 |
| Chosen pairs profitable in the test | 10 of 10 | 3 of 10 |

## Layout

| Path | Contents |
|---|---|
| `notebooks/pairs.ipynb` | The whole study: the rule, loading quotes, choosing the pairs, the test and the results |
| `scripts/pull_nbbo.py` | Pulls and cleans the quotes from WRDS |
| `data/` | The quote files. Not in the repository: WRDS data is licensed, and the files are several GB. |

## Getting the data

You need a WRDS account with access to TAQ. Put your password in `~/.pgpass` (see the WRDS documentation); each connection also needs a Duo approval. Then pull January 2026 for the 30 stocks into the two folders the notebook reads:

```bash
export WRDS_USERNAME=<your username>
uv run scripts/pull_nbbo.py --start 2026-01-01 --end 2026-01-31 --out data/wrds_nbbo_energy_2026_01 \
    --symbols APA BKR BP COP CTRA CVX DINO DK DVN EOG EQT EXE FANG HAL KMI MPC OKE OXY PBF PSX SLB TPL TRGP VLO WMB XOM
uv run scripts/pull_nbbo.py --start 2026-01-01 --end 2026-01-31 --out data/wrds_nbbo_energy_intl_2026_01 \
    --symbols EQNR SHEL SU TTE
```

Each trading day is saved as one parquet file. Days already pulled are skipped, so an interrupted pull can be restarted.

**Cleaning.** `pull_nbbo.py` reads WRDS's complete NBBO table and keeps regular trading hours (09:30–16:00 ET), each stock's main listing, and the quote conditions that Holden and Jacobsen (2014) treat as giving a valid best bid and offer. The notebook then drops crossed quotes and puts the quotes on a 1-second grid, where each row holds the last quote before it.

## Setup

```bash
uv sync
```

Then open `notebooks/pairs.ipynb` in Jupyter or VS Code with the project's `.venv` kernel, and run it from the `notebooks/` folder. It takes about a minute.

## Limits

- **One month.** The test is 18 days: plenty of seconds, but few days for judging profit.
- **The hedge ratios come from one day** and are held for the month.
- **Costs left out:** exchange fees and rebates, price impact, short borrowing and feed latency. Each would lower the results.
- **Fills are modelled:** every order fills in full one second after the decision, at the quoted bid or ask.

## Reference

Aldridge, I. (2013). Statistical arbitrage strategies. Chapter 8 in *High-Frequency Trading: A Practical Guide to Algorithmic Strategies and Trading Systems*, 2nd ed. Wiley.
