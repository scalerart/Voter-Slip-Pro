# VoterSlip Pro v5.6.0 — Release Notes

- HTML Slip Template UI, registry, hidden Chromium renderer, temporary HTML crop pipeline and bundled HTML template assets removed.
- Single and batch slip generation use the native PDF engine and the candidate profile’s uploaded image-based slip artwork.
- Voter serial lookup now normalizes Bengali/English digits and ignores leading-zero width (e.g. ০১, ০০১, ০০০১, ০০০০০১, ০০০০০০১).
- Added a borderless on-demand crop preview for each matched serial.
- Added editable district, upazila, union, ward, polling centre and gender metadata.
- Added recent PDF job deletion with generated-file cleanup.
- Added bundled Noto Sans Bengali Regular/Bold selectors for PDF and a separate UI font selector.
- Real source-PDF validation: 869/869 and 1,860/1,860 voter records imported with verified serials; no OCR fallback was needed for these text-layer PDFs.

## Verification

- Python engine unit tests: 40 passed.
- Python syntax compilation: passed.
- Electron/React typecheck and Windows installer build could not be completed in this environment because npm dependencies could not be installed (no package lock was supplied and npm install timed out). Run `npm install` and `npm run check` on the Windows build machine before production deployment.
