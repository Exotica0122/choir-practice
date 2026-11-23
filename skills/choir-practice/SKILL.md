---
name: choir-practice
description: Make choir part-practice videos (파트연습) from an SATB score PDF, with soprano/alto/tenor/bass videos where the part is highlighted and louder, a full-choir video, a piano-only MR, and optional solo/descant videos. Covers the whole pipeline: OMR with Audiveris, lyrics from the PDF, proofreading against the print, a corrected MuseScore master, and rendering. Use it whenever the user brings a new choir score or anthem (찬양대, 성가대, choir, SATB, 악보), asks for practice parts, 파트 연습 영상, MR, or a solo/descant practice video, or wants to fix notes in or re-render an existing practice set — even if they don't say "skill" or "practice video".
---

# Choir part-practice videos

Turns a printed SATB score into the practice set a choir uses. Each piece gets its own folder. Put new
pieces next to the user's existing ones (look for folders with a `_source/piece.json`), or ask where:

```
<piece>/
├── <file_stem> (소프라노).mp4   (알토) (테너) (베이스)   featured part blue and louder, others soft
├── <file_stem> (합창).mp4       all four parts equal
├── <file_stem> (솔로).mp4       only when there is a solo/descant the conductor wants practised
├── <file_stem> (MR).mp3         piano only, same timeline as the videos
├── <the score>.pdf
├── score.mscz                   the corrected master; every output is rendered from it
├── _source/piece.json           settings for this piece (references/piece-json.md)
├── _source/uncertainties.md     what was corrected and what is still open
└── _work/                       scratch: page images, drafts, proof sheets, render stems
```

Video style: one printed system per 16:9 frame, bar numbers matching the print, the featured staff
tinted with blue notes, each note turning red as it sounds. Audio: the featured voice in Aahs doubled
by a reed, the others in Oohs about 14 dB lower, piano about 20 dB under the lead. Keep this style
consistent across a choir's pieces: the singers learn where to look.

The notes are what matter. A video that looks right but teaches a wrong note is worse than no video,
because the choir will learn it. Most of the work is proofreading, not rendering.

## Tools

```
S=${CLAUDE_PLUGIN_ROOT}/scripts
PY=${CHOIR_PRACTICE_VENV:-$HOME/.local/share/choir-practice/venv}/bin/python
```

Start by running `python3 $S/doctor.py`. It lists what is installed and what is missing:
- MuseScore 4, fluidsynth, ffmpeg and poppler (`pdftoppm`)
- Audiveris, needed only to read a new PDF
- the Python packages

If the Python environment is missing, `sh $S/setup.sh` creates it once. Tell the user how to install
anything else that is missing (Homebrew on a Mac: `brew install --cask musescore audiveris`,
`brew install fluid-synth ffmpeg poppler`). Programs in unusual places can be set with `CHOIR_MSCORE`,
`CHOIR_SOUNDFONT`, `CHOIR_AUDIVERIS` and `CHOIR_FONT`.

Every script takes the piece folder as its first argument, so pass absolute paths. Read
`references/lessons.md` before proofing: it lists what OMR gets wrong in these scores.

## New piece

1. **Folder and settings.** Create `<title>/`, copy the PDF in (leave the original where it was), and
   write `_source/piece.json` (`references/piece-json.md`). Read the printed tempo from the score. If
   the user has earlier pieces, copy their conventions from those `piece.json` files. Otherwise confirm:
   - title and `file_stem`: e.g. `제목 (작곡) (by편곡)`
   - practice tempo: slightly under the printed tempo suits most choirs; printed × 15/16 (80 → 75,
     112 → 105) is a good default
   - whether there is a solo or descant to practise

2. **Page images** for proofing: `pdftoppm -r 300 -gray -png "<pdf>" "<piece>/_work/pages/p"`

3. **Scan.** Run `$PY $S/scan.py "<piece>"`. It runs Audiveris on every page (about a minute per page)
   and writes `_work/omr/pageNN.mxl` (the notes) and `pageNN.omr` (where everything sits on the page).
   Its warnings per page are in `pageNN.warnings.txt`.

4. **Bar numbering.** Run `$PY $S/piece.py "<piece>"`. It prints the first bar of every system as
   counted from the scan. Compare that with the bar numbers printed at the start of each system. If the
   first full bar is printed as 1 and there is no pickup, set `first_bar: 1`. If the scan miscounts,
   set `system_starts` and `page_starts` by hand.

5. **Lyrics.** If the PDF was exported from notation software, run `$PY $S/lyrics.py "<piece>" --fonts`,
   put the lyric font in `lyrics`, and run `lyrics.py` again without `--fonts`. A photographed or
   scanned PDF has no text layer: set `"lyrics": null` and expect to fix lyrics by hand.

6. **Draft.** Run `$PY $S/assemble.py "<piece>"`, then `$PY $S/build_master.py "<piece>"`.
   - `assemble.py` reports unplaced lyrics and the ties it added; read the list.
   - If systems have a staff layout other than S / A / closed T-B (with an optional solo staff on top),
     set `staff_layouts`.

7. **Proof every system.**
   - `$PY $S/dump.py "<piece>"/_work/omr/page*.mxl | grep SHORT` lists bars missing beats. Bar numbers there count
     from each page's first bar. The pickup always shows up.
   - `$PY $S/proof.py "<piece>"` writes `_work/proof/sheets/sysNN_barM.png`, with the print above and the
     draft below. Look at every sheet. Check pitches, rhythms, ties, lyric placement, dynamics and bar
     numbers.
   - Put each fix in `piece.json` (`corrections`, `fake_dynamics`, ...). Re-run `assemble.py`,
     `build_master.py` and `proof.py` until the sheets agree with the print.
   - Write every correction and every open question to `_source/uncertainties.md`. When the print
     itself is ambiguous, record it rather than guessing.

8. **Master.** Run `$PY $S/build_master.py "<piece>" --master`, which copies the draft to `score.mscz`.
   From then on, small fixes can be made in MuseScore directly. A later `--master` refuses to overwrite
   score.mscz, because that would discard those fixes. Move it aside on purpose if a rebuild is really
   wanted.

9. **Render.** Run `$PY $S/make_practice.py "<piece>"`. That makes the four parts, 합창 and MR in a
   few minutes. Add part names to make only some, e.g. `... 알토 MR`.

10. **Check before handing over.**
    - Video length should be beats × 60 / practice tempo + 4 s.
    - Grab frames at a few bars: `ffmpeg -ss <t> -i "<video>" -frames:v 1 f.png`. Confirm the bar
      number, the highlighted staff, the red notes and the lyrics against the print.
    - Tell the user what was checked by eye and that nobody has listened yet. Ask them to play a
      minute before sending it to the choir.

## Solo or descant

When the score has a solo or descant staff (Audiveris gives it as a 4th vocal staff → role `Extra`),
`assemble.py` writes it to `_work/draft_solo.musicxml`. The SATB videos leave it out.

To make a solo video:
1. Ask which bars the conductor wants. Put them in `solo.bars`. They can differ from what the print
   labels as solo.
2. Proof the solo line against the print as well.
3. Run `$PY $S/make_practice.py "<piece>" 솔로`. It builds `_work/solo/score_solo.mscz` (the master plus a
   Solo staff on top) and renders `(솔로).mp4`, with the solo as the lead and SATB and piano underneath.

Make the solo/descant its own video, not part of the soprano video. Whoever the conductor assigns it to
can use it, and the soprano video keeps showing the line the sopranos actually sing under the descant.
Rebuild the solo after any change to score.mscz: `make_practice.py` does this each time it is asked for 솔로.

## Existing piece

- **A wrong note reported:** fix it in `score.mscz` (MuseScore) or in `piece.json` followed by a
  rebuild. Re-render only the affected parts. Add a line to `uncertainties.md`.
- **Different tempo:** change `practice_tempo` and re-render everything, so all files keep the same
  timeline.
- **A master made some other way** (typed by hand, or a closed SA / TB score): give it a
  `piece.json` with `title`, `file_stem`, tempos and `system_starts` (no OMR needed). `make_practice.py`
  splits closed SA / TB staves into four lines itself.

## Reporting

End with:
- the file list, and the tempo used against the printed tempo
- what was left out (e.g. solo, swing — none of this renders swing, and gospel pieces often want it)
- what was corrected from the scan, pointing to `uncertainties.md`
- what still needs a human ear

Keep it short and plain. The reader is probably a choir member or director, not a programmer.
