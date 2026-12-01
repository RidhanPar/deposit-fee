"""Command line entry point: parse options, run, return an exit code.

Exit codes: 0 success, 1 the run failed (details in the log), 2 bad options.
"""

import argparse
import time
import traceback
from collections.abc import Callable, Sequence
from datetime import datetime
from pathlib import Path

from deposit_fee.calculation import FeeRun, calculate_fees, parse_tiers, total_fees
from deposit_fee.config import DEFAULT_SETTLE_SECONDS, HOME_ENV_VAR, Settings, build_settings
from deposit_fee.errors import DepositFeeError
from deposit_fee.fileio import RATES_FILE, RunLog, find_account_files, read_csv, read_rates, write_output


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Read the command-line options.

    Example: ["--input-dir", "D:/fees/input", "--settle-seconds", "0"].
    """
    parser = argparse.ArgumentParser(
        prog="deposit-fee",
        description="Calculate monthly deposit fees from the daily account export.",
        epilog=f"Defaults are relative to {HOME_ENV_VAR} if set, otherwise the "
               "folder holding the .exe, otherwise the current folder.",
    )
    parser.add_argument("--input-dir", help="folder with rates.csv and account files (default: input)")
    parser.add_argument("--output-dir", help="folder for fees_<timestamp>.csv (default: output)")
    parser.add_argument("--log-file", help="log file, appended to (default: log.txt)")
    parser.add_argument("--settle-seconds", type=float, default=DEFAULT_SETTLE_SECONDS,
                        help="pause before reading each account file (default: 2)")
    return parser.parse_args(argv)


def run(settings: Settings, clock: Callable[[], datetime], log: RunLog) -> tuple[FeeRun, Path]:
    """Do one fee run and return the result and the output path. Raises on failure.

    clock is a function returning the current time. It is read once at the
    start for "today", and again at write time for the file name, as before.
    """
    today = clock().date()
    account_files = find_account_files(settings.input_dir)  # listed before the rates, as the original did
    tiers, rejected = parse_tiers(read_rates(settings.input_dir))
    for row in rejected:
        log.warning(f"{RATES_FILE} row {row!r} ignored, not a valid tier")
    if not tiers:
        log.warning(f"{RATES_FILE} has no valid tiers, every fee will be 0")
    if not account_files:
        log.warning(f"no account files found in {settings.input_dir}, the fee file will be empty")

    rows: list[list[str]] = []
    for path in account_files:
        log.info("processing " + path.name)
        time.sleep(settings.settle_seconds)  # kept from the original: "let the network share settle"
        rows.extend(read_csv(path)[1:])

    result = calculate_fees(rows, tiers, today, settings.currency)
    for message in result.warnings:
        log.warning(message)

    output = write_output(result.rows, total_fees(result.rows), settings.output_dir, clock(),
                          settings.currency)
    log.info("wrote " + output.name)
    return result, output


def main(argv: Sequence[str] | None = None) -> int:
    """Run from the command line and return the exit code: 0 success, 1 failed, 2 bad options."""
    args = parse_args(argv)
    settings = build_settings(args.input_dir, args.output_dir, args.log_file, args.settle_seconds)
    log = RunLog(settings.log_file)  # opened once for the whole run
    try:
        try:
            result, _ = run(settings, datetime.now, log)
        except DepositFeeError as error:
            # Same first line as the original, then the plain-English reason, then the details.
            log.info("something went wrong\n" + str(error) + "\n" + traceback.format_exc().rstrip())
            return 1
        except Exception:
            # Same first line as the original, now followed by the details.
            log.info("something went wrong\n" + traceback.format_exc().rstrip())
            return 1
        log.info("done. processed=" + str(result.processed) + " skipped=" + str(result.skipped)
                 + " errors=" + str(result.errors))
        if result.other_currency:
            log.warning(f"{result.other_currency} row(s) in other currencies ignored, not in the counts above")
        return 0
    finally:
        log.close()  # also on failure
