"""Fee rules. Pure functions: no files, no clock, no logging.

Every rule here reproduces the original script (legacy/main.py) exactly,
including behaviour that looks wrong. DESIGN.md lists those cases.
Money stays as float on purpose, so results match the original to the cent.
"""

from dataclasses import dataclass, field
from datetime import date, datetime

ACCOUNT_COLUMNS = 6
DATE_FORMATS = ("%Y-%m-%d", "%d.%m.%Y")


def parse_amount(s):
    """Read a formatted amount such as "1 250 000" or "2.450.000,75"."""
    s = s.strip().replace(" ", "")
    if s == "":
        return 0  # int on purpose: the output then shows "0", as before
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    return float(s)


def parse_balance(raw):
    """Read a balance the way the original did. Raises ValueError if unreadable.

    The quick path runs first, so "1.250" becomes 1.25, not 1250.
    """
    try:
        return float(raw.replace(",", "."))
    except ValueError:
        return parse_amount(raw)


def parse_opened(raw):
    """Return the opening date, or None if it is in neither known format."""
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(raw.strip(), fmt).date()
        except ValueError:
            pass
    return None


def parse_tiers(rows):
    """Turn rates.csv rows (header first) into sorted (tier_min, rate_pct) pairs.

    Rows that cannot be read are returned separately instead of being lost,
    so the caller can log them. They are still left out, as before.
    """
    if not rows:
        raise ValueError("rates file is empty")
    tiers = []
    rejected = []
    for row in rows[1:]:
        try:
            tiers.append((float(row[0]), float(row[1])))
        except (ValueError, IndexError):
            rejected.append(row)
    tiers.sort()
    return tiers, rejected


def get_rate(balance, tiers):
    """Rate of the highest tier whose minimum the balance reaches (>=)."""
    r = 0.0
    for t in tiers:
        if balance >= t[0]:
            r = t[1]
    return r


def calculate_fee(balance, rate, opened, today):
    """Monthly fee. Half fee in the calendar year the account was opened.

    Fees below 1 after rounding become 0 (a minimum fee rule).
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
    rows: list = field(default_factory=list)
    processed: int = 0
    skipped: int = 0
    errors: int = 0
    other_currency: int = 0  # not part of the original counts
    warnings: list = field(default_factory=list)


def calculate_fees(rows, tiers, today, currency="EUR"):
    """Apply the fee rules to account rows (headers already removed)."""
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


def total_fees(rows):
    """Sum of the already rounded fees, rounded again, as before."""
    total = 0
    for r in rows:
        total = total + r[4]
    return round(total, 2)
