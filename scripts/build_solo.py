"""Copy of the master with the solo/descant line as a Solo staff above the soprano.

usage: build_solo.py <piece dir>     writes _work/solo/score_solo.mscz
The line comes from _work/draft_solo.musicxml; piece.json "solo" gives its bars and any text fixes.
"""
import re
import sys
import zipfile

from build_master import import_musicxml
from piece import Piece


def staff_span(mscx, staff_id):
    start = mscx.index(f'<Staff id="{staff_id}">')
    return start, mscx.index("</Staff>", start) + len("</Staff>")


def solo_staff(solo_mscx, master_first_bar, solo_bars, text_fixes):
    s, e = staff_span(solo_mscx, 1)
    bars = solo_mscx[s:e].split("<Measure")
    header = re.search(r"<Clef>.*?</TimeSig>", master_first_bar, re.S).group(0)
    header = re.sub(r"\s*<eid>[^<]*</eid>", "", header)
    bars[1] = bars[1].replace("<voice>", "<voice>\n" + header, 1)
    stray = [i - 1 for i in range(1, len(bars)) if i - 1 not in solo_bars and "<Chord>" in bars[i]]
    if stray:
        print("notes outside the solo bars, kept as printed:", stray)
    staff = "<Measure".join(bars)
    for wrong, right in text_fixes.items():
        staff = staff.replace(wrong, right)
    return staff.replace('<Staff id="1">', '<Staff id="0">', 1)


def build(piece, master=None):
    cfg = piece["solo"]
    first = piece.get("first_bar", 0)
    solo_bars = {b - first for lo, hi in cfg["bars"] for b in range(lo, hi + 1)}
    out_dir = piece.work / "solo"
    out_dir.mkdir(parents=True, exist_ok=True)
    solo_raw = import_musicxml(piece.work / "draft_solo.musicxml", out_dir / "solo_line.mscz")

    with zipfile.ZipFile(master or piece.master) as z:
        name = next(n for n in z.namelist() if n.endswith(".mscx"))
        mscx = z.read(name).decode("utf-8")
        files = {n: z.read(n) for n in z.namelist() if n != name}
    with zipfile.ZipFile(solo_raw) as z:
        solo = z.read(next(n for n in z.namelist() if n.endswith(".mscx"))).decode("utf-8")

    sop = re.search(r'<Part id="1">.*?</Part>', mscx, re.S).group(0)
    part = re.sub(r"\s*<eid>[^<]*</eid>", "", sop)
    part = re.sub(r"(<(?:trackName|longName|shortName)>)[^<]*(</)", r"\1Solo\2", part)
    part = part.replace('<Part id="1">', '<Part id="0">')
    s, _ = staff_span(mscx, 1)
    staff = solo_staff(solo, mscx[s:].split("<Measure")[1], solo_bars, cfg.get("text_fixes", {}))

    mscx = mscx.replace('<Part id="1">', part + '\n    <Part id="1">', 1)
    mscx = mscx.replace('<Staff id="1">', staff + '\n    <Staff id="1">', 1)
    mscx = re.sub(r'<(Part|Staff) id="(\d+)">', lambda m: f'<{m[1]} id="{int(m[2]) + 1}">', mscx)

    out = out_dir / "score_solo.mscz"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(name, mscx)
        for n, data in files.items():
            z.writestr(n, data)
    return out


if __name__ == "__main__":
    print("wrote", build(Piece(sys.argv[1])))
