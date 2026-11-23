"""Proof sheets: each printed system above the same bars engraved from the draft.

usage: proof.py <piece dir> [score.mscz]     (default: _work/draft.mscz)
needs _work/pages/p-*.png (pdftoppm -r 300 -gray -png <pdf> _work/pages/p)
writes _work/proof/sheets/sysNN_barM.png
"""
import re
import shutil
import sys
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image

from piece import Piece, geometry, run_mscore

STYLE = {"pageWidth": "8.5", "pageHeight": "6", "pagePrintableWidth": "7.6", "showHeader": "0",
         "showFooter": "0", "measureNumberInterval": "1", "showMeasureNumberOne": "1",
         "lastSystemFillLimit": "0", "spatium": "1.75"}
ABOVE, BELOW = 170, 130   # sheet px kept around the outer staves, for text above and lyrics/bar numbers below


def engrave(mscz, work, system_starts):
    """One printed system per page, so engraved and printed systems line up one-to-one."""
    d = work / "x"
    shutil.rmtree(d, ignore_errors=True)
    with zipfile.ZipFile(mscz) as z:
        z.extractall(d)
    mscx = next(d.glob("*.mscx"))
    s = mscx.read_text(encoding="utf-8")
    s = re.sub(r"<LayoutBreak>.*?</LayoutBreak>\s*", "", s, flags=re.S)
    s = re.sub(r"<(VBox|TBox)>.*?</\1>\s*", "", s, flags=re.S)
    first_staff = s.index("<Staff id=\"1\">", s.index("</Part>"))
    end_first = s.index("</Staff>", first_staff)
    head, body, tail = s[:first_staff], s[first_staff:end_first], s[end_first:]
    bars = body.split("<Measure")
    brk = '<LayoutBreak>\n<subtype>page</subtype>\n</LayoutBreak>\n'
    for i in range(1, len(bars)):
        bar = i - 1
        if bar + 1 in system_starts or bar == len(bars) - 2:
            bars[i] = bars[i].replace("</Measure>", brk + "</Measure>", 1)
    mscx.write_text(head + "<Measure".join(bars) + tail, encoding="utf-8")
    style = d / "score_style.mss"
    st = style.read_text(encoding="utf-8")
    for k, v in STYLE.items():
        st, n = re.subn(rf"<{k}>[^<]*</{k}>", f"<{k}>{v}</{k}>", st)
        if not n:
            st = st.replace("</Style>", f"<{k}>{v}</{k}>\n</Style>")
    style.write_text(st, encoding="utf-8")
    out = work / "proof.mscz"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(d.rglob("*")):
            if p.is_file():
                z.write(p, p.relative_to(d))
    pages = work / "eng"
    shutil.rmtree(pages, ignore_errors=True)
    pages.mkdir()
    run_mscore(pages / "s-1.png", "-r", "200", "-o", str(pages / "s.png"), str(out))
    return sorted(pages.glob("s-*.png"), key=lambda p: int(p.stem.split("-")[1]))


def trim(img):
    a = np.array(img.convert("L"))
    rows = np.where((a < 200).any(axis=1))[0]
    cols = np.where((a < 200).any(axis=0))[0]
    return img.crop((cols[0], rows[0], cols[-1] + 1, rows[-1] + 1))


def printed_systems(piece):
    """Crops of every printed system, located by the staff lines Audiveris found."""
    for omr, page_png in zip(piece.omr_pages, piece.print_pages):
        img = Image.open(page_png).convert("L")
        systems, (_, sheet_h) = geometry(omr)
        k = img.height / sheet_h
        for sysd in systems:
            y0 = max(0, int((sysd["staves"][0][0] - ABOVE) * k))
            y1 = min(img.height, int((sysd["staves"][-1][1] + BELOW) * k))
            yield trim(img.crop((0, y0, img.width, y1)))


def main(folder, mscz=None):
    piece = Piece(folder)
    work = piece.work / "proof"
    work.mkdir(parents=True, exist_ok=True)
    starts = piece.system_starts()
    eng = engrave(Path(mscz) if mscz else piece.work / "draft.mscz", work, piece.system_start_indices())
    sheets = work / "sheets"
    shutil.rmtree(sheets, ignore_errors=True)
    sheets.mkdir()
    for k, (orig, bar) in enumerate(zip(printed_systems(piece), starts)):
        e = trim(Image.open(eng[k]))
        e = e.resize((orig.width, int(e.height * orig.width / e.width)))
        sheet = Image.new("L", (orig.width, orig.height + e.height + 40), 255)
        sheet.paste(orig, (0, 0))
        sheet.paste(Image.new("L", (orig.width, 6), 0), (0, orig.height + 17))
        sheet.paste(e.convert("L"), (0, orig.height + 40))
        sheet.save(sheets / f"sys{k:02d}_bar{bar}.png")
    print(len(starts), "systems,", len(eng), "engraved pages ->", sheets)
    if len(eng) != len(starts):
        print("engraved page count differs from the printed systems: check the bar count")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
