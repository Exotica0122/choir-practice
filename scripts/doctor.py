"""Reports which programs and Python packages the pipeline can find. Runs on any Python 3.

usage: doctor.py [python]     python: the interpreter the scripts will run with (default: the setup.sh venv)
"""
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(__file__))
import tools  # noqa: E402

VENV_PY = os.path.join(os.environ.get("CHOIR_PRACTICE_VENV",
                                      os.path.expanduser("~/.local/share/choir-practice/venv")), "bin", "python")
PACKAGES = ["music21", "mido", "numpy", "PIL", "pymupdf"]


def line(ok, what, detail, needed_for):
    print(f"  {'ok ' if ok else 'MISSING'}  {what:<12} {detail or ''}" + ("" if ok else f"   (needed for {needed_for})"))
    return ok


def main(python):
    print("programs")
    ok = all([
        line(tools.mscore(), "MuseScore 4", tools.mscore(), "everything; or set CHOIR_MSCORE"),
        line(tools.soundfont(), "soundfont", tools.soundfont(), "audio; or set CHOIR_SOUNDFONT"),
        line(tools.font()[0], "font", tools.font()[0], "video titles; or set CHOIR_FONT to a font with Hangul"),
        line(shutil.which("fluidsynth"), "fluidsynth", shutil.which("fluidsynth"), "audio"),
        line(shutil.which("ffmpeg"), "ffmpeg", shutil.which("ffmpeg"), "video"),
        line(shutil.which("pdftoppm"), "pdftoppm", shutil.which("pdftoppm"), "scanning and proofing (poppler)"),
    ])
    scan_ok = line(tools.audiveris(), "Audiveris", tools.audiveris(), "reading a new PDF; or set CHOIR_AUDIVERIS")
    print(f"python  {python}")
    if not os.path.exists(python):
        print("  MISSING  run scripts/setup.sh")
        return 1
    missing = []
    for pkg in PACKAGES:
        done = subprocess.run([python, "-c", f"import {pkg}"], capture_output=True)
        missing += [] if done.returncode == 0 else [pkg]
        line(done.returncode == 0, pkg, "", "the scripts; run scripts/setup.sh")
    if ok and not missing:
        print("ready" + ("" if scan_ok else " to render; install Audiveris to read new PDFs"))
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else VENV_PY))
