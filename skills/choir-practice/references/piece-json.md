# piece.json

Lives at `<piece>/_source/piece.json`. Every script reads it; nothing piece-specific lives in the scripts.

```json
{
  "title": "Oh Happy Day",
  "file_stem": "Oh Happy Day",
  "artist": "Edwin R. Hawkins / Arr. Roger Emerson",
  "pdf": "Oh Happy Day - SATB - Roger Emerson.pdf",
  "printed_tempo": 112,
  "practice_tempo": 105,
  "lyrics": {"font": "Times-Bold", "size": 8.7},
  "corrections": {"31": {"Alto": [[null, 2, null], ["F4", 0.5, null], ["G4", 0.5, "start"]]}},
  "fake_dynamics": ["sf", "p"],
  "drop_piano_dynamics_bars": [67],
  "solo": {"bars": [[39, 52], [66, 75]], "text_fixes": {"may improvised": "may be improvised"}}
}
```

| key | required | meaning |
|---|---|---|
| `title` | yes | Shown at the top of every video frame and in the MR's metadata. |
| `file_stem` | yes | Output names: `<file_stem> (소프라노).mp4`, `<file_stem> (MR).mp3`. Earlier pieces used `제목 (작곡) (by편곡)`. |
| `artist` | no | MR mp3 artist tag, e.g. `설경욱 / Arr. 김다영`. |
| `pdf` | for OMR | The score PDF, relative to the piece folder. |
| `omr_dir` | no | Where the per-page `pageNN.mxl` / `pageNN.omr` are, relative to the piece folder. Default `_work/omr`, where `scan.py` writes them. |
| `printed_tempo`, `practice_tempo` | yes | Every tempo in the score is scaled by practice/printed. The choir has used 75/80 (about 94%). |
| `lyrics` | no | Font name and size of the lyrics in the PDF text layer (`lyrics.py --fonts` lists them). `null` or absent: keep whatever OMR read, which on scans needs heavy correcting. |
| `staff_layouts` | no | Vocal staff roles by the number of vocal staves in a system. Default `{"3": ["Soprano","Alto","TB"], "4": ["Extra","Soprano","Alto","TB"]}`. Roles: `Soprano` `Alto` `Tenor` `Bass` `Extra` (solo/descant) and the closed pairs `TB` `SA`. Open SATB: `{"4": ["Soprano","Alto","Tenor","Bass"]}`. |
| `first_bar` | no | Number of the first bar. 0 when the piece opens with a pickup (the print numbers the first full bar 1), else 1. Default 0. Check against the print. |
| `corrections` | no | Bars OMR misread, rewritten from the print: `{"bar": {"Part": [[pitch or null, quarter-lengths, tie or null], ...]}}`. `null` pitch is a rest; tie is `"start"`, `"stop"` or `"continue"`. Bars are printed bar numbers. |
| `fake_dynamics` | no | Dynamic values OMR invented (often from text such as "build to end"), removed everywhere. |
| `drop_piano_dynamics_bars` | no | Bars whose piano dynamics are misreads. |
| `solo` | no | `bars`: inclusive ranges the solo video covers (what the conductor marked). `text_fixes`: wrong → right replacements in the solo staff's text. |
| `master` | no | Master score file name in the piece folder. Default `score.mscz`. |
| `out_dir` | no | Where the videos and MR go, relative to the piece folder. Default the piece folder itself, e.g. `파트연습` to keep the videos in a subfolder. |
| `system_starts`, `page_starts` | no | First bar of every printed system / page. Normally counted from the scan; set them only when the scan count is wrong or there is no scan (a hand-made master). |
