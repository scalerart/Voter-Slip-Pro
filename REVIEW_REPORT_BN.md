# VoterSlip Pro — Source Review & Change Report

## Changes made in this revision

1. **Serial anchor detection**
   - The PDF text-layer serial/name anchor now accepts common separators between the serial and `নাম`: period, comma, Arabic comma, danda, colon, or no separator.
   - It continues to normalize Bengali and ASCII digits and supports serial strings up to 8 digits.
   - The same anchor expression is used by text-block detection, first-voter-page detection, and the sparse-grid fallback.

2. **Top quick-action bar**
   - Added always-visible Language, Light/Dark, and PDF Font controls at the top of the main workspace.
   - The existing settings page remains available for detailed PDF settings.

3. **GitHub Actions**
   - Consolidated duplicate Windows installer workflows into `.github/workflows/windows-build.yml`.
   - The single Windows workflow now runs Python compilation, Python unit tests, TypeScript checks, the Windows installer build, and uploads the `.exe` artifact.
   - Removed the older overlapping `build-windows.yml`; the separate fast Linux `source-check.yml` remains.

## Tests run in this environment

- `python -m unittest discover -s tests -v` — **33 tests passed**.
- Python modules are exercised for serial normalization, punctuation variants, crop-boundary handling, cut-and-stack ordering, PDF generation, Bengali font shaping, and database operations.
- `python -m compileall -q python-engine scripts tests` — run as a source syntax check.

## Important items that are NOT certified yet

The uploaded ZIP contains the application source code, but does **not** contain the two real voter-list PDFs or the separate `bangla_election_voter_slip_generator` HTML/template project mentioned in the brief. Therefore:

- The 111-page / 15-record-third-page / 18-record-subsequent-page layout has **not** been revalidated against the actual PDFs in this revision.
- A real-world, page-by-page proof that every voter crop is borderless and contains no neighbouring voter text is **not** possible from the source ZIP alone.
- This codebase currently stores a candidate slip background as an image (PNG/JPG/WEBP) plus editable overlay positions. It does **not** yet contain a complete multi-HTML-template manager or the separate supplied HTML template files. Those must be merged and tested before claiming that exact requirement is complete.
- The TypeScript check and Windows installer build were not run locally because this environment does not have the project's npm dependencies installed and is not a Windows build host. GitHub Actions is configured to perform those checks on Windows.

## Performance expectations

The importer stores PDF crop geometry and renders voter crops on demand, rather than permanently saving one image per voter. That reduces storage and repeated work. Millisecond completion for a large PDF or thousands of output slips cannot be guaranteed; actual timings depend on page count, PDF complexity, output DPI, CPU, and storage speed. Benchmarking with the actual voter-list PDFs is required before setting performance targets.

## Before production use

Upload the real two voter-list PDFs and the complete HTML template project (including `bangla_election_voter_slip_generator`) so the actual page layout, serial anchors, cancelled records, crop margins, and each required HTML template can be validated and integrated. Do not use the generated installer for election-office production until those real-file checks pass.
