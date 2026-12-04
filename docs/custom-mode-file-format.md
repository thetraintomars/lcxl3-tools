# Launch Control XL 3: the custom-mode `.syx` file format

How a Launch Control XL 3 custom mode is laid out in the `.syx` files that
Novation Components imports and exports. Novation doesn't publish this.
It was worked out from Components' exports in December 2026, on a Launch
Control XL 3 with the firmware of that time. `lcxl3_mode.py` reads and
writes it.

Each fact is marked by how it was established:

- **[export]**: seen in files exported by Components, and changing only
  that setting in Components changed only those bytes.
- **[round trip]**: files written by `lcxl3_mode.py` were imported into
  Components, sent to the controller and used, and Components exported
  them back unchanged.
- **[checked on the controller]**: the controller, playing the mode, was
  seen to send it.
- **[audiocontrol]**: from the audiocontrol project's protocol notes (see
  *Credits*), not checked here.
- **[unknown]**: constant in every file seen; its meaning isn't known.

The byte-level checks are in `tests/test_lcxl3_mode.py`. Ten files
decode and build back byte for byte, eight of them Components exports.
One of them is the example mode built by `lcxl3_mode.py`, imported,
sent to the controller and exported again (`tests/fixtures/`).

## The file

A mode is two SysEx messages, one after the other **[export]**:

| Message | Page byte | Controls |
|---|---|---|
| 1 | `00` | the 24 knobs, `0x10`-`0x27` |
| 2 | `03` | the 8 faders, `0x28`-`0x2F`, then the 16 buttons, `0x30`-`0x3F` |

Control IDs **[export]**:

| IDs | Controls |
|---|---|
| `10`-`17` | knobs, top row, left to right |
| `18`-`1F` | knobs, middle row |
| `20`-`27` | knobs, bottom row |
| `28`-`2F` | faders |
| `30`-`37` | buttons, top row |
| `38`-`3F` | buttons, bottom row |

## A message

```
F0 00 20 29 02 15 05 00 45 <page> 7F 20 <name length> <name...>
   <group> [<group>]
F7
```

- `F0`, `F7`: SysEx start and end.
- `00 20 29`: Novation's manufacturer ID. `02 15`: the Launch Control XL
  3. `05 00`: custom mode **[audiocontrol]**.
- `45`: write a mode **[audiocontrol]**. (`40` reads one from the
  device, and the device answers each page's write with
  `F0 00 20 29 02 15 05 00 15 <page> <status> F7` **[audiocontrol]**.)
- `<page>`: `00` or `03`, as in the table above **[export]**.
- `7F`: always `7F` in exported files **[export]**. The audiocontrol notes
  show `00` here when writing to the device directly. It's probably
  "the slot Components chooses" **[unknown]**.
- `20 <length> <name>`: the mode's name, ASCII, up to 18 characters
  **[export]**. Both messages carry it.

A group is its controls' records, then their labels, in ID order
**[export]**. Message 1 has one group (the knobs). Message 2 has two:
first the faders' 8 records and 8 labels, then the buttons' 16 records and
16 labels.

## A control's record

A record's first byte is `40` plus the number of bytes after the control's
ID, so it gives the record's length **[export]**:

- `49` is an ordinary (7-bit) control: 11 bytes.
- `4C` is a 14-bit control: 14 bytes.

Labels work the same way, at `60`. (The audiocontrol notes show `48` in
what the device sends back when a mode is read **[audiocontrol]**.)

### 7-bit (11 bytes)

```
49 <id> 02 <colour> <type> <channel> <flags> 00 <cc> <max> <min>
```

| Byte | Value | Meaning |
|---|---|---|
| 0 | `49` | a record, 9 bytes after the ID **[export]** |
| 1 | `10`-`3F` | the control's ID **[export]** |
| 2 | `02` | a 7-bit CC (`06` for 14-bit) **[export]** |
| 3 | `00`-`7F` | its colour: a palette number (see *Colours*) **[export]** |
| 4 | `00` / `03` | `00` a knob or fader, `03` a button **[export]** |
| 5 | see below | its MIDI channel, and toggle **[export]** |
| 6 | see below | flags: default channel, button **[export]** |
| 7 | `00` | always `00` **[unknown]** |
| 8 | `00`-`7F` | its CC number **[export]** |
| 9 | `00`-`7F` | the value it sends at the top of its travel (a button: on); `7F` by default **[export]** |
| 10 | `00`-`7F` | the value at the bottom (a button: off); `00` by default **[export]** |

The range was checked with knobs set to 10-100 and 20-64, and a toggle
button set to send 5 off and 120 on **[export]**.

### Byte 5: the channel, and toggle

- The low four bits are the MIDI channel less one: `00` is channel 1, `0F`
  is channel 16 **[export]**. (Checked with controls on channels 1, 2, 3,
  5 and 16, on knobs, faders and buttons.)
- `20` is added for a **toggle** (latching) button. A momentary button
  doesn't have it **[export]**.
- When the control uses the mode's default channel, byte 5 is `01` (plus
  `20` for a toggle) and byte 6 has `40` added **[export]**.

### Byte 6: flags

| Bit | Meaning |
|---|---|
| `40` | the control uses the mode's default channel (and byte 5's channel bits are `01`) **[export]** |
| `10` | a button **[export]** |
| `02` | a **relative** knob: Components' *Advanced* setting (knobs only) **[export]** |

A relative knob sends **64 plus the change** on its CC and channel: 65
for one step clockwise, 63 for one anticlockwise. Turned quickly it
sends larger steps: 66 or 68 (+2, +4), and 62 or 60 (-2, -4). This is
the same encoding as DAW mode's relative encoders **[checked on the
controller]**.

So, for example **[export]**:

| Record | Control |
|---|---|
| `49 10 02 05 00 01 40 00 0D 7F 00` | knob 1 as a new mode has it: CC 13, default channel, colour `05` |
| `49 10 02 0D 00 00 00 00 66 7F 00` | knob 1 on channel 1, CC 102, colour `0D` |
| `49 30 02 19 03 21 50 00 46 7F 00` | button 1, toggle, default channel, CC 70 |
| `49 30 02 19 03 24 10 00 46 7F 00` | button 1, toggle, channel 5, CC 70 |
| `49 3F 02 25 03 0F 10 00 5A 7F 00` | button 16, momentary, channel 16, CC 90 |

### 14-bit (14 bytes)

Components' *Advanced* settings can make any control 14-bit **[export]**:

```
4C <id> 06 <colour> <type> <channel> <flags> 00 <cc> 00 <max lo> <max hi> <min lo> <min hi>
```

As the 7-bit record, but:

- byte 2 is `06`, not `02`;
- byte 9 is `00` **[unknown]**;
- the maximum and minimum are 14-bit values (0-16383), each as two 7-bit
  bytes, low first **[export]**.

A full range is `7F 7F 00 00` (16383 and 0). Set to 1000-10000 it was
`10 4E 68 07`: 16 + 78×128 = 10000, and 104 + 7×128 = 1000.

The CC is 0-31: MIDI pairs a 14-bit controller's CC n (the high 7 bits)
with n+32 (the low 7). Components set the CC to 31 when 14-bit was chosen
**[export]**. A knob, a fader and a button were all checked.

### Not decoded yet

- **Byte 7** of every record, and **byte 9** of a 14-bit one, have
  always been `00`. What they're for isn't known.
  `lcxl3_mode.py decode` keeps the raw record of any control whose bytes
  it doesn't recognise (`"raw"` in its output). Contributions welcome.

## A label

```
<60 + length> <id> <text...>
```

The label is the control's name on the controller's screen: ASCII, up to
15 characters, with `60` meaning no label **[export]** **[round trip]**.
The audiocontrol notes report a "+1 offset" between label IDs and control
IDs for some knobs. That wasn't seen in these exports, where each label's
ID is its own control's.

## Colours

Byte 3 is a palette number, 0-127: the same palette the controller uses
in DAW mode (Novation's programmer's reference guide prints it)
**[export]**. A new mode's defaults are **[export]**:

| Controls | Colour |
|---|---|
| knobs, top row | `05` |
| knobs, middle row | `09` |
| knobs, bottom row | `0D` |
| faders | `00` |
| buttons, top row | `19` |
| buttons, bottom row | `25` |

Components' colour picker offered these, in its order **[export]**:
`05 09 0D 11 15 19 1D 21 25 29 2D 31 35 39 03`, and `00` for the light
off. (The exported rows used every one but `15`. `15` was seen on a
button.) Other palette numbers, written by `lcxl3_mode.py`, load as
well **[round trip]**.

(The audiocontrol notes list these values as a "control type". They
change when a control is recoloured in Components, so they're the
colour.)

## A new mode's defaults

A mode created in Components and exported untouched has
**[export]** **[round trip]**:

- knobs on CC 13-36 and faders on CC 5-12;
- buttons on CC 37-52, momentary;
- every control on the mode's default channel;
- the colours above, and no labels.

`lcxl3_mode.py` fills in any control a JSON file leaves out the same way.
Built with the same name, its output is byte for byte such an export.

## Credits

The audiocontrol project (Orion Letizi and contributors, Apache-2.0),
<https://github.com/audiocontrol-org/audiocontrol>,
`modules/launch-control-xl3/docs/PROTOCOL.md`, documented the read and
write commands, the name, and the labels first. Its notes were the
starting point here. This document adds the channel, toggle, colour,
button, default-channel, relative, 14-bit and range encoding, the
records' length byte, and the file's layout of groups. (The audiocontrol
notes give a read-back layout with the minimum before the CC. In files
exported by Components, the maximum and then the minimum come after
it.)
