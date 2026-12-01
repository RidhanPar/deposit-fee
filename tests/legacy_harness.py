"""Run the untouched legacy script, and the new code, against the same input.

The legacy script hard-codes Windows paths and reads the clock, so it cannot
be run as-is. Instead of editing it, we load a fresh copy of the module and
replace a few of its module-level names before calling it:

- INPUT_DIR, OUTPUT_DIR, LOGFILE point at a temporary folder.
- datetime is swapped for a subclass whose now() returns a fixed moment.
- time is swapped for a stub whose sleep() returns at once.
- On non-Windows machines, open() translates the hard-coded "\\" separator.

A fresh module is loaded for every run because the legacy script keeps its
results and counts in module-level globals, and process() has a mutable
default argument. Reusing one module would leak rows between runs.
"""

import builtins
import importlib.util
import os
import shutil
import uuid
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

from deposit_fee.cli import run
from deposit_fee.config import Settings
from deposit_fee.fileio import RunLog

REPO_ROOT = Path(__file__).resolve().parent.parent
LEGACY_SCRIPT = REPO_ROOT / "legacy" / "main.py"
FIXTURES = Path(__file__).resolve().parent / "fixtures"

# A fixed "now" so the half-fee rule (opened this calendar year) is deterministic.
FROZEN_NOW = datetime(2026, 6, 15, 7, 30, 0)


def frozen_datetime(moment):
    class FrozenDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return moment

    return FrozenDatetime


def _open_with_os_separator(path, *args, **kwargs):
    return builtins.open(str(path).replace("\\", os.sep), *args, **kwargs)


def load_legacy_module():
    name = "legacy_main_" + uuid.uuid4().hex
    spec = importlib.util.spec_from_file_location(name, LEGACY_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def prepare_input(source_dir, work_dir):
    """Copy a fixture folder into work_dir/input and return that path."""
    input_dir = Path(work_dir) / "input"
    shutil.copytree(source_dir, input_dir)
    return input_dir


def run_legacy(input_dir, work_dir, now=FROZEN_NOW):
    """Run legacy process() and write_output(), as its __main__ block does.

    Returns (output_path, counts). Exceptions are not swallowed here, so a
    test can see that the legacy script would have failed.
    """
    output_dir = Path(work_dir) / "legacy_output"
    legacy = load_legacy_module()
    legacy.INPUT_DIR = str(input_dir)
    legacy.OUTPUT_DIR = str(output_dir)
    legacy.LOGFILE = str(Path(work_dir) / "legacy_log.txt")
    legacy.datetime = frozen_datetime(now)
    legacy.time = SimpleNamespace(sleep=lambda seconds: None)
    if os.sep != "\\":
        legacy.open = _open_with_os_separator

    legacy.process()
    legacy.write_output(legacy.results)

    counts = {
        "processed": legacy.CONFIG["processed"],
        "skipped": legacy.CONFIG["skipped"],
        "errors": legacy.CONFIG["errors"],
    }
    return single_output_file(output_dir), counts


def run_new(input_dir, work_dir, now=FROZEN_NOW):
    """Run the new code on the same input, with the same frozen clock.

    Returns (output_path, counts).
    """
    def clock():
        return now

    settings = Settings(
        input_dir=Path(input_dir),
        output_dir=Path(work_dir) / "new_output",
        log_file=Path(work_dir) / "new_log.txt",
        settle_seconds=0,
    )
    with RunLog(settings.log_file, clock=clock) as log:
        result, output = run(settings, clock, log)
    counts = {"processed": result.processed, "skipped": result.skipped, "errors": result.errors}
    return output, counts


def single_output_file(output_dir):
    files = list(Path(output_dir).glob("fees_*.csv"))
    assert len(files) == 1, f"expected one output file in {output_dir}, found {files}"
    return files[0]


def fixture_dirs():
    """The provided sample input plus every folder under tests/fixtures."""
    cases = {"provided": REPO_ROOT / "input"}
    for path in sorted(FIXTURES.iterdir()):
        if path.is_dir() and path.name != "empty_rates":
            cases[path.name] = path
    return cases
