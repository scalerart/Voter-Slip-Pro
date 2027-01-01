# VoterSlip Pro v5.14.0 — House-wise UI Memory Optimization

## Changes
- Added database-side pagination for the House-wise voter review screen.
- The renderer now requests only 30 voter records per page instead of loading every extracted voter row into React state.
- Added database-side total, auto-check and attention counts so the dashboard counters remain accurate without loading all records.
- Added server-side search across serial, name, voter number, father, mother, house name and address.
- Search accepts Bengali or ASCII digit spellings.
- Added a 250 ms input debounce to avoid a database query on every keystroke.
- Kept full-record retrieval for Word export, where all records are genuinely required to build the document.

## Validation
- Python compile check and unit tests are included in the QA report.
- Full React/TypeScript build and Windows installer still require GitHub Actions verification.
- Real 50,000-voter OCR and Word export performance must be benchmarked using a representative source PDF on the target Windows computer.
