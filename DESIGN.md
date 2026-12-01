# Design

## Structure

`src/deposit_fee/` has five small modules: `calculation.py` (pure fee rules, today passed in), `fileio.py` (CSV files and the log), `config.py` (paths), `cli.py` (options, exit codes) and `errors.py` (known failures). Standard library only; the original stays in `legacy/main.py`. CI runs ruff, mypy and pytest on Windows and Linux.

Rejected: a class hierarchy or a framework (too heavy here), pandas (large exe), a config file (three paths suit options).

## How I decided what to change

First I proved the output unchanged. `tests/legacy_harness.py` runs the untouched original (paths, clock and sleep patched at runtime) and the new code on the same input. Output, counts and the log (minus the new `WARNING:` lines) must match byte for byte. They do, on the sample and eleven edge-case fixtures. Only the timestamped file name is not compared.

`tests/test_calculation.py` pins each awkward case: amount formats, tier boundaries, status casing, dates and the minimum fee.

Suspicious behaviour is kept and logged so the business can decide. I changed it only where it hid failures or tied the script to one machine.

## Findings

* `closed` is charged. Only exact `CLOSED` is skipped; `BLOCKED` ignores case. Riga Port SIA pays 2,062.50. Should ignore case. Kept and warned: fees change, so the owner decides.
* Half fee uses the machine's calendar year. Kept; today is now injected.
* Unreadable opening date gives the full fee. Kept, warning added.
* Empty balance becomes 0 and is written. Should be an error. Kept, warning added.
* Amounts: `1.250` reads as 1.25, `1,250,000` is an error. Kept; agree the export format.
* Non-EUR rows are not counted. Kept, separate count logged.
* Fees under 1.00 become 0. Likely a deliberate minimum fee. Kept.
* Money is float, rounded per fee and on the total. Kept: Decimal would move some fees a cent.
* Bad `rates.csv` rows are dropped silently; `0,35` removes a whole tier. Should fail the run. Kept, now logged.
* `sleep(2)` per file, reason unknown. Kept as `--settle-seconds`.
* Any failure exited with code 0, so a scheduler saw success. Changed to exit 1, with the reason after "something went wrong".
* Hard-coded user paths. Changed: options, then `DEPOSIT_FEE_HOME`, then the exe or current folder.
* Encoding came from the machine. Now explicitly cp1252, as on the original machine; the source owner must confirm it.
* Globals and a mutable default argument: removed.

## Concerns

* A UTF-8 export would garble non-ASCII names; some characters would stop the run.
* The header is unchecked; columns are positional.
* Two runs in one second overwrite one output file.
* The exe is configured, not built.

## With another day

1. Agree `OWNER_DECISIONS.md` with the owner, then change the rules behind tests.
2. Move to Decimal after a cent-by-cent comparison on real exports.
3. Validate the header.
4. Add a release job that builds the exe and runs the golden master against it.
