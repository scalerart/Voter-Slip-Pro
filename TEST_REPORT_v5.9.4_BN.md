# VoterSlip Pro v5.9.4 — Final Test Report

Date: 2026-12-27

## Root cause fixed
`cached_page_image` and its related cache handles were initialized inside the `try` block even though the `finally` block referenced them. An exception during early PDF setup could therefore be replaced by `UnboundLocalError`. The cache variables are now initialized before `try`, and cleanup is best-effort so it cannot hide the original exception.

## Automated tests
- Python unit tests: 50 passed.
- Python bytecode compilation: passed.
- Added regression test: force ReportLab Canvas construction to fail; confirm the original `RuntimeError` is returned rather than `UnboundLocalError`.

## Real supplied PDF tests
| Source PDF | Imported voter blocks | Verified serials | Import time |
|---|---:|---:|---:|
| 510409… (51 pages) | 869 | 869 | 2.19 s |
| 510406… (111 pages) | 1,860 | 1,860 | 4.27 s |

## Real PDF export test
- 1,860 voters
- 6 slips per page
- 310 pages
- 100 DPI
- Export time: 3.39 s
- Output size: 24.51 MiB
- Output opened with PyMuPDF; page count and key Bengali metadata text verified.

## Build limitation
Electron/TypeScript build was not verified in this environment. `npm ci` is unavailable because the project has no package-lock.json; `npm install` timed out during dependency resolution. On the Windows build machine, run:

```bash
npm install
npm run check
npm run dist:win
```

## Timing caveat
Timings are from the current Linux container and the two supplied text-layer PDFs. Local disk speed, CPU, antivirus, DPI, template image size, OCR/scanned pages, and print settings affect actual timings. OCR-heavy scanned PDFs will generally take longer.
