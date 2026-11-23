"""Optical music recognition with Audiveris, one page at a time.

usage: scan.py <piece dir>
reads the PDF named in piece.json; writes _work/omr/pageNN.png, pageNN.mxl (notes) and pageNN.omr (layout)
"""
import shutil
import subprocess
import sys

import numpy as np
from PIL import Image, ImageOps

from piece import Piece
from tools import audiveris, require

DPI = 400            # Audiveris wants a big image; the layout code expects 400 dpi letter pages
TARGET_HEIGHT = 3500
TIMEOUT = 3600


def best_skew(gray, limit=6.0, step=0.25):
    """The rotation that makes staff lines most horizontal, judged inside the frame so fill never wins."""
    image = Image.fromarray(gray)
    h, w = gray.shape
    box = (int(w * 0.18), int(h * 0.18), w - int(w * 0.18), h - int(h * 0.18))
    threshold = float(np.percentile(gray[box[1]:box[3], box[0]:box[2]], 35))
    best_angle, best_score = 0.0, None
    for angle in np.arange(-limit, limit + 1e-9, step):
        patch = np.asarray(image.rotate(angle, resample=Image.BILINEAR, fillcolor=255).crop(box), dtype=float)
        inked = (patch < threshold).mean(axis=1)
        if inked.mean() <= 1e-6:
            continue
        score = float(inked.var() / inked.mean() ** 2)
        if best_score is None or score > best_score:
            best_angle, best_score = float(angle), score
    return best_angle


def prepare(src, dst):
    """Upright, greyscale, deskewed, contrast-stretched: what OMR reads best. Returns the skew corrected."""
    image = ImageOps.grayscale(ImageOps.exif_transpose(Image.open(src)))
    if image.width > image.height:
        image = image.transpose(Image.ROTATE_90)
    if image.height < TARGET_HEIGHT:
        scale = TARGET_HEIGHT / image.height
        image = image.resize((int(image.width * scale), TARGET_HEIGHT), Image.LANCZOS)
    thumb = image.copy()
    thumb.thumbnail((1000, 1000), Image.LANCZOS)
    angle = best_skew(np.asarray(thumb, dtype=np.uint8))
    if abs(angle) > 0.05:
        image = image.rotate(angle, resample=Image.BICUBIC, fillcolor=255, expand=True)
    ImageOps.autocontrast(image, cutoff=1).save(dst, "PNG")
    return angle


def main(folder):
    piece = Piece(folder)
    engine = require("audiveris", audiveris())
    out = piece.omr_dir
    raster = out / "_raster"
    shutil.rmtree(raster, ignore_errors=True)
    raster.mkdir(parents=True)
    subprocess.run(["pdftoppm", "-r", str(DPI), "-gray", "-png", str(piece.pdf), str(raster / "p")], check=True)
    pages = sorted(raster.glob("p-*.png"), key=lambda p: int(p.stem.split("-")[1]))
    failed = []
    for i, src in enumerate(pages, 1):
        page = out / f"page{i:02d}.png"
        skew = prepare(src, page)
        done = subprocess.run([engine, "-batch", "-export", "-output", str(out), "--", str(page)],
                              capture_output=True, text=True, timeout=TIMEOUT)
        warnings = [line for line in (done.stdout or "").splitlines() if line.startswith(("WARN", "SEVERE"))]
        (out / f"page{i:02d}.warnings.txt").write_text("\n".join(warnings), encoding="utf-8")
        mxl = sorted(out.glob(f"page{i:02d}*.mxl"))
        ok = (out / f"page{i:02d}.mxl").exists() and (out / f"page{i:02d}.omr").exists()
        print(f"page {i:2d}  skew {skew:+.2f}  {'ok' if ok else 'FAILED'}  {len(warnings)} warning(s)")
        if len(mxl) > 1:
            print(f"  read as {len(mxl)} movements: join them into page{i:02d}.mxl by hand")
        if not ok:
            failed.append(i)
    shutil.rmtree(raster)
    if failed:
        raise SystemExit(f"pages {failed} were not recognised; see the .warnings.txt files")
    print(len(pages), "pages ->", out)


if __name__ == "__main__":
    main(sys.argv[1])
