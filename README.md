# Intraday pairs trading in US energy stocks

Backtest of an intraday pairs-trading rule on US energy stocks, using WRDS TAQ quotes for January 2026.

- `notebooks/pairs.ipynb`: the rule, choosing the pairs, and the test
- `scripts/pull_nbbo.py`: pulls and cleans the quotes from WRDS

## Data

The data isn't included (WRDS data is licensed). With WRDS access and your password in `~/.pgpass`:

```bash
export WRDS_USERNAME=<your username>
uv run scripts/pull_nbbo.py --start 2026-01-01 --end 2026-01-31 --out data/wrds_nbbo_energy_2026_01 \
    --symbols APA BKR BP COP CTRA CVX DINO DK DVN EOG EQT EXE FANG HAL KMI MPC OKE OXY PBF PSX SLB TPL TRGP VLO WMB XOM
uv run scripts/pull_nbbo.py --start 2026-01-01 --end 2026-01-31 --out data/wrds_nbbo_energy_intl_2026_01 \
    --symbols EQNR SHEL SU TTE
```

## Setup

```bash
uv sync
```

Run the notebook from `notebooks/` with the project's `.venv` kernel.
