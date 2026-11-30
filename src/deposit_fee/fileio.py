"""Reading input files, writing the output file, and the run log.

Named fileio rather than io so it is never confused with the standard library.

Every file uses cp1252, the encoding the original script got by default on the
operations team's Windows machines. Stating it means the result no longer
depends on the machine's settings. Newline handling is the same as the
original: inputs and the log use Python's default, the output uses newline="".
"""

import csv
import os
from datetime import datetime

ENCODING = "cp1252"
RATES_FILE = "rates.csv"
OUTPUT_HEADER = ["account", "customer", "balance", "rate", "fee", "currency"]


def read_csv(path):
    with open(path, encoding=ENCODING) as f:
        return list(csv.reader(f))


def find_account_files(input_dir):
    """Every .csv in the input folder except rates.csv, in directory order."""
    return [input_dir / name for name in os.listdir(input_dir)
            if name.endswith(".csv") and name != RATES_FILE]


def write_output(rows, total, output_dir, now, currency):
    """Write fees_<timestamp>.csv and return its path."""
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"fees_{now:%Y%m%d%H%M%S}.csv"
    with open(path, "w", newline="", encoding=ENCODING) as f:
        w = csv.writer(f)
        w.writerow(OUTPUT_HEADER)
        w.writerows(rows)
        w.writerow([])
        w.writerow(["TOTAL", "", "", "", total, currency])
    return path


class RunLog:
    """Print each message and append it to the log file, in the original format:
    str(datetime.now()) + " " + message. Lines added by this version start
    with "WARNING: " so they are easy to find and to filter out.
    """

    def __init__(self, path, clock=datetime.now):
        self.path = path
        self.clock = clock
        path.parent.mkdir(parents=True, exist_ok=True)

    def info(self, msg):
        print(msg)
        with open(self.path, "a", encoding=ENCODING) as f:
            f.write(str(self.clock()) + " " + msg + "\n")

    def warning(self, msg):
        self.info("WARNING: " + msg)
