# choir-practice

A Claude Code plugin that turns an SATB choir score (PDF) into the practice set a choir actually uses:

| file | what it is |
|---|---|
| `<title> (소프라노).mp4` `(알토)` `(테너)` `(베이스)` | the score scrolling system by system; your part highlighted in blue and sung louder, each note turning red as it sounds |
| `<title> (합창).mp4` | all four parts equal |
| `<title> (솔로).mp4` | the solo or descant, when the conductor wants one practised |
| `<title> (MR).mp3` | piano accompaniment only, on the same timeline |

You tell Claude "make practice parts for this score" and hand it the PDF. The plugin's skill walks
Claude through the whole job:
- reading the notes with optical music recognition
- taking the lyrics from the PDF itself
- checking every system against the printed page
- building a corrected MuseScore master that you can open and fix
- rendering the videos

## Install

In Claude Code:

```
/plugin marketplace add Exotica0122/choir-practice
/plugin install choir-practice@choir-practice
```

Then the programs it drives. On a Mac with [Homebrew](https://brew.sh):

```
brew install --cask musescore audiveris
brew install fluid-synth ffmpeg poppler
```

The first time you ask for practice parts, Claude creates the Python environment and checks what is
installed. You can also do it yourself:

```
sh ~/.claude/plugins/marketplaces/choir-practice/scripts/setup.sh
python3 ~/.claude/plugins/marketplaces/choir-practice/scripts/doctor.py
```

Linux works if MuseScore 4, Audiveris, fluidsynth, ffmpeg and poppler are installed. Programs in
unusual places can be set with `CHOIR_MSCORE`, `CHOIR_SOUNDFONT`, `CHOIR_AUDIVERIS` and `CHOIR_FONT`
(a font with Hangul, for Korean titles).

## Use

```
> make practice parts for ~/Downloads/Oh Happy Day - SATB.pdf
> the conductor wants the solo in bars 39–52 and 66 to the end as a separate video
> bar 31 alto should be four eighths, re-render the alto
> make everything at the printed tempo instead
```

Each piece gets a folder with the videos, `score.mscz` (the master, editable in MuseScore),
`_source/piece.json` (its settings and the corrections made) and `_source/uncertainties.md` (what was
fixed and what still needs a human ear).

## What to expect

- **Born-digital PDFs work best.** That means scores exported from Sibelius, Finale, Dorico or MuseScore.
  Their lyrics are real text and are placed exactly.
- **Scans and photos need more correcting.** They work, but the lyrics have to be fixed by hand.
- **OMR is never perfect.** Expect a few rhythm fixes per piece. Claude proofreads every system against
  the print and records each correction, but **listen to a minute of each video before sending it to
  the choir**.
- **The sound is basic.** It uses General MIDI voices (Aahs, Oohs, piano), meant for learning notes,
  not for performance.
- **No swing.** Swung rhythms play straight.

## Layout

```
.claude-plugin/          plugin and marketplace manifests
skills/choir-practice/   SKILL.md (the workflow) and references/ (piece.json settings, known OMR pitfalls)
scripts/                 the pipeline: scan, lyrics, assemble, build_master, proof, make_practice, ...
requirements.txt         Python packages, installed by scripts/setup.sh
```

## License

MIT. Scores you process remain under their own copyright. Don't commit them to a public repository.
