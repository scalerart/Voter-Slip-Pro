# Automatic extraction / Word export QA — v5.10.3

- Regression: 869 records with `verified=0` are still exported.
- RPC export invokes idempotent extraction first, then exports without a human verification gate.
- Manual verification required: false.
- Duplicate and incomplete fields are reported; neither blocks document creation.
- Build script deletes an old bundled engine before building a fresh one.

The test suite is run separately in the build environment. OCR factual correctness cannot be guaranteed from a scan alone; source-image ambiguity is reported rather than invented.
