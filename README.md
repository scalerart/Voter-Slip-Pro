# VoterSlip Pro 5.9.6 — Fixed-Position Slip Designer

Voter PDF import and slip generation desktop application. See RELEASE_NOTES_v5.9.7_BN.md for fixed-box Bengali auto-fit behavior and verification status.


## v5.10.0 — House-wise Word voter register
The Workspace now includes **বাড়িভিত্তিক Word তালিকা / House-wise Word List**. Select one or more imported voter PDFs, extract voter fields from each stored voter crop, review and edit the extracted values, and mark each record verified against the original PDF. Export creates an A4 portrait `.docx` grouped by Bengali house-name order and locality.

**Accuracy safeguards:** OCR output is never auto-verified. Export is blocked for unverified or incomplete records and duplicate voter numbers. If a PDF has a broken embedded font map, the engine compares text-layer extraction with page-level Bengali OCR and uses the parse that recognizes more labeled fields. For image-only PDFs, install Tesseract with `ben` and `eng` language data and add it to PATH; without it, records remain pending for manual entry.
