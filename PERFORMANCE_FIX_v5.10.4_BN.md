# VoterSlip Pro v5.10.4 — OCR Performance Fix

- Bulk house-wise extraction now OCRs a scanned PDF page once and reuses the cached page word boxes for all voter crops on that page.
- Removed automatic per-voter crop OCR PSM 6/11 retries from the bulk path. Those retries launched Tesseract up to twice for every incomplete voter and caused long apparent hangs.
- Incomplete or uncertain fields remain explicitly flagged; they are not guessed or represented as factually verified.
- Added extraction metrics: elapsed seconds, actual page OCR runs, cached OCR pages, and crop OCR runs (always zero in bulk mode).
- Existing PDF text-layer extraction, page OCR cache, batch SQLite writes, and Word export are preserved.

Note: scanned PDFs still require OCR time proportional to page count and image quality. No fixed few-second guarantee is made for thousands of scanned pages.
