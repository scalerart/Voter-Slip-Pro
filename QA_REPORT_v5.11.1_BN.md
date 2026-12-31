# QA Report — VoterSlip Pro v5.11.1

## Automated checks
- `python -m unittest discover -s tests -q`: 84 tests passed.
- `python -m compileall -q python-engine tests`: passed.
- TSX syntax transpilation for `src/App.tsx`, `src/main.tsx`, `electron/main/index.ts`, `electron/preload/index.ts`: no syntax diagnostics.

## Real PDF first-page OCR sample
The following Library PDFs were inspected from their actual first pages:

| Source file | Pages | Detected district | Upazila | Union | Ward | Gender | OCR elapsed |
|---|---:|---|---|---|---:|---|---:|
| 510409_com_869_male_without_photo_49_2026-12-9.pdf | 51 | লক্ষ্মীপুর | রায়পুর | চরপাতা | 1 | male | 11.283 s |
| 510406_com_1860_male_without_photo_109_2023-10-1.pdf | 111 | লক্ষ্মীপুর | রায়পুর | সোনাপুর | 7 | male | 9.213 s |
| 510406_com_1860_male_without_photo_109_2023-10-1(2).pdf | 111 | লক্ষ্মীপুর | রায়পুর | সোনাপুর | 7 | male | 7.138 s |

The last two files had identical SHA-256 hashes, confirming content-level duplicate identity for this sample. First-page OCR output included ASCII ward digits; the application normalization layer converts ward values to Bengali digits before UI/export.

## Not verified
- Full voter record OCR accuracy against a manually verified ground-truth set.
- Full folder import, duplicate skip, retry and database isolation on a production-size union folder.
- Full batch PDF output correctness for every source PDF.
- Windows native installer build and installation/runtime test.
- Complete English UI string coverage and visual QA.
- Large-dataset throughput, memory and responsiveness benchmarks.
