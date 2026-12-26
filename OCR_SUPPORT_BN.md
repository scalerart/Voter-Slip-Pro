# বাংলা OCR ও Scanned PDF Support

VoterSlip Pro v5.5.0 supports two import paths:

- Text-layer PDF: voter serial/name anchors and complete text blocks are used directly.
- Scanned/image-only PDF: bundled Tesseract OCR (`ben+eng`) is attempted to locate serial/name anchors. The software then crops the complete 3-column voter cell, not only OCR-recognized text.

For the described Election Commission layout, OCR grid fallback keeps all 15 cells on the first voter page and all 18 cells on subsequent pages. If OCR misses a serial, the corresponding cell is retained as an unverified crop rather than silently dropped. Those entries appear as unverified serials and should be checked in the crop review workflow.

The Windows GitHub Actions workflow installs Tesseract and checks that `ben.traineddata` and `eng.traineddata` are present before building the installer. The runtime is bundled under `resources/tesseract` and exposed to the Python engine through `PATH` and `TESSDATA_PREFIX`.

OCR is not a guarantee of perfect text recognition on every scan. Low-resolution, skewed, blurred, or unusually formatted PDFs still require preview/review; the source image itself is preserved in the generated slip.
