"""Compact per-bar text of Audiveris pages: one line per part per measure; SHORT marks a voice missing beats.

usage: dump.py page01.mxl [page02.mxl ...]
Run it on the raw pages: music21 pads short bars with rests when a draft is re-read, hiding them.
"""
import sys
from music21 import converter, note, chord


def tok(e):
    d = e.quarterLength
    if isinstance(e, note.Rest):
        return f"r{d:g}"
    names = [p.nameWithOctave for p in (e.pitches if isinstance(e, chord.Chord) else [e.pitch])]
    tie = "~" if e.tie and e.tie.type in ("start", "continue") else ""
    lyr = f'"{e.lyric}"' if e.lyric else ""
    return "+".join(names) + f":{d:g}{tie}{lyr}"


for path in sys.argv[1:]:
    s = converter.parse(path)
    print("=====", path)
    for pi, p in enumerate(s.parts):
        for m in p.getElementsByClass("Measure"):
            voices = m.voices or [m]
            txt = " | ".join(" ".join(tok(e) for e in v.notesAndRests) for v in voices)
            tot = [sum(e.quarterLength for e in v.notesAndRests) for v in voices]
            short = "  SHORT" if min(tot) < m.barDuration.quarterLength - 1e-6 else ""
            print(f"p{pi} m{m.number} [{','.join(f'{t:g}' for t in tot)}] {txt}{short}")
