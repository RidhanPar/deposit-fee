"""Golden master: the legacy script and the new code must agree on every fixture.

Outputs are compared byte for byte. Only the file name differs between runs,
because it carries a timestamp; with the clock frozen both names are equal
anyway, but the comparison does not rely on that.
"""

import pytest

from legacy_harness import FIXTURES, fixture_dirs, prepare_input, run_legacy, run_new

CASES = fixture_dirs()


@pytest.mark.parametrize("case", sorted(CASES))
def test_new_output_matches_legacy(case, tmp_path):
    input_dir = prepare_input(CASES[case], tmp_path)

    legacy_output, legacy_counts = run_legacy(input_dir, tmp_path)
    new_output, new_counts = run_new(input_dir, tmp_path)

    assert new_output.read_bytes() == legacy_output.read_bytes()
    assert new_counts == legacy_counts


def test_both_fail_on_empty_rates_file(tmp_path):
    input_dir = prepare_input(FIXTURES / "empty_rates", tmp_path)
    with pytest.raises(StopIteration):
        run_legacy(input_dir, tmp_path)
    with pytest.raises(ValueError, match="rates file is empty"):
        run_new(input_dir, tmp_path)
