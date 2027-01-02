from pathlib import Path
import shutil
import sys

from PyInstaller.__main__ import run

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "python-engine"
FONT_DIR = ENGINE / "voterslip_engine" / "fonts"
REQUIRED_BENGALI_FONTS = (
    "HindSiliguri-Regular.ttf", "NotoSansBengali-Regular.ttf",
    "NotoSansBengali-Bold.ttf", "NotoSerifBengali-Regular.ttf",
    "BalooDa2.ttf", "TiroBangla-Regular.ttf", "Kalpurush.ttf",
)
missing_fonts = [name for name in REQUIRED_BENGALI_FONTS if not (FONT_DIR / name).is_file()]
if missing_fonts:
    raise SystemExit("Missing Bengali fonts: " + ", ".join(missing_fonts) +
                     r". Run scripts\download-fonts.ps1 before building.")
OUT = ROOT / "resources" / "engine"
WORK = ROOT / "build" / "pyinstaller"
SPEC = ROOT / "build" / "spec"

OUT.mkdir(parents=True, exist_ok=True)
WORK.mkdir(parents=True, exist_ok=True)
SPEC.mkdir(parents=True, exist_ok=True)
# Remove a previously bundled executable so a failed PyInstaller run cannot
# leave a stale engine that electron-builder might package as the new release.
expected = OUT / ("voterslip_engine.exe" if sys.platform == "win32" else "voterslip_engine")
if expected.exists():
    expected.unlink()
shutil.rmtree(WORK, ignore_errors=True)
WORK.mkdir(parents=True, exist_ok=True)

args = [
    str(ENGINE / "run_engine.py"),
    "--name=voterslip_engine",
    "--onefile",
    "--clean",
    "--noconfirm",
    f"--paths={ENGINE}",
    f"--distpath={OUT}",
    f"--workpath={WORK}",
    f"--specpath={SPEC}",
    "--collect-all=fitz",
    "--collect-all=pymupdf",
    "--collect-all=reportlab",
    "--collect-all=PIL",
    "--collect-all=docx",
    "--collect-all=lxml",
    "--hidden-import=docx",
    "--hidden-import=fitz",
    "--collect-submodules=fontTools",
    "--hidden-import=reportlab.pdfbase._fontdata",
    f"--add-data={ENGINE / 'voterslip_engine' / 'fonts'}{';' if sys.platform == 'win32' else ':'}voterslip_engine/fonts",
    f"--add-data={ENGINE / 'voterslip_engine' / 'house_aliases.json'}{';' if sys.platform == 'win32' else ':'}voterslip_engine",
    f"--add-data={ENGINE / 'voterslip_engine' / 'glyph_map.json'}{';' if sys.platform == 'win32' else ':'}voterslip_engine",
]
run(args)
if not expected.is_file():
    raise SystemExit(f"PyInstaller output missing: {expected}")
print(f"Engine ready: {expected}")
