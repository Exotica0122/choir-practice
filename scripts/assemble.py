"""Join the Audiveris pages into one score: S, A, T, B, Piano; an extra (solo/descant) line goes to its own file.

usage: assemble.py <piece dir>
writes _work/draft.musicxml and _work/draft_solo.musicxml
"""
import copy
import json
import sys
from collections import defaultdict

from music21 import (articulations, chord, clef, converter, duration, dynamics, expressions, harmony, layout,
                     note, stream, tie)

from piece import PAIRS, Piece

VOICES = ("Soprano", "Alto", "Tenor", "Bass")
HEAD_HALF = 14   # px at 400 dpi: half a notehead, slot x is the head's left edge


def bars_of(part):
    return list(part.getElementsByClass(stream.Measure))


def strip(m, vocal, clear_lyrics):
    for el in list(m.recurse().getElementsByClass((harmony.Harmony, expressions.TextExpression))):
        if isinstance(el, harmony.Harmony) or el.content.strip().isdigit():
            el.activeSite.remove(el)
    if clear_lyrics:
        for n in m.recurse().notes:
            n.lyrics = []
    if vocal:
        for c in list(m.recurse().getElementsByClass(clef.Clef)):
            c.activeSite.remove(c)
    return m


def pick(n, top):
    """One line of a closed two-part chord: top or bottom note, ties kept."""
    if not isinstance(n, chord.Chord):
        return copy.deepcopy(n)
    p = max(n.notes, key=lambda x: x.pitch.ps) if top else min(n.notes, key=lambda x: x.pitch.ps)
    out = note.Note(p.pitch, quarterLength=n.quarterLength)
    out.tie = copy.deepcopy(p.tie) if p.tie else copy.deepcopy(n.tie)
    out.articulations = copy.deepcopy(n.articulations)
    out.expressions = copy.deepcopy(n.expressions)
    for lyr in n.lyrics:
        out.lyrics.append(copy.deepcopy(lyr))
    return out


def split_pair(m):
    """Return (upper, lower) measures from a closed two-part measure; voices are told apart by pitch."""
    hi, lo = stream.Measure(number=m.number), stream.Measure(number=m.number)
    hi.paddingLeft = lo.paddingLeft = m.paddingLeft
    hi.paddingRight = lo.paddingRight = m.paddingRight
    for side in (hi, lo):
        for el in m.getElementsByClass(("KeySignature", "TimeSignature")):
            side.insert(el.offset, copy.deepcopy(el))
    vs = sorted(m.voices, key=lambda v: -sum(p.ps for n in v.notes for p in n.pitches) / max(1, len(v.notes)))
    vs = [v for v in vs if v.notes] or vs
    sources = ((hi, vs[0], True), (lo, vs[-1], False)) if vs else ((hi, m, True), (lo, m, False))
    for side, src, top in sources:
        for n in src.notesAndRests:
            side.insert(n.offset, pick(n, top) if not n.isRest else copy.deepcopy(n))
        for d in src.getElementsByClass(("Dynamic", "DynamicWedge")):
            side.insert(d.offset, copy.deepcopy(d))
    return hi, lo


def pad_voices(m, length):
    for v in (m.voices or [m]):
        total = sum(e.quarterLength for e in v.notesAndRests)
        if total < length - 1e-6:
            v.insert(total, note.Rest(quarterLength=length - total))


def rest_bar(length):
    return stream.Measure([note.Rest(quarterLength=c.quarterLength) for c in duration.Duration(length).components])


def rewrite(m, events):
    """Replace a measure's notes with [pitch or null, quarterLength, tie or null] events."""
    for el in list(m.notesAndRests) + list(m.voices):
        m.remove(el)
    off = 0.0
    for p, ql, tie_type in events:
        n = note.Rest(quarterLength=ql) if p is None else note.Note(p, quarterLength=ql)
        if tie_type:
            n.tie = tie.Tie(tie_type)
        m.insert(off, n)
        off += ql


def clean_marks(parts, fake_dynamics, piano_bars):
    """OMR reads slurs as fermatas, text as dynamics, stray dots as trills and breath marks."""
    for k, p in parts.items():
        for m in p.getElementsByClass(stream.Measure):
            for n in m.recurse().notes:
                n.expressions = [e for e in n.expressions
                                 if not isinstance(e, (expressions.Fermata, expressions.Trill))]
                n.articulations = [a for a in n.articulations if not isinstance(a, articulations.BreathMark)]
            for d in list(m.recurse().getElementsByClass(dynamics.Dynamic)):
                if d.value in fake_dynamics or (k.startswith("Piano") and m.number in piano_bars):
                    d.activeSite.remove(d)


def mend_ties(parts):
    """Engine drops ties: a syllable-less note repeating the pitch it directly follows is a tie continuation."""
    added = []
    for k in VOICES:
        prev = None
        for n in parts[k].flatten().notesAndRests:
            if n.isRest:
                prev = None
                continue
            if prev is not None and prev.pitch.step == n.pitch.step and prev.pitch.octave == n.pitch.octave:
                if not n.lyrics and not (prev.tie and prev.tie.type in ("start", "continue")):
                    prev.tie = tie.Tie("continue" if prev.tie and prev.tie.type == "stop" else "start")
                    n.tie = tie.Tie("continue" if n.tie and n.tie.type == "start" else "stop")
                    added.append((k, n.measureNumber, n.nameWithOctave))
                if n.tie and n.tie.type in ("stop", "continue"):
                    n.pitch = copy.deepcopy(prev.pitch)   # a tie carries the accidental across the barline
            prev = n
    return added


def onsets(m):
    return [n for n in m.recurse().notes
            if not (n.tie and n.tie.type in ("stop", "continue"))]


def attach_lyrics(parts, words):
    """Each word goes to the onset nearest its x; a word under a closed staff goes to both of its parts."""
    by_bar = {k: {m.number: m for m in p.getElementsByClass(stream.Measure)} for k, p in parts.items()}
    used, misses = defaultdict(int), []
    for w in words:
        targets = PAIRS.get(w["role"], (w["role"],))
        for role in targets:
            m = by_bar[role].get(w["bar"])
            best = None
            for n in onsets(m) if m is not None else []:
                off = n.getOffsetInHierarchy(m)
                sx = min(w["slots"], key=lambda s: abs(s[1] - off))
                if abs(sx[1] - off) > 1e-3:
                    continue
                gap = min(abs(w["cx"] - (sx[0] + HEAD_HALF)), abs(w["x0"] - sx[0]))
                if best is None or gap < best[0]:
                    best = (gap, n)
            if best is None or best[0] > 60:
                if w["role"] not in PAIRS:
                    misses.append((role, w["bar"], w["text"], None if best is None else round(best[0])))
                continue
            n = best[1]
            n.addLyric(w["text"], applyRaw=True)
            n.lyrics[-1].syllabic = w["syllabic"]
            used[id(n)] += 1
    doubled = sum(1 for v in used.values() if v > 1)
    return misses, doubled


def main(folder):
    piece = Piece(folder)
    text_lyrics = piece.get("lyrics") is not None
    names = VOICES + ("Piano RH", "Piano LH")
    parts = {k: (stream.PartStaff() if k.startswith("Piano") else stream.Part()) for k in names}
    parts["Extra"] = stream.Part()
    number = piece.get("first_bar", 0)
    for path in piece.mxl_pages:
        page = converter.parse(path)
        vocal, piano = page.parts[:-2], page.parts[-2:]
        rows = {r: bars_of(p) for r, p in zip(piece.layout(len(vocal)), vocal)}
        rh, lh = bars_of(piano[0]), bars_of(piano[1])
        for i in range(len(rh)):
            length = rh[i].duration.quarterLength
            bar = {}
            for role, bars in rows.items():
                m = strip(bars[i], True, text_lyrics)
                if role in PAIRS:
                    pad_voices(m, length)
                    hi, lo = split_pair(m)
                    pad_voices(hi, length)
                    pad_voices(lo, length)
                    bar.update(zip(PAIRS[role], (hi, lo)))
                else:
                    if role != "Extra":
                        pad_voices(m, length)
                    bar[role] = m
            for role in VOICES + ("Extra",):
                bar.setdefault(role, rest_bar(length))
            bar["Piano RH"], bar["Piano LH"] = strip(rh[i], False, text_lyrics), strip(lh[i], False, text_lyrics)
            for key, m in bar.items():
                m.number = number
                parts[key].append(m)
            number += 1

    for bar_no, fixes in piece.get("corrections", {}).items():
        for k, events in fixes.items():
            m = next(m for m in parts[k].getElementsByClass(stream.Measure) if m.number == int(bar_no))
            rewrite(m, events)
    clean_marks(parts, set(piece.get("fake_dynamics", [])), set(piece.get("drop_piano_dynamics_bars", [])))
    if text_lyrics:
        words = json.loads((piece.work / "lyrics.json").read_text(encoding="utf-8"))
        misses, doubled = attach_lyrics(parts, words)
        for miss in misses:
            print("unplaced lyric", miss)
        print(doubled, "notes got more than one word")
    for k, bar_no, name in mend_ties(parts):
        print("tie added", k, bar_no, name)

    clefs = {"Tenor": clef.Treble8vbClef(), "Bass": clef.BassClef(), "Piano LH": clef.BassClef()}
    score = stream.Score()
    for k in names:
        p = parts[k]
        p.partName = "Piano" if k.startswith("Piano") else k
        first = p.getElementsByClass(stream.Measure)[0]
        for c in first.getElementsByClass(clef.Clef):
            first.remove(c)
        first.insert(0, clefs.get(k, clef.TrebleClef()))
        score.insert(0, p)
    score.insert(0, layout.StaffGroup([parts["Piano RH"], parts["Piano LH"]], name="Piano", symbol="brace"))
    out = piece.work / "draft.musicxml"
    score.write("musicxml", out)
    extra = parts["Extra"]
    extra.partName = "Solo / Descant"
    stream.Score([extra]).write("musicxml", piece.work / "draft_solo.musicxml")
    print("wrote", out, number, "measures")


if __name__ == "__main__":
    main(sys.argv[1])
