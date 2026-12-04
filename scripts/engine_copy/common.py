import duckdb, os, pandas as pd, sys
pd.set_option('display.width', 250); pd.set_option('display.max_rows', 500)
def connect(base, db=None):
    con = duckdb.connect(db or ':memory:')
    con.sql(f"SET threads={int(os.environ.get('CR_DUCKDB_THREADS', '4'))}; SET enable_progress_bar=false")
    if os.environ.get('CR_DUCKDB_MEMORY'): con.sql(f"SET memory_limit='{os.environ['CR_DUCKDB_MEMORY']}'")
    if os.environ.get('CR_DUCKDB_TEMP'):
        os.makedirs(os.environ['CR_DUCKDB_TEMP'], exist_ok=True)
        con.sql(f"SET temp_directory='{os.environ['CR_DUCKDB_TEMP']}'")
    def T(n):
        p = os.path.join(base, n + '.csv')
        return f"read_csv('{p}', escape='\\', quote='\"', header=true, delim=',', all_varchar=true, strict_mode=false, ignore_errors=true)"
    return con, T
def q(con, sql, w=60, show=True):
    df = con.sql(sql).fetchdf()
    if show: print(df.to_string(max_colwidth=w)); print()
    return df
