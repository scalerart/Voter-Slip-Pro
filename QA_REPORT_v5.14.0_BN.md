# QA Report — VoterSlip Pro v5.14.0

## Verified in this environment
- Python compileall: passed.
- Python unit tests: 91 passed.
- Added test confirms paged retrieval returns only the requested 30 rows while reporting totals across the full selected dataset.
- Added test confirms Bengali digit search can match records stored with ASCII digits.
- Added RPC test for the new bounded page query.
- Synthetic SQLite benchmark: 50,000 voter rows, 30-row page retrieval plus aggregate counters completed in approximately 0.065 seconds in this environment. This is a database paging benchmark only, not OCR or DOCX export.
- ZIP archive integrity: to be checked after packaging.

## Not verified
- TypeScript/React build: not run because npm dependency installation timed out in this environment.
- Windows installer build: not run.
- 50,000-record OCR/Word end-to-end test: not run because a representative source PDF and target Windows machine are not available.
- OCR character accuracy: cannot be guaranteed without comparing extracted fields against the original source PDF and authoritative records.

## Known architectural boundary
- The House-wise review UI now loads 30 rows per page.
- Word export still loads all extracted records in the Python process because grouping and document creation require a complete selected dataset. This avoids transferring all records into the renderer, but large DOCX export memory/runtime still needs a real 50,000-record benchmark.
