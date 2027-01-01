# QA Report — VoterSlip Pro v5.13.1

## Change
Removed unsupported `publisherName` from the root of `electron-builder.yml`. The package author remains `ABDUL KADIR` in `package.json`.

## Checks
- Python compile check: run before release.
- Python unit tests: run before release.
- Electron Builder / Windows installer: not executed in this environment; GitHub Actions must confirm the complete Windows build.

## Important
This change addresses the exact configuration-validation error shown in the supplied GitHub Actions screenshot. It does not establish that later build stages will pass; any subsequent error should be diagnosed from the new workflow log.
