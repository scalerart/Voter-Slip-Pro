# VoterSlip Pro v5.5.0 — Verification Record

## Passed in this development environment

- Python syntax compile: `python -m compileall -q python-engine tests`.
- Python engine tests: 42 passed.
- Tesseract Bengali scanned-PDF serial-anchor test: passed with `ben+eng`.
- Actual 111-page PDF import: 1,860/1,860 serial-verified, 4.17 seconds.
- Actual 51-page PDF import: 869/869 serial-verified, 1.96 seconds.
- HTML template bridge: all five design keys rendered in Chromium.
- HTML print pagination: 1, 2, 4, 6, 8 and 10 slips per page tested; one-page fixtures produced one PDF page.
- Actual source PDF crops: 1,860 crop assets prepared; four real crops exported into a one-page Chromium PDF fixture.
- TypeScript source syntax: transpile checks passed for `src/App.tsx`, `electron/main/index.ts` and `electron/preload/index.ts`.

## Not certified here

- Full npm dependency installation timed out in this environment, so `npm run typecheck`, `npm run build:web`, `npm run build:electron` and NSIS packaging were not executed here.
- The GitHub Actions Windows workflow now installs Tesseract, checks Bengali and English traineddata, runs tests/typecheck and builds the Windows installer. The workflow must complete successfully before treating the `.exe` as released.
- The actual 111-page text-layer source PDF was benchmarked; the scanned-PDF test used a synthetic Bengali scan. Different scan quality, skew, low resolution and layout variations still require review.
- Named HTML template copies currently reuse one of the five built-in design keys; arbitrary custom HTML/CSS authoring is not yet supported.
