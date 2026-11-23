"""One piece's settings and folder layout, shared by every script.

<piece>/
  <the score>.pdf
  score.mscz            master, corrected by hand in MuseScore
  _source/piece.json    settings (see references/piece-json.md)
  _work/                omr/, pages/, lyrics.json, draft*.musicxml, proof/, practice/, solo/
"""
import json
import xml.etree.ElementTree as ET
import zipfile
from fractions import Fraction
from pathlib import Path

from tools import run_mscore  # noqa: F401  (re-exported for the other scripts)


PAIRS = {"TB": ("Tenor", "Bass"), "SA": ("Soprano", "Alto")}
DEFAULT_LAYOUTS = {"3": ["Soprano", "Alto", "TB"], "4": ["Extra", "Soprano", "Alto", "TB"]}


def geometry(omr):
    """Systems on one Audiveris page: bar stacks (x, beat slots) and staff y-ranges, in sheet pixels."""
    with zipfile.ZipFile(omr) as z:
        name = next(n for n in z.namelist() if n.endswith(".xml") and n.startswith("sheet#"))
        root = ET.fromstring(z.read(name))
    systems = []
    for sysel in root.iter("system"):
        stacks = []
        for st in sysel.findall("stack"):
            left = float(st.get("left"))
            if stacks and stacks[-1]["id"] == st.get("id"):   # courtesy key change after the barline
                stacks[-1]["right"] = float(st.get("right"))
                continue
            stacks.append({"id": st.get("id"), "left": left, "right": float(st.get("right")),
                           "slots": [(left + float(s.get("x-offset")), float(Fraction(s.get("time-offset")) * 4))
                                     for s in st.findall("slot")]})
        staves = []
        for part in sysel.findall("part"):
            for staff in part.findall("staff"):
                ys = [float(p.get("y")) for line in staff.find("lines").findall("line") for p in line.findall("point")]
                staves.append((min(ys), max(ys)))
        systems.append({"stacks": stacks, "staves": staves})
    pic = root.find("picture")
    return systems, (float(pic.get("width")), float(pic.get("height")))


class Piece:
    def __init__(self, folder):
        self.dir = Path(folder).resolve()
        self.cfg = json.loads((self.dir / "_source" / "piece.json").read_text(encoding="utf-8"))
        self.work = self.dir / "_work"
        self.master = self.dir / self.cfg.get("master", "score.mscz")
        self.out_dir = self.dir / self.cfg.get("out_dir", ".")
        self.omr_dir = self.dir / self.cfg.get("omr_dir", "_work/omr")

    def __getitem__(self, key):
        return self.cfg[key]

    def get(self, key, default=None):
        return self.cfg.get(key, default)

    @property
    def pdf(self):
        return self.dir / self.cfg["pdf"]

    @property
    def omr_pages(self):
        return sorted(self.omr_dir.glob("page*.omr"))

    @property
    def mxl_pages(self):
        return sorted(self.omr_dir.glob("page*.mxl"))

    @property
    def print_pages(self):
        return sorted((self.work / "pages").glob("p-*.png"), key=lambda p: int(p.stem.split("-")[1]))

    def layout(self, n_vocal):
        roles = self.get("staff_layouts", DEFAULT_LAYOUTS).get(str(n_vocal))
        if roles is None:
            raise SystemExit(f"no staff_layouts entry for a system with {n_vocal} vocal staves")
        return roles

    def systems(self):
        """(page number, first bar) for every printed system, counted from the scan; piece.json can overrule."""
        if "system_starts" in self.cfg:
            pages = self.cfg.get("page_starts", [0]) + [10 ** 9]
            return [(next(i for i in range(len(pages)) if pages[i + 1] > b) + 1, b) for b in self.cfg["system_starts"]]
        out, bar = [], self.get("first_bar", 0)
        for pno, omr in enumerate(self.omr_pages, 1):
            for sysd in geometry(omr)[0]:
                out.append((pno, bar))
                bar += len(sysd["stacks"])
        return out

    def page_starts(self):
        seen = {}
        for pno, bar in self.systems():
            seen.setdefault(pno, bar)
        return [seen[p] for p in sorted(seen)]

    def system_starts(self):
        return [bar for _, bar in self.systems()]

    def system_start_indices(self):
        """Measure indices (first measure = 0) where printed systems start."""
        return [bar - self.get("first_bar", 0) for bar in self.system_starts()]


if __name__ == "__main__":
    import sys
    p = Piece(sys.argv[1])
    for pno, bar in p.systems():
        print(f"page {pno:2d}  system starts at bar {bar}")
