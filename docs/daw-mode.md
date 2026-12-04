# Launch Control XL 3: DAW mode in practice

DAW mode lets software (or hardware) drive the Launch Control XL 3 as its
own control surface: it sets the lights and the screen, and receives every
control, buttons included. Novation's *Launch Control XL 3 programmer's
reference guide* (v1.0) describes it. This document adds what it took to
make it work, checked on the controller in December 2026, both from a
Mac's CoreMIDI and from a microcontroller's USB host port.

Marks: **[checked]** seen on the controller; **[guide]** from Novation's
guide, not checked here.

## The ports

Over USB the XL 3 is one USB-MIDI interface carrying four ports as
**cables** (USB vendor `1235`, product `0148`, full speed) **[checked]**:

| Cable | macOS name | Use |
|---|---|---|
| 0 | `LCXL3 1 MIDI In` / `Out` | its custom modes |
| 1 | `LCXL3 1 DAW In` / `Out` | **DAW mode** |
| 2 | `LCXL3 1 To DIN Out` | out of its first DIN port |
| 3 | `LCXL3 1 To DIN Out 2` | out of its second |

(Windows lists the four in the same order **[guide]**. The `1` in the
names is the device ID, set in its bootloader **[guide]**.)

The device also has an audio-control interface and a HID interface,
which DAW mode doesn't use **[checked]**. A USB host on a microcontroller
needs only the MIDI streaming interface's two endpoints: an interrupt IN
and a bulk OUT. Everything in this document is on cable 1.

## Starting and stopping

1. **DAW mode on:** `9F 0C 7F` (or SysEx `F0 00 20 29 02 15 02 7F F7`). It
   echoes `9F 0C 7F` **[checked]**.
2. **Select the DAW Control surface:** `B6 1E 02`. **This step is easy
   to miss.** The guide lists it under "mode report and select", but
   without it the surface stays in its custom mode (the XL 3 reports
   `B6 1E 06`, custom mode 1) and its controls go on reporting on cable 0,
   not the DAW port **[checked]**. `B6 1E 01` selects DAW Mixer instead
   **[guide]**.
3. Optionally, **relative encoders**, a row at a time: `B6 45 7F`,
   `B6 48 7F`, `B6 49 7F` for rows 1, 2, 3 (`00` to turn off)
   **[checked]**.

**DAW mode off:** `9F 0C 00`. The XL 3 reports `B6 1E 06` and `B6 1F 06`
and goes back to its custom mode **[checked]**.

In DAW mode nothing goes out of its DIN ports **[guide]**.

## What the controls send (DAW Control)

| Control | Message | Values |
|---|---|---|
| encoders, absolute | channel 16 (`BF`), CC 13-20, 21-28, 29-36 by row | 0-127 **[checked]** |
| encoders, relative | channel 16, CC 77-84, 85-92, 93-100 by row (64 above) | 64 = still; 65+ clockwise, 63- anticlockwise **[checked]** |
| faders | channel 16, CC 5-12 | 0-127, absolute **[checked]** |
| buttons, top row | channel 1 (`B0`), CC 37-44 | 127 pressed, 0 released **[checked]** |
| buttons, bottom row | channel 1, CC 45-52 | **[checked]** |
| Page up / down | channel 1, CC 106 / 107 | **[checked]** |
| Track left / right | channel 1, CC 103 / 102 | **[checked]** |
| Record / Play | channel 1, CC 118 / 116 | **[checked]** |
| Solo/Arm | channel 1, **CC 65** | **[checked]** |
| Mute/Select | channel 1, **CC 66** | **[checked]** |
| Shift | channel 7 (`B6`), CC 63 | **[checked]** |

Relative encoders accelerate. A quick turn sends steps of 2, 4 or more
(`68` or `3C`, say), so add `value - 64`, don't count messages
**[checked]**.

Solo/Arm and Mute/Select are 65 and 66. The guide's pictures put other
numbers near them, so it's worth knowing **[checked]**.

On entering DAW mode the XL 3 also sent `B0 6A 7F` then `B0 6A 00`,
probably a report of Page up's state **[checked]**.

## Lights

- **A palette colour:** `B0 <control> <colour>`, with the control's DAW
  number (for encoders, the absolute ones, 13-36, even when relative)
  **[checked]**. 0 is off. The palette is printed in the guide.
  Checked: `05` red, `0D` yellow, `15` green, `2D` blue. Others used,
  from the guide's palette: `09` orange, `25` cyan, `31` purple, `35`
  pink, `03` white, `01` dim grey **[guide]**.
- **Any colour:** `F0 00 20 29 02 15 01 53 <control> <R> <G> <B> F7`
  **[guide]**.
- The encoders have one light each, not a ring **[checked]**.

## The screen

Each fader and encoder has a "temporary display", shown when it moves,
with its own target number (its absolute CC: 5-12 the faders, 13-36 the
encoders). Target `35` is the stationary display, shown otherwise, and
`36` is an overlay **[guide]**.

Configure a display: `F0 00 20 29 02 15 04 <target> <config> F7`
**[guide]**. The config byte:

- bit 6: show it automatically when the control changes;
- bit 5: show it on touch (Shift and turn);
- bits 0-4: the arrangement (below);
- `7F`: show it now; `00`: cancel it.

| Arrangement | Lines |
|---|---|
| 1 | name, text value |
| 2 | title, name, text value |
| 3 | title and 8 names |
| 4 | name, numeric value |

Set a line: `F0 00 20 29 02 15 06 <target> <field> <ASCII...> F7`
**[guide]**. Field 0 is the first line.

What was checked:

- Each encoder's and fader's display set to `61` (arrangement 1, shown
  on change and on touch), then fields 0 and 1 set to a name and a value,
  shows them as the control moves **[checked]**.
- The stationary display set to `62` (arrangement 2) and given three
  fields showed only the third. The other arrangements are still to be
  tried **[checked]**.

Text: ASCII `20`-`7E`, plus a few symbols in `1B`-`1E` **[guide]**. A
128×64 bitmap can be sent too (command `09`) **[guide]**.

## Driving it well

- **Send only what changed.** Keep what each light and line was last
  set to, and compare. A whole page of names, values and lights is about
  3.5 KB of MIDI **[checked]**.
- Over USB-MIDI, a SysEx goes three bytes a packet, code index `4`, with
  the last packet `5`, `6` or `7` for 1, 2 or 3 bytes. Each packet's
  first byte has the cable number in its high nibble: `1x` for the DAW
  port.
- Leave DAW mode (`9F 0C 00`) on the way out, so the controller goes
  back to its custom modes. (What it does if the software just
  disappears wasn't tried.)

`daw_mode_demo.py` does the start, a screen, some colours and a printout
of every control, then stops. It was checked on the controller from a Mac
(python-rtmidi 1.5.8): the title, each control's name and value, the
colours and the button lights all showed as described, and it handed the
controller back to its custom mode.
