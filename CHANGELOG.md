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
