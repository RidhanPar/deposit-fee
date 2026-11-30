"""Reading input files, writing the output file, and logging.

Named fileio rather than io so it is never confused with the standard library.
Files are opened the same way as the original (platform default encoding),
so the bytes written match the original output.
"""

import csv
import logging
import os
import sys

RATES_FILE = "rates.csv"
OUTPUT_HEADER = ["account", "customer", "balance", "rate", "fee", "currency"]
LOGGER_NAME = "deposit_fee"


def read_csv(path):
    with open(path) as f:
        return list(csv.reader(f))


def find_account_files(input_dir):
    """Every .csv in the input folder except rates.csv, in directory order."""
    return [input_dir / name for name in os.listdir(input_dir)
            if name.endswith(".csv") and name != RATES_FILE]


def write_output(rows, total, output_dir, now, currency):
    """Write fees_<timestamp>.csv and return its path."""
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"fees_{now:%Y%m%d%H%M%S}.csv"
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(OUTPUT_HEADER)
        w.writerows(rows)
        w.writerow([])
        w.writerow(["TOTAL", "", "", "", total, currency])
    return path


def setup_logging(log_file):
    """Log to the console and append to log_file, as the original did."""
    log_file.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    file_handler = logging.FileHandler(log_file, mode="a")
    file_handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
    logger.addHandler(file_handler)
    logger.addHandler(console)
    return logger


def close_logging(logger):
    for handler in list(logger.handlers):
        handler.close()
        logger.removeHandler(handler)
