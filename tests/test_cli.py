"""The program as operations run it: options, paths, exit codes, log."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

from deposit_fee.config import build_settings

REPO_ROOT = Path(__file__).resolve().parent.parent


def run_cli(*args, cwd, env_extra=None):
    env = dict(os.environ, PYTHONPATH=str(REPO_ROOT / "src"))
    env.pop("DEPOSIT_FEE_HOME", None)
    env.update(env_extra or {})
    return subprocess.run([sys.executable, "-m", "deposit_fee", *args],
                          cwd=cwd, env=env, capture_output=True, text=True)


def test_runs_with_defaults_from_current_folder(tmp_path):
    shutil.copytree(REPO_ROOT / "input", tmp_path / "input")
    result = run_cli("--settle-seconds", "0", cwd=tmp_path)

    assert result.returncode == 0, result.stdout + result.stderr
    assert len(list((tmp_path / "output").glob("fees_*.csv"))) == 1
    log = (tmp_path / "log.txt").read_text()
    assert "done. processed=8 skipped=1 errors=1" in log
    assert "status 'closed' is not treated as CLOSED" in log
    assert "1 row(s) in other currencies ignored" in log


def test_paths_from_options(tmp_path):
    shutil.copytree(REPO_ROOT / "input", tmp_path / "in")
    result = run_cli("--input-dir", str(tmp_path / "in"), "--output-dir", str(tmp_path / "out"),
                     "--log-file", str(tmp_path / "logs" / "run.log"), "--settle-seconds", "0",
                     cwd=tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr
    assert list((tmp_path / "out").glob("fees_*.csv"))
    assert (tmp_path / "logs" / "run.log").exists()


def test_failed_run_exits_non_zero_and_logs_the_reason(tmp_path):
    result = run_cli("--settle-seconds", "0", cwd=tmp_path)  # no input folder
    assert result.returncode == 1
    log = (tmp_path / "log.txt").read_text()
    assert "run failed" in log and "FileNotFoundError" in log


def test_bad_option_exits_with_2(tmp_path):
    assert run_cli("--no-such-option", cwd=tmp_path).returncode == 2


def test_option_beats_environment_beats_default(tmp_path):
    env = {"DEPOSIT_FEE_HOME": str(tmp_path / "home")}
    settings = build_settings(input_dir=str(tmp_path / "cli_input"), env=env)
    assert settings.input_dir == tmp_path / "cli_input"
    assert settings.output_dir == tmp_path / "home" / "output"
    assert settings.log_file == tmp_path / "home" / "log.txt"

    default = build_settings(env={})
    assert default.input_dir == Path.cwd() / "input"
