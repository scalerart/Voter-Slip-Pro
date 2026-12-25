# VoterSlip Pro v5.5.0 — Final Engineering & Acceptance Report

## Source baseline
- Electron + React + TypeScript + Vite desktop application.
- Python PDF engine using PyMuPDF, Pillow and ReportLab.
- SQLite persistence; original PDF and crop geometry retained for reproducible export.
- Five built-in candidate slip templates and the supplied HTML reference designer retained in `assets/` and `public/templates/`.

## Changes in this build
1. Added a Dashboard landing page with saved-list, voter and candidate totals plus recent imports.
2. Added a paginated Voter Database screen (100 rows per page) to review imported serials and correct a serial.
3. Serial edits reject numeric duplicates even when digit padding or Bengali/ASCII digits differ, then atomically re-index records so Normal and Cut & Stack exports use the corrected numeric order. The original voter image remains unchanged; serial editing changes the database key/order, not printed source text inside the crop.
4. Added election date to imported-list metadata, including SQLite migration for existing databases. Template export uses the imported-list election date first and candidate date only as a legacy fallback.
5. Added the imported-list date to the import/edit UI and template preview.
6. Improved Cut & Stack page-raster reuse with a 256 MiB byte-bounded LRU cache. This avoids re-rendering source pages repeatedly in the interleaved stack order. Each voter crop image is released after drawing to reduce memory retention.
7. Kept five built-in candidate templates, candidate photo/symbol fields, draggable custom template layout fields, PDF font selection, normal/batch export and Cut & Stack export.
8. Kept persistent Light/Dark, Bengali/English and UI font controls; light-mode text/status colors have high-contrast overrides.

## Real PDF acceptance tests
The two supplied PDFs were imported using the actual Python engine and isolated test databases:

| Input | PDF pages | Imported voter records | Serial-verified | Import time |
|---|---:|---:|---:|---:|
| `510406_com_1860_male_without_photo_109_2023-10-1(1).pdf` | 111 | 1,860 | 1,860 | 6.66 s |
| `510409_com_869_male_without_photo_49_2026-12-9.pdf` | 51 | 869 | 869 | 3.40 s |

- The second PDF's third page contains 15 detected voters; the fourth page contains 18.
- The first PDF contains cancelled/missing serial positions on some pages; the engine imported the 1,860 complete voter records rather than fabricating records for gaps.
- Visual crop samples were inspected: serial, name, voter ID, parents, profession/date and address were present in the crop sample; adjacent voter text was not visible in the reviewed samples.

## Real Cut & Stack export tests

| Input records | Quality DPI | Layout | Output pages | Measured time |
|---:|---:|---:|---:|---:|
| 1,860 | 100 | 6-up Cut & Stack | 310 | 27.56 s |
| 869 | 75 | 6-up Cut & Stack | 145 | 12.35 s |

The generated PDFs were reopened with PyMuPDF and page counts/text were checked. The 1,860-record output's first page followed the expected six-stack ordering; the 869-record output began with serials 001, 146, 291, 436, 581, 727 (the last position reflects the source list's missing/cancelled serial gap).

## Automated tests
- `python -m py_compile python-engine/voterslip_engine/*.py`: passed.
- `python -m unittest discover -s tests -q`: **36 passed, 0 failed**.
- Added tests for zero-padded Bengali/ASCII serial equivalence, duplicate blocking, serial re-indexing, import metadata date persistence and old-database migration.

## Important limits — do not treat as certified
- The supplied PDFs are text-layer PDFs. Full OCR for scanned/image-only voter lists is not implemented; those use the existing geometry/grid fallback and require manual layout review. Do not assume the same accuracy as text-layer PDFs.
- “Any size” is constrained by available disk, memory, CPU and PDF complexity. The two real PDFs are acceptance samples, not proof of unlimited-size processing.
- Borderless crop was visually checked on sample records, not every one of the 2,729 records. A full-page visual audit/manual review is still recommended before operational printing.
- 100-DPI Cut & Stack export of 1,860 records took 27.56 seconds. Higher DPI increases rendering and output time; this build does not promise a few-second export for thousands of high-resolution slips.
- Python engine tests passed. Frontend/Electron production build and Windows installer were not verified in this environment because npm dependency installation timed out and `node_modules` was unavailable. Run `npm install`, `npm run check`, then `npm run dist:win` on a Windows build runner before production deployment.
- UI runtime, print-driver output, duplex printing and physical cut/stack order must be validated on the target Windows printer.

## Build commands
```bash
npm install
npm run check
npm run dist:win
```

## Data safety
Always keep a separate backup of the SQLite database and original voter PDFs. Corrected serials change database ordering only; the embedded source crop remains faithful to the original PDF.
