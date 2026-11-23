# What OMR gets wrong, and what went wrong before

Read this before proofing. Each item cost real time on an earlier piece.

## Reading the score

- **Audiveris reads one page at a time** (`scan.py`). Each `pageNN.mxl` holds every staff of that page,
  and `assemble.py` joins them. Pages where it reads several movements come out as `pageNN.mvt1.mxl`
  and so on; join those by hand before assembling.
- **Lyrics.** Audiveris reads few lyrics and also mistakes chord symbols and directions for them. A
  born-digital PDF (Sibelius, Finale, Dorico, MuseScore export) has every lyric as real text in one font.
  `lyrics.py` places it by position, which was exact for all 480 syllables of Oh Happy Day. Words under a
  closed T/B staff belong to both lines; words above it and nearer to it belong to the tenor only.
- **Text spans can hold several words.** Split them at spaces using the per-character boxes
  (`rawdict`), not the span box. Replace the ﬁ/ﬂ ligatures.
- **A courtesy key signature splits a bar into two stacks with the same id** in the `.omr` geometry.
  Merge them, or every bar after it moves one late.
- **Closed T/B staves**: Audiveris sometimes lists the bass voice first. Tell the voices apart by
  average pitch, not by voice order.
- **Short bars.** Audiveris drops beats in bars with shared stems or tuplets. music21 pads them with
  rests when a draft is read back in, which hides them. Run `dump.py` on the raw pages and look for SHORT.
- **Rhythm misreads** (triplets read where the print has eighths, half notes for dotted halves,
  garbled shared stems) go in `corrections` in piece.json, copied from the print.
- **Dropped ties.** `assemble.py` mends them: a note with no syllable of its own, at the same pitch as
  the note right before it, is a tie continuation. A tied note keeps the accidental it is tied from,
  even across the barline (a tied A♮ must not drop back to A♭ from the key).
- **Invented marks.** Slurs read as fermatas, dots as trills and breath marks, the "fall" strokes as
  *sf*, text such as "build to end" as *p*. Fermatas, trills and breath marks are stripped always; list
  wrong dynamics in `fake_dynamics` / `drop_piano_dynamics_bars`.
- **Text can lose words.** "may be improvised" came through as "may improvised". Fix it with
  `solo.text_fixes`, or in score.mscz for the main staves.
- **Odd-looking accidentals can be real.** The C♭s in Oh Happy Day's descant are printed blue notes.
  Check the print before "fixing" anything.

## MuseScore

- **Pickup numbering.** On MusicXML import MuseScore sets `<noOffset>-1</noOffset>` on the pickup, which
  numbers every bar one lower than the print. `build_master.py` removes it and makes sure the bar is
  `<irregular>`. Any staff that becomes the first staff (the solo staff) needs the same treatment,
  because the first staff decides the numbering.
- **The CLI can crash on exit** after writing its output. Success means the output file exists.
- `score.mscz` is the master and may hold hand corrections. Never regenerate over it without moving the
  old one aside.

## Rendering

- **ffmpeg's concat demuxer resolves relative paths against the list file.** Pass absolute paths to
  `make_practice.py`.
- Each video runs `1 s lead-in + score + 3 s tail`. Check the length: beats × 60 / practice tempo + 4 s.
- A solo video needs a five-staff display. It still fits on a 16:9 page at the standard spacing.

## Checking the result

- Proof every system against the print (`proof.py` puts the print above the engraving). Look at
  pitches, rhythms, ties, lyrics under the right notes, and bar numbers at system starts.
- Grab frames from the finished video at a few bars (`ffmpeg -ss <t> -i video -frames:v 1 f.png`).
  Check the bar number, the highlighted staff and the red notes against the print.
- Nobody has listened to a render until a person does. Say so.
