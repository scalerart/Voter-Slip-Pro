# Auto Extraction QA — v5.10.2

## Automated test coverage
- 12-digit legacy voter number accepted and saved.
- 10/12/13/17-digit voter ID widths checked.
- OCR serial noise before `নং` does not get absorbed into voter ID.
- Legacy font-map mojibake is detected.
- DOCX export no longer requires manual Verified flag.
- Duplicate IDs are reported rather than silently dropped or used to block export.
- Empty fields are emitted as `তথ্য পাওয়া যায়নি`, not fabricated.
- Cancelled/migrated entries are excluded when identified by source/OCR.
- SQLite writes are batched.

## Results
`python -m unittest discover -s tests -v` — **67 tests passed**.

## Limitations
OCR cannot guarantee exact recognition for low-resolution or damaged scans. The supplied PDF has a legacy embedded font map that produces corrupted text-layer extraction, so Bengali OCR is required. Automatic checks identify structural problems but do not independently authenticate names or relationships against the Election Commission master database. OCR-heavy scans take longer than valid Unicode text-layer PDFs; a fixed “few seconds” guarantee for thousands of scanned records is not technically supportable on all PCs.
