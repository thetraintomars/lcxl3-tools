"""Tests for lcxl3_mode. Run from the repository's root:

    python3 -m unittest discover tests

The records below are copied byte for byte from modes exported by
Novation Components (Launch Control XL 3, December 2026). Any .syx in
tests/fixtures/ (exports from Components) must decode and build back to
the same bytes.
"""

import json
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import lcxl3_mode as m  # noqa: E402

# (control, settings, the record Components wrote for it)
FROM_EXPORTS = [
    # A new mode's first knob: CC 13, the row's colour, default channel.
    (0x10, {}, "49 10 02 05 00 01 40 00 0d 7f 00"),
    # Its first fader and first button.
    (0x28, {}, "49 28 02 00 00 01 40 00 05 7f 00"),
    (0x30, {}, "49 30 02 19 03 01 50 00 25 7f 00"),
    # A knob recoloured (0D) on CC 102, default channel.
    (0x10, {"cc": 102, "colour": 0x0D}, "49 10 02 0d 00 01 40 00 66 7f 00"),
    # A toggle button on CC 70, default channel.
    (0x30, {"cc": 70, "toggle": True}, "49 30 02 19 03 21 50 00 46 7f 00"),
    # Channel 1.
    (0x10, {"cc": 102, "colour": 0x0D, "channel": 1},
     "49 10 02 0d 00 00 00 00 66 7f 00"),
    (0x30, {"cc": 70, "toggle": True, "channel": 1},
     "49 30 02 19 03 20 10 00 46 7f 00"),
    # Channels 2, 3, 16 (knob, fader, fader), 5 (a toggle button), 16 (a
    # momentary button).
    (0x10, {"cc": 102, "colour": 0x0D, "channel": 2},
     "49 10 02 0d 00 01 00 00 66 7f 00"),
    (0x28, {"cc": 73, "channel": 3}, "49 28 02 00 00 02 00 00 49 7f 00"),
    (0x2F, {"cc": 108, "channel": 16}, "49 2f 02 00 00 0f 00 00 6c 7f 00"),
    (0x30, {"cc": 70, "toggle": True, "channel": 5},
     "49 30 02 19 03 24 10 00 46 7f 00"),
    (0x3F, {"cc": 90, "colour": 0x25, "channel": 16},
     "49 3f 02 25 03 0f 10 00 5a 7f 00"),
    # Components' Advanced settings: a relative knob, and 14-bit knob,
    # fader and button (Components set their CC to 31).
    (0x11, {"cc": 71, "colour": 0x0D, "channel": 1, "relative": True},
     "49 11 02 0d 00 00 02 00 47 7f 00"),
    (0x12, {"cc": 31, "colour": 0x05, "channel": 1, "resolution": 14},
     "4c 12 06 05 00 00 00 00 1f 00 7f 7f 00 00"),
    (0x28, {"cc": 31, "channel": 1, "resolution": 14},
     "4c 28 06 00 00 00 00 00 1f 00 7f 7f 00 00"),
    (0x30, {"cc": 31, "colour": 0x15, "channel": 1, "resolution": 14},
     "4c 30 06 15 03 00 10 00 1f 00 7f 7f 00 00"),
    # Ranges: a knob 10-100, a knob 20-64, a 14-bit knob 1000-10000, a
    # toggle button off 5 and on 120.
    (0x10, {"cc": 102, "colour": 0x0D, "channel": 1, "min": 10, "max": 100},
     "49 10 02 0d 00 00 00 00 66 64 0a"),
    (0x11, {"cc": 112, "colour": 0x0D, "channel": 1, "min": 20, "max": 64},
     "49 11 02 0d 00 00 00 00 70 40 14"),
    (0x12, {"cc": 31, "colour": 0x05, "channel": 1, "resolution": 14,
            "min": 1000, "max": 10000},
     "4c 12 06 05 00 00 00 00 1f 00 10 4e 68 07"),
    (0x32, {"cc": 15, "colour": 0x19, "channel": 1, "toggle": True,
            "min": 5, "max": 120},
     "49 32 02 19 03 20 10 00 0f 78 05"),
]


class Records(unittest.TestCase):
    def test_records_match_components_exports(self):
        for cid, settings, hex_ in FROM_EXPORTS:
            with self.subTest(control=m.IDS[cid], settings=settings):
                self.assertEqual(m.record(cid, **settings).hex(" "), hex_)

    def test_bad_settings_are_refused(self):
        with self.assertRaises(ValueError):
            m.record(0x10, toggle=True)  # a knob can't toggle
        with self.assertRaises(ValueError):
            m.record(0x10, channel=17)
        with self.assertRaises(ValueError):
            m.record(0x10, cc=128)
        with self.assertRaises(ValueError):
            m.label(0x10, "sixteen letters!")
        with self.assertRaises(ValueError):
            m.record(0x28, relative=True)  # only knobs are relative
        with self.assertRaises(ValueError):
            m.record(0x10, cc=40, resolution=14)  # 14-bit: CC 0-31
        with self.assertRaises(ValueError):
            m.record(0x10, cc=10, resolution=8)
        with self.assertRaises(ValueError):
            m.record(0x10, max=128)  # 7-bit: 0-127
        with self.assertRaises(ValueError):
            m.record(0x10, cc=1, resolution=14, max=16384)
        with self.assertRaises(ValueError):
            m.build({"controls": {"knob25": {}}})
        with self.assertRaises(ValueError):
            m.build({"name": "a name far too long for it"})


class Modes(unittest.TestCase):
    def test_a_new_modes_layout(self):
        data = m.build({"name": "Example"})
        pages = m.messages(data)
        self.assertEqual(len(pages), 2)
        for page, msg in zip((0x00, 0x03), pages):
            self.assertEqual(
                msg[:16].hex(" "),
                "f0 00 20 29 02 15 05 00 45 %02x 7f 20 07 45 78 61" % page)
        # The header (9), page, slot, name marker and length (4), the
        # name (7), then 24 records and 24 empty labels (8 and 8 for the
        # faders, 16 and 16 for the buttons), and the end.
        self.assertEqual(len(pages[0]), 9 + 4 + 7 + 24 * 11 + 24 * 2 + 1)
        self.assertEqual(len(pages[1]), 9 + 4 + 7 + 24 * 11 + 24 * 2 + 1)

    def test_page_three_is_faders_then_buttons_each_with_its_labels(self):
        data = m.build({"name": "",
                        "controls": {"fader1": {"label": "Attack"},
                                     "button1": {"label": "Go"}}})
        page3 = m.messages(data)[1]
        body = page3[13:-1]  # past the header, page, slot, marker, length
        fader_labels = body[8 * 11:]
        self.assertEqual(fader_labels[:8], b"\x66\x28Attack")
        buttons = body[8 * 11 + 8 * 2 + 6:]
        self.assertEqual(buttons[:2], b"\x49\x30")
        self.assertIn(b"\x62\x30Go", buttons)

    def test_build_and_decode_agree(self):
        mode = {
            "name": "Round trip",
            "controls": {
                "knob1": {"cc": 74, "channel": 2, "colour": 21,
                          "label": "Cutoff"},
                "fader8": {"cc": 7, "channel": "default", "colour": 0,
                           "label": "Volume"},
                "button16": {"cc": 64, "channel": 1, "colour": 37,
                             "toggle": True, "label": "Hold"},
            },
        }
        back = m.decode(m.build(mode))
        self.assertEqual(back["name"], "Round trip")
        for name, want in mode["controls"].items():
            got = back["controls"][name]
            for k, v in want.items():
                self.assertEqual(got[k], v, f"{name}.{k}")
        # Every control is there, the rest at their defaults.
        self.assertEqual(len(back["controls"]), 48)
        self.assertEqual(back["controls"]["knob2"]["cc"], 14)
        self.assertEqual(m.build(back), m.build(mode))

    def test_the_roundtrip_fixture_is_what_the_example_builds(self):
        # examples/example-mode.json built, imported into Components, sent
        # to the controller and exported again: unchanged.
        with open(ROOT / "examples" / "example-mode.json") as f:
            built = m.build(json.load(f))
        fixture = ROOT / "tests" / "fixtures" / "example-roundtrip.syx"
        self.assertEqual(built, fixture.read_bytes())

    def test_the_template_builds(self):
        t = m.template()
        self.assertEqual(m.build(t), m.build({"name": t["name"]}))

    def test_the_example_builds(self):
        with open(ROOT / "examples" / "example-mode.json") as f:
            m.build(json.load(f))


class Fixtures(unittest.TestCase):
    def test_exports_decode_and_build_back(self):
        # (Not macOS's "._" sidecar files, made on some drives.)
        found = sorted(p for p in (ROOT / "tests" / "fixtures").glob("*.syx")
                       if not p.name.startswith("._"))
        self.assertTrue(found, "no fixtures")
        for path in found:
            with self.subTest(fixture=path.name):
                data = path.read_bytes()
                mode = m.decode(data)
                raw = [n for n, c in mode["controls"].items() if "raw" in c]
                if raw:
                    self.skipTest(f"settings not yet understood: {raw}")
                self.assertEqual(m.build(mode), data)


if __name__ == "__main__":
    unittest.main()
