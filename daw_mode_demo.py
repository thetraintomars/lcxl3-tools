#!/usr/bin/env python3
"""Drive a Launch Control XL 3 in DAW mode for a while: enter it, put a
title on the screen, colour the top row's lights, make the top row of
encoders relative, show each encoder's and fader's name and value as it
moves, print what every control sends, then hand the controller back.

    pip install python-rtmidi
    python3 daw_mode_demo.py [seconds]      (default 30)

Close Novation Components (and any DAW using the controller) first. See
docs/daw-mode.md for what each message does. MIT licence (LICENSE). Not
affiliated with Novation.
"""

import sys
import time

try:
    import rtmidi
except ImportError:
    sys.exit("needs python-rtmidi: pip install python-rtmidi")

SYSEX = [0xF0, 0x00, 0x20, 0x29, 0x02, 0x15]

# What the controls send in DAW Control (docs/daw-mode.md).
BUTTONS = {106: "Page up", 107: "Page down", 103: "Track left",
           102: "Track right", 118: "Record", 116: "Play",
           65: "Solo/Arm", 66: "Mute/Select"}
BUTTONS.update({37 + i: f"button {i + 1}" for i in range(16)})

RED, YELLOW, GREEN, BLUE = 0x05, 0x0D, 0x15, 0x2D


def find_port(ports, words):
    """The first port whose name has all of `words` in it."""
    for i, name in enumerate(ports):
        if all(w in name for w in words):
            return i
    return None


def open_daw_port():
    """The XL 3's DAW port, in and out. Its names differ by system:
    "LCXL3 1 DAW In"/"Out" on macOS; on Windows, its second port."""
    midi_in, midi_out = rtmidi.MidiIn(), rtmidi.MidiOut()
    i = find_port(midi_in.get_ports(), ["LCXL3", "DAW"])
    o = find_port(midi_out.get_ports(), ["LCXL3", "DAW"])
    if i is None or o is None:
        # Windows names the ports by number: the DAW port is the second.
        ins = [n for n in midi_in.get_ports() if "LCXL3" in n]
        outs = [n for n in midi_out.get_ports() if "LCXL3" in n]
        if len(ins) >= 2 and len(outs) >= 2:
            i = midi_in.get_ports().index(ins[1])
            o = midi_out.get_ports().index(outs[1])
    if i is None or o is None:
        sys.exit("no Launch Control XL 3 DAW port found. Ports:\n  "
                 + "\n  ".join(midi_in.get_ports() + midi_out.get_ports()))
    midi_in.ignore_types(sysex=False, timing=True, active_sense=True)
    midi_in.open_port(i)
    midi_out.open_port(o)
    print(f"in:  {midi_in.get_ports()[i]}\nout: {midi_out.get_ports()[o]}")
    return midi_in, midi_out


def main():
    seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 30
    midi_in, out = open_daw_port()
    send = out.send_message

    def sysex(*body):
        send(SYSEX + list(body) + [0xF7])

    def text(target, field, s):
        sysex(0x06, target, field, *s.encode("ascii", "replace")[:24])

    # Start: DAW mode, the DAW Control surface, the top row relative.
    send([0x9F, 0x0C, 0x7F])
    send([0xB6, 0x1E, 0x02])
    send([0xB6, 0x45, 0x7F])
    # Each encoder's (13-36) and fader's (5-12) display: name and text
    # value, shown when it moves or is touched.
    for target in range(5, 37):
        sysex(0x04, target, 0x61)
        kind = "Fader" if target < 13 else "Knob"
        number = target - 4 if target < 13 else target - 12
        text(target, 0, f"{kind} {number}")
    # The stationary display: one line of title (arrangement 1).
    sysex(0x04, 0x35, 0x61)
    text(0x35, 0, "DAW mode demo")
    text(0x35, 1, "turn a knob")
    sysex(0x04, 0x35, 0x7F)
    # Light the top row's encoders.
    for i, colour in enumerate([RED, YELLOW, GREEN, BLUE] * 2):
        send([0xB0, 13 + i, colour])

    values = {}
    print(f"for {seconds:.0f} s: turn, move and press anything")
    end = time.time() + seconds
    try:
        while time.time() < end:
            msg = midi_in.get_message()
            if not msg:
                time.sleep(0.002)
                continue
            m, _ = msg
            if len(m) != 3:
                print("other:", " ".join(f"{b:02X}" for b in m))
                continue
            status, number, value = m
            if status == 0xBF and 77 <= number <= 100:
                knob = number - 76
                values[knob] = max(0, min(127, values.get(knob, 64)
                                          + value - 64))
                print(f"knob {knob}: {value - 64:+d} -> {values[knob]}")
                text(12 + knob, 1, str(values[knob]))
            elif status == 0xBF and 13 <= number <= 36:
                print(f"knob {number - 12}: {value}")
                text(number, 1, str(value))
            elif status == 0xBF and 5 <= number <= 12:
                print(f"fader {number - 4}: {value}")
                text(number, 1, str(value))
            elif status == 0xB0 and number in BUTTONS:
                state = "pressed" if value else "released"
                print(f"{BUTTONS[number]} {state}")
                # Light a pressed button green.
                if 37 <= number <= 52:
                    send([0xB0, number, GREEN if value else 0])
            elif status == 0xB6 and number == 63:
                print("Shift", "pressed" if value else "released")
            elif status == 0x9F and number == 0x0C:
                print("(DAW mode", "on)" if value else "off)")
            elif status == 0xB6 and number in (0x1E, 0x1F):
                print(f"(surface mode: {value:02X}; 02 is DAW Control)")
            else:
                print("other:", " ".join(f"{b:02X}" for b in m))
    except KeyboardInterrupt:
        pass
    finally:
        # Hand it back: encoders absolute, DAW mode off.
        send([0xB6, 0x45, 0x00])
        send([0x9F, 0x0C, 0x00])
        time.sleep(0.1)
        print("done: back to its custom mode")


if __name__ == "__main__":
    main()
