"""Exact text recovery for Election Commission PDFs: glyph ID -> Bengali, no OCR."""
import hashlib, io, json, re
from pathlib import Path
import pymupdf
from functools import lru_cache
from fontTools.ttLib import TTFont

def shapes(font_bytes, gids):
    t = TTFont(io.BytesIO(font_bytes)); order = t.getGlyphOrder(); glyf = t["glyf"]
    out = {}
    for g in gids:
        if g < len(order):
            c, e, f = glyf[order[g]].getCoordinates(glyf)
            out[g] = hashlib.sha1(repr((list(c), list(e))).encode()).hexdigest()[:16]
    return out

def open_decoded(path):
    """Replace the broken ToUnicode table. A glyph whose outline differs from the
    verified one becomes the marker U+E000, so it is flagged instead of guessed."""
    table = {int(k): v for k, v in json.loads(Path(__file__).with_name("glyph_map.json").read_text(encoding="utf-8")).items()}
    doc = pymupdf.open(path); done = set()
    for page in doc:
        for f in page.get_fonts():
            xref = f[0]
            if "Bangla" not in f[3] or xref in done:
                continue
            done.add(xref)
            have = shapes(doc.extract_font(xref)[3], range(65535) if False else table)
            count = len(TTFont(io.BytesIO(doc.extract_font(xref)[3])).getGlyphOrder())
            lines = []
            for g in range(count):
                value = table[g][0] if g in table and have.get(g) == table[g][1] else "\ue000"
                lines.append(f"<{g:04X}> <{value.encode('utf-16-be').hex()}>")
            body = "".join(f"{len(lines[i:i+100])} beginbfchar\n" + "\n".join(lines[i:i+100]) + "\nendbfchar\n" for i in range(0, len(lines), 100))
            cmap = ("/CIDInit /ProcSet findresource begin 12 dict begin begincmap /CMapName /Fix def\n"
                    "1 begincodespacerange <0000> <FFFF> endcodespacerange\n" + body + "endcmap end end")
            ref = int(doc.xref_get_key(xref, "ToUnicode")[1].split()[0])
            doc.update_stream(ref, cmap.encode())
    return doc

_C = "[\u0995-\u09b9\u09ce\u09dc-\u09df]\u09bc?"
_CL = f"(?:{_C}\u09cd)*{_C}(?:\u09cd[\u09af\u09b2\u09ac])*"

def reorder(text):
    """Visual glyph order -> Unicode logical order."""
    text = text.replace("\ue002", "")  # .notdef: the PDF's own empty box
    text = re.sub(f"([\u09bf\u09c7\u09c8])({_CL})", r"\2\1", text)
    text = re.sub(f"({_CL}\u09cd?)([\u09be-\u09cc\u09d7\u0981]*)\ue001", "\u09b0\u09cd\\1\\2", text)
    text = re.sub("\u0981([\u09be-\u09cc])", "\\1\u0981", text)
    text = text.replace("\x00", "")
    return text.replace("\u09c7\u09be", "\u09cb").replace("\u09c7\u09d7", "\u09cc")

_REC = re.compile(
    r"^([০-৯]{3,4})\. নাম: ?(.*)\nভোটার নং: ?([০-৯]+)\nপিতা: ?(.*)\nমাতা: ?(.*)\n"
    r"পেশা: ?(.*?),? ?জন্ম তারিখ: ?([০-৯/]+)\nঠিকানা: ?(.*(?:\n(?![০-৯]{3,4}\.).*(?:লক্ষ্মীপুর|রায়পুর).*)?)", re.M)

def parse_pdf(path):
    return _parse(str(path), Path(path).stat().st_mtime_ns)

@lru_cache(maxsize=4)
def _parse(path, _mtime):
    """{serial: record} for every complete voter block. Incomplete or unknown-glyph blocks are omitted."""
    doc = open_decoded(path)
    text = "\n".join(reorder(p.get_text("text")) for p in doc)
    doc.close()
    keys = ("serial", "name", "voter_no", "father", "mother", "occupation", "birth_date", "address")
    out = {}
    for m in _REC.finditer(text):
        values = [v.replace("\n", " ").strip() for v in m.groups()]
        if not any("\ue000" in v or "\ue001" in v for v in values):
            out[values[0].zfill(4).replace("0", "০")] = dict(zip(keys, values))
    return out
