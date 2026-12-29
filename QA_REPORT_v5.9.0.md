# VoterSlip Pro v5.9.0 — QA Report

Date: 2026-12-27

## Implemented
- Candidate profile form reduced to candidate name, candidate introduction/position, symbol name, election date, candidate photo, symbol image and uploaded slip artwork.
- Legacy slogan and unrelated candidate-profile fields are no longer shown or saved by the simplified form.
- The standard slip header uses the election date in the former top-slogan position.
- Election dates use Bengali long-date formatting, e.g. `১৭ জানুয়ারি ২০২৭`.
- Uploaded slip designer can select all five content layers (voter information, polling centre, voter area, ward and election date), move them together, resize proportionally, and stretch/shrink horizontally.
- Bengali text-art cache increased; temporary per-voter crop images are closed immediately after being placed in the PDF.

## Verification
- Python regression suite: **47/47 passed**.
- Python source compilation: passed.
- Synthetic PDF generation benchmark: **1,860 slips / 310 pages in 4.98 seconds** at 100 DPI, 6-up, on the current test environment. This benchmark uses a repeated sample crop and is not a guarantee for every real-world PC/PDF; source-PDF complexity, unique image data, fonts, and hardware affect elapsed time.
- Windows/React production build: **not run**. Node dependencies are not present and offline npm install could not resolve uncached packages. Run `npm install`, `npm run check`, then `npm run dist:win` on a connected Windows build machine before deployment.
