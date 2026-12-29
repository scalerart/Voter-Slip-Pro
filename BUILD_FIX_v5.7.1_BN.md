# VoterSlip Pro v5.7.1 — Windows Build Fix

- GitHub Actions now runs the Bengali font downloader and validation step before PyInstaller packaging.
- Font download script validates file signatures and size, retries a fallback Kalpurush source, and copies all six families into both the Python engine and UI asset folders.
- The engine build retains a hard preflight check so an incomplete font pack cannot silently produce an installer.

## Local build

Run `powershell -ExecutionPolicy Bypass -File scripts\download-fonts.ps1` once, then `npm run dist:win`. Internet access is required if the four non-Noto font files are not already present.
