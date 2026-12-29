# VoterSlip Pro v5.5.1 — Premium UI Update

## UI changes
- Rebuilt the desktop shell with a consistent 256px navigation rail, compact navigation, workspace header and responsive content spacing.
- Light mode is now the first-run default; the existing persisted Dark mode preference is respected.
- Replaced the previous dark-gradient look with neutral surface tokens, subtle borders, accessible focus rings and a restrained emerald accent.
- Applied shared visual tokens to existing import, voter database, candidate, slip generation, history and settings screens without changing their business logic or IPC calls.
- Improved small-window behavior with icon-only navigation and compact topbar controls.
- Updated app/package version to 5.5.1.

## Verification
- Python engine regression suite: 42/42 passed in this environment.
- ZIP integrity and source file presence: checked.
- TypeScript/Electron build: not verified here because npm dependencies could not be installed within the available execution window.
- Windows NSIS installer: not built here; run the GitHub Actions Windows workflow before distribution.

## Notes
This release changes the renderer's visual presentation only; it does not claim new OCR accuracy, crop accuracy, template capability or PDF performance beyond the v5.5.0 engine tests.
