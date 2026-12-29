## v5.10.6 — First-page metadata classification fix
- Fixes bulk-folder import for Election Commission cover pages whose embedded Bengali text layer is garbled.
- Uses first-page OCR fallback when labelled metadata is incomplete, even if a text layer exists.
- Combines Tesseract PSM 6 and PSM 11 results to read district, upazila, union/municipal ward, ward number and gender.
- Keeps source filenames irrelevant; archived PDF names are generated from first-page geography and gender metadata.
- Adds regression tests for union and municipal ward cover-page layouts. Python tests: 75/75 passed.

## v5.10.2 — Automatic voter extraction and house-wise Word export
- Fixed 12-digit legacy voter-number rejection; common 10, 12, 13 and 17 digit forms are structurally recognized.
- Detects legacy embedded-font mojibake and avoids treating corrupted PDF text as real voter data.
- Adds page-level Bengali OCR with targeted voter-cell OCR fallback when automatic checks find missing or conflicting fields.
- Uses automatic completeness/date/ID/duplicate checks; manual Verified marking is no longer required to export Word.
- Word export includes every extracted voter row, labels missing values instead of inventing them, and reports incomplete/duplicate records.
- Excludes explicitly cancelled/migrated voter entries when the source text/OCR identifies them.
- Batches SQLite writes instead of opening a database connection for each voter crop.
- Adds re-extract action to refresh old OCR results without deleting source PDF/crop records.
- Python regression suite: 67/67 passed. Full Windows Electron installer was not built in this environment.

## v5.10.1 — Windows test cleanup fix
- Fixed test SQLite connections to use the deterministic-closing connection class, preventing PermissionError [WinError 32] when TemporaryDirectory cleans up database files on Windows.
- Re-ran the complete Python engine test suite: 63/63 passed.

# VoterSlip Pro v5.9.6

- Fixed-position metadata boxes; no automatic shifting or expanding during PDF export.
- Clip every metadata image to its exact user-defined rectangle.
- Keep user-defined text-box geometry fixed; auto-fit Bengali text up to 12pt inside each assigned box without spillover.
- Validate out-of-page and overlapping boxes.

## v5.10.0 — House-wise verified Word voter register

- Added persistent `house_voters` records linked to source voter crops and imports.
- Added PDF text-layer extraction with optional Bengali+English Tesseract OCR fallback.
- Added editable voter review queue; OCR-derived rows remain unverified until manually confirmed.
- Added strict Word export gate for missing fields, unverified rows and duplicate voter numbers.
- Added A4 portrait DOCX export with Bengali house-name grouping and per-house voter counts.
- House grouping includes district/upazila/union/ward to prevent same-named houses in different localities being merged.
- Added Word save dialog and dedicated House-wise Word List workspace.
