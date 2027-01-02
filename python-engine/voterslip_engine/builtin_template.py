"""Built-in slip design drawn from the candidate form (used when no design image is uploaded)."""
import base64, html, os, tempfile
import pymupdf

LAYOUT = {"center": {"x": 2, "y": 56, "w": 96, "h": 4}, "area": {"x": 2, "y": 60, "w": 72, "h": 4},
          "ward": {"x": 76, "y": 60, "w": 22, "h": 4}, "voter": {"x": 2, "y": 65, "w": 90, "h": 22},
          "date": {"x": 12, "y": 88, "w": 76, "h": 5}}
NAVY = (0.08, 0.11, 0.19)

def build_template(cand, font_path):
    get = lambda k: str((cand[k] if k in cand.keys() else "") or "").strip()
    W, H = 640, 608
    doc = pymupdf.open(); page = doc.new_page(width=W, height=H)
    arch = pymupdf.Archive(os.path.dirname(font_path))
    css = f"@font-face{{font-family:bn;src:url({os.path.basename(font_path)});}} *{{font-family:bn;margin:0;padding:0;line-height:1.25}}"

    def text(box, value, size, color="#14192f", align="center"):
        if value:
            page.insert_htmlbox(pymupdf.Rect(box), f'<div style="font-size:{size}px;font-weight:bold;color:{color};text-align:{align}">{html.escape(value)}</div>', css=css, archive=arch)

    def box(r, fill=None, radius=None):
        page.draw_rect(pymupdf.Rect(r), color=NAVY, fill=fill, width=1.2, radius=radius)

    def image(r, key):
        if os.path.isfile(get(key)):
            page.insert_image(pymupdf.Rect(r), filename=get(key), keep_proportion=True)

    box((4, 4, 636, 604))
    if get("slogan_top"):
        box((250, 12, 390, 34), radius=0.4); text((250, 13, 390, 36), get("slogan_top"), 13)
    text((10, 36, 630, 68), get("election_title") or "আসন্ন ইউনিয়ন পরিষদ নির্বাচনে", 23)
    text((10, 68, 630, 94), get("area_name"), 18)
    text((60, 100, 268, 124), get("party_line"), 14, align="right")
    page.draw_rect(pymupdf.Rect(272, 99, 420, 125), color=NAVY, fill=NAVY)
    text((272, 101, 420, 128), get("position"), 17, "#ffffff")
    box((422, 99, 510, 125)); text((422, 101, 510, 128), "পদপ্রার্থী", 15)
    image((10, 132, 210, 324), "photo_path")
    page.draw_rect(pymupdf.Rect(346, 142, 636, 188), color=NAVY, fill=NAVY, radius=0.3)
    text((352, 148, 630, 190), f"{get('name')} কে", 23, "#ffffff")
    symbol = get("symbol_name")
    text((215, 205, 465, 300), "", 20)
    for i, line in enumerate((f"{symbol} প্রতীকে" if symbol else "", "ভোট দিয়ে", "জয়যুক্ত করুন")):
        text((215, 208 + i * 31, 465, 242 + i * 31), line, 21)
    image((478, 198, 608, 318), "symbol_path")
    page.draw_line((4, 328), (636, 328), color=NAVY, width=1.2)
    box((250, 317, 390, 339), fill=(1, 1, 1), radius=0.4); text((250, 318, 390, 342), "ভোটারের তথ্য", 13)
    page.draw_line((4, 388), (636, 388), color=NAVY, width=1.2)
    if get("printer_credit"):
        text((200, 577, 626, 602), f"মুদ্রণে: {get('printer_credit')}", 13, "#000000", "right")
    fd, path = tempfile.mkstemp(suffix=".png", prefix="slip-design-"); os.close(fd)
    page.get_pixmap(matrix=pymupdf.Matrix(2, 2)).save(path)
    return path

BW_LAYOUT = {"center": {"x": 3, "y": 51.5, "w": 47, "h": 5.5}, "area": {"x": 51, "y": 51.5, "w": 46, "h": 5.5},
             "ward": {"x": 3, "y": 57.5, "w": 47, "h": 5.5}, "date": {"x": 51, "y": 57.5, "w": 46, "h": 5.5},
             "voter": {"x": 5, "y": 67, "w": 90, "h": 29}}

def build_bw(cand, font_path):
    get = lambda k: str((cand[k] if k in cand.keys() else "") or "").strip()
    doc = pymupdf.open(); page = doc.new_page(width=754, height=800)
    arch = pymupdf.Archive(os.path.dirname(font_path))
    css = f"@font-face{{font-family:bn;src:url({os.path.basename(font_path)});}} *{{font-family:bn;margin:0;padding:0;line-height:1.2}}"
    bold = os.path.join(os.path.dirname(font_path), "NotoSansBengali-Bold.ttf")
    if os.path.isfile(bold):
        css += "@font-face{font-family:bn;font-weight:bold;src:url(NotoSansBengali-Bold.ttf);}"
    black, grey = (0, 0, 0), (0.72, 0.72, 0.72)

    def text(r, value, size, color="#000000"):
        if value:
            page.insert_htmlbox(pymupdf.Rect(r), f'<div style="font-size:{size}px;font-weight:bold;color:{color};text-align:center">{html.escape(value)}</div>', css=css, archive=arch)

    def pill(r, radius):
        page.draw_rect(pymupdf.Rect(r), color=black, fill=black, radius=radius)

    def image(r, key):
        if os.path.isfile(get(key)):
            page.insert_image(pymupdf.Rect(r), filename=get(key), keep_proportion=True)

    image((562, 36, 732, 318), "photo_path")
    image((34, 30, 210, 215), "symbol_path")
    page.draw_oval(pymupdf.Rect(40, 198, 208, 232), color=black, fill=grey)
    text((230, 20, 545, 46), get("slogan_top"), 13)
    area = get("area_name")
    first, _, rest = area.partition(" ইউনিয়ন")
    text((210, 52, 560, 102), f"আসন্ন {first}".strip() if area else "", 35)
    text((210, 102, 560, 148), ("ইউনিয়ন" + rest) if rest else "", 33)
    text((210, 148, 560, 178), get("election_title"), 21)
    text((222, 178, 435, 248), get("position"), 50)
    pill((434, 192, 528, 223), 0.25); text((434, 193, 528, 226), "পদপ্রার্থী", 19, "#ffffff")
    page.draw_line((20, 246), (470, 246), color=grey, width=4)
    page.draw_line((20, 317), (458, 317), color=grey, width=4)
    text((25, 252, 462, 314), f"{get('name')} কে", 39)
    pill((34, 331, 338, 396), 0.25)
    symbol = get("symbol_name")
    text((38, 338, 334, 398), f"{symbol} মার্কায়" if symbol else "", 37, "#ffffff")
    text((344, 332, 734, 374), "ভোট দিয়ে জয়যুক্ত করুন।", 30)
    if get("printer_credit"):
        page.draw_rect(pymupdf.Rect(354, 372, 735, 402), color=black, width=1)
        text((357, 374, 732, 402), get("printer_credit"), 16)
    page.draw_rect(pymupdf.Rect(19, 18, 735, 782), color=black, width=1.5)
    page.draw_line((19, 403), (735, 403), color=black, width=1.5)
    page.draw_line((22, 518), (733, 518), color=black, width=2, dashes="[2 4] 0")
    fd, path = tempfile.mkstemp(suffix=".png", prefix="slip-design-"); os.close(fd)
    page.get_pixmap(matrix=pymupdf.Matrix(2, 2)).save(path)
    return path
