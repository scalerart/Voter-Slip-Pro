# VoterSlip Pro v5.5.0 — Release Notes

## Added
- Integrated all five supplied HTML slip designs into the Windows desktop PDF export flow.
- Added a common Candidate Profile form for the shared candidate, election, symbol, party, date, area and print-credit fields.
- Added template selection per candidate and named template copies.
- Added HTML-based batch PDF export and Cut & Stack ordering through the local Electron Chromium runtime.
- Added source voter crop image panels to every HTML slip.
- Added local font injection so the selected PDF TTF/OTF font is also used by HTML slip export.
- Added Dashboard and History & Jobs pages with PDF export records.
- Added scanned PDF OCR support using Bengali + English Tesseract models.
- Added OCR grid fallback that retains unrecognized voter cells as unverified crops.
- Added a two-page raster cache limit for HTML export to bound memory usage.

## Validation
- 42 Python engine tests pass in the development environment.
- OCR serial-anchor recognition was exercised against a generated Bengali scanned-PDF fixture with Tesseract.
- HTML template render bridge was exercised in Chromium for all five designs; 1/2/4/6/8/10-up pagination was checked.
- TypeScript source syntax was checked with the globally available TypeScript transpiler.

## Not verified in this environment
- Full npm dependency installation and `npm run typecheck` could not be completed because package installation timed out.
- Windows NSIS installer was not built here. The GitHub Actions workflow performs the Windows dependency, OCR runtime, test, typecheck and installer steps.
- The real 111-page source PDF has not been re-imported end-to-end through the new OCR/HTML export pipeline in this turn.


## Real voter-list import benchmark

- 111-page male voter-list PDF: 1,860 serial-verified voter crops in 4.17 seconds.
- 51-page male voter-list PDF: 869 serial-verified voter crops in 1.96 seconds.
- Both were text-layer PDFs; scanned-PDF OCR was validated separately with a generated Bengali scanned-PDF fixture.
- The actual 111-page source PDF was also used to prepare 1,860 on-demand crop assets; four real voter crops were rendered into a one-page Chromium HTML-template PDF sample.
