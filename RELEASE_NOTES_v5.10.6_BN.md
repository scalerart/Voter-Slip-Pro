# VoterSlip Pro v5.10.6 — First-page metadata classification fix

- Bulk folder import now parses Bangladesh Election Commission voter-list cover-page layouts.
- If the embedded Bengali text layer is present but its glyph mapping is unusable/incomplete, the importer falls back to first-page OCR instead of trusting text length.
- First-page OCR uses two Tesseract page segmentation layouts and merges fields: PSM 6 for table-row values and PSM 11 for district/union headings.
- District, upazila, union/municipal ward, ward number, and gender are derived from the first page, never from the random source filename.
- Archived PDF names remain geography-based: District_Upazila_Union_Ward-Gender.pdf, stored in hash-isolated folders so same-name PDFs cannot overwrite each other.
- Added regression cases for union and municipal ward cover-page layouts.
