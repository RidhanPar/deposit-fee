# deposit-fee

Calculates monthly deposit fees from the daily account export and writes
`fees_<timestamp>.csv` with one row per charged account and a TOTAL row.

The output is the same as the original script's. `legacy/main.py` is that
original, kept unchanged for comparison only. See `DESIGN.md` for what was
kept, what changed and why.

Business rules waiting for an owner decision, with their fee impact on the
sample input, are listed in [OWNER_DECISIONS.md](OWNER_DECISIONS.md).

## Folder layout at run time

```
<base folder>\
  input\rates.csv        fee tiers
  input\*.csv            account exports (every .csv except rates.csv)
  output\                fees_YYYYMMDDHHMMSS.csv is written here
  log.txt                appended to on every run
```

## Setup

Python 3.10 or later (tested on Python 3.10 to 3.15). No runtime dependencies beyond
the standard library.

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
```

`[dev]` adds pytest, mypy, ruff and PyInstaller. Running the program needs none of them.

## Run

```powershell
python -m deposit_fee
```

Or, with explicit locations:

```powershell
python -m deposit_fee --input-dir D:\fees\input --output-dir D:\fees\output --log-file D:\fees\log.txt
```

| Option | Default |
|---|---|
| `--input-dir` | `<base>\input` |
| `--output-dir` | `<base>\output` |
| `--log-file` | `<base>\log.txt` |
| `--settle-seconds` | `2` (pause before reading each account file, kept from the original) |

`<base>` is decided in this order:

1. the `DEPOSIT_FEE_HOME` environment variable, if set
2. the folder holding `deposit-fee.exe`, when running the built exe
3. the current folder

An option on the command line always wins over `<base>`.

### Exit codes

| Code | Meaning |
|---|---|
| 0 | Success, output written |
| 1 | Run failed. The log says `something went wrong`, then a plain-English reason for known problems (missing input folder, missing or empty `rates.csv`), then the technical details. No reliable output |
| 2 | Bad command-line options |

The original always exited with 0, even on failure. Schedulers should now
check the exit code.

### Log

Same format as the original: one line per message, `<date time> <message>`.
Lines added by this version start with `WARNING: `. They flag rows the
original handled silently: a `closed` status that is still charged, an empty
balance, an unrecognised opening date, unreadable rows, ignored rows in
`rates.csv`, rows in other currencies, and an input folder with no account
files. They do not change the output.

### Encoding

All files are read and written as `cp1252` (Windows Western European), which
is what the original used on the operations team's Windows machines. If the
account export is ever produced in UTF-8, this must change.

## Test

```powershell
python -m pytest
```

```powershell
mypy
```

```powershell
ruff check
```

`mypy` runs in strict mode on `src/` (set in `pyproject.toml`). `pytest` also runs
the `>>>` examples in the docstrings.

`tests/test_golden_master.py` runs the original script and the new code on
the provided input and on the fixture folders in `tests/fixtures/`, and checks the
output files are identical byte for byte. The other tests cover the fee rules
and the command line.

## Continuous integration

`.github/workflows/ci.yml` runs on every push and pull request. It runs
`ruff check`, `mypy --strict src` and `pytest` on Windows and Linux, with
Python 3.10 (the oldest supported) and the latest stable Python. The
`non_ascii` golden master case is skipped wherever Python's default encoding is
not cp1252 (Linux, and Windows from Python 3.15, which defaults to UTF-8),
because the original script reads files in that default encoding. This code
states cp1252 explicitly, so it is not affected. The workflow does not build
the exe.

## Build the Windows exe

From the repository root, with the `[dev]` extras installed:

```powershell
pyinstaller packaging\deposit_fee.spec
```

This produces `dist\deposit-fee.exe`. Copy it into the base folder next to
`input\`, or set `DEPOSIT_FEE_HOME`. `build\` and `dist\` are not committed.
