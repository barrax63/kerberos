# SPDX-License-Identifier: AGPL-3.0-or-later
"""python3 -m unittest discover web"""
import copy
import os
import tempfile
import unittest

import anlage
import ansagen
from test_vorlage import FULL

SECOND = b"\x10\x20" * 16000


def convert(command):
    """Steht fuer "file convert" in Asterisk."""
    _, _, source, target = command.split()
    with open(target, "wb") as f:
        f.write(b"x" * ((os.path.getsize(source) - 44) // 4))


class Sounds(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(setattr, anlage, "SOUNDS", anlage.SOUNDS)
        self.addCleanup(setattr, anlage, "FOLDER", anlage.FOLDER)
        anlage.SOUNDS, anlage.FOLDER = folder.name, os.path.join(folder.name, "kerberos")
        os.makedirs(anlage.path("versionen"))
        self.good = ansagen.wav(SECOND, 16000)

    def test_add_edit_delete(self):
        name = ansagen.add("ansage", "Nacht; ruhig", "Zeile\n\x00zwei", "anna", self.good, convert)
        self.assertRegex(name, r"^eigene-[0-9a-f]{8}$")
        self.assertIn(name, anlage.available())
        self.assertEqual((ansagen.meta()[name]["label"], ansagen.meta()[name]["text"]), ("Nacht, ruhig", "Zeile zwei"))
        ansagen.remember(name, "Neu", "")
        self.assertEqual((ansagen.meta()[name]["label"], ansagen.meta()[name]["user"]), ("Neu", "anna"))
        ansagen.delete(name)
        self.assertEqual((anlage.available(), ansagen.meta()), (set(), {}))

    def test_used_ones_stay(self):
        name = ansagen.add("spot", "Spot", "", "anna", self.good, convert)
        config = copy.deepcopy(FULL)
        config["spots"].append(name.removeprefix("spot-"))
        self.assertEqual(anlage.check(config), [])
        anlage.write(anlage.path("entwurf.json"), anlage.dump(anlage.entry(config, "", "")))
        with self.assertRaises(ValueError):
            ansagen.delete(name)
        for other in ("beep", "../x", None):
            with self.assertRaises(ValueError):
                ansagen.delete(other)

    def test_song_in_pieces(self):
        first = ansagen.add("musik-hold", "Lied, Teil 1", "", "anna", self.good, convert)
        self.assertEqual(first, "hold-1001")
        self.assertEqual(ansagen.add("musik-hold", "Lied, Teil 2", "", "anna", self.good, convert, 10), "hold-1002")
        self.assertEqual(ansagen.add("musik-hold", "Anderes, Teil 1", "", "anna", self.good, convert), "hold-1101")
        self.assertEqual(ansagen.add("musik-song", "Lied, Teil 1", "", "anna", self.good, convert), "song-1001")
        for song in (0, 12, "10", True):
            with self.assertRaises(ValueError):
                ansagen.add("musik-hold", "x", "", "anna", self.good, convert, song)
        config = copy.deepcopy(FULL)
        config["pieces"]["hold"] = [1001, 1002]
        self.assertEqual(anlage.check(config), [])
        anlage.write(anlage.path("entwurf.json"), anlage.dump(anlage.entry(config, "", "")))
        with self.assertRaises(ValueError):
            ansagen.delete("hold-1002")
        ansagen.delete("hold-1101")

    def test_bad_audio(self):
        for data in (b"", b"RIFF", ansagen.wav(SECOND, 8000), ansagen.wav(b"\0\0" * 100, 16000), ansagen.wav(SECOND * 121, 16000), self.good[:30]):
            with self.assertRaises(Exception):
                ansagen.add("ansage", "x", "", "anna", data, convert)
        self.assertEqual(anlage.available(), set())

    def test_failed_conversion_leaves_nothing(self):
        def broken(command):
            if not command.endswith("ulaw"):
                convert(command)
        with self.assertRaises(OSError):
            ansagen.add("ansage", "x", "", "anna", self.good, broken)
        self.assertEqual([n for n in os.listdir(anlage.SOUNDS) if n != "kerberos"], [])
        self.assertEqual(ansagen.meta(), {})

    def test_own_notice_allows_recording(self):
        config = copy.deepcopy(FULL)
        hotline = next(f for f in config["flows"] if f["id"] == "hotline")
        hotline["steps"][1]["sounds"] = ["hinweis-0123abcd"]
        self.assertEqual(anlage.check(config), [])
        hotline["steps"][1]["sounds"] = ["eigene-0123abcd"]
        self.assertTrue(anlage.check(config))


if __name__ == "__main__":
    unittest.main()
