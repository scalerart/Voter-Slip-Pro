# VoterSlip Pro v5.4.0 — Source Update Notes (বাংলা)

## নতুন Source Archive
এই সংস্করণটি ব্যবহারকারীর সর্বশেষ `VoterSlip-Pro-copilot-windows-build-20261222(2).zip` সোর্সের ওপর তৈরি; পুরোনো v5.3.x ZIP-এর ওপর নয়।

## বাস্তব PDF Import যাচাই
দুটি ব্যবহারকারী-প্রদত্ত PDF-তে প্রকৃত Import Engine চালানো হয়েছে (Text-layer PDF, 155 DPI import setting):

| তালিকা | পৃষ্ঠা | বৈধ voter records | Verified serial | সময় (এই পরীক্ষার মেশিনে) |
|---|---:|---:|---:|---:|
| 510406 / সোনাপুর | 111 | 1,860 | 1,860 | 9.29 sec |
| 510409 / চরপাতা | 51 | 869 | 869 | 3.51 sec |

- দুই PDF-তেই পৃষ্ঠা ১ তথ্য/কভার, পৃষ্ঠা ২ খালি; Import blank page বাদ দিয়েছে।
- পৃষ্ঠা ৩-এ সোনাপুরে ১৪টি বৈধ রেকর্ড (১৫টি ঘরের মধ্যে ১টি কর্তনকৃত), চরপাতায় ১৫টি বৈধ রেকর্ড।
- পৃষ্ঠা ৪-এ সোনাপুরে ১৭টি বৈধ রেকর্ড (একটি কর্তনকৃত ঘর), চরপাতায় ১৮টি বৈধ রেকর্ড।
- সোনাপুর serial: ০০০১–১৯৪৪; ১,৮৬০টি বৈধ রেকর্ড, cancelled/unused serial বাদ।
- চরপাতা serial: ০০১–৮৭০; ৮৬৯টি বৈধ রেকর্ড, cancelled/unused serial বাদ।
- দুই PDF-তেই 0 unverified records; duplicate serial check সক্রিয়।

## পরিবর্তন
1. Variable-width serial parsing: 1–8 Bengali/ASCII digits; leading zeroes retained for display, numeric value used for ordering/duplicate detection.
2. Text-layer voter block validation uses serial anchor, voter ID and multiline record; does not require Bengali father/mother labels because source PDF font encoding may garble those labels.
3. Text block bounds drive individual voter crop; page raster ink-bound trimming removes outer cell rules while retaining a safety margin around glyphs.
4. PDF font selector: Settings can select a `.ttf` or `.otf`; font is copied into app data and used by MuPDF/HarfBuzz text rendering. Bundled Noto Sans Bengali remains the searchable text-layer font.
5. SQLite connection context now always closes its handle after commit/rollback. This addresses the Windows `PermissionError: [WinError 32]` TemporaryDirectory cleanup failure seen in GitHub Actions.
6. Light/Dark appearance toggle added and preference saved locally in the app UI.
7. Windows artifact label updated to v5.4.0.

## Test Results
- Python Unit Tests: 33/33 passed in this environment.
- Python compileall: passed.
- Real PDF Import: 2,729/2,729 valid voter records detected and stored with verified serials.
- Crop sample inspection: first voter from both PDFs rendered as isolated text-only crops; no cell border or adjacent voter content visible in the inspected samples.
- Full Cut & Stack PDF export: 869 slips, 218 pages, 8.62 MB, completed in 16.26 sec at 75 DPI on this test machine.
- Windows TypeScript/Electron build was not run here (Node dependencies/Windows runner unavailable). GitHub Actions must verify TypeScript and NSIS installer.

## Release blockers / honest limitations
- Scanned/image-only PDF currently uses grid fallback; OCR serial recognition and OCR-verified crop boundaries are not implemented. Do not treat scanned-only PDFs as verified.
- The two tested PDFs have selectable text layers. Results do not prove every Election Commission PDF layout will work.
- Custom font must contain the glyphs required by the selected language; test Bengali conjuncts in PDF preview before production printing.
- Cut & Stack ordering is implemented and unit-tested; physical print/cut stack alignment must be checked on the target printer.
- Multi-HTML-template gallery/common popup form is not implemented in this source; existing candidate designer supports one background/template image with editable overlay positions.
