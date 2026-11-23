"""Where the external programs are. Each can be set with an environment variable; otherwise common
install locations are searched. doctor.py reports what was found."""
import glob
import os
import shutil
import subprocess
from pathlib import Path


def _first(*candidates):
    for c in candidates:
        if not c:
            continue
        found = shutil.which(c) or (c if os.path.exists(c) else None)
        if found:
            return found
    return None


def _globbed(*patterns):
    for pattern in patterns:
        hits = sorted(glob.glob(os.path.expanduser(pattern), recursive=True))
        if hits:
            return hits[-1]
    return None


def mscore():
    return _first(os.environ.get("CHOIR_MSCORE"), "mscore4", "mscore", "musescore4", "musescore",
                  "/Applications/MuseScore 4.app/Contents/MacOS/mscore",
                  _globbed("~/Applications/MuseScore*.AppImage", "/opt/MuseScore*/bin/mscore*"))


def soundfont():
    """MuseScore's own General MIDI soundfont: the practice videos are voiced with its Aahs, Oohs and piano."""
    return _first(os.environ.get("CHOIR_SOUNDFONT"),
                  "/Applications/MuseScore 4.app/Contents/Resources/sound/MS Basic.sf3",
                  _globbed("/usr/share/mscore*/sound/MS Basic.sf3", "/usr/share/sounds/sf3/MS*Basic.sf3",
                           "/usr/share/sounds/sf2/FluidR3_GM.sf2"))


def audiveris():
    return _first(os.environ.get("CHOIR_AUDIVERIS"), "audiveris", "Audiveris",
                  "/Applications/Audiveris.app/Contents/MacOS/Audiveris", "/opt/audiveris/bin/Audiveris")


def font():
    """(path, bold index, regular index) of a font that has Hangul; titles are often Korean."""
    env = os.environ.get("CHOIR_FONT")
    if env:
        return env, 0, 0
    if os.path.exists("/System/Library/Fonts/AppleSDGothicNeo.ttc"):
        return "/System/Library/Fonts/AppleSDGothicNeo.ttc", 6, 2
    noto = _globbed("/usr/share/fonts/**/NotoSansCJK-Bold.ttc", "/usr/share/fonts/**/NotoSansKR-Bold.*")
    if noto:
        return noto, 0, 0
    return None, 0, 0


def require(name, path):
    if not path:
        raise SystemExit(f"{name} not found: install it or set CHOIR_{name.upper()} (run doctor.py)")
    return path


def run_mscore(out, *args):
    """MuseScore 4 CLI can crash on exit after writing; success means the file exists."""
    subprocess.run([require("mscore", mscore()), *args], stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, timeout=300)
    if not Path(out).exists():
        raise RuntimeError(f"MuseScore did not write {out}")
