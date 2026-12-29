# বাংলা OCR ও Scanned PDF Support — v5.10.2

## Import path
- Valid Unicode text-layer PDFs are read directly.
- PDFs with legacy embedded-font mapping (garbled text such as `Ï`/`Ú`) are treated as unreadable text sources and routed to Bengali OCR.
- Scanned/image-only PDFs use Tesseract Bengali+English (`ben+eng`) to locate voter cells and extract field text.
- OCR word boxes created during PDF import are cached by import/page and reused by House-wise Word extraction. This avoids a second full-page OCR pass for newly imported files.
- If page-level OCR leaves structural warnings, a focused cell OCR pass is attempted only for that voter cell.

## Automatic checks and export
- Recognizes 10-, 12-, 13- and 17-digit voter-number patterns.
- Checks missing fields, date format, duplicate voter numbers, duplicate parent values and likely OCR field contamination.
- Manual `Verified` marking is not required for Word export. Records with warnings remain exportable and are counted in the DOCX summary.
- Missing values are printed as `তথ্য পাওয়া যায়নি`; the software does not invent names, IDs, dates or house names.
- Entries explicitly identified as cancelled/migrated by the source/OCR are excluded.

## Windows OCR runtime
The GitHub Actions Windows workflow installs Tesseract and verifies `ben.traineddata` and `eng.traineddata` before building. It bundles the OCR runtime under `resources/tesseract` and configures `PATH` and `TESSDATA_PREFIX` for the Python engine. For local builds, install Tesseract with Bengali and English language data and make `tesseract.exe` available on PATH, or use the GitHub Actions build workflow.

## Accuracy and performance limits
OCR is probabilistic, not an authoritative identity check. A damaged, low-resolution or skewed source may produce wrong characters even when format checks pass. The program does not claim that structural checks authenticate voter details against the Election Commission master database. Valid text-layer PDFs are fast; OCR-heavy scans take time proportional to page count and PC performance. A fixed few-second guarantee for thousands of scanned records is not technically supportable on every computer.
