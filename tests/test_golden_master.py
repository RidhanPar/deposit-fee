"""Golden master: the legacy script and the new code must agree on every fixture.

For each fixture both are run on the same input with the same frozen clock.
The output files must be identical byte for byte, and so must the counts.
The log must also be identical once the lines added by this version
(those starting "WARNING: ") are removed.

The output file name is not compared: it is a timestamp, not content.
"""

import locale

import pytest

from legacy_harness import FIXTURES, fixture_dirs, prepare_input, run_legacy, run_new

CASES = fixture_dirs()


def without_warnings(log_path):
    lines = log_path.read_bytes().splitlines(keepends=True)
    return b"".join(line for line in lines if b" WARNING: " not in line)


@pytest.mark.parametrize("case", sorted(CASES))
def test_new_matches_legacy(case, tmp_path):
    if case == "non_ascii" and locale.getpreferredencoding(False).lower() != "cp1252":
        pytest.skip("the legacy script uses the machine encoding; this check needs a cp1252 machine")
    input_dir = prepare_input(CASES[case], tmp_path)

    legacy_output, legacy_counts = run_legacy(input_dir, tmp_path)
    new_output, new_counts = run_new(input_dir, tmp_path)

    assert new_output.read_bytes() == legacy_output.read_bytes()
    assert new_counts == legacy_counts
    assert without_warnings(tmp_path / "new_log.txt") == (tmp_path / "legacy_log.txt").read_bytes()


def test_both_fail_on_empty_rates_file(tmp_path):
    input_dir = prepare_input(FIXTURES / "empty_rates", tmp_path)
    with pytest.raises(StopIteration):
        run_legacy(input_dir, tmp_path)
    with pytest.raises(ValueError, match="rates file is empty"):
        run_new(input_dir, tmp_path)
