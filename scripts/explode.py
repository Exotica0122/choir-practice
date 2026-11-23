"""Split the S A / T B closed score into four vocal staves: top note up, bottom note down, unisons to both."""
import copy
import xml.etree.ElementTree as ET

NAMES = (("소프라노", "알토"), ("테너", "베이스"))


def strip_eids(el):
    for parent in el.iter():
        for child in [c for c in parent if c.tag == "eid"]:
            parent.remove(child)


def keep_one_note(chord, highest):
    notes = chord.findall("Note")
    if len(notes) < 2:
        return
    keep = (max if highest else min)(notes, key=lambda n: int(n.findtext("pitch")))
    for n in notes:
        if n is not keep:
            chord.remove(n)


def split_staff(staff, upper):
    """Return the staff reduced to one line: the upper or lower part."""
    out = copy.deepcopy(staff)
    for m in out.findall("Measure"):
        voices = m.findall("voice")
        if len(voices) > 1:
            for v in (voices[1:] if upper else voices[:1]):
                m.remove(v)
            if not upper:
                kept = voices[1]
                for el in voices[0]:
                    if el.tag in ("Chord", "Rest", "location", "Spanner", "Beam"):
                        continue
                    if el.tag == "Fermata" and kept.find("Fermata") is not None:
                        continue
                    kept.insert(0, copy.deepcopy(el))
                src, dst = voices[0].find("Chord"), kept.find("Chord")
                if src is not None and dst is not None and dst.find("Lyrics") is None:
                    for lyr in src.findall("Lyrics"):
                        dst.insert(list(dst).index(dst.find("Note")), copy.deepcopy(lyr))
            continue
        for chord in m.iter("Chord"):
            keep_one_note(chord, upper)
    if not upper:
        for v in out.iter("voice"):
            for el in list(v):
                if el.tag in ("Tempo", "StaffText") or (el.tag == "Spanner" and el.get("type") in ("TextLine", "HairPin")):
                    v.remove(el)
        strip_eids(out)
    return out


def explode(src_mscx, dst_mscx):
    tree = ET.parse(src_mscx)
    score = tree.getroot().find("Score")
    parts = score.findall("Part")
    staves = score.findall("Staff")
    assert len(parts) == 3 and len(staves) == 4, (len(parts), len(staves))

    new_parts = []
    for part, (hi, lo) in zip(parts[:2], NAMES):
        for name in (hi, lo):
            p = copy.deepcopy(part)
            p.find("trackName").text = name
            inst = p.find("Instrument")
            inst.find("longName").text = name
            short = inst.find("shortName")
            if short is not None:
                short.text = name
            if name == lo:
                strip_eids(p)
            new_parts.append(p)
    new_parts.append(parts[2])

    new_staves = []
    for st in staves[:2]:
        new_staves += [split_staff(st, True), split_staff(st, False)]
    new_staves += staves[2:]

    first = list(score).index(parts[0])
    for el in parts + staves:
        score.remove(el)
    for i, el in enumerate(new_parts):
        score.insert(first + i, el)
    for i, st in enumerate(new_staves, 1):
        st.set("id", str(i))
        score.append(st)
    for inst in score.iter("Instance"):
        inst.set("staffId", str(int(inst.get("staffId")) + 2))
    tree.write(dst_mscx, encoding="UTF-8", xml_declaration=True)
