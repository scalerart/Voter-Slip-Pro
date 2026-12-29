# VoterSlip Pro 5.10.2 — Automatic Bengali Voter Extraction

Desktop application for importing voter-list PDFs, generating voter slips and exporting house-wise A4 Word registers.

## v5.10.2 — Automatic house-wise Word register
- Extracts voter fields from PDF text layers and Bengali+English Tesseract OCR.
- Detects legacy embedded-font text corruption and uses OCR instead of saving garbled text.
- Runs automatic structural checks for voter-number width, date format, required fields, duplicate numbers and conflicting parent fields.
- Manual verification is not required to export. Unclear fields remain visibly incomplete; the software does not fabricate missing values.
- Groups records by house name and locality, sorts voters by serial and exports an A4 portrait DOCX.
- Includes a re-extract option for previously imported PDFs after an OCR/parser update.
- Uses batched SQLite writes for lower per-voter database overhead.

## OCR requirement
For scanned/image-only PDFs or PDFs with broken embedded-font maps, install Tesseract OCR with Bengali (`ben`) and English (`eng`) language data and make `tesseract.exe` available on PATH. Text-layer PDFs with valid Unicode text can be extracted without OCR. OCR is probabilistic: the software can run automatic structural checks, but cannot guarantee every handwritten/printed glyph is character-perfect. It never invents missing voter data.

## Setup and build
```powershell
.\scripts\setup-windows.ps1
.\scripts\build-windows.ps1
```

Run the Python regression tests:
```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
