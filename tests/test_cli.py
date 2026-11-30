"""The program as operations run it: options, paths, exit codes, log."""

import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest

from deposit_fee.cli import run
from deposit_fee.config import Settings, build_settings
from deposit_fee.fileio import RunLog

REPO_ROOT = Path(__file__).resolve().parent.parent


def run_cli(*args, cwd):
    env = dict(os.environ, PYTHONPATH=str(REPO_ROOT / "src"))
    env.pop("DEPOSIT_FEE_HOME", None)
    return subprocess.run([sys.executable, "-m", "deposit_fee", *args],
                          cwd=cwd, env=env, capture_output=True, text=True)


def test_runs_with_defaults_and_writes_original_log_format(tmp_path):
    shutil.copytree(REPO_ROOT / "input", tmp_path / "input")
    result = run_cli("--settle-seconds", "0", cwd=tmp_path)

    assert result.returncode == 0, result.stdout + result.stderr
    assert len(list((tmp_path / "output").glob("fees_*.csv"))) == 1
    lines = (tmp_path / "log.txt").read_text(encoding="cp1252").splitlines()
    stamp = r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d(\.\d{6})? "
    assert re.fullmatch(stamp + "processing accounts.csv", lines[0])
    assert re.fullmatch(stamp + "done. processed=8 skipped=1 errors=1", lines[-2])
    assert re.fullmatch(stamp + "WARNING: 1 row.s. in other currencies ignored, not in the counts above",
                        lines[-1])
    assert any("WARNING: account SE1150000000050111237: status 'closed'" in line for line in lines)


def test_paths_from_options(tmp_path):
    shutil.copytree(REPO_ROOT / "input", tmp_path / "in")
    result = run_cli("--input-dir", str(tmp_path / "in"), "--output-dir", str(tmp_path / "out"),
                     "--log-file", str(tmp_path / "logs" / "run.log"), "--settle-seconds", "0",
                     cwd=tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr
    assert list((tmp_path / "out").glob("fees_*.csv"))
    assert (tmp_path / "logs" / "run.log").exists()


@pytest.mark.parametrize("args, code, log_text", [
    pytest.param(["--settle-seconds", "0"], 1, "something went wrong", id="missing-input-folder"),
    pytest.param(["--no-such-option"], 2, None, id="bad-option"),
])
def test_exit_codes(args, code, log_text, tmp_path):
    result = run_cli(*args, cwd=tmp_path)
    assert result.returncode == code
    if log_text:
        log = (tmp_path / "log.txt").read_text(encoding="cp1252")
        assert log_text in log and "FileNotFoundError" in log


def test_file_name_time_is_taken_at_write_time(tmp_path):
    # The original named the file after the clock at write time, after the
    # 2 second pause per file. The run reads the clock at start and at write.
    shutil.copytree(REPO_ROOT / "input", tmp_path / "input")
    times = iter([datetime(2026, 6, 15, 7, 0, 0), datetime(2026, 6, 15, 7, 0, 2)])
    settings = Settings(tmp_path / "input", tmp_path / "output", tmp_path / "log.txt", settle_seconds=0)
    _, output = run(settings, lambda: next(times), RunLog(settings.log_file))
    assert output.name == "fees_20260615070002.csv"


def test_option_beats_environment_beats_default(tmp_path):
    env = {"DEPOSIT_FEE_HOME": str(tmp_path / "home")}
    settings = build_settings(input_dir=str(tmp_path / "cli_input"), env=env)
    assert settings.input_dir == tmp_path / "cli_input"
    assert settings.output_dir == tmp_path / "home" / "output"
    assert settings.log_file == tmp_path / "home" / "log.txt"
    assert build_settings(env={}).input_dir == Path.cwd() / "input"
