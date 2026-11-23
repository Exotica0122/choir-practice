"""Part-practice videos from the MuseScore master: featured part loud and blue, sounding notes turn red.

usage: make_practice.py <piece dir> [소프라노 알토 테너 베이스 합창 솔로 MR]   (default: all but 솔로)
reads score.mscz and _source/piece.json; writes "<file_stem> (<part>).mp4" and "(MR).mp3" into the piece folder
"""
import re
import shutil
import subprocess
import sys
import wave
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import mido
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from build_solo import build as build_solo
from explode import explode
from piece import Piece, run_mscore
from tools import font, require, soundfont


PARTS = [  # (Korean name, English = the part's name in the master)
    ("소프라노", "Soprano"),
    ("알토", "Alto"),
    ("테너", "Tenor"),
    ("베이스", "Bass"),
    ("솔로", "Solo"),        # only in the solo master, score_solo.mscz
    ("합창", "Choir"),       # all four parts equal, nothing highlighted
]
SATB = ["Soprano", "Alto", "Tenor", "Bass"]
ALIASES = {"소프라노": "Soprano", "알토": "Alto", "테너": "Tenor", "베이스": "Bass", "솔로": "Solo",
           "Solo / Descant": "Solo"}

BLUE = (21, 101, 192)
RED = np.array([226, 32, 32], dtype=np.float32)
TINT = np.array([214, 233, 255], dtype=np.float32) / 255.0
W, H = 1920, 1080
LEAD_IN = 1.0
TAIL = 3.0

AAHS, OOHS, PIANO = 52, 53, 0
BG_BELOW, PIANO_BELOW = 13.8, 19.6   # dB under the lead, as in the earlier practice videos
CHOIR_PAN = [44, 56, 72, 84]          # S A T B, left to right as a choir stands
CHOIR_PIANO_BELOW = 8.0               # dB under the full choir

DISPLAY_STYLE = {
    "pageWidth": "13.333", "pageHeight": "7.5", "pagePrintableWidth": "12.733",
    "pageEvenLeftMargin": "0.3", "pageOddLeftMargin": "0.3",
    "pageEvenTopMargin": "0.75", "pageOddTopMargin": "0.75",
    "pageEvenBottomMargin": "0.1", "pageOddBottomMargin": "0.1",
    "lastSystemFillLimit": "0", "showHeader": "0", "showFooter": "0",
    "measureNumberInterval": "1", "showMeasureNumberOne": "1",
    "minStaffSpread": "9", "maxStaffSpread": "9", "enableVerticalSpread": "0",
    "hideEmptyStaves": "0", "spatium": "1.9",
}


def unpack(mscz, dest):
    shutil.rmtree(dest, ignore_errors=True)
    with zipfile.ZipFile(mscz) as z:
        z.extractall(dest)
    return next(Path(dest).glob("*.mscx"))


def pack(src_dir, mscz):
    with zipfile.ZipFile(mscz, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(Path(src_dir).rglob("*")):
            if p.is_file():
                z.write(p, p.relative_to(src_dir))


def vocal_names(master):
    with zipfile.ZipFile(master) as z:
        root = ET.fromstring(z.read(next(n for n in z.namelist() if n.endswith(".mscx"))))
    names = [p.findtext("Instrument/longName") for p in root.find("Score").findall("Part")][:-1]
    return [ALIASES.get(n, n) for n in names]


def build_display(master, work, featured_staff, n_vocal, page_starts):
    """Vocal staves only, one system per 16:9 page, featured part's notes blue."""
    d = Path(work) / "display"
    mscx = unpack(master, d)
    tree = ET.parse(mscx)
    score = tree.getroot().find("Score")
    parts = score.findall("Part")
    score.remove(parts[-1])
    staves = score.findall("Staff")
    for st in staves[n_vocal:]:
        score.remove(st)
    for so in score.findall("SystemObjects"):
        score.remove(so)
    for part in parts[:n_vocal]:
        inst = part.find("Instrument")
        long_name = inst.findtext("longName")
        short = inst.find("shortName")
        if short is None:
            short = ET.SubElement(inst, "shortName")
        short.text = long_name

    first = staves[0]
    for frame in [e for e in first if e.tag in ("VBox", "HBox", "TBox")]:
        first.remove(frame)
    shown_text = set()
    for si, st in enumerate(staves[:n_vocal]):
        for bar, m in enumerate(st.findall("Measure")):
            for lb in m.findall("LayoutBreak"):
                m.remove(lb)
            if si == 0 and bar + 1 in page_starts:
                lb = ET.Element("LayoutBreak")
                ET.SubElement(lb, "subtype").text = "page"
                m.insert(0, lb)
            for v in m.findall("voice"):
                for t in v.findall("StaffText"):
                    key = (bar, ET.tostring(t.find("text"), encoding="unicode"))
                    if key in shown_text:
                        v.remove(t)
                    shown_text.add(key)
                if si == featured_staff:
                    for note in v.iter("Note"):
                        c = ET.SubElement(note, "color")
                        c.set("r", str(BLUE[0])); c.set("g", str(BLUE[1])); c.set("b", str(BLUE[2])); c.set("a", "255")
    tree.write(mscx, encoding="UTF-8", xml_declaration=True)

    style = d / "score_style.mss"
    s = style.read_text(encoding="utf-8")
    for k, v in DISPLAY_STYLE.items():
        s, n = re.subn(rf"<{k}>[^<]*</{k}>", f"<{k}>{v}</{k}>", s)
        if not n:
            s = s.replace("</Style>", f"    <{k}>{v}</{k}>\n  </Style>")
    style.write_text(s, encoding="utf-8")

    out = Path(work) / "display.mscz"
    pack(d, out)
    pages = Path(work) / "pages"
    shutil.rmtree(pages, ignore_errors=True)
    pages.mkdir()
    run_mscore(pages / "page-1.png", "-r", "144", "-o", str(pages / "page.png"), str(out))
    run_mscore(pages / "display.spos", "-o", str(pages / "display.spos"), str(out))
    run_mscore(pages / "display.mid", "-o", str(pages / "display.mid"), str(out))
    return pages


def stems(master_mid, featured_track, choir_tracks, n_vocal, reed, work):
    src = mido.MidiFile(master_mid)
    tempo = mido.MidiTrack()
    last, tick = 0, 0
    for msg in src.tracks[0]:
        tick += msg.time
        if msg.type == "set_tempo":
            tempo.append(msg.copy(time=tick - last))
            last = tick

    def voice_track(i, channel, program, velocity, volume, pan=64):
        out = mido.MidiTrack([mido.Message("program_change", channel=channel, program=program),
                              mido.Message("control_change", channel=channel, control=7, value=volume),
                              mido.Message("control_change", channel=channel, control=10, value=pan)])
        for msg in src.tracks[i]:
            if msg.type in ("note_on", "note_off"):
                vel = velocity if msg.type == "note_on" and msg.velocity > 0 else 0
                out.append(msg.copy(channel=channel, velocity=vel))
            else:
                out.append(mido.MetaMessage("text", text="", time=msg.time))  # keeps delta times intact
        return out

    def piano_track(i, channel):
        out = mido.MidiTrack([mido.Message("program_change", channel=channel, program=PIANO),
                              mido.Message("control_change", channel=channel, control=7, value=127)])
        for msg in src.tracks[i]:
            if msg.type in ("note_on", "note_off", "control_change"):
                out.append(msg.copy(channel=channel))
            else:
                out.append(mido.MetaMessage("text", text="", time=msg.time))
        return out

    if featured_track < 0:
        files = {f"voice{k}": [voice_track(t, k, AAHS, 100, 127, CHOIR_PAN[k])] for k, t in enumerate(choir_tracks)}
    else:
        files = {
            "lead": [voice_track(featured_track, 0, AAHS, 104, 110), voice_track(featured_track, 1, reed, 112, 127)],
            "bg": [voice_track(t, 2 + k, OOHS, 70, 127)
                   for k, t in enumerate(t for t in range(n_vocal) if t != featured_track)],
        }
    files["piano"] = [piano_track(n_vocal, 6), piano_track(n_vocal + 1, 6)]
    wavs = {}
    for name, tracks in files.items():
        mid = mido.MidiFile(ticks_per_beat=src.ticks_per_beat)
        mid.tracks.append(tempo)
        mid.tracks.extend(tracks)
        mpath = Path(work) / f"{name}.mid"
        mid.save(mpath)
        wpath = Path(work) / f"{name}.wav"
        subprocess.run(["fluidsynth", "-ni", "-g", "0.5", "-r", "44100", "-F", str(wpath), require("soundfont", soundfont()), str(mpath)],
                       check=True, capture_output=True)
        wavs[name] = wpath
    return wavs


def load(path):
    w = wave.open(str(path))
    a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).reshape(-1, w.getnchannels()).astype(float)
    return a, w.getframerate()


def active_level(a, sr):
    """RMS in dB over the parts of the stem that are actually sounding."""
    block = sr // 10
    n = len(a) // block
    rms = np.sqrt((a[:n * block].reshape(n, block, -1) ** 2).mean(axis=(1, 2)))
    loud = rms[rms > rms.max() * 10 ** (-30 / 20)]
    return 20 * np.log10(np.sqrt((loud ** 2).mean()) / 32768)


def mix(wavs, out, total_seconds):
    stems_ = {k: load(v)[0] for k, v in wavs.items()}
    sr = load(wavs["piano"])[1]
    n = max(len(a) for a in stems_.values())
    pad = lambda a: np.vstack([a, np.zeros((n - len(a), a.shape[1]))])
    piano = pad(stems_["piano"])
    if "lead" in stems_:
        lead, bg = pad(stems_["lead"]), pad(stems_["bg"])
        L = active_level(lead, sr)
        g_bg = (L - BG_BELOW) - active_level(bg, sr)
        g_piano = (L - PIANO_BELOW) - active_level(piano, sr)
        m = lead + bg * 10 ** (g_bg / 20) + piano * 10 ** (g_piano / 20)
    else:
        voices = [pad(stems_[f"voice{t}"]) for t in range(4)]
        ref = active_level(voices[0], sr)
        choir = sum(v * 10 ** ((ref - active_level(v, sr)) / 20) for v in voices)
        g_bg = 0.0
        g_piano = (active_level(choir, sr) - CHOIR_PIANO_BELOW) - active_level(piano, sr)
        m = choir + piano * 10 ** (g_piano / 20)
    m = m / np.abs(m).max() * 32768 * 10 ** (-1.5 / 20)
    m = np.vstack([np.zeros((int(LEAD_IN * sr), 2)), m])[:int(total_seconds * sr)]
    fade = int(1.5 * sr)
    m[-fade:] *= np.linspace(1, 0, fade)[:, None]
    w = wave.open(str(out), "wb")
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr)
    w.writeframes(m.astype(np.int16).tobytes())
    w.close()
    return g_bg, g_piano


def staff_lines(img, n_staves):
    ink = (img[:, 400:1800].mean(axis=2) < 128).mean(axis=1)
    rows = np.where(ink > 0.6)[0]
    lines = []
    for r in rows:
        if lines and r - lines[-1][-1] <= 2:
            lines[-1].append(r)
        else:
            lines.append([r])
    staves = [lines[i:i + 5] for i in range(0, len(lines), 5)]
    assert len(staves) == n_staves and all(len(s) == 5 for s in staves), [len(s) for s in staves]
    return staves


def video(pages_dir, audio, out_mp4, title, featured_staff, n_vocal, tick_seconds):
    spos = (Path(pages_dir) / "display.spos").read_text()
    segs = {int(i): (float(x) / 100, float(y) / 100, float(sx) / 100, float(sy) / 100, int(p))
            for i, x, y, sx, sy, p in re.findall(
                r'<element id="(\d+)" x="([-\d.e+]+)" y="([-\d.e+]+)" sx="([-\d.e+]+)" '
                r'sy="([-\d.e+]+)" page="(\d+)"', spos)}
    events = sorted((int(t), int(e)) for e, t in re.findall(r'<event elid="(\d+)" position="(\d+)"', spos))
    audio_len = len(load(audio)[0]) / 44100

    path, bold, regular = font()
    title_font = ImageFont.truetype(require("font", path), 36, index=bold)
    small_font = ImageFont.truetype(path, 30, index=regular)
    n_pages = max(s[4] for s in segs.values()) + 1
    pages = []
    for p in range(n_pages):
        page = Image.open(Path(pages_dir) / f"page-{p + 1}.png").convert("RGBA")
        raw = np.array(Image.alpha_composite(Image.new("RGBA", page.size, "white"), page).convert("RGB"))
        st = staff_lines(raw, n_vocal)
        line_rows = np.zeros(H, bool)
        for staff in st:
            for line in staff:
                line_rows[min(line) - 1:max(line) + 2] = True
        lyric_rows = np.zeros(H, bool)
        for i, staff in enumerate(st):
            below = max(staff[-1]) + 12
            until = min(st[i + 1][0]) - 30 if i + 1 < len(st) else below + 90
            lyric_rows[below:until] = True
        img = raw.astype(np.float32)
        if featured_staff >= 0:
            lead = st[featured_staff]
            gap = (min(lead[0]) - max(st[featured_staff - 1][-1]) if featured_staff
                   else min(st[1][0]) - max(lead[-1]))
            img[min(lead[0]) - int(gap * 0.3):min(H, max(lead[-1]) + int(gap * 0.6))] *= TINT
        frame = Image.fromarray(img.astype(np.uint8))
        d = ImageDraw.Draw(frame)
        d.text((40, 24), title, font=title_font, fill=(20, 20, 20))
        label = f"{p + 1} / {n_pages}"
        d.text((W - 40 - d.textlength(label, font=small_font), 28), label, font=small_font, fill=(110, 110, 110))
        pages.append((np.array(frame).astype(np.float32), raw.mean(axis=2) < 150, line_rows, lyric_rows))

    work = Path(pages_dir) / f"follow_{featured_staff}"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir()
    shots = [(work / "lead_in.png", 0.0)]
    Image.fromarray(pages[0][0].astype(np.uint8)).save(shots[0][0])
    for k, (ms, elid) in enumerate(events):
        x, y, sx, sy, p = segs[elid]
        base, ink, line_rows, lyric_rows = pages[p]
        img = base.copy()
        mask = np.zeros(ink.shape, bool)
        mask[int(y):min(H, int(y + sy) + 80), int(x) - 3:int(x + sx) + 4] = True
        lyr = np.zeros(ink.shape, bool)
        lyr[:, max(0, int(x) - 18):int(x + sx) + 19] = True
        mask |= lyr & lyric_rows[:, None]
        mask &= ink
        mask[line_rows] = False
        img[mask] = RED
        path = work / f"s{k:03d}.png"
        Image.fromarray(img.astype(np.uint8)).save(path)
        shots.append((path, LEAD_IN + tick_seconds(ms)))

    listing = work / "list.txt"
    with open(listing, "w") as f:
        for i, (path, start) in enumerate(shots):
            end = shots[i + 1][1] if i + 1 < len(shots) else audio_len
            f.write(f"file '{path}'\nduration {end - start:.4f}\n")
        f.write(f"file '{shots[-1][0]}'\n")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(listing),
                    "-i", str(audio), "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-preset", "medium",
                    "-crf", "18", "-tune", "stillimage", "-c:a", "aac", "-b:a", "192k", "-shortest",
                    "-movflags", "+faststart", str(out_mp4)], check=True)
    return len(shots)


def tempo_map(path):
    mid = mido.MidiFile(path)
    tmap, tick = [], 0
    for msg in mid.tracks[0]:
        tick += msg.time
        if msg.type == "set_tempo":
            tmap.append((tick, msg.tempo))
    spans, t = [], 0.0
    for i, (at, tempo) in enumerate(tmap):
        spans.append((at, t, tempo))
        if i + 1 < len(tmap):
            t += (tmap[i + 1][0] - at) * tempo / mid.ticks_per_beat / 1e6
    return spans, mid.ticks_per_beat, mid.length


def spos_to_audio(display_mid, master_mid):
    """spos times follow the display score's own tempo map; route them through score ticks to the master's."""
    disp, d_tpq, _ = tempo_map(display_mid)
    mast, m_tpq, _ = tempo_map(master_mid)

    def convert(ms):
        sec = ms / 1000
        at, t0, tempo = [s for s in disp if s[1] <= sec + 1e-9][-1]
        tick = (at + (sec - t0) * 1e6 / tempo * d_tpq) * m_tpq / d_tpq
        at, t0, tempo = [s for s in mast if s[0] <= tick + 1e-6][-1]
        return t0 + (tick - at) * tempo / m_tpq / 1e6
    return convert


def make_mr(master_mid, n_vocal, work, out_dir, total_seconds, piece):
    """Piano-only accompaniment on the same timeline as the practice videos."""
    src = mido.MidiFile(master_mid)
    mid = mido.MidiFile(ticks_per_beat=src.ticks_per_beat)
    tempo, last, tick = mido.MidiTrack(), 0, 0
    for msg in src.tracks[0]:
        tick += msg.time
        if msg.type == "set_tempo":
            tempo.append(msg.copy(time=tick - last))
            last = tick
    mid.tracks.append(tempo)
    for i in (n_vocal, n_vocal + 1):
        mid.tracks.append(mido.MidiTrack(
            msg.copy(channel=0) if msg.type in ("note_on", "note_off", "control_change", "program_change")
            else mido.MetaMessage("text", text="", time=msg.time) for msg in src.tracks[i]))
    work = Path(work)
    work.mkdir(exist_ok=True)
    mid.save(work / "mr.mid")
    subprocess.run(["fluidsynth", "-ni", "-g", "0.6", "-r", "44100", "-F", str(work / "mr_raw.wav"), require("soundfont", soundfont()),
                    str(work / "mr.mid")], check=True, capture_output=True)
    a, sr = load(work / "mr_raw.wav")
    a = a / np.abs(a).max() * 32768 * 10 ** (-1.0 / 20)
    a = np.vstack([np.zeros((int(LEAD_IN * sr), 2)), a])[:int(total_seconds * sr)]
    fade = int(1.5 * sr)
    a[-fade:] *= np.linspace(1, 0, fade)[:, None]
    w = wave.open(str(work / "mr.wav"), "wb")
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr)
    w.writeframes(a.astype(np.int16).tobytes())
    w.close()
    out = Path(out_dir) / f"{piece['file_stem']} (MR).mp3"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(work / "mr.wav"), "-codec:a", "libmp3lame",
                    "-b:a", "256k", "-metadata", f"title={piece['title']} (MR)", "-metadata", f"artist={piece.get('artist', '')}",
                    str(out)], check=True)
    return out


def slow_down(path, ratio):
    """Every tempo scales by the same ratio, so rit. and fermatas slow with it."""
    mid = mido.MidiFile(path)
    for track in mid.tracks:
        for msg in track:
            if msg.type == "set_tempo":
                msg.tempo = round(msg.tempo * ratio)
    mid.save(path)


def four_staff(master, work):
    """The practice pipeline needs S, A, T, B on their own staves; split a closed SA / TB score."""
    d = Path(work) / "four_staff"
    mscx = unpack(master, d)
    if len(ET.parse(mscx).getroot().find("Score").findall("Staff")) != 4:
        return master
    explode(mscx, mscx)
    out = Path(work) / "four_staff.mscz"
    pack(d, out)
    return out


def main(folder, wanted):
    piece = Piece(folder)
    out_dir, work = piece.out_dir, piece.work / "practice"
    work.mkdir(parents=True, exist_ok=True)
    master = four_staff(piece.master, work)
    jobs = []
    if any(w != "솔로" for w in wanted):
        jobs.append((master, [w for w in wanted if w != "솔로"]))
    if "솔로" in wanted:
        jobs.append((build_solo(piece, master), ["솔로"]))
    out_dir.mkdir(parents=True, exist_ok=True)
    for score, names_wanted in jobs:
        render(piece, score, names_wanted, out_dir, work)


def render(piece, master, wanted, out_dir, work):
    names = vocal_names(master)
    n_vocal = len(names)
    page_starts = piece.system_start_indices()
    master_mid = work / "master.mid"
    master_mid.unlink(missing_ok=True)
    run_mscore(master_mid, "-o", str(master_mid), str(master))
    slow_down(master_mid, piece["printed_tempo"] / piece["practice_tempo"])
    total = LEAD_IN + tempo_map(master_mid)[2] + TAIL
    if "MR" in wanted:
        print("done MR ->", make_mr(master_mid, n_vocal, work / "MR", out_dir, total, piece))
    for name, en in PARTS:
        if name not in wanted:
            continue
        if en != "Choir" and en not in names:
            raise SystemExit(f"{en} is not a part of {master}: {names}")
        idx = names.index(en) if en in names else -1
        pw = work / en
        pw.mkdir(exist_ok=True)
        pages = build_display(master, pw, idx, n_vocal, page_starts)
        wavs = stems(master_mid, idx, [names.index(n) for n in SATB], n_vocal, 70 if en == "Bass" else 71, pw)
        g_bg, g_piano = mix(wavs, pw / "mix.wav", total)
        out = out_dir / f"{piece['file_stem']} ({name}).mp4"
        heading = f"{name} ({en})" if idx < 0 else f"{name} 연습 ({en})"
        shots = video(pages, pw / "mix.wav", out, f"{piece['title']}  ·  {heading}", idx, n_vocal,
                      spos_to_audio(pages / "display.mid", master_mid))
        print(f"done {name}: {shots} shots, bg {g_bg:+.1f} dB, piano {g_piano:+.1f} dB -> {out}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:] or ["소프라노", "알토", "테너", "베이스", "합창", "MR"])
