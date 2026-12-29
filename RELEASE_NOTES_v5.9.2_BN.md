# VoterSlip Pro v5.9.2 — Layout & PDF Performance

## Slip field order
- Default template layout is now top-to-bottom: polling centre, voter area, election date and ward on one shared row, then voter-record crop.
- Old untouched v5.9.1 default layouts are migrated to the new default. User-customized layouts are preserved.
- Designer and live preview use the same 12pt CSS font size for the editable metadata layers.

## Fixed PDF typography
- Uploaded-template metadata labels/values (centre, area, date, ward) render at a strict 12pt.
- Font scaling is disabled for those metadata images; insufficient box geometry raises a clear layout-fit error instead of silently shrinking text.
- The voter-record layer remains a source-PDF crop to preserve original voter data fidelity; its glyph size is determined by the source voter-list PDF and the crop scale, not a font object.

## PDF performance
- Repeated metadata artwork is rasterized once per export and reused from temporary assets.
- Static template/photo/symbol assets use stable file-path XObjects rather than repeated ImageReader pixel hashing.
- Per-voter raster crops are staged as temporary JPEGs and embedded as reusable file-backed XObjects.
- ReportLab ASCII85 wrapping is disabled for already-compressed JPEG streams (direct DCTDecode), reducing CPU work and PDF size without lowering image quality.

## Verification
- Python unit tests: 48 passed.
- Real voter PDF benchmark, 869 records, 6-up, 100 DPI: 2.65 seconds PDF generation.
- Real voter PDF benchmark, 1,860 records, 6-up, 100 DPI: 5.60 seconds PDF generation.
- Benchmarks ran in the current Linux test environment; Windows speed depends on hardware, storage, and PDF source complexity.
- Electron/TypeScript Windows packaging was not run in this environment.
