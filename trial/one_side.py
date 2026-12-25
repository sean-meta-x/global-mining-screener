"""Run the daily refresh of the checkout in the current directory on a copy of the station DB, with Yahoo's answers
saved by the first side and replayed by the second. Nothing is uploaded or committed.

    MARKET=ca python one_side.py save|replay ANSWERS.pkl
"""
import logging
import pickle
import sqlite3
import sys

sys.path.insert(0, ".")
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
mode, path = sys.argv[1:3]

import config
import scheduler.jobs as jobs

if mode == "save":
    real_all, real_spot, kept = jobs.fetch_all, jobs.fetch_spot_prices, {}

    def fetch_all(tickers):
        df = real_all(tickers)
        kept["all"] = df.copy()
        pickle.dump(kept, open(path, "wb"))
        return df

    def fetch_spot_prices():
        kept["spot"] = real_spot()
        return kept["spot"]
else:
    kept = pickle.load(open(path, "rb"))

    def fetch_all(tickers):
        df = kept["all"]
        gone = [t for t in tickers if t not in df.index]
        print("only in the old universe:", len(gone), gone)
        return df.loc[[t for t in tickers if t in df.index]].copy()

    def fetch_spot_prices():
        return kept["spot"]

jobs.fetch_all, jobs.fetch_spot_prices = fetch_all, fetch_spot_prices
jobs.run_daily_refresh()
c = sqlite3.connect(config.DB_PATH)
c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
c.close()
