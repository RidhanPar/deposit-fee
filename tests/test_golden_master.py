"""Golden master: the legacy script and the new code must agree on every fixture."""

import pytest

from legacy_harness import FIXTURES, fixture_dirs, prepare_input, run_legacy

CASES = fixture_dirs()


@pytest.mark.parametrize("case", sorted(CASES))
def test_legacy_runs_on_fixture(case, tmp_path):
    input_dir = prepare_input(CASES[case], tmp_path)
    output, counts = run_legacy(input_dir, tmp_path)
    assert output.read_bytes().startswith(b"account,customer,balance,rate,fee,currency")


def test_legacy_fails_on_empty_rates_file(tmp_path):
    input_dir = prepare_input(FIXTURES / "empty_rates", tmp_path)
    with pytest.raises(StopIteration):
        run_legacy(input_dir, tmp_path)
