# Design

## Structure

`src/deposit_fee/` has four small modules: `calculation.py` (pure fee rules, today passed in), `fileio.py` (CSV files and the log), `config.py` (paths) and `cli.py` (options, exit codes). Standard library only; the original stays in `legacy/main.py`.

Rejected: classes or a framework (too heavy for this size), pandas (large exe), a config file (three paths fit as options).

## How I decided what to change

I proved the output is unchanged first. `tests/legacy_harness.py` runs the untouched legacy script (paths, clock and sleep patched at runtime) and the new code on the same input. Output, counts and log must match byte for byte. They do, on the provided input and ten edge-case fixtures. Only the timestamped file name is not compared.

Suspicious behaviour is kept and logged so the business can decide. I changed it only where it hid failures.

## Findings

- **`closed` is charged.** Only exact `CLOSED` is skipped; `BLOCKED` ignores case. Riga Port SIA pays 2,062.50. Should ignore case. Kept: it changes fees, so the owner decides. Warning logged.
- **Half fee** uses the machine's calendar year. Kept; today is now injected and tested.
- **Unreadable opening date** gives the full fee. Kept, warning added.
- **Empty balance** becomes 0 and is written. Should be an error. Kept, warning added.
- **Amounts:** `1.250` reads as 1.25, `1,250,000` is an error. Kept; the export format should be agreed.
- **Non-EUR rows** are not counted. Kept, separate count logged.
- **Fees under 1.00 become 0.** Likely a deliberate minimum fee. Kept.
- **Float money,** rounded per fee and again on the total. Kept; Decimal moves cents on half-way values.
- **Bad `rates.csv` rows are dropped silently;** `0,35` removes a whole tier. Should fail the run. Kept, now logged.
- **`sleep(2)` per file,** reason unknown. Kept as `--settle-seconds`.
- **Any failure exits with code 0.** Changed to exit code 1, with the reason after "something went wrong".
- **Hard-coded user paths.** Changed: options, then `DEPOSIT_FEE_HOME`, then the exe or current folder.
- **Encoding came from the machine.** Now explicitly cp1252, as on the original Windows machines, removing the machine dependency. The source owner must confirm the export encoding.
- **Globals, mutable default argument:** removed.
- New log lines start with `WARNING: `; existing lines are unchanged.

## Concerns

- A UTF-8 export would garble non-ASCII names, and some characters would stop the run.
- The header is unchecked; columns are positional.
- Two runs in the same second overwrite one output file.
- The exe is configured, not built.

## With another day

1. Agree the status, half fee and rates rules with the owner, then change them behind tests.
2. Move to Decimal after a cent-by-cent comparison on real exports.
3. Validate the header.
4. Build the exe in CI and run the golden master against it.
