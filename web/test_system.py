# SPDX-License-Identifier: AGPL-3.0-or-later
"""python3 -m unittest discover web"""
import io
import json
import os
import tempfile
import time
import unittest
import zipfile
from unittest import mock

import agent
import anlage
import ansagen
import lists
import server
import sprache
import system


class System(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(sprache.use, "de")
        self.folder, self.sounds = os.path.join(folder.name, "k"), os.path.join(folder.name, "s")
        for name in ("k/versionen", "s", "r/stimme"):
            os.makedirs(os.path.join(folder.name, name))
        self.recordings = os.path.join(folder.name, "r")
        for module, name, value in ((system, "FOLDER", self.folder), (anlage, "FOLDER", self.folder), (anlage, "SOUNDS", self.sounds), (lists, "FILE", os.path.join(folder.name, "listen.conf")),
                                    (agent, "RECORDINGS", self.recordings), (agent, "CALLS", os.path.join(folder.name, "calls.csv")), (agent, "EVENTS", os.path.join(folder.name, "cel.csv")),
                                    (agent, "run", lambda command: "0 active channels\n")):
            patch = mock.patch.object(module, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def set(self, keep=90, country="49"):
        with open(os.path.join(self.folder, system.FILE), "w") as f:
            json.dump({"keep": keep, "country": country}, f)

    def test_defaults_and_broken_file(self):
        with mock.patch.dict(os.environ, TZ="Europe/Berlin"):
            self.assertEqual(system.settings(), {"keep": 90, "country": "49"})
            for text in ("", "[]", "{", '{"keep": true, "country": 49}', '{"keep": 1, "country": "999"}', '{"keep": [], "country": {}}'):
                with open(os.path.join(self.folder, system.FILE), "w") as f:
                    f.write(text)
                self.assertEqual(system.settings()["keep"], 90, text)
        os.unlink(os.path.join(self.folder, system.FILE))
        with mock.patch.dict(os.environ, TZ="Europe/Vienna"):
            self.assertEqual(system.settings()["country"], "43")
        for bad in (None, {}, {"keep": 90}, {"keep": "90", "country": "49"}, {"keep": 90, "country": 49}, {"keep": False, "country": "49"}, {"keep": 91, "country": "49"}):
            self.assertFalse(system.check(bad))

    def test_countries(self):
        for country, raw, full, shown in (("49", "0171 1234567", "+491711234567", "01711234567"), ("43", "0664 123456", "+43664123456", "0664123456"), ("39", "06 1234567", "+39061234567", "061234567"),
                                          ("45", "20 12 34 56", "+4520123456", "20123456"), ("36", "06 1 234 5678", "+3612345678", "0612345678"), ("43", "+49 171 1234567", "+491711234567", "+491711234567"),
                                          ("39", "0049 171 1234567", "+491711234567", "+491711234567"), ("423", "230 1234", "+4232301234", "2301234")):
            self.set(country=country)
            self.assertEqual(lists.normalize(raw), full)
            self.assertEqual(system.national(full), shown)
        self.set()
        self.assertIsNone(lists.normalize("1711234567"))

    def test_cleanup(self):
        now = time.time()
        old, new = int(now - 100 * 86400), int(now - 80 * 86400)
        for name, stamp in (("alt.wav16", old), ("neu.wav16", new), ("stimme/alt.wav16", old), ("alt.txt", old)):
            path = os.path.join(self.recordings, name)
            open(path, "w").close()
            os.utime(path, (stamp, stamp))
        calls = f"{old},unbekannt,,1,,,a\ntelefon,a,1\n{new},unbekannt,,1,,,b\ntelefon,b,1\n"
        for path, text in ((agent.CALLS, calls), (agent.EVENTS, f'"{old}.5","X"\n"{new}.5","Y"\n')):
            with open(path, "w") as f:
                f.write(text)
        self.set(keep=0)
        self.assertEqual(agent.cleanup(), 0)
        self.set(keep=90)
        with mock.patch.object(agent, "run", lambda command: "1 active channel\n"):
            self.assertEqual(agent.cleanup(), 1)  # die Protokolle warten, bis niemand mehr telefoniert
        self.assertEqual(agent.cleanup(), 2)
        self.assertEqual(agent.cleanup(), 0)
        self.assertEqual(sorted(os.listdir(self.recordings)), ["alt.txt", "neu.wav16", "stimme"])
        self.assertEqual(os.listdir(os.path.join(self.recordings, "stimme")), [])
        with open(agent.CALLS) as f:
            self.assertEqual(f.read(), f"{new},unbekannt,,1,,,b\ntelefon,b,1\n")
        with open(agent.EVENTS) as f:
            self.assertEqual(f.read(), f'"{new}.5","Y"\n')

    def test_publishing_notices_a_missing_module(self):
        text = "[ablauf-a]\nexten => s,1,Gosub(aufzeichnen,s,1)\n"
        answers = {"dialplan show": "[ Context 'ablauf-a' created by 'pbx_config' ]", "dialplan show globals": "   KERBEROS_VERSION=3\n"}
        for about, fine in (("  -= Info about application 'MixMonitor' =- \n", True), ("Your application(s) is (are) not registered\nCommand 'core show application MixMonitor' failed.\n", False), ("", False)):
            with mock.patch.object(agent, "run", lambda command: answers.get(command, about)):
                self.assertEqual(agent.loaded(text, 3), fine, about)

    def test_clear(self):
        for name in ("a.wav16", "b-nachricht.wav16", "c.WAV", "notiz.txt", "stimme/a.wav16"):
            open(os.path.join(self.recordings, name), "w").close()
        for path, text in ((agent.CALLS, "1000,unbekannt,,1,,,a\ntelefon,a,1\n2000,unbekannt,,1,,,b\n"), (agent.EVENTS, '"1000.5","X"\n')):
            with open(path, "w") as f:
                f.write(text)
        for busy in ("1 active channel\n", "10 active channels\n", ""):  # leer: Asterisk antwortet nicht
            with mock.patch.object(agent, "run", lambda command: busy):
                self.assertEqual([agent.clear({"clear": what}) for what in ("calls", "recordings")], [None, None])
        self.assertEqual(len(os.listdir(self.recordings)), 5)
        self.assertEqual(agent.clear({"clear": "recordings"}), 3)
        self.assertEqual(sorted(os.listdir(self.recordings)), ["notiz.txt", "stimme"])
        self.assertEqual(os.listdir(os.path.join(self.recordings, "stimme")), [])
        self.assertGreater(os.path.getsize(agent.CALLS), 0)
        self.assertEqual(agent.clear({"clear": "calls"}), 2)
        self.assertEqual([os.path.getsize(path) for path in (agent.CALLS, agent.EVENTS)], [0, 0])
        self.assertEqual([agent.clear({"clear": what}) for what in ("calls", "recordings")], [0, 0])
        for what in ("", "..", None, ["calls"]):
            with self.assertRaises(ValueError):
                agent.clear({"clear": what})

    def test_new_installation_speaks_the_language(self):
        anlage.start()
        sprache.use("en")
        anlage.translate_default()
        self.assertEqual([f["name"] for f in anlage.active()["config"]["flows"]], ["Straight through", "Decline"])
        changed = anlage.active()
        changed["config"]["flows"][0]["name"] = "Mein Ablauf"
        anlage.store(changed)
        anlage.translate_default()
        self.assertEqual(anlage.active()["config"]["flows"][0]["name"], "Mein Ablauf")

    def restore(self, name, byte, song=None):
        return ansagen.restore(name, "Lied, Teil 1", "", "anna", {codec: byte * 8000 for codec in ansagen.CODECS}, song)

    def test_restore_keeps_or_changes_names(self):
        self.assertEqual(self.restore("hinweis-0123abcd", b"a"), "hinweis-0123abcd")
        self.assertEqual(self.restore("hinweis-0123abcd", b"a"), "hinweis-0123abcd")  # schon da
        other = self.restore("hinweis-0123abcd", b"b")
        self.assertRegex(other, r"^hinweis-[0-9a-f]{8}$")
        self.assertNotEqual(other, "hinweis-0123abcd")
        self.assertEqual(self.restore("hold-1001", b"a"), "hold-1001")
        self.assertEqual(self.restore("hold-1001", b"b"), "hold-1101")
        self.assertEqual(self.restore("hold-1002", b"b", 11), "hold-1102")
        self.assertEqual(self.restore("welcome", b"a"), "welcome")
        for bad in ("beep", "../x", "", "A", None):
            with self.assertRaises(ValueError):
                self.restore(bad, b"a")
        with self.assertRaises(ValueError):
            ansagen.restore("eigene-1", "x", "", "anna", {"g722": b"a" * 8000, "alaw": b"a" * 80000, "ulaw": b"a" * 8000})

    def test_backup_is_a_valid_zip(self):
        anlage.start()
        self.restore("eigene-01234567", b"a")
        lists.save({"whitelist": {"+491711234567": "Anna"}, "blacklist": {}})
        out = io.BytesIO()
        server.write_backup(out)
        with zipfile.ZipFile(io.BytesIO(out.getvalue())) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(json.loads(z.read("kerberos.json")), anlage.active()["config"])
            self.assertEqual(json.loads(z.read("listen.json"))["whitelist"], {"+491711234567": "Anna"})
            self.assertEqual(json.loads(z.read("ansagen.json")), {"eigene-01234567": {"label": "Lied, Teil 1", "text": ""}})
            self.assertEqual(z.read("ansagen/eigene-01234567.alaw"), b"a" * 8000)

    def test_import_lists_adds_only(self):
        lists.save({"whitelist": {"+491711234567": "Anna"}, "blacklist": {}})
        saved = {}
        with mock.patch.object(server, "agent", lambda wait=0, save=None: saved.update(save)):
            server.import_lists({"whitelist": {"+491711234568": "Ben"}, "blacklist": {"+491711234567": "Fremd", "quatsch": "x"}})
            self.assertEqual(saved, {"whitelist": {"+491711234567": "Anna", "+491711234568": "Ben"}, "blacklist": {}})
            for bad in ({}, {"whitelist": [], "blacklist": {}}):
                with self.assertRaises(server.UserError):
                    server.import_lists(bad)
