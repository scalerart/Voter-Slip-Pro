# VoterSlip Pro v5.10.3 — Word Export Fix

- Word Export now performs an idempotent extraction preflight for selected imports.
- Manual Verified flags are never a prerequisite for Word export.
- All extracted records are included; incomplete fields use an explicit placeholder rather than fabricated values.
- OCR/structural warnings and duplicate voter numbers are reported without blocking export.
- Engine build removes any previous executable before PyInstaller runs, preventing stale Python binaries from being packaged.
- RPC regression test covers the reported 869-unverified-record case.

## Accuracy note
Automated checks validate structure, formats, and extraction consistency. They cannot prove that every OCR-recognized Bengali name/address matches the source image or an Election Commission master record. Ambiguous values are not silently guessed.
