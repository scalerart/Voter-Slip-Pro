# Build Verification — 2026-12-25

## Verified in this environment

- Python syntax compilation: PASS (`python -m compileall -q python-engine tests`)
- Python regression suite: PASS (34 tests)
- Five built-in template render smoke test: PASS (each template produced a non-empty PDF)
- Existing serial normalization, borderless crop, database, Bengali font, and Cut & Stack regression tests: PASS

## Not verified in this environment

- React/TypeScript typecheck and Vite production build: BLOCKED. `npm ci` cannot run because this repository has no package-lock; `npm install` timed out. A direct `tsc` attempt failed because React, React DOM, and lucide-react packages/types were unavailable, so JSX typechecking cannot be certified.
- Electron/Windows installer: NOT RUN. This Linux environment cannot certify a clean Windows 10/11 installation.
- Real-world 111-page and 51-page voter-list regression: NOT RUN. Those two original PDF datasets were not included in the current upload.
- Scanned-only OCR: NOT certified; the current engine's OCR capability is not a complete bundled Bengali OCR pipeline.

Do not treat this report as a Windows release certification.
