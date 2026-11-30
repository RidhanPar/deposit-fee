"""Behaviour of the fee rules, including the awkward cases.

Cases marked "kept" pin behaviour that looks wrong but was kept on purpose.
DESIGN.md explains why. If the business changes a rule, that case is the one
to update.
"""

from datetime import date

import pytest

from deposit_fee.calculation import (calculate_fee, calculate_fees, get_rate, parse_balance,
                                     parse_opened, parse_tiers, total_fees)

TODAY = date(2026, 6, 15)
TIERS = [(0.0, 0.0), (100000.0, 0.35), (1000000.0, 0.55), (5000000.0, 0.80)]


def account(acct="A1", balance="1000000", status="ACTIVE", opened="2019-03-14", ccy="EUR"):
    return [acct, "Customer", balance, status, opened, ccy]


@pytest.mark.parametrize("raw, expected", [
    ("1 250 000", 1250000.0),
    ("2.450.000,75", 2450000.75),
    ("99999.99", 99999.99),
    ("150000,50", 150000.5),
    ("1 250 000,50", 1250000.5),
    (" 310000 ", 310000.0),
    ("", 0),                 # int 0, so the output shows "0" as before
    ("   ", 0),
    ("1.250", 1.25),         # kept: a European reader means 1250
    ("100_000", 100000.0),   # kept: Python's float() allows underscores
    ("NaN", float("nan")),   # kept: makes the TOTAL nan
])
def test_parse_balance(raw, expected):
    # repr() also checks int 0 versus float 0.0, and matches nan with nan
    assert repr(parse_balance(raw)) == repr(expected)


@pytest.mark.parametrize("raw", ["n/a", "abc", "1.250.000", "1,250,000"])
def test_unreadable_balance_raises(raw):
    with pytest.raises(ValueError):
        parse_balance(raw)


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


@pytest.mark.parametrize("tiers, balance, rate", [
    (TIERS, 99999.99, 0.0),
    (TIERS, 100000, 0.35),
    (TIERS, 100000.01, 0.35),
    (TIERS, 999999.99, 0.35),
    (TIERS, 1000000, 0.55),
    (TIERS, 1000000.01, 0.55),
    (TIERS, 4999999.99, 0.55),
    (TIERS, 5000000, 0.80),
    (TIERS, 50000000, 0.80),
    (TIERS, -1, 0.0),
    ([], 1000000, 0.0),
])
def test_get_rate_tier_boundaries(tiers, balance, rate):
    assert get_rate(balance, tiers) == rate


@pytest.mark.parametrize("rows, tiers, rejected", [
    pytest.param([["tier_min", "rate_pct"], ["5000000", "0.80"], ["0", "0.00"], ["100000", "0.35"]],
                 [(0.0, 0.0), (100000.0, 0.35), (5000000.0, 0.80)], [], id="unsorted"),
    pytest.param([["tier_min", "rate_pct"], ["0", "0.00"], ["abc", "0.10"], ["100000", "0,35"], [], ["200000"]],
                 [(0.0, 0.0)], [["abc", "0.10"], ["100000", "0,35"], [], ["200000"]], id="bad-rows"),
])
def test_parse_tiers(rows, tiers, rejected):
    assert parse_tiers(rows) == (tiers, rejected)


def test_parse_tiers_fails_on_empty_file():
    with pytest.raises(ValueError):
        parse_tiers([])


@pytest.mark.parametrize("balance, rate, opened, today, fee", [
    pytest.param(1000000, 0.55, date(2026, 1, 1), TODAY, 229.17, id="half-fee-opened-1-jan"),
    pytest.param(1000000, 0.55, date(2025, 12, 31), TODAY, 458.33, id="full-fee-opened-last-year"),
    pytest.param(1000000, 0.55, date(2025, 12, 1), date(2025, 12, 31), 229.17, id="kept-calendar-year-31-dec"),
    pytest.param(1000000, 0.55, date(2025, 12, 1), date(2026, 1, 1), 458.33, id="kept-calendar-year-1-jan"),
    pytest.param(1000000, 0.55, None, TODAY, 458.33, id="kept-full-fee-when-date-unreadable"),
    pytest.param(118800, 0.01, None, TODAY, 0, id="min-fee-0.99-becomes-0"),
    pytest.param(119400, 0.01, None, TODAY, 0, id="min-fee-0.995-rounds-down-to-0"),
    pytest.param(119401, 0.01, None, TODAY, 1.0, id="min-fee-0.99501-rounds-up-to-1"),
    pytest.param(120000, 0.01, None, TODAY, 1.0, id="min-fee-exactly-1-kept"),
    pytest.param(237600, 0.01, date(2026, 3, 1), TODAY, 0, id="min-fee-applies-after-halving"),
])
def test_calculate_fee(balance, rate, opened, today, fee):
    assert repr(calculate_fee(balance, rate, opened, today)) == repr(fee)


@pytest.mark.parametrize("status, charged", [
    ("ACTIVE", True),
    ("CLOSED", False),
    ("closed", True),    # kept: only exact "CLOSED" is skipped
    ("Blocked", False),
    ("BLOCKED", False),
    (" BLOCKED", True),  # kept: status is not trimmed
])
def test_status_rules(status, charged):
    run = calculate_fees([account(status=status)], TIERS, TODAY)
    assert (run.processed, run.skipped) == ((1, 0) if charged else (0, 1))


@pytest.mark.parametrize("ccy, processed, other_currency", [
    ("EUR", 1, 0),
    (" EUR ", 1, 0),  # accepted, and written to the output as received
    ("SEK", 0, 1),    # kept: not in processed, skipped or errors
    ("eur", 0, 1),
])
def test_currency_rules(ccy, processed, other_currency):
    run = calculate_fees([account(ccy=ccy)], TIERS, TODAY)
    assert (run.processed, run.skipped, run.errors, run.other_currency) == (processed, 0, 0, other_currency)
    if processed:
        assert run.rows[0][5] == ccy


@pytest.mark.parametrize("rows, errors, written", [
    pytest.param([["A1", "Short", "50000", "ACTIVE"]], 1, [], id="short-row"),
    pytest.param([[]], 1, [], id="blank-line"),
    pytest.param([account() + ["extra"]], 0, [["A1", "Customer", 1000000.0, 0.55, 458.33, "EUR"]],
                 id="extra-column-ignored"),
    pytest.param([account(balance="n/a")], 1, [], id="unreadable-balance"),
    pytest.param([account(balance="")], 0, [["A1", "Customer", 0, 0.0, 0, "EUR"]],
                 id="kept-empty-balance-written-as-0"),
])
def test_row_shapes_and_counts(rows, errors, written):
    run = calculate_fees(rows, TIERS, TODAY)
    assert (run.processed, run.errors) == (len(written), errors)
    assert repr(run.rows) == repr(written)


@pytest.mark.parametrize("row, text", [
    (account(acct="X1", status="closed"), "status 'closed' is not treated as CLOSED, fee charged"),
    (account(acct="X1", balance=""), "empty balance treated as 0"),
    (account(acct="X1", opened="not available"), "opening date 'not available' not recognised"),
    (account(acct="X1", balance="n/a"), "balance 'n/a' not readable"),
    (["X1", "Short"], "has 2 column(s), counted as error"),
])
def test_suspicious_rows_produce_a_warning(row, text):
    run = calculate_fees([row], TIERS, TODAY)
    assert len(run.warnings) == 1
    assert "X1" in run.warnings[0] and text in run.warnings[0]


@pytest.mark.parametrize("fees, total", [
    pytest.param([], 0, id="no-rows-int-zero"),
    pytest.param([0.1, 0.2], 0.3, id="sum-of-rounded-fees-rounded-again"),
])
def test_total_fees(fees, total):
    rows = [["a", "", 0, 0, fee, "EUR"] for fee in fees]
    assert repr(total_fees(rows)) == repr(total)
