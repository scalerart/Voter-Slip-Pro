# VoterSlip Pro — Source Audit & Change Report (2026-12-25)

## পর্যালোচিত ইনপুট
- `Voter-Slip-Pro-main.zip` — Electron + React/Vite + Python/PyMuPDF + SQLite source project.
- `bangla_election_voter_slip_generator.html` — standalone HTML designer (5 template labels, candidate fields, Bengali font controls, live preview/print UI).
- `image(9).webp` — sidebar/UI reference.
- `Pasted text(1).txt` — master development requirements.

**গুরুত্বপূর্ণ ডেটা সীমাবদ্ধতা:** ZIP-এ এবং আলাদা আপলোডে ১১১-পৃষ্ঠা/৫১-পৃষ্ঠার মূল Election Commission voter-list PDF দুটি পাওয়া যায়নি। ফলে বাস্তব PDF-এর পূর্ণ regression test, record count reconciliation (1,860/869), deleted-record validation এবং crop visual QA করা সম্ভব হয়নি। এগুলোকে পরীক্ষিত বলে দাবি করা হচ্ছে না।

## বিদ্যমান আর্কিটেকচার
- Desktop shell: Electron, context isolation enabled, Node integration disabled.
- UI: React 18 + TypeScript + Vite + Tailwind.
- Processing: separate Python JSON-lines RPC process.
- PDF: PyMuPDF; image work: Pillow; PDF output: PyMuPDF/reportlab dependency set.
- Persistence: SQLite; candidate/import/settings tables and backup/restore code.
- Packaging: PyInstaller engine + electron-builder NSIS; GitHub Actions workflows.

## বিদ্যমান সক্ষমতার প্রমাণ
- Variable-length ASCII/Bengali serial normalization and numeric ordering.
- Text-layer voter-block detection, serial + voter-ID + multiline completeness heuristic.
- Crop geometry stored relative to source page; raster crop deferred until export.
- Text page rendered once for ink-bound calculation; batched SQLite inserts.
- Existing Cut & Stack ordering function with a six-up sequential-bundle regression test.
- Candidate save/edit, custom template layout fields, PDF font selection, batch generation, preview, backup/restore.
- Existing 33 Python unit tests passed before and after the UI changes.

## পরিবর্তন বাস্তবায়িত
1. Added a persistent top toolbar with language switch, Light/Dark switch, and UI font selector.
2. Added UI font options: Noto Sans Bengali, Segoe UI, Arial, System UI. UI font preference persists in localStorage and is independent of PDF font selection.
3. Language preference now persists across restarts; document `lang` updates.
4. Theme remains immediate and persistent; toolbar controls have focus-visible treatment and light-theme styling.
5. Added reduced-motion preference CSS.
6. Windows build workflow now explicitly runs Python regression tests and frontend production build before packaging.

## গুরুত্বপূর্ণ অমীমাংসিত/ঝুঁকিপূর্ণ বিষয়
1. **Scanned PDF OCR:** current `requirements.txt` has no Tesseract/OCR dependency and importer fallback is geometry/grid-based, not a verified OCR pipeline.
2. **Scanned layout geometry:** importer contains landscape assumptions (three columns and estimated row heights) and fallback row counts. This is not universal dynamic layout detection. Text-layer records are stronger than image-only fallback.
3. **Portrait pages:** current portrait branch uses a generic three-column/five-row grid unless manual grid supplied; needs actual source PDF validation.
4. **Cancelled/deleted records:** text-layer heuristic requires voter-ID-like digits and multiline data, but cannot guarantee every cancellation convention or scanned cancellation mark.
5. **Serial duplicate policy:** exact duplicate numeric serials stop import. This is safe against silent wrong assignment, but lists with legitimately repeated serials across sections require a section-aware composite identity.
6. **Cut & Stack:** existing algorithm has a six-up test; only the implemented layout/order variants are covered. Physical print-cut-stack validation across 2/4/6/8/custom, rotation and duplex is still needed.
7. **UI translation:** language switch exists, but not every screen string is routed through translation helper. Full bilingual coverage remains incomplete.
8. **Template system:** current candidate template is primarily image + adjustable overlay geometry, not a complete independent HTML/CSS template registry with versioning/layer management as specified.
9. **Progress/cancellation:** long engine RPC calls are synchronous from UI perspective; true progress events and cancellation protocol are not fully implemented.
10. **Build validation:** Windows installer cannot be built in this Linux environment. Node dependency installation did not complete within the execution window, so TypeScript/Vite/Electron build remains unverified.
11. **Reference voter PDFs:** absent from delivered inputs, blocking full 111/51-page acceptance and performance benchmark.

## Test results
- `python -m unittest discover -s tests -v`: **33 passed, 0 failed** (run after code changes).
- Python compile/build and Windows installer: not yet verified.
- TypeScript check / Vite build: not verified (Node packages were not installed successfully).
- Real PDF import/crop/export benchmark: not run (the two source PDFs were not included).

## Recommended next acceptance gate
Provide the two original voter-list PDFs. Run complete import on both, reconcile valid records and serial anomalies, visually sample crops from every page type, and benchmark import/export on a documented Windows 10/11 reference PC before marking production-ready.


## এই আপডেটে অতিরিক্ত পরিবর্তন (2026-12-25)

- Candidate form-এ পাঁচটি built-in PDF template selector যোগ করা হয়েছে: Modern Sidebar, Elegant Banner, Minimal Premium, Bold Hero, Compact Print Pro।
- নির্বাচিত template ID প্রার্থীর বিদ্যমান `template_layout` JSON-এ সংরক্ষিত হয়; পুরোনো profile-গুলোর migration ছাড়াই default template ব্যবহার হয়।
- PDF generator-এ পাঁচটি vector-based built-in layout যোগ করা হয়েছে। একই voter crop, candidate photo, symbol, candidate name, position, centre, area, ward ও election date ব্যবহার করে layout ভিন্ন হয়।
- সরবরাহ করা `bangla_election_voter_slip_generator.html`-কে `assets/reference-template-designer.html` হিসেবে মূল সোর্সে রাখা হয়েছে।
- Light Mode-এর amber/emerald/sky/pink/rose status text ও tinted surfaces-এর contrast override যোগ করা হয়েছে; template selector-ও দুই থিমে আলাদা contrast পায়।

**সীমাবদ্ধতা:** supplied HTML-এর image background removal, crop modal, arbitrary extra voter fields, drag-resize template editor এবং সব editable design controls এখনো সম্পূর্ণভাবে React/PDF engine-এ port করা হয়নি। Built-in template নির্বাচন ও PDF rendering যুক্ত হয়েছে; এগুলোকে সম্পূর্ণ visual designer বলা যাবে না। OCR-only PDF-র universal crop accuracy এবং real 111/51-page reference-PDF validation-ও এই পরিবেশে যাচাই করা হয়নি।
