# VoterSlip Pro v5.13.0 — House-wise OCR Performance

## Performance changes
- Extraction RPC batch size reduced to 30 voter crops per request (normally about 10 pages for a three-column voter list) to keep each desktop IPC call bounded on 8 GB RAM / Core i5 class systems.
- OCR cache reads are now limited to the pages present in the current batch instead of loading every cached OCR page for all selected imports on every batch.
- Existing extracted crop IDs are checked only for the current batch rather than loading every extracted ID for the selected imports on each request.
- Invalid/corrupt OCR-cache JSON entries are ignored safely and re-OCRed instead of aborting the complete extraction.
- Word export UI now completes extraction using progress-reporting bounded RPC calls before starting document generation.
- Word export can accept `extraction_complete=true` to avoid repeating a full extraction scan inside one long-running export IPC call. Legacy callers keep the previous safe auto-extraction behavior.

## Accuracy and reliability
- Existing page-level OCR reuse is preserved; automatic per-voter crop OCR remains disabled during bulk extraction to avoid thousands of extra Tesseract process launches.
- Existing structural checks and warnings remain in place. Auto-check is not factual verification against the Election Commission master database.
- No OCR text is silently guessed or rewritten to claim certainty.

## QA
- Python unit tests: 88 passed.
- Full Windows Electron/TypeScript build and real 50,000-voter benchmark still require execution on a Windows target machine with the production dependencies and representative source PDFs.

- Household grouping now uses locality + first-token blocking for fuzzy matching instead of comparing each household with every previous household.
- The React renderer no longer receives every record's large raw OCR text in the initial 50k-record load; raw source text is fetched on demand when a voter record's source panel is opened.
- Added a composite SQLite index for import + serial ordering.
- Synthetic grouping micro-benchmark: 50,000 synthetic voter rows / 10,000 distinct house labels grouped in about 6.95 seconds in this test environment. This measures grouping only, not OCR or full Word export.
