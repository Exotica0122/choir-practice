"""Lyrics from a born-digital PDF's text layer, placed by position against the Audiveris page geometry.

usage: lyrics.py <piece dir>            writes _work/lyrics.json
       lyrics.py <piece dir> --fonts    lists the PDF's text fonts, to find the lyric font for piece.json
"""
import json
import sys
from collections import Counter

import pymupdf as fitz

from piece import PAIRS, Piece, geometry


def fonts(doc):
    count = Counter()
    for page in doc:
        for b in page.get_text("dict")["blocks"]:
            for line in b.get("lines", []):
                for s in line["spans"]:
                    count[(s["font"], round(s["size"], 1))] += len(s["text"].split())
    for (font, size), n in count.most_common(12):
        print(f"{n:6d} words  {font} {size}")


def words(page, font, size, px_per_pt):
    out = []
    for b in page.get_text("rawdict")["blocks"]:
        for line in b.get("lines", []):
            for s in line["spans"]:
                if s["font"] != font or abs(s["size"] - size) > 0.2:
                    continue
                word = []
                for ch in s["chars"] + [{"c": " ", "bbox": None}]:
                    if ch["c"].isspace():
                        if word:
                            x0, y0 = word[0]["bbox"][:2]
                            x1, y1 = word[-1]["bbox"][2:]
                            text = "".join(c["c"] for c in word).replace("ﬁ", "fi").replace("ﬂ", "fl")
                            out.append({"text": text, "x0": x0 * px_per_pt, "x1": x1 * px_per_pt,
                                        "cy": (y0 + y1) / 2 * px_per_pt})
                        word = []
                    else:
                        word.append(ch)
    return out


def place(systems, ws, roles_for, first_bar):
    """Attach each word to (role, bar, slot candidates); hyphen tokens set syllabic.

    A word under a closed two-part staff goes to both parts; above it and nearer to it, to the upper part only.
    """
    bar0, placed = first_bar, []
    for sysd in systems:
        staves = sysd["staves"]
        vocal = staves[:-2]
        roles = roles_for(len(vocal))
        top, bottom = staves[0][0] - 150, staves[-1][1]
        lines = {}
        for w in ws:
            if not (top < w["cy"] < bottom):
                continue
            k = None
            for i, (t, b) in enumerate(vocal):
                nxt = vocal[i + 1][0] if i + 1 < len(vocal) else staves[len(vocal)][0]
                if b < w["cy"] < nxt:
                    k = (i, "below")
                    if i + 1 < len(vocal) and roles[i + 1] in PAIRS and (nxt - w["cy"]) < (w["cy"] - b):
                        k = (i + 1, "above")
            if k is None:
                continue
            lines.setdefault((k, round(w["cy"] / 20)), []).append(w)
        for ((i, where), _), line in sorted(lines.items(), key=lambda kv: kv[0][1]):
            line.sort(key=lambda w: w["x0"])
            role = roles[i]
            if role in PAIRS and where == "above":
                role = PAIRS[role][0]
            for j, w in enumerate(line):
                if w["text"] == "-":
                    continue
                prev_h = j > 0 and line[j - 1]["text"] == "-"
                next_h = j + 1 < len(line) and line[j + 1]["text"] == "-"
                syl = {(False, False): "single", (False, True): "begin",
                       (True, True): "middle", (True, False): "end"}[(prev_h, next_h)]
                cx = (w["x0"] + w["x1"]) / 2
                for bi, st in enumerate(sysd["stacks"]):
                    if st["left"] - 10 <= w["x0"] < st["right"]:
                        placed.append({"role": role, "bar": bar0 + bi, "text": w["text"], "syllabic": syl,
                                       "x0": w["x0"], "cx": cx, "slots": st["slots"]})
                        break
        bar0 += len(sysd["stacks"])
    return placed


def main(folder, list_fonts=False):
    piece = Piece(folder)
    doc = fitz.open(piece.pdf)
    if list_fonts:
        fonts(doc)
        return
    font, size = piece["lyrics"]["font"], piece["lyrics"]["size"]
    all_words = []
    for pno, (omr, start) in enumerate(zip(piece.omr_pages, piece.page_starts())):
        systems, (sheet_w, _) = geometry(omr)
        px_per_pt = sheet_w / doc[pno].rect.width
        all_words += place(systems, words(doc[pno], font, size, px_per_pt), piece.layout, start)
    out = piece.work / "lyrics.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(all_words, ensure_ascii=False, indent=0), encoding="utf-8")
    print(len(all_words), "lyric syllables ->", out)
    if not all_words:
        print("no words in that font: run with --fonts, or set \"lyrics\": null to keep the OMR lyrics")


if __name__ == "__main__":
    main(sys.argv[1], "--fonts" in sys.argv[2:])
