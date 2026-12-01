"""Fee rules. Pure functions: no files, no clock, no logging.

Every rule here reproduces the original script (legacy/main.py) exactly,
including behaviour that looks wrong. DESIGN.md lists those cases.
Money stays as float on purpose, so results match the original to the cent.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import cast

from deposit_fee.errors import DepositFeeError

ACCOUNT_COLUMNS = 6
DATE_FORMATS = ("%Y-%m-%d", "%d.%m.%Y")

Tier = tuple[float, float]  # (tier_min, rate_pct)
OutputRow = list[str | float]  # [account, customer, balance, rate, fee, currency]


def parse_amount(s: str) -> float:
    """Read a formatted amount with spaces, dots or commas.

    >>> parse_amount("2.450.000,75")
    2450000.75
    >>> parse_amount("")
    0
    """
    s = s.strip().replace(" ", "")
    if s == "":
        return 0  # int on purpose: the output then shows "0", as before
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    return float(s)


def parse_balance(raw: str) -> float:
    """Read a balance the way the original did. Raises ValueError if unreadable.

    The quick path runs first, so "1.250" becomes 1.25, not 1250.

    >>> parse_balance("1 250 000")
    1250000.0
    >>> parse_balance("1.250")
    1.25
    """
    try:
        return float(raw.replace(",", "."))
    except ValueError:
        return parse_amount(raw)


def parse_opened(raw: str) -> date | None:
    """Return the opening date, or None if it is in neither known format.

    >>> parse_opened("14.02.2021")
    datetime.date(2021, 2, 14)
    >>> parse_opened("not available") is None
    True
    """
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(raw.strip(), fmt).date()
        except ValueError:
            pass
    return None


def parse_tiers(rows: Sequence[Sequence[str]]) -> tuple[list[Tier], list[Sequence[str]]]:
    """Turn rates.csv rows (header first) into sorted tiers, plus the rows that could not be read.

    Unreadable rows are still left out, as before, but returned so they can be logged.

    >>> parse_tiers([["tier_min", "rate_pct"], ["100000", "0.35"], ["0", "0.00"], ["abc", "1"]])
    ([(0.0, 0.0), (100000.0, 0.35)], [['abc', '1']])
    """
    if not rows:
        raise DepositFeeError(
            "rates file is empty: rates.csv has no rows at all. Restore the fee tier table and run again."
        )
    tiers: list[Tier] = []
    rejected: list[Sequence[str]] = []
    for row in rows[1:]:
        try:
            tiers.append((float(row[0]), float(row[1])))
        except (ValueError, IndexError):
            rejected.append(row)
    tiers.sort()
    return tiers, rejected


def get_rate(balance: float, tiers: Sequence[Tier]) -> float:
    """Rate of the highest tier whose minimum the balance reaches (>=).

    >>> get_rate(100000, [(0.0, 0.0), (100000.0, 0.35)])
    0.35
    """
    r = 0.0
    for t in tiers:
        if balance >= t[0]:
            r = t[1]
    return r


def calculate_fee(balance: float, rate: float, opened: date | None, today: date) -> float:
    """Monthly fee: half in the calendar year of opening, and 0 if under 1 after rounding.

    >>> calculate_fee(1000000, 0.55, None, date(2026, 6, 15))
    458.33
    >>> calculate_fee(1000000, 0.55, date(2026, 1, 1), date(2026, 6, 15))
    229.17
    """
    fee = balance * rate / 100 / 12
    if opened is not None and opened.year == today.year:
        fee = fee / 2
    fee = round(fee, 2)
    if fee < 1:
        fee = 0  # int on purpose, see parse_amount
    return fee


@dataclass
class FeeRun:
    """The result of applying the fee rules: output rows, counts and warnings."""

    rows: list[OutputRow] = field(default_factory=list)
    processed: int = 0
    skipped: int = 0
    errors: int = 0
    other_currency: int = 0  # not part of the original counts
    warnings: list[str] = field(default_factory=list)


def calculate_fees(rows: Sequence[Sequence[str]], tiers: Sequence[Tier], today: date,
                   currency: str = "EUR") -> FeeRun:
    """Apply the fee rules to account rows (headers already removed), in the original order."""
    run = FeeRun()
    for row in rows:
        if len(row) < ACCOUNT_COLUMNS:
            run.errors += 1
            run.warnings.append(f"row {row!r} has {len(row)} column(s), counted as error")
            continue
        acct, cust, bal_raw, status, opened_raw, ccy = row[:ACCOUNT_COLUMNS]

        # Only exact "CLOSED" is skipped, but "BLOCKED" in any case is.
        if status == "CLOSED" or status.upper() == "BLOCKED":
            run.skipped += 1
            continue
        if ccy.strip() != currency:
            run.other_currency += 1
            continue
        try:
            balance = parse_balance(bal_raw)
        except ValueError:
            run.errors += 1
            run.warnings.append(f"account {acct}: balance {bal_raw!r} not readable, counted as error")
            continue

        if status.strip().upper() == "CLOSED":
            run.warnings.append(f"account {acct}: status {status!r} is not treated as CLOSED, fee charged")
        if bal_raw.strip() == "":
            run.warnings.append(f"account {acct}: empty balance treated as 0")
        opened = parse_opened(opened_raw)
        if opened is None:
            run.warnings.append(f"account {acct}: opening date {opened_raw!r} not recognised, no half fee")

        rate = get_rate(balance, tiers)
        fee = calculate_fee(balance, rate, opened, today)
        run.rows.append([acct, cust, balance, rate, fee, ccy])
        run.processed += 1
    return run


def total_fees(rows: Sequence[OutputRow]) -> float:
    """Sum of the already rounded fees, rounded again, as before.

    >>> total_fees([["A1", "x", 0, 0.0, 0.1, "EUR"], ["A2", "x", 0, 0.0, 0.2, "EUR"]])
    0.3
    """
    total: float = 0
    for r in rows:
        total = total + cast(float, r[4])  # column 4 is always the fee
    return round(total, 2)
