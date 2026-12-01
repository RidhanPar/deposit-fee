# Decisions for the business owner

Each case below keeps the original behaviour, most with a logged warning, until the owner decides. Fee impact is computed on the provided `input/accounts.csv`, where today's TOTAL is 7,182.09 EUR.

| Behaviour | Today | Suggested rule | Fee impact on the sample |
|---|---|---|---|
| Status `closed` (not exact `CLOSED`) | Charged a fee | Skip any casing of CLOSED, like BLOCKED | Riga Port SIA: −2,062.50. TOTAL becomes 5,119.59 |
| Empty balance | Treated as 0, row written with fee 0 | Count as an error and leave the row out | 0.00. Kaunas Agro UAB moves from processed to errors |
| Unreadable opening date | Full fee, half-fee rule skipped | Count as an error and hold for manual review | Gdansk Trade: −90.42 held back. True fee is 90.42, or 45.21 if opened this year |
| Bad rows in `rates.csv` | Row ignored, so that tier is lost | Fail the run (exit 1) | 0.00. No bad rows in the sample |
| File encoding | cp1252 assumed for every file | Confirm the export encoding with the source system owner | 0.00. Names only; the sample is ASCII |
| No account files in the input folder | Empty fee file, exit 0, now with a warning | Fail the run (exit 1), so a missing export can't pass as a real run | None. The sample has an account file |
