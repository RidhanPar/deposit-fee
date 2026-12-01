"""Reading input files, writing the output file, and the run log.

Named fileio rather than io so it is never confused with the standard library.

Every file uses cp1252, the encoding the original script got by default on the
operations team's Windows machines. Stating it means the result no longer
depends on the machine's settings. Newline handling is the same as the
original: inputs and the log use Python's default, the output uses newline="".
"""

import csv
import os
from collections.abc import Callable, Sequence
from datetime import datetime
from pathlib import Path

from deposit_fee.calculation import OutputRow
from deposit_fee.errors import DepositFeeError

ENCODING = "cp1252"
RATES_FILE = "rates.csv"
OUTPUT_HEADER = ["account", "customer", "balance", "rate", "fee", "currency"]


def read_csv(path: Path) -> list[list[str]]:
    """Read every row of a CSV file as lists of strings, header included."""
    with open(path, encoding=ENCODING) as f:
        return list(csv.reader(f))


def read_rates(input_dir: Path) -> list[list[str]]:
    """Read rates.csv from the input folder. Stops the run with a clear message if it is missing."""
    path = input_dir / RATES_FILE
    try:
        return read_csv(path)
    except FileNotFoundError as error:
        raise DepositFeeError(
            f"Fee tier table not found: {path}. Put {RATES_FILE} in the input folder and run again."
        ) from error


def find_account_files(input_dir: Path) -> list[Path]:
    """Every .csv in the input folder except rates.csv, in directory order.

    Stops the run with a clear message if the input folder does not exist.
    """
    try:
        names = os.listdir(input_dir)
    except FileNotFoundError as error:
        raise DepositFeeError(
            f"Input folder not found: {input_dir}. Check the --input-dir option or the DEPOSIT_FEE_HOME setting."
        ) from error
    return [input_dir / name for name in names if name.endswith(".csv") and name != RATES_FILE]


def write_output(rows: Sequence[OutputRow], total: float, output_dir: Path, now: datetime,
                 currency: str) -> Path:
    """Write fees_<timestamp>.csv (header, rows, blank line, TOTAL) and return its path.

    Example: a run at 07:30:00 on 15 June 2026 writes fees_20260615073000.csv.
    """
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

    The file is opened once, when the RunLog is created, and must be closed
    with close() (or by using it in a with block). It is line buffered, so
    each line reaches the file as soon as it is written, even if the run crashes.
    """

    def __init__(self, path: Path, clock: Callable[[], datetime] = datetime.now) -> None:
        self.path = path
        self.clock = clock
        path.parent.mkdir(parents=True, exist_ok=True)
        self._file = open(path, "a", encoding=ENCODING, buffering=1)

    def info(self, msg: str) -> None:
        """Print msg and append "<date time> msg" to the log.

        Example: "2026-06-15 07:30:00 processing accounts.csv".
        """
        print(msg)
        self._file.write(str(self.clock()) + " " + msg + "\n")

    def warning(self, msg: str) -> None:
        """Log msg with "WARNING: " in front."""
        self.info("WARNING: " + msg)

    def close(self) -> None:
        """Close the log file."""
        self._file.close()

    def __enter__(self) -> "RunLog":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()
