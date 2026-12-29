# VoterSlip Pro v5.7.0 — Performance & Bengali font update

## Changes
- Resolve the selected PDF font path once per export instead of opening a SQLite connection for every Bengali text box.
- Use 100 DPI as the fast default; 75 DPI remains available for speed and 150 DPI is recommended for print clarity.
- Increase the default polling-center text box height and retain wrapped auto-fit rendering.
- Add six Bengali font choices to the PDF font selector and UI font selector.
- Add a Windows font-pack setup script. It downloads the four additional font files before setup/build; the two Noto families are already included.
- Preserve the legacy `bold` font RPC key for older UI/database compatibility.

## Benchmark (this build environment)
Using the supplied 1,860-voter / 111-page voter list, 6 slips per output page:

| Quality | Slips | Output pages | Measured generation time | Output size |
|---|---:|---:|---:|---:|
| 75 DPI | 1,860 | 310 | 19.14 s | 17.8 MB |
| 100 DPI | 1,860 | 310 | 21.39 s | 26.7 MB |
| 150 DPI | 1,860 | 310 | 24.26 s | 45.8 MB |

Using the supplied 869-voter / 51-page list at 100 DPI:
- Import: 2.71 s; all 869 serials verified.
- PDF generation: 10.37 s; 145 output pages.

The generated PDFs were reopened and checked: expected page counts, zero blank pages, and one searchable polling-center field per slip. These timings are from the build environment and are not a guarantee for every Windows PC. The previous user-reported 68.8 s run used a different environment, so direct hardware-to-hardware comparison is not controlled.

## Font installation
Run `scripts/setup-windows.ps1` or `scripts/build-windows.ps1`. Both invoke `scripts/download-fonts.ps1`, which downloads Hind Siliguri, Baloo Da 2, Tiro Bangla and Kalpurush into the app. An internet connection is required on the first setup/build. Noto Sans Bengali and Noto Serif Bengali are included in this source package.

## Verification limits
- Python unit tests are run in this environment.
- A Windows NSIS installer and the four remote font downloads cannot be executed/verified in this Linux build session.
- Please run the Windows setup/build scripts on the target PC before treating the installer as a release build.
