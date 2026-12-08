"""Pull regular-hours NBBO from WRDS TAQ into a parquet cache, one file per trading day.

Reads WRDS's complete NBBO (`taqmsec.complete_nbbo_YYYYMMDD`) and keeps regular hours (09:30-16:00 ET), each
symbol's main listing (no suffix), and the quote conditions Holden and Jacobsen (2014) treat as giving a valid
NBBO. Each day is written as `<out>/YYYY-MM-DD.parquet` with the columns DATE, TS (US Eastern, nanoseconds),
EX ("NBBO"), SYM_ROOT, BID, ASK and QU_SEQNUM, the same names as `data/quotes.parquet`. Days already in the
cache are skipped, and an interrupted pull leaves no partial file.

Give your WRDS username with --username or the WRDS_USERNAME environment variable. The password comes from
~/.pgpass; each connection also needs a Duo approval. Rows are streamed with COPY on
the underlying psycopg2 connection, which is faster than `wrds.raw_sql` (and that does not work with pandas 3).

    WRDS_USERNAME=<your username> uv run scripts/pull_nbbo.py --symbols BP CVX XOM --start 2026-01-01 --end 2026-01-31 \
        --out data/wrds_nbbo
"""

import argparse
import io
import os
import time
from pathlib import Path

import duckdb
import pandas as pd

WRDS_LIBRARY = "taqmsec"
WRDS_USERNAME = os.environ.get("WRDS_USERNAME")  # or pass --username

# Holden and Jacobsen (2014): quote conditions that give a valid NBBO
VALID_QU_COND = ("A", "B", "H", "O", "R", "W")

_db = None


def wrds_cursor(username=WRDS_USERNAME):
    """Cursor on the WRDS PostgreSQL server. Connects on first use, which needs a Duo approval."""
    global _db
    if _db is None:
        import wrds

        _db = wrds.Connection(wrds_username=username)
    return _db.connection.connection.cursor()  # the psycopg2 connection under SQLAlchemy


def nbbo_columns(day):
    """Column names of one day's complete_nbbo table: check these if a pull fails on a column name."""
    with wrds_cursor() as cur:
        cur.execute("select column_name from information_schema.columns where table_schema = %s and table_name = %s",
                    (WRDS_LIBRARY, f"complete_nbbo_{pd.Timestamp(day):%Y%m%d}"))
        return [name for (name,) in cur.fetchall()]


def nbbo_days(start, end):
    """Trading days from `start` to `end` that have a complete_nbbo table on WRDS."""
    with wrds_cursor() as cur:
        cur.execute("select table_name from information_schema.tables where table_schema = %s", (WRDS_LIBRARY,))
        names = [name for (name,) in cur.fetchall() if name.startswith("complete_nbbo_")]
    days = pd.to_datetime([name.removeprefix("complete_nbbo_") for name in names], format="%Y%m%d", errors="coerce")
    return sorted(d for d in days.dropna() if pd.Timestamp(start) <= d <= pd.Timestamp(end))


def pull_nbbo_day(day, symbols, out):
    """Regular-hours NBBO for `symbols` on one day, saved to `out`."""
    symbol_list = ", ".join(f"'{s}'" for s in symbols)
    conditions = ", ".join(f"'{c}'" for c in VALID_QU_COND)
    sql = f"""
        copy (
            select (extract(epoch from time_m) * 1000000)::bigint * 1000 + coalesce(time_m_nano, 0) as ns,
                   sym_root, best_bid, best_ask,
                   row_number() over () as seq  -- the table has no sequence number; keep the order it is stored in
            from {WRDS_LIBRARY}.complete_nbbo_{day:%Y%m%d}
            where sym_root in ({symbol_list}) and (sym_suffix is null or sym_suffix = '')
              and time_m >= '09:30:00' and time_m < '16:00:00' and qu_cond in ({conditions})
        ) to stdout with (format csv, header)
    """
    buffer = io.BytesIO()
    with wrds_cursor() as cur:
        cur.copy_expert(sql, buffer)
    buffer.seek(0)
    raw = pd.read_csv(buffer, dtype={"sym_root": str})
    quotes = pd.DataFrame({
        "DATE": day.date(),
        "TS": day + pd.to_timedelta(raw["ns"], unit="ns"),  # US Eastern time, to the nanosecond
        "EX": "NBBO",                                        # one "exchange": the national best bid and offer
        "SYM_ROOT": raw["sym_root"],
        "BID": raw["best_bid"].astype(float),
        "ASK": raw["best_ask"].astype(float),
        "QU_SEQNUM": raw["seq"],                             # orders records with the same TS
    })
    path = out / f"{day:%Y-%m-%d}.parquet"
    partial = path.with_suffix(".partial")
    duckdb.sql(f"copy quotes to '{partial}' (format parquet)")
    partial.rename(path)  # only complete days get the final name
    return quotes


def pull_nbbo(symbols, start, end, out):
    """Pull every trading day from `start` to `end` that is not already in `out`."""
    out.mkdir(parents=True, exist_ok=True)
    days = nbbo_days(start, end)
    todo = [d for d in days if not (out / f"{d:%Y-%m-%d}.parquet").exists()]
    print(f"{len(days)} trading days, {len(days) - len(todo)} cached, {len(todo)} to pull", flush=True)
    for n, day in enumerate(todo, 1):
        started = time.perf_counter()
        quotes = pull_nbbo_day(day, symbols, out)
        print(f"  {n}/{len(todo)}  {day.date()}  {len(quotes):,} rows  {time.perf_counter() - started:.0f}s", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--symbols", nargs="+", required=True, help="ticker roots, e.g. BP CVX XOM")
    parser.add_argument("--start", required=True, help="first day, YYYY-MM-DD")
    parser.add_argument("--end", required=True, help="last day, YYYY-MM-DD")
    parser.add_argument("--out", type=Path, required=True, help="cache directory, one parquet file per day")
    parser.add_argument("--username", default=WRDS_USERNAME, help="WRDS username (default: $WRDS_USERNAME)")
    args = parser.parse_args()
    if not args.username:
        parser.error("give your WRDS username with --username or the WRDS_USERNAME environment variable")
    wrds_cursor(args.username).close()  # connect once up front, so the Duo prompt comes first
    pull_nbbo(args.symbols, args.start, args.end, args.out)
