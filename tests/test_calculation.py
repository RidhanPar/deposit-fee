"""Behaviour of the fee rules, including the awkward cases.

Several tests pin behaviour that looks wrong. They are named "keeps_..." and
DESIGN.md explains why the behaviour was kept. If the business decides to
change one, the matching test is the one to update.
"""

import math
from datetime import date

import pytest

from deposit_fee.calculation import (calculate_fee, calculate_fees, get_rate, parse_balance,
                                     parse_opened, parse_tiers, total_fees)

TODAY = date(2026, 6, 15)
TIERS = [(0.0, 0.0), (100000.0, 0.35), (1000000.0, 0.55), (5000000.0, 0.80)]


def account(acct="A1", balance="1000000", status="ACTIVE", opened="2019-03-14", ccy="EUR"):
    return [acct, "Customer", balance, status, opened, ccy]


# --- amounts --------------------------------------------------------------

@pytest.mark.parametrize("raw, expected", [
    ("1 250 000", 1250000.0),
    ("2.450.000,75", 2450000.75),
    ("99999.99", 99999.99),
    ("150000,50", 150000.5),
    ("1 250 000,50", 1250000.5),
    (" 310000 ", 310000.0),
])
def test_parse_balance_formats(raw, expected):
    assert parse_balance(raw) == expected


def test_empty_balance_is_int_zero():
    # int, not float: the output shows "0", as the original did
    assert parse_balance("") == 0 and type(parse_balance("")) is int
    assert parse_balance("   ") == 0


@pytest.mark.parametrize("raw", ["n/a", "abc", "1.250.000", "1,250,000"])
def test_unreadable_balance_raises(raw):
    with pytest.raises(ValueError):
        parse_balance(raw)


def test_keeps_reading_dot_as_decimal_point():
    # "1.250" in European notation means 1250. The original reads 1.25.
    assert parse_balance("1.250") == 1.25


def test_keeps_accepting_python_float_spellings():
    assert parse_balance("100_000") == 100000.0
    assert math.isnan(parse_balance("NaN"))


# --- tiers ------------------------------------------------------------------

@pytest.mark.parametrize("balance, rate", [
    (99999.99, 0.0), (100000, 0.35), (100000.01, 0.35),
    (999999.99, 0.35), (1000000, 0.55), (1000000.01, 0.55),
    (4999999.99, 0.55), (5000000, 0.80), (50000000, 0.80),
    (-1, 0.0),
])
def test_tier_boundaries_are_inclusive(balance, rate):
    assert get_rate(balance, TIERS) == rate


def test_no_tiers_means_rate_zero():
    assert get_rate(1000000, []) == 0.0


def test_parse_tiers_sorts_unsorted_rows():
    rows = [["tier_min", "rate_pct"], ["5000000", "0.80"], ["0", "0.00"], ["100000", "0.35"]]
    tiers, rejected = parse_tiers(rows)
    assert tiers == [(0.0, 0.0), (100000.0, 0.35), (5000000.0, 0.80)]
    assert rejected == []


def test_parse_tiers_returns_bad_rows_instead_of_hiding_them():
    rows = [["tier_min", "rate_pct"], ["0", "0.00"], ["abc", "0.10"], ["100000", "0,35"], [], ["200000"]]
    tiers, rejected = parse_tiers(rows)
    assert tiers == [(0.0, 0.0)]
    assert rejected == [["abc", "0.10"], ["100000", "0,35"], [], ["200000"]]


def test_parse_tiers_fails_on_empty_file():
    with pytest.raises(ValueError):
        parse_tiers([])


# --- dates and the half fee ---------------------------------------------------

@pytest.mark.parametrize("raw, expected", [
    ("2019-03-14", date(2019, 3, 14)),
    ("14.02.2021", date(2021, 2, 14)),
    (" 2026-02-02 ", date(2026, 2, 2)),
    ("not available", None),
    ("", None),
    ("2026/03/01", None),
])
def test_parse_opened(raw, expected):
    assert parse_opened(raw) == expected


def test_half_fee_in_the_year_the_account_was_opened():
    assert calculate_fee(1000000, 0.55, date(2026, 1, 1), TODAY) == 229.17
    assert calculate_fee(1000000, 0.55, date(2025, 12, 31), TODAY) == 458.33


def test_keeps_half_fee_tied_to_calendar_year_of_today():
    # Same account, opened December 2025: half fee in 2025, full fee from 1 January.
    opened = date(2025, 12, 1)
    assert calculate_fee(1000000, 0.55, opened, date(2025, 12, 31)) == 229.17
    assert calculate_fee(1000000, 0.55, opened, date(2026, 1, 1)) == 458.33


def test_keeps_full_fee_when_date_unreadable():
    assert calculate_fee(1000000, 0.55, None, TODAY) == 458.33


# --- minimum fee ------------------------------------------------------------

@pytest.mark.parametrize("balance, expected", [
    (118800, 0),    # 0.99 -> 0
    (119400, 0),    # 0.995 rounds to 0.99 in float -> 0
    (119401, 1.0),  # 0.99501 rounds up to 1.00 -> kept
    (120000, 1.0),  # exactly 1.00 -> kept
])
def test_fees_below_one_become_zero(balance, expected):
    assert calculate_fee(balance, 0.01, None, TODAY) == expected


def test_minimum_fee_applies_after_halving():
    assert calculate_fee(237600, 0.01, date(2026, 3, 1), TODAY) == 0


# --- status, currency and row shape -----------------------------------------

@pytest.mark.parametrize("status, charged", [
    ("ACTIVE", True),
    ("CLOSED", False),
    ("closed", True),   # kept: only exact "CLOSED" is skipped
    ("Blocked", False),
    ("BLOCKED", False),
    (" BLOCKED", True),  # kept: status is not trimmed
])
def test_status_rules(status, charged):
    run = calculate_fees([account(status=status)], TIERS, TODAY)
    assert (run.processed == 1) == charged
    assert run.skipped == (0 if charged else 1)


def test_lowercase_closed_is_charged_but_warned():
    run = calculate_fees([account(acct="X1", status="closed")], TIERS, TODAY)
    assert run.rows[0][4] == 458.33
    assert any("X1" in w and "closed" in w for w in run.warnings)


@pytest.mark.parametrize("ccy, charged", [("EUR", True), (" EUR ", True), ("SEK", False), ("eur", False)])
def test_currency_rules(ccy, charged):
    run = calculate_fees([account(ccy=ccy)], TIERS, TODAY)
    assert run.processed == (1 if charged else 0)


def test_other_currency_rows_are_not_in_the_original_counts():
    run = calculate_fees([account(ccy="SEK")], TIERS, TODAY)
    assert (run.processed, run.skipped, run.errors) == (0, 0, 0)
    assert run.other_currency == 1


def test_currency_written_as_received():
    run = calculate_fees([account(ccy=" EUR ")], TIERS, TODAY)
    assert run.rows[0][5] == " EUR "


def test_short_and_blank_rows_are_errors():
    run = calculate_fees([["A1", "Short", "50000", "ACTIVE"], [], account()], TIERS, TODAY)
    assert (run.processed, run.errors) == (1, 2)
    assert len(run.warnings) == 2


def test_empty_balance_row_is_still_written():
    run = calculate_fees([account(balance="")], TIERS, TODAY)
    assert run.rows == [["A1", "Customer", 0, 0.0, 0, "EUR"]]
    assert run.processed == 1


def test_no_rows():
    run = calculate_fees([], TIERS, TODAY)
    assert run.rows == [] and total_fees(run.rows) == 0


# --- total ------------------------------------------------------------------

def test_total_sums_rounded_fees_then_rounds_again():
    rows = [["a", "", 0, 0, 0.1, "EUR"], ["b", "", 0, 0, 0.2, "EUR"]]
    assert total_fees(rows) == 0.3  # 0.1 + 0.2 is 0.30000000000000004 before rounding
