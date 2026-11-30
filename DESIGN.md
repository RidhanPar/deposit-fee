# Design

## Structure

`src/deposit_fee/` has four small modules: `calculation.py` (pure fee rules, today passed in), `fileio.py` (CSV and logging), `config.py` (paths) and `cli.py` (options, exit codes). Standard library only. The original stays untouched in `legacy/main.py`.

Rejected: classes or a framework (too heavy for 150 lines), pandas (large exe), a config file (three paths fit as options).

## How I decided what to change

Output must not change, so I proved that first. `tests/legacy_harness.py` runs the untouched legacy script, with paths, clock and sleep patched at runtime, and the new code on the same input. Output files must match byte for byte, and counts must match. The provided input and nine edge-case fixtures all match.

The file name is not compared because it holds a timestamp. It is now taken at run start, not write time (about 2 seconds earlier per file).

Suspicious behaviour is kept and logged, so the business can decide. I changed behaviour only where it hid failures.

## Findings

- **`closed` is charged.** Only exact `CLOSED` is skipped, but `BLOCKED` ignores case. Riga Port SIA pays 2,062.50. Should be case-insensitive. Kept, because it changes fees and needs an owner decision. Warning logged.
- **Half fee** uses the machine's calendar year. Kept, but today is now passed in and tested.
- **Unreadable opening date** gives the full fee. Kept, warning added.
- **Empty balance** becomes 0 and is written. Probably should be an error. Kept, warning added.
- **Amounts:** `1.250` reads as 1.25, `1,250,000` is an error. Kept. The export format should be agreed.
- **Non-EUR rows** are not counted. Kept. A separate count is now logged.
- **Fees under 1.00 become 0.** Looks like a deliberate minimum fee. Kept.
- **Float money,** rounded per fee and again on the total. Kept. Decimal would move cents on half-way values.
- **Bad `rates.csv` rows are dropped silently.** `0,35` removes a whole tier. Should fail the run. Kept, each dropped row now logged.
- **`sleep(2)` per file.** Nobody knows why. Kept as `--settle-seconds`, default 2.
- **Any failure exits with code 0.** Changed to exit code 1 with the real error. A scheduler could not see failures before.
- **Hard-coded user paths.** Changed: options, then `DEPOSIT_FEE_HOME`, then the exe or current folder.
- **Globals and a mutable default argument.** Removed. No output effect.
- Log lines now include a level.

## Concerns

- Default encoding (cp1252 on Windows), as before. UTF-8 exports with non-ASCII names would be misread.
- The header is skipped unchecked. Columns are trusted by position.
- Two runs in the same second overwrite one output file.
- The exe is configured but not built or tested, as requested.

## With another day

1. Agree the status, half fee and rates rules with the business owner, then change them behind tests.
2. Move to Decimal after comparing months of real exports cent by cent.
3. Validate the header.
4. Build the exe in CI and run the golden master against it.
