"""Command line entry point: parse options, run, return an exit code.

Exit codes: 0 success, 1 the run failed (details in the log), 2 bad options.
"""

import argparse
import time
from datetime import datetime

from deposit_fee.calculation import calculate_fees, parse_tiers, total_fees
from deposit_fee.config import DEFAULT_SETTLE_SECONDS, HOME_ENV_VAR, build_settings
from deposit_fee.fileio import (RATES_FILE, close_logging, find_account_files, read_csv,
                                setup_logging, write_output)


def parse_args(argv=None):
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


def run(settings, now, logger):
    """Do one fee run. Returns (FeeRun, output path). Raises on failure."""
    tiers, rejected = parse_tiers(read_csv(settings.input_dir / RATES_FILE))
    for row in rejected:
        logger.warning("%s row %r ignored, not a valid tier", RATES_FILE, row)
    if not tiers:
        logger.warning("%s has no valid tiers, every fee will be 0", RATES_FILE)

    rows = []
    for path in find_account_files(settings.input_dir):
        logger.info("processing %s", path.name)
        time.sleep(settings.settle_seconds)  # kept from the original: "let the network share settle"
        rows.extend(read_csv(path)[1:])

    result = calculate_fees(rows, tiers, now.date(), settings.currency)
    for message in result.warnings:
        logger.warning(message)

    output = write_output(result.rows, total_fees(result.rows), settings.output_dir, now,
                          settings.currency)
    logger.info("wrote %s", output.name)
    logger.info("done. processed=%d skipped=%d errors=%d",
                result.processed, result.skipped, result.errors)
    if result.other_currency:
        logger.info("not counted above: %d row(s) in other currencies ignored",
                    result.other_currency)
    return result, output


def main(argv=None):
    args = parse_args(argv)
    settings = build_settings(args.input_dir, args.output_dir, args.log_file, args.settle_seconds)
    logger = setup_logging(settings.log_file)
    try:
        run(settings, datetime.now(), logger)
        return 0
    except Exception:
        logger.exception("run failed")
        return 1
    finally:
        close_logging(logger)
