# Design

## Structure

`src/deposit_fee/` has five small modules: `calculation.py` (pure fee rules, today passed in), `fileio.py` (CSV files and the log), `config.py` (paths), `cli.py` (options, exit codes) and `errors.py` (known failures). Standard library only; the original stays in `legacy/main.py`. CI runs ruff, mypy and pytest on Windows and Linux.

Rejected: classes or a framework (too heavy here), pandas (large exe), a config file (three paths fit as options).

## How I decided what to change

I proved the output is unchanged first. `tests/legacy_harness.py` runs the untouched legacy script (paths, clock and sleep patched at runtime) and the new code on the same input. Output and counts must match byte for byte, and so must the log once the new `WARNING:` lines are removed. They do, on the provided input and eleven edge-case fixtures. Only the timestamped file name is not compared.

`tests/test_calculation.py` pins each awkward case: amount formats, tier boundaries, status casing, dates and the minimum fee.

Suspicious behaviour is kept and logged so the business can decide. I changed behaviour only where it hid failures or tied the script to one machine.

## Findings

* `closed` is charged. Only exact `CLOSED` is skipped; `BLOCKED` ignores case. Riga Port SIA pays 2,062.50. Should ignore case. Kept and warned: it changes fees, so the owner decides.
* Half fee uses the machine's calendar year. Kept; today is now injected.
* Unreadable opening date gives the full fee. Kept, warning added.
* Empty balance becomes 0 and is written. Should be an error. Kept, warning added.
* Amounts: `1.250` reads as 1.25, `1,250,000` is an error. Kept; agree the export format.
* Non-EUR rows are not counted. Kept, separate count logged.
* Fees under 1.00 become 0. Likely a deliberate minimum fee. Kept.
* Money is float, rounded per fee and again on the total. Kept: Decimal would change some fees by a cent.
* Bad `rates.csv` rows are dropped silently; `0,35` removes a whole tier. Should fail the run. Kept, now logged.
* `sleep(2)` per file, reason unknown. Kept as `--settle-seconds`.
* Any failure exited with code 0, so a scheduler saw success. Changed to exit code 1, with the reason after "something went wrong".
* Hard-coded user paths. Changed: options, then `DEPOSIT_FEE_HOME`, then the exe or current folder.
* Encoding came from the machine. Now explicitly cp1252, as on the original machine; the source owner must confirm it.
* Globals and a mutable default argument: removed.

## Concerns

* A UTF-8 export would garble non-ASCII names, and some characters would stop the run.
* The header is unchecked; columns are positional.
* Two runs in the same second overwrite one output file.
* The exe is configured, not built.

## With another day

1. Agree the rules in `OWNER_DECISIONS.md` with the owner, then change them behind tests.
2. Move to Decimal after a cent-by-cent comparison on real exports.
3. Validate the header.
4. Add a release job that builds the exe and runs the golden master against it.
