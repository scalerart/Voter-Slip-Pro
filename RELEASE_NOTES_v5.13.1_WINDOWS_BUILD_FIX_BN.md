# VoterSlip Pro v5.13.1 — Windows Build Configuration Fix

## Fix
- Removed the unsupported top-level `publisherName` property from `electron-builder.yml`.
- Kept the application author metadata (`author: ABDUL KADIR`) in `package.json`.
- Updated the application version to `5.13.1`.

## Why
The Windows build failed during electron-builder configuration validation because the installed electron-builder version does not accept `publisherName` as a top-level configuration property.

## Validation scope
Python engine tests and source syntax checks are run separately. A successful GitHub Actions Windows installer build still needs to be confirmed by running the workflow in GitHub Actions.
