"""MuseScore import of a draft MusicXML, with the pickup counted as bar 0 like the print.

usage: build_master.py <piece dir>            _work/draft.musicxml -> _work/draft.mscz
       build_master.py <piece dir> --master   also copies it to score.mscz (refuses to overwrite)
"""
import re
import shutil
import sys
import zipfile

from piece import Piece, run_mscore


def import_musicxml(src, out):
    """MuseScore marks a short first bar irregular and also sets noOffset -1, which numbers every bar one low."""
    raw = out.with_name(out.stem + "_raw.mscz")
    raw.unlink(missing_ok=True)
    run_mscore(raw, "-o", str(raw), str(src))
    with zipfile.ZipFile(raw) as z:
        files = {n: z.read(n) for n in z.namelist()}
    name = next(n for n in files if n.endswith(".mscx"))
    mscx = files[name].decode("utf-8")
    if "<irregular>1</irregular>" in mscx:
        mscx = re.sub(r"\s*<noOffset>-1</noOffset>", "", mscx)
    else:
        mscx = mscx.replace("<noOffset>-1</noOffset>", "<irregular>1</irregular>")
    files[name] = mscx.encode("utf-8")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for n, data in files.items():
            z.writestr(n, data)
    raw.unlink()
    return out


def main(folder, as_master=False):
    piece = Piece(folder)
    draft = import_musicxml(piece.work / "draft.musicxml", piece.work / "draft.mscz")
    print("wrote", draft)
    if as_master:
        if piece.master.exists():
            raise SystemExit(f"{piece.master} exists and may hold hand corrections; move it aside first")
        shutil.copy(draft, piece.master)
        print("wrote", piece.master)


if __name__ == "__main__":
    main(sys.argv[1], "--master" in sys.argv[2:])
