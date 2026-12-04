# lcxl3-tools

Notes and tools for the **Novation Launch Control XL 3**:

- **The custom-mode `.syx` format**, worked out from Novation Components'
  exports. It covers each control's CC, MIDI channel, colour, label,
  and toggle or momentary. See [docs/custom-mode-file-format.md](docs/custom-mode-file-format.md).
- **`lcxl3_mode.py`**, which builds custom modes from a short JSON file
  and decodes `.syx` files back to JSON. Plain Python 3, no
  dependencies. You can write modes in a text editor (or generate them),
  keep them in version control, and import them into Components.
- **DAW mode in practice**: driving the XL 3 as a control surface from
  your own software or hardware (lights, screen, relative encoders). It
  covers what Novation's programmer's guide leaves out and the step that
  is easy to miss. See [docs/daw-mode.md](docs/daw-mode.md).
- **`daw_mode_demo.py`**, a small, working DAW-mode example.

Everything here was checked on a Launch Control XL 3 in December 2026.
The documents mark what was checked and what comes from Novation's guide
or other sources.

## Making a custom mode

```sh
python3 lcxl3_mode.py template > my-mode.json     # every control, defaults
# edit my-mode.json: name, and each control's cc, channel, colour, label, toggle
python3 lcxl3_mode.py build my-mode.json          # writes my-mode.syx
```

Then, in Novation Components: **Launch Control XL 3 → Custom Modes →
import** `my-mode.syx`, and send it to a slot on the controller.

A mode needs only the controls you want to change. Anything left out gets
Components' defaults for a new mode. See
[examples/example-mode.json](examples/example-mode.json):

```json
{
  "name": "Example Synth",
  "controls": {
    "knob1":   {"cc": 74, "channel": 1, "colour": 13, "label": "Cutoff"},
    "fader1":  {"cc": 73, "channel": 1, "label": "Attack"},
    "button2": {"cc": 65, "channel": 1, "toggle": true, "label": "Portamento"}
  }
}
```

The controls are `knob1`-`knob24` (three rows of eight, top row first),
`fader1`-`fader8` and `button1`-`button16` (top row first). Their settings
are:

| Setting | Values |
|---|---|
| `cc` | 0-127 |
| `channel` | 1-16, or `"default"` for the mode's default channel |
| `colour` | 0-127, the controller's palette (see the docs) |
| `label` | up to 15 ASCII characters, shown on the screen |
| `toggle` | `true` for a latching button (buttons only) |
| `relative` | `true` for a knob sending relative values (knobs only): 64 plus the change, as 65 or 63 for one step |
| `resolution` | `7` (default) or `14` for a 14-bit CC (`cc` 0-31, paired with `cc`+32) |
| `min`, `max` | the values sent at each end of its travel (a button: off and on); 0-127, or 0-16383 at 14 bits; default the whole range |

To see what's in an existing mode, including one exported from
Components:

```sh
python3 lcxl3_mode.py decode exported.syx
```

## Trying DAW mode

```sh
pip install python-rtmidi
python3 daw_mode_demo.py 30
```

It takes the controller over for 30 seconds: a title on the screen,
coloured lights, relative encoders, and each control's messages printed
as you use it. Then it hands the controller back. Close Components first.

## Tests

```sh
python3 -m unittest discover tests
```

The tests compare `lcxl3_mode.py`'s output with control records exported
from Components, byte for byte. Every Components export in
`tests/fixtures/` must decode and build back unchanged. One of them,
`example-roundtrip.syx`, is the example mode after a trip through
Components and the controller: it came back identical.

## Not yet known

- Two bytes that have always been `00` in every record seen (see the
  format document).

`decode` keeps the raw record for any control it doesn't fully
understand, so an export with one of those set shows it. If you work one
out, please share it (an issue, or a pull request with an export as a
fixture).

## Credits and licence

The [audiocontrol](https://github.com/audiocontrol-org/audiocontrol)
project's protocol notes (Apache-2.0) documented the read and write
commands, the mode name and the labels first. They were the starting
point here.

MIT licence: see [LICENSE](LICENSE). Not affiliated with or endorsed by
Novation or Focusrite. "Novation", "Launch Control" and "Components" are
their trademarks.
