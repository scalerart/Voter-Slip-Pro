# Bulk Folder Import — Verification v5.10.6

## User-supplied cover-page PDFs

The two supplied PDFs were tested by rendering and OCR-reading page 1. The original source filenames were not used for classification.

| Source PDF (random/original name) | District | Upazila | Union / municipal ward | Ward | Gender | Resulting archive name |
|---|---|---|---|---|---|---|
| 510406_com_1860_male_without_photo_109_2023-10-1.pdf | লক্ষ্মীপুর | রায়পুর | সোনাপুর | ৭ | পুরুষ | লক্ষ্মীপুর_রায়পুর_সোনাপুর_ওয়ার্ড-৭_পুরুষ.pdf |
| 510409_com_869_male_without_photo_49_2026-12-9.pdf | লক্ষ্মীপুর | রায়পুর | চরপাতা | ১ | পুরুষ | লক্ষ্মীপুর_রায়পুর_চরপাতা_ওয়ার্ড-১_পুরুষ.pdf |

## Fixes

- A present but incorrectly encoded embedded Bengali text layer no longer suppresses OCR fallback.
- Tesseract PSM 6 and PSM 11 are both used on the first page and their field results are merged.
- PSM 6 is preferred for the table row values; PSM 11 is preferred for the district and union/municipal-ward headings.
- The importer requires district, upazila, union/municipal ward, ward number and gender before saving, preventing guessed paths.
- Archive filenames are generated from the detected first-page metadata; source filenames are ignored.
- Ward digits in the archive path/name are Bengali digits.
- SHA-256 duplicate detection remains in place; each imported source is stored in a hash-isolated directory so same geographic names do not overwrite each other.

## Checks performed

- Actual first-page OCR/metadata classification on both user-supplied PDFs: passed.
- Python regression suite: 75/75 passed.
- Python byte-compilation: passed.
- ZIP integrity: checked after packaging.
- Electron/TypeScript build: not run in this environment because npm dependencies are not installed.
