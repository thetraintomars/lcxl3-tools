#!/usr/bin/env python3
"""Build and read Novation Launch Control XL 3 custom modes as .syx files,
the form Novation Components imports and exports.

    python3 lcxl3_mode.py build mode.json -o mode.syx
    python3 lcxl3_mode.py decode mode.syx            (prints JSON)
    python3 lcxl3_mode.py template                   (a starting JSON)

A mode is described in JSON (see examples/example-mode.json): its name,
and any of its 48 controls by name, "knob1".."knob24" (three rows of
eight, top row first), "fader1".."fader8", "button1".."button16" (top
row first), each with any of:

    "cc":      0-127
    "channel": 1-16, or "default" (the mode's default channel)
    "colour":  0-127, Components' palette number
    "label":   up to 15 printable ASCII characters, shown on the screen
    "toggle":  true for a latching button (buttons only)
    "relative": true for a knob sending relative values (knobs only)
    "resolution": 7 (the default) or 14 (a 14-bit CC: 0-31, paired with
               32-63 by MIDI's rule)
    "min", "max": the values it sends at its ends (a button: off and on);
               0-127, or 0-16383 at 14 bits; the default, the whole range

Controls left out keep Components' defaults for a new mode: knobs CC
13-36, faders 5-12, buttons 37-52, the default channel, each row's
default colour, no label, momentary buttons.

The format is in docs/custom-mode-file-format.md. Python 3.8+, no
dependencies. MIT licence (LICENSE). Not affiliated with Novation.
"""

import json
import sys

# Novation's SysEx header, then the custom-mode command as Components'
# files have it: 05 00 45 (write), then the page.
HEADER = bytes([0xF0, 0x00, 0x20, 0x29, 0x02, 0x15, 0x05, 0x00, 0x45])
# After the page: the slot byte as Components' exported files have it
# (7F), then the name marker (20).
SLOT_IN_FILES = 0x7F
NAME_MARKER = 0x20
END = 0xF7

# Control IDs: knobs 0x10-0x27, faders 0x28-0x2F, buttons 0x30-0x3F.
KNOBS = range(0x10, 0x28)
FADERS = range(0x28, 0x30)
BUTTONS = range(0x30, 0x40)
# The two messages: page 00 the knobs; page 03 the faders, then the
# buttons. Each group is its records, then its labels.
PAGES = [(0x00, [list(KNOBS)]), (0x03, [list(FADERS), list(BUTTONS)])]

# A record's first byte is 40 plus how many bytes follow the control ID:
# 49 for a 7-bit control (11 bytes in all), 4C for a 14-bit one (14).
RECORD_BASE = 0x40
RECORD = 0x49
RECORD_LEN = 11
RECORD_14 = 0x4C
RECORD_14_LEN = 14
RELATIVE = 0x02         # in the flags byte, for a knob
KIND_7 = 0x02           # byte 2: a 7-bit CC
KIND_14 = 0x06          # byte 2: a 14-bit CC
LABEL = 0x60
NAME_MAX = 18
LABEL_MAX = 15

TOGGLE = 0x20          # in the channel byte, for a button
DEFAULT_CHANNEL = 0x40  # in the flags byte
BUTTON_FLAG = 0x10      # in the flags byte
BUTTON_TYPE = 0x03      # the type byte: 00 a knob or fader, 03 a button


def control_names():
    """{name: id} for every control."""
    names = {}
    for n, cid in enumerate(KNOBS, 1):
        names[f"knob{n}"] = cid
    for n, cid in enumerate(FADERS, 1):
        names[f"fader{n}"] = cid
    for n, cid in enumerate(BUTTONS, 1):
        names[f"button{n}"] = cid
    return names


NAMES = control_names()
IDS = {cid: name for name, cid in NAMES.items()}


def default_cc(cid):
    """Components' CCs for a new mode."""
    if cid in KNOBS:
        return 13 + cid - 0x10
    if cid in FADERS:
        return 5 + cid - 0x28
    return 37 + cid - 0x30


def default_colour(cid):
    """Components' colours for a new mode: one per knob row, the faders',
    one per button row."""
    if cid in KNOBS:
        return (0x05, 0x09, 0x0D)[(cid - 0x10) // 8]
    if cid in FADERS:
        return 0x00
    return (0x19, 0x25)[(cid - 0x30) // 8]


def record(cid, cc=None, channel="default", colour=None, toggle=False,
           relative=False, resolution=7, min=None, max=None):
    """A control's record. 7-bit (11 bytes):

        49 <id> 02 <colour> <type> <channel byte> <flags> 00 <cc> <max> <min>

    14-bit (14 bytes; max and min each as two 7-bit bytes, low first):

        4C <id> 06 <colour> <type> <channel byte> <flags> 00 <cc> 00
           <max low> <max high> <min low> <min high>

    type: 00 a knob or fader, 03 a button. channel byte: the channel less
    one (0-15), plus 20 for a toggle button; for the mode's default
    channel, 01 here and 40 added to the flags. flags: 10 for a button,
    02 for a relative knob.
    """
    cc = default_cc(cid) if cc is None else cc
    colour = default_colour(cid) if colour is None else colour
    button = cid in BUTTONS
    if toggle and not button:
        raise ValueError(f"{IDS[cid]}: only buttons toggle")
    if relative and cid not in KNOBS:
        raise ValueError(f"{IDS[cid]}: only knobs are relative")
    if resolution not in (7, 14):
        raise ValueError(f"{IDS[cid]}: resolution {resolution!r} isn't 7 "
                         "or 14")
    if resolution == 14 and not (isinstance(cc, int) and 0 <= cc <= 31):
        raise ValueError(f"{IDS[cid]}: a 14-bit control's cc must be 0-31 "
                         f"(it's paired with cc+32), not {cc!r}")
    for what, v in (("cc", cc), ("colour", colour)):
        if not (isinstance(v, int) and 0 <= v <= 127):
            raise ValueError(f"{IDS[cid]}: {what} {v!r} isn't 0-127")
    if channel == "default":
        number, flags = 0x01, DEFAULT_CHANNEL
    elif isinstance(channel, int) and 1 <= channel <= 16:
        number, flags = channel - 1, 0x00
    else:
        raise ValueError(f"{IDS[cid]}: channel {channel!r} isn't 1-16 or "
                         "\"default\"")
    if button:
        flags |= BUTTON_FLAG
    if relative:
        flags |= RELATIVE
    top = 16383 if resolution == 14 else 127
    lo = 0 if min is None else min
    hi = top if max is None else max
    for what, v in (("min", lo), ("max", hi)):
        if not (isinstance(v, int) and 0 <= v <= top):
            raise ValueError(f"{IDS[cid]}: {what} {v!r} isn't 0-{top}")
    head = [cid, colour, BUTTON_TYPE if button else 0x00,
            number | (TOGGLE if toggle else 0), flags, 0x00, cc]
    if resolution == 14:
        return bytes([RECORD_14, head[0], KIND_14] + head[1:]
                     + [0x00, hi & 0x7F, hi >> 7, lo & 0x7F, lo >> 7])
    return bytes([RECORD, head[0], KIND_7] + head[1:] + [hi, lo])


def label(cid, text):
    """60+length, the ID, the text."""
    raw = text.encode("ascii")
    if len(raw) > LABEL_MAX or any(not 0x20 <= b < 0x7F for b in raw):
        raise ValueError(f"{IDS[cid]}: label {text!r} must be up to "
                         f"{LABEL_MAX} printable ASCII characters")
    return bytes([LABEL + len(raw), cid]) + raw


def build(mode):
    """A mode (the JSON's dict) as the .syx file's bytes: two messages."""
    name = mode.get("name", "")
    raw_name = name.encode("ascii")
    if len(raw_name) > NAME_MAX:
        raise ValueError(f"name {name!r}: at most {NAME_MAX} characters")
    controls = mode.get("controls", {})
    unknown = set(controls) - set(NAMES)
    if unknown:
        raise ValueError(f"unknown controls: {sorted(unknown)} (knob1-24, "
                         "fader1-8, button1-16)")
    out = b""
    for page, groups in PAGES:
        body = b""
        for ids in groups:
            body += b"".join(
                record(cid, **{k: v for k, v in
                               controls.get(IDS[cid], {}).items()
                               if k != "label"})
                for cid in ids)
            body += b"".join(label(cid, controls.get(IDS[cid], {})
                                   .get("label", ""))
                             for cid in ids)
        out += (HEADER + bytes([page, SLOT_IN_FILES, NAME_MARKER,
                                len(raw_name)]) + raw_name
                + body + bytes([END]))
    return out


def messages(data):
    """The SysEx messages in a file's bytes."""
    out, start = [], None
    for i, b in enumerate(data):
        if b == 0xF0:
            start = i
        elif b == END and start is not None:
            out.append(data[start:i + 1])
            start = None
    return out


def decode(data):
    """A .syx file's bytes as a mode (the JSON's dict), with every control
    in it. Raises ValueError for anything it doesn't recognise."""
    mode = {"name": None, "controls": {}}
    pages = messages(data)
    if len(pages) != 2:
        raise ValueError(f"expected 2 SysEx messages, found {len(pages)}")
    for msg, (page, groups) in zip(pages, PAGES):
        if msg[:len(HEADER)] != HEADER or msg[len(HEADER)] != page:
            raise ValueError(f"page {page:02X}: unexpected header "
                             f"{msg[:12].hex(' ')}")
        at = len(HEADER) + 2
        if msg[at] != NAME_MARKER:
            raise ValueError(f"page {page:02X}: no name marker at {at}")
        n = msg[at + 1]
        name = msg[at + 2:at + 2 + n].decode("ascii")
        mode["name"] = name
        at += 2 + n
        for ids in groups:
            at = decode_group(msg, at, ids, mode)
        if at != len(msg) - 1:
            raise ValueError(f"page {page:02X}: {len(msg) - 1 - at} bytes "
                             "left over")
    return mode


def decode_group(msg, at, ids, mode):
    """Read a group's records and labels from `msg` at `at` into `mode`;
    where it ends."""
    for cid in ids:
        if at + 2 > len(msg) or not RECORD_BASE <= msg[at] < LABEL:
            raise ValueError(f"{IDS[cid]}: no record at byte {at}")
        length = 2 + msg[at] - RECORD_BASE
        r = msg[at:at + length]
        if len(r) < length or r[1] != cid or length not in (
                RECORD_LEN, RECORD_14_LEN):
            raise ValueError(f"{IDS[cid]}: unexpected record "
                             f"{r.hex(' ')}")
        at += length
        colour, kind, chan, flags, cc = r[3], r[4], r[5], r[6], r[8]
        c = {"cc": cc, "colour": colour}
        if flags & DEFAULT_CHANNEL:
            c["channel"] = "default"
        else:
            c["channel"] = (chan & 0x0F) + 1
        if kind == BUTTON_TYPE and chan & TOGGLE:
            c["toggle"] = True
        if flags & RELATIVE:
            c["relative"] = True
        if length == RECORD_14_LEN:
            c["resolution"] = 14
            hi, lo, top = r[10] | r[11] << 7, r[12] | r[13] << 7, 16383
            tail_ok = r[2] == KIND_14 and r[9] == 0x00
        else:
            hi, lo, top = r[9], r[10], 127
            tail_ok = r[2] == KIND_7
        if (lo, hi) != (0, top):
            c["min"], c["max"] = lo, hi
        known = (tail_ok and r[7] == 0x00
                 and kind in (0x00, BUTTON_TYPE)
                 and flags & ~(DEFAULT_CHANNEL | BUTTON_FLAG
                               | RELATIVE) == 0)
        if not known:
            # Bytes this tool doesn't know the meaning of: kept raw.
            c["raw"] = r.hex(" ")
        mode["controls"][IDS[cid]] = c
    for cid in ids:
        if at >= len(msg) - 1 or not LABEL <= msg[at] <= LABEL + 0x1F:
            break
        n = msg[at] - LABEL
        if msg[at + 1] != cid:
            raise ValueError(f"{IDS[cid]}: label for {msg[at + 1]:02X}")
        text = msg[at + 2:at + 2 + n].decode("ascii")
        if text:
            mode["controls"][IDS[cid]]["label"] = text
        at += 2 + n
    return at


def template():
    """A mode with every control at Components' defaults, for editing."""
    return {
        "name": "My Mode",
        "controls": {
            name: {
                "cc": default_cc(cid),
                "channel": "default",
                "colour": default_colour(cid),
                "label": "",
                **({"toggle": False} if cid in BUTTONS else {}),
            }
            for name, cid in NAMES.items()
        },
    }


def main(argv):
    usage = (__doc__.split("\n\n")[1] if __doc__ else "")
    if len(argv) < 2 or argv[1] in ("-h", "--help"):
        print(__doc__)
        return 0
    command = argv[1]
    try:
        if command == "build" and len(argv) >= 3:
            with open(argv[2]) as f:
                mode = json.load(f)
            out = argv[argv.index("-o") + 1] if "-o" in argv else \
                argv[2].rsplit(".", 1)[0] + ".syx"
            data = build(mode)
            with open(out, "wb") as f:
                f.write(data)
            print(f"wrote {out} ({len(data)} bytes)")
        elif command == "decode" and len(argv) >= 3:
            with open(argv[2], "rb") as f:
                print(json.dumps(decode(f.read()), indent=2))
        elif command == "template":
            print(json.dumps(template(), indent=2))
        else:
            print(usage, file=sys.stderr)
            return 2
    except (ValueError, OSError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
