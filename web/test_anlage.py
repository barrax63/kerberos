# SPDX-License-Identifier: AGPL-3.0-or-later
"""python3 -m unittest discover web"""
import atexit
import copy
import json
import os
import random
import re
import shutil
import tempfile
import unittest
from unittest import mock
import unittest.mock

import anlage
from test_vorlage import FULL, OLD, sounds

REPO = tempfile.mkdtemp()
atexit.register(shutil.rmtree, REPO)
sounds(REPO)


class Check(unittest.TestCase):
    def setUp(self):
        anlage.SOUNDS = REPO
        self.config = copy.deepcopy(FULL)

    def flow(self, name):
        return next(f for f in self.config["flows"] if f["id"] == name)

    def bad(self, part):
        found = anlage.problems(self.config)
        self.assertTrue(any(part in text for text in found), found)

    def test_default_is_fine(self):
        self.assertEqual(anlage.problems(self.config), [])

    def test_numbers_that_cost_money(self):
        for number in ("**701", "**7", "0171123456", "**610&PJSIP/0190", "**0123", "+49441", "**610\n", "610", "**６10"):
            self.config["phones"][0]["number"] = number
            self.bad("interne Nummern")

    def test_no_dialplan_through_ids_and_sounds(self):
        for value in ("x)\n same => n,System(id)", "a,b", "../busy", "a&b", "${X}", "Busy", ""):
            self.config = copy.deepcopy(FULL)
            self.flow("direkt")["steps"][1]["sounds"] = [value]
            self.bad("Ansage ungültig")
            self.config = copy.deepcopy(FULL)
            self.config["lists"][0]["items"][0] = [value]
            self.bad("Titel ungültig")
            self.config = copy.deepcopy(FULL)
            self.config["lists"][0]["id"] = value
            self.bad("Name ungültig")
            self.config = copy.deepcopy(FULL)
            self.flow("direkt")["id"] = value
            self.bad("Ablauf")

    def test_names_never_reach_the_dialplan(self):
        for entry in (*self.config["phones"], *self.config["flows"], *self.config["lists"]):
            entry["name"] = "Zeile]; System(x)"
        self.assertEqual(anlage.problems(self.config), [])
        self.assertNotIn("System", anlage.render_dialplan(self.config, 1) + anlage.render_music(self.config, {}))

    def test_recording_needs_notice(self):
        self.flow("hotline")["steps"][1]["sounds"] = ["welcome"]
        self.bad("Hinweis")

    def test_recording_in_one_branch_needs_notice_there(self):
        steps = self.flow("hotline")["steps"]
        steps[1]["sounds"] = ["welcome"]
        del steps[3]
        keys = steps[3]["keys"]
        keys["1"].insert(0, {"type": "say", "sounds": ["record-warning"]})
        keys["2"].insert(0, {"type": "record", "mail": False})
        self.bad("Hinweis")

    def test_endless_needs_limit_and_sound(self):
        self.flow("hotline")["limit"] = 0
        self.bad("nur mit einer Höchstdauer")
        self.flow("hotline")["limit"] = 600
        self.flow("hotline")["steps"][4]["keys"]["2"] = [{"type": "repeat", "times": 0, "steps": [{"type": "say", "sounds": ["busy"]}]}]
        self.bad("braucht eine Wiedergabeliste")

    def test_limit_does_not_end_conversation(self):
        self.flow("warteschleife")["limit"] = 300
        self.assertEqual(anlage.problems(self.config), [])
        text = anlage.render_dialplan(self.config, 1).split("[ablauf-warteschleife]")[1].split("\n[")[0]
        self.assertLess(text.index("TIMEOUT(absolute)=0"), text.index("Dial("))
        self.assertLess(text.index("Dial("), text.index("TIMEOUT(absolute)=${IF"))

    def test_back_to_menu(self):
        hotline = self.flow("hotline")
        keys = hotline["steps"][4]["keys"]
        keys["3"] = [{"type": "say", "sounds": ["busy"]}, {"type": "back"}]
        self.assertEqual(anlage.problems(self.config), [])
        self.assertIn("Playback(busy)\n same => n,Goto(menue-hotline-", anlage.render_dialplan(self.config, 1))
        keys["3"].reverse()
        self.bad("nur am Ende einer Taste")
        keys["3"] = [{"type": "repeat", "times": 2, "steps": [{"type": "back"}]}]
        self.bad("nur am Ende einer Taste")
        keys["3"] = [{"type": "back"}]
        keys["2"] = [{"type": "say", "sounds": ["busy"]}]
        hotline["limit"] = 0
        self.bad("sonst endet der Anruf nie")

    def test_music_after_free_ringing_answers_first(self):
        self.flow("direkt")["steps"].append({"type": "ring", "phones": ["haustelefon"], "seconds": 30, "list": "warteschleife", "busy": []})
        text = anlage.render_dialplan(self.config, 1).split("[ablauf-direkt]")[1].split("\n[")[0]
        self.assertLess(text.index("Dial("), text.index("Answer()"))

    def test_menu_comes_last(self):
        self.flow("hotline")["steps"].append({"type": "say", "sounds": ["busy"]})
        self.bad("Menü muss am Ende")

    def test_missing_files(self):
        self.flow("direkt")["steps"][1]["sounds"] = ["gibts-nicht"]
        self.bad("gibts-nicht")
        self.config = copy.deepcopy(FULL)
        self.config["lists"][0]["items"] = [["hold-1"], ["hold-99"]]
        self.bad("hold-99")
        self.config["lists"][0]["items"] = []
        self.bad("Die Liste ist leer")

    def test_rubbish_never_raises(self):
        def parts(value, trail=()):
            yield trail
            for key in value if isinstance(value, dict) else range(len(value)) if isinstance(value, list) else ():
                yield from parts(value[key], (*trail, key))
        for trail in parts(FULL):
            for rubbish in (None, True, -1, 1.5, float("nan"), "x\n", [], {}, [[]], {"type": []}, {"type": "say"}, 10 ** 30):
                config = copy.deepcopy(FULL)
                if trail:
                    target = config
                    for key in trail[:-1]:
                        target = target[key]
                    target[trail[-1]] = rubbish
                else:
                    config = rubbish
                if not anlage.check(config):  # was durchgeht, muss sich auch uebersetzen lassen
                    anlage.describe(config)
                    text = anlage.render_dialplan(config, 1) + anlage.render_music(config, {})
                    self.assertNotIn("nan", text.lower().replace("unbekannt", ""))

    def test_deep_nesting(self):
        steps = [{"type": "pause", "seconds": 1}]
        for _ in range(5000):
            steps = [{"type": "repeat", "times": 2, "steps": steps}]
        self.flow("direkt")["steps"] = steps
        self.assertTrue(anlage.check(self.config))


class Lines(unittest.TestCase):
    def setUp(self):
        anlage.SOUNDS = REPO
        self.config = {**copy.deepcopy(FULL), "fritzbox": "192.168.178.1", "lines": [
            {"id": 1, "name": "Privat", "user": "asterisk", "password": "0000000a", "box": ""},
            {"id": 3, "name": "", "user": "buero.2", "password": "0000000b", "box": ""}]}
        self.known = {"0000000a": "geheim;eins", "0000000b": "zwei"}

    def test_fine(self):
        self.assertEqual(anlage.problems(self.config, self.known), [])
        text = anlage.render_sip(self.config, self.known)
        self.assertIn("password = geheim\\;eins\n", text)
        self.assertIn("contact_user = leitung3", text)
        self.assertIn("auth = fritzbox_auth,fritzbox3_auth", text)
        self.assertNotIn("geheim", anlage.render_dialplan(self.config, 1) + json.dumps(anlage.describe(self.config)) + json.dumps(self.config))

    def test_only_home_network(self):
        for address in ("8.8.8.8", "evil.example", "127.0.0.1", "0.0.0.0", "192.168.178.1:5070", "192.168.1.1;x", "192.168.178.1\n", "169.254.1.1", "::1", "010.0.0.1"):
            self.config["fritzbox"] = address
            self.assertTrue(anlage.problems(self.config, self.known), address)

    def test_users(self):
        for user in ("a", "x y", "x\n[y]", "x;y", "leitung2", "${X}", "_X.", "buero.2", "", "a@b"):
            self.config["lines"][0]["user"] = user
            self.assertTrue(anlage.problems(self.config, self.known), user)

    def test_password_missing(self):
        self.assertTrue(any("Kennwort fehlt" in p for p in anlage.problems(self.config, {"0000000a": "x"})))

    def test_passwords(self):
        for value in ("", " x", "x\ny", "a\\b", "x" * 129, None, 5):
            self.assertFalse(anlage.password_ok(value), value)


class Rules(unittest.TestCase):
    def setUp(self):
        anlage.SOUNDS = REPO
        lines = [{"id": n, "name": "", "user": f"telefon{n}", "password": "", "box": ""} for n in (1, 2)]
        self.config = {**copy.deepcopy(FULL), "fritzbox": "192.168.178.1", "lines": lines,
                       "times": [{"id": "nacht", "name": "Nacht", "kind": "week", "days": [1, 2, 3, 4, 5, 6, 7], "from": "22:00", "to": "07:00"}]}
        self.config["routes"]["default"]["unbekannt"]["nacht"] = "voicemail"
        self.config["routes"]["2"] = {key: {"": "direkt"} for key in anlage.ROUTES}

    def test_windows_match_every_minute_of_the_week(self):
        def inside(window, day, text):
            clock, days = window.split(",")
            return anlage.DAYS[day - 1] in days.split("&") and clock[:5] <= text <= clock[6:]
        for start, end in (("22:00", "07:00"), ("08:30", "17:00"), ("18:00", "00:00"), ("00:00", "00:00"), ("23:59", "00:01"), ("12:00", "12:00")):
            for days in ([5], [7], [1, 2, 3, 4, 5], [1, 2, 3, 4, 5, 6, 7]):
                found = anlage.windows({"days": days, "from": start, "to": end})
                wanted = set()
                for day in days:
                    first = (day - 1) * 1440 + int(start[:2]) * 60 + int(start[3:])
                    length = (int(end[:2]) * 60 + int(end[3:]) - int(start[:2]) * 60 - int(start[3:])) % 1440 or 1440
                    wanted |= {(first + i) % 10080 for i in range(length)}
                for minute in range(10080):
                    day, rest = divmod(minute, 1440)
                    hits = any(inside(w, day + 1, "{:02d}:{:02d}".format(*divmod(rest, 60))) for w in found)
                    self.assertEqual(hits, minute in wanted, (start, end, days, minute))

    def test_wrong_rules(self):
        for change in (lambda c: c["routes"].pop("default"), lambda c: c["routes"].update({"4": c["routes"]["2"]}),
                       lambda c: c["routes"]["2"]["whitelist"].pop(""), lambda c: c["routes"]["2"]["whitelist"].update(tag="direkt"),
                       lambda c: c["routes"]["2"]["whitelist"].update({"": "weg"}), lambda c: c["times"][0].update(days=[]),
                       lambda c: c["times"][0].update({"from": "24:00"}), lambda c: c["times"][0].update(to="7:00,mon,*,*?x"),
                       lambda c: c["times"].append(c["times"][0])):
            config = copy.deepcopy(self.config)
            change(config)
            self.assertTrue(anlage.problems(config))
        self.assertEqual(anlage.problems(self.config), [])

    def test_voicemail_needs_announcement_and_beep(self):
        flow = next(f for f in self.config["flows"] if f["id"] == "voicemail")
        self.assertIn("&beep)", anlage.render_dialplan(self.config, 1))
        flow["steps"].insert(2, {"type": "pause", "seconds": 1})
        self.assertIn("Playback(beep)", anlage.render_dialplan(self.config, 1))
        flow["steps"][1]["sounds"] = ["welcome"]
        self.assertTrue(any("Hinweis auf die Aufzeichnung" in p for p in anlage.problems(self.config)))
        self.assertEqual(anlage.check(self.config), [])  # eine laufende Version bleibt gueltig
        del flow["steps"][1]
        self.assertTrue(any("muss eine Ansage" in p for p in anlage.problems(self.config)))


    def test_voicemail_notice_counts_only_after_the_last_ring(self):
        say = lambda name: {"type": "say", "sounds": [name]}
        ring, mail = {"type": "ring", "phones": ["haustelefon"], "seconds": 30, "list": "warteschleife", "busy": []}, {"type": "voicemail", "seconds": 60}
        notice, plain = say("record-warning"), say("busy")
        menu = lambda *branch: {"type": "menu", "sound": "menu-select", "none": [], "wrong": [], "seconds": 5, "tries": 3, "fallback": "1", "keys": {"1": [plain], "2": list(branch)}}
        for steps, fine in (([notice, mail], True), ([notice, plain, mail], True), ([plain, mail], False), ([notice, ring, mail], False), ([notice, ring, plain, mail], False),
                            ([plain, ring, notice, mail], True), ([notice, menu(mail)], True), ([notice, menu(ring, plain, mail)], False), ([plain, menu(notice, mail)], True),
                            ([notice, {"type": "repeat", "times": 2, "steps": [ring]}, plain, mail], False), ([plain, {"type": "repeat", "times": 2, "steps": [notice]}, mail], True)):
            self.config["flows"][1]["steps"] = steps
            self.assertEqual(anlage.problems(self.config) == [], fine, steps)


class Render(unittest.TestCase):
    def test_every_goto_has_a_target(self):
        text = anlage.render_dialplan(FULL, 1)
        contexts = re.findall(r"(?m)^\[([\w-]+)\]$", text)
        self.assertEqual(len(contexts), len(set(contexts)))
        for name in re.findall(r"Goto\(([\w-]+),s,1\)", text):
            self.assertIn(name, contexts)

    def test_consecutive_says_become_one(self):
        config = copy.deepcopy(FULL)
        config["flows"][0]["steps"].append({"type": "say", "sounds": ["redirect"]})
        self.assertIn("Playback(busy&redirect)", anlage.render_dialplan(config, 1))

    def test_mixes_are_stable_and_complete(self):
        found = anlage.mixes(FULL)
        self.assertEqual((found, len(found)), (anlage.mixes(copy.deepcopy(FULL)), anlage.MIXES))  # nur was beim Klingeln laeuft
        for entries in found.values():
            self.assertEqual(entries[0], "hold-1")
            self.assertEqual(set(entries), {s for s in anlage.list_sounds(FULL["lists"][0])})
            self.assertTrue(all(a.startswith("hold") != b.startswith("hold") for a, b in zip(entries, entries[1:])))

    def test_mix_follows_the_rules(self):
        entry = {"order": "list", "first": False, "items": [["a"], ["b", "c"], ["d"]], "inserts": [{"every": 2, "order": "once", "items": [["x"]]}, {"every": 1, "order": "list", "items": [["1"], ["2"]]}]}
        self.assertEqual(anlage.mix(entry, random.Random(1)), ["a", "1", "b", "c", "x", "2", "d", "1"])

    def test_songs_stay_in_one_piece(self):
        items = [["hold-1001"], ["hold-1002"], ["hold-1003"], ["spot-x"], ["hold-1101"], ["hold-1102"], ["a", "b"]]
        self.assertEqual(anlage.songs_of(items), [[0, 1, 2], [3], [4, 5], [6]])
        entry = {"order": "songs", "first": False, "items": items, "inserts": []}
        starts = set()
        for seed in range(30):
            text = " ".join(anlage.mix(entry, random.Random(seed))) + " "
            self.assertIn("hold-1001 hold-1002 hold-1003 ", text)
            self.assertIn("hold-1101 hold-1102 ", text)
            self.assertEqual(len(text.split()), 8)
            starts.add(text.split()[0])
        self.assertEqual(len(starts), 4)
        config = copy.deepcopy(FULL)
        config["lists"][1].update(order="songs", items=items[:6])
        text = anlage.render_dialplan(config, 1)
        self.assertIn("L2G=1&2&3\nL2G_1=1&2&3\nL2G_2=4\nL2G_3=5&6\n", text)
        config["lists"][1]["inserts"][0]["order"] = "songs"
        self.assertTrue(anlage.check(config))

    def test_following_callers_start_with_different_songs(self):
        items = [[f"hold-{song * 100 + part}"] for song, parts in ((10, 11), (11, 5), (12, 5), (13, 7)) for part in range(1, parts + 1)]
        spots = [[f"spot-{n}"] for n in range(5)]
        for order, many in (("songs", 4), ("shuffle", 28)):
            config = copy.deepcopy(FULL)
            config["lists"][0].update(order=order, first=False, items=items, inserts=[{"every": 1, "order": "shuffle", "items": spots}])
            found = [v for k, v in anlage.mixes(config).items() if k.startswith(anlage.class_name(config["lists"][0]))]
            self.assertEqual(len(found) % many, 0)
            first = [anlage.song_of([m[0]]) if order == "songs" else m[0] for m in found]
            for n in range(len(first)):  # auch ueber das Ende hinweg
                self.assertEqual(len({first[(n + k) % len(first)] for k in range(many)}), many)
            self.assertTrue(all(set(m) == {x for item in items + spots for x in item} for m in found))
            self.assertIn(f"%{len(found)}+1", anlage.render_dialplan(config, 1))

    def test_spots_finish_music_does_not(self):
        lengths = {"hold-1001": 30, "spot-a": 20, "hold-1002": 30, "hinweis-x": 10}
        with mock.patch.object(anlage, "length", lambda name: lengths.get(name, 0)):
            titles = list(lengths)  # Musik bis 30, Spot bis 50, Musik bis 80, Ansage bis 90, dann von vorn
            for seconds, end in ((20, 20), (30, 30), (31, 50), (50, 50), (60, 60), (85, 90), (100, 100), (125, 140)):
                self.assertEqual(anlage.ring_time(titles, seconds), end)
            self.assertEqual(anlage.ring_time(["hold-1001", "fehlt"], 31), 31)

    def test_limit_pauses_while_ringing_and_on_voicemail(self):
        config = copy.deepcopy(FULL)
        config["flows"][0].update(limit=60, end=[], steps=[{"type": "say", "sounds": ["record-warning"]}, {"type": "ring", "phones": ["haustelefon"], "seconds": 20, "list": "", "busy": []},
                                                          {"type": "say", "sounds": ["record-warning"]}, {"type": "voicemail", "seconds": 120}])
        text = anlage.render_dialplan(config, 1).split(f"[ablauf-{config['flows'][0]['id']}]")[1].split("\n[")[0]
        for app in ("Dial(", "Gosub(nachricht"):
            before, after = text.split(app)
            self.assertGreater(before.rindex("Set(TIMEOUT(absolute)=0)"), before.rfind("${FRIST}-"))
            self.assertIn("${FRIST}-${EPOCH}", after)
        self.assertIn('"${DIALSTATUS}"="NOANSWER"', text)  # auch mit Freizeichen bis zum Ende der Wartezeit

    def test_old_mixes_stay_for_old_calls(self):
        old = {"warte-0123abcd-1": ["hold-7", "spot-alt"], "warte-0123abcd-2": ["boese\n"]}
        text = anlage.render_music(FULL, old)
        self.assertIn("[warte-0123abcd-1]\nmode=playlist\nentry=" + anlage.SOUNDS + "/hold-7\n", text)
        self.assertNotIn("boese", text)
        many = {f"warte-{n:08x}-1": ["hold-7"] for n in range(2000)}
        self.assertEqual(anlage.render_music(FULL, many).count("mode=playlist"), anlage.MAX_CLASSES)

    def test_ring_several_and_busy_branch(self):
        config = copy.deepcopy(FULL)
        config["phones"].append({"id": "kueche", "name": "Küche", "number": "**611", "box": ""})
        ring = config["flows"][0]["steps"][0]
        ring["phones"], ring["busy"] = ["haustelefon", "kueche"], [{"type": "say", "sounds": ["busy"]}]
        self.assertEqual(anlage.problems(config), [])
        text = anlage.render_dialplan(config, 1)
        self.assertIn("Dial(PJSIP/**610@fritzbox_endpoint&PJSIP/**611@fritzbox_endpoint,$[${ENDE}-", text)
        self.assertIn('="BUSY"]?zweig-direkt-', text)
        self.assertIn("\n[zweig-direkt-", text)
        ring["phones"] = []
        self.assertTrue(any("mindestens ein Haustelefon" in p for p in anlage.problems(config)))

    def test_end_of_maximum_length(self):
        config = copy.deepcopy(FULL)
        hotline = next(f for f in config["flows"] if f["id"] == "hotline")
        text = anlage.render_dialplan(config, 1)
        self.assertIn("Set(ENDZIEL=ende-hotline)", text)
        for bad in ({"type": "play", "list": "lied", "amount": "endless", "count": 1}, {"type": "record", "mail": False}, {"type": "back"}):  # endlos, schon aufgezeichnet, kein Menue
            hotline["end"] = [{"type": "say", "sounds": ["record-warning"]}, bad]
            self.assertTrue(anlage.problems(config), bad)
        hotline["end"] = [{"type": "ring", "phones": ["haustelefon"], "seconds": 20, "list": "", "busy": []}]
        self.assertEqual(anlage.problems(config), [])
        end = anlage.render_dialplan(config, 1).split("\n[ende-hotline]")[1].split("\n[")[0]
        self.assertNotIn("TIMEOUT", end)  # sonst endete der Anruf beim Klingeln sofort

    def test_back_to_menu_from_busy_branch(self):
        config = copy.deepcopy(FULL)
        menu = next(f for f in config["flows"] if f["id"] == "hotline")["steps"][4]
        menu["keys"]["3"] = [{"type": "ring", "phones": ["haustelefon"], "seconds": 20, "list": "", "busy": [{"type": "back"}]}]
        self.assertEqual(anlage.problems(config), [])
        branch = re.search(r"\[zweig-hotline-\d+\].*?Hangup", anlage.render_dialplan(config, 1), re.S)[0]
        self.assertRegex(branch, r"Goto\(menue-hotline-\d+,s,1\)")


class Ways(unittest.TestCase):
    say = staticmethod(lambda name="busy": {"type": "say", "sounds": [name]})
    mail = {"type": "voicemail", "seconds": 60}

    def setUp(self):
        anlage.SOUNDS = REPO
        self.config = {**copy.deepcopy(FULL), "fritzbox": "192.168.178.1", "lines": [{"id": 1, "name": "", "user": "telefon1", "password": "", "box": ""}],
                       "times": [{"id": "nacht", "name": "Nacht", "kind": "week", "days": [1, 2, 3, 4, 5, 6, 7], "from": "22:00", "to": "07:00"}]}

    def flow(self, name="direkt"):
        return next(f for f in self.config["flows"] if f["id"] == name)

    def fork(self, by, *ways, rest=()):
        return {"type": "switch", "by": by, "ways": [{"when": w, "steps": s} for w, s in ways], "else": list(rest)}

    def test_switch_is_translated(self):
        self.flow()["steps"] = [self.fork("time", ("nacht", [self.say("welcome")])), self.fork("list", ("whitelist", []), ("blacklist", [{"type": "hangup"}])),
                                self.fork("line", ("1", [self.say()])), self.fork("random", (30, [self.say()]), (50, []), rest=[self.say("redirect")]), self.say()]
        self.assertEqual(anlage.problems(self.config), [])
        text = anlage.render_dialplan(self.config, 1).split("[ablauf-direkt]")[1].split("\n[")[0]
        for part in ("GotoIfTime(22:00-23:59,", "GotoIfTime(00:00-06:59,", '"${PFAD}"="blacklist"', '"${ANSCHLUSS}"="1"', "${ZUFALL}<=30]", "${ZUFALL}<=80]"):
            self.assertIn(part, text)
        for label in re.findall(r"\?(weg\w+)\)|Goto\((weg\w+)\)", text):
            self.assertIn(f" same => n({''.join(label)}),", text)
        anlage.describe(self.config)

    def test_bad_switches(self):
        for step in (self.fork("random", (60, []), (50, [])), self.fork("random", ("x", [])), self.fork("time", ("weg", [])), self.fork("list", ("blacklist", []), ("blacklist", [])),
                     self.fork("mond", (1, [])), self.fork("line", ("4", [])), self.fork("line")):
            self.flow()["steps"] = [step, self.say()]
            self.assertTrue(anlage.problems(self.config), step)

    def test_nothing_after_the_end(self):
        stop = {"type": "hangup"}
        for steps, fine in (([self.say(), stop], True), ([stop, self.say()], False), ([self.fork("random", (50, [stop]), rest=[stop]), self.say()], False),
                            ([self.fork("random", (50, [stop])), self.say()], True), ([{"type": "repeat", "times": 2, "steps": [self.say(), stop]}], False)):
            self.flow()["steps"] = steps
            self.assertEqual(anlage.problems(self.config) == [], fine, steps)

    def test_notice_on_every_way_to_the_voicemail(self):
        told, plain, stop = self.say("record-warning"), self.say(), {"type": "hangup"}
        for steps, fine in (([plain, self.fork("random", (50, [told])), self.mail], False), ([plain, self.fork("random", (50, [told]), rest=[told]), self.mail], True),
                            ([plain, self.fork("random", (50, [stop]), rest=[told]), self.mail], True), ([told, self.fork("random", (50, [self.mail])), plain], True)):
            self.flow()["steps"] = steps
            self.assertEqual(anlage.problems(self.config) == [], fine, steps)

    def test_jumps(self):
        self.flow("hotline")["steps"][4].update(fallback="", none=[{"type": "flow", "flow": "voicemail"}])
        self.assertEqual(anlage.problems(self.config), [])
        text = anlage.render_dialplan(self.config, 1)
        self.assertIn("exten => ohne,1,NoOp(KEINE TASTE)\n same => n,Goto(ablauf-voicemail,s,1)", text)
        target = text.split("[ablauf-voicemail]")[1].split("\n[")[0]
        self.assertLess(target.index("TIMEOUT(absolute)=0"), target.index("Playback"))  # die Hoechstdauer der Hotline gilt hier nicht
        self.flow("voicemail")["steps"] = [{"type": "flow", "flow": "warteschleife"}]
        self.flow("warteschleife")["steps"] = [{"type": "flow", "flow": "hotline"}]
        self.assertTrue(any("zu sich selbst" in p for p in anlage.problems(self.config)))
        self.flow("voicemail")["steps"] = [{"type": "flow", "flow": "weg"}]
        self.assertTrue(anlage.problems(self.config))

    def test_answers_only_when_something_is_heard(self):
        ring = {"type": "ring", "phones": ["haustelefon"], "seconds": 30, "list": "", "busy": []}
        self.flow()["steps"] = [self.fork("list", ("blacklist", [{"type": "hangup"}])), ring, self.say()]
        text = anlage.render_dialplan(self.config, 1).split("[ablauf-direkt]")[1].split("\n[")[0]
        self.assertEqual(text.count("Answer()"), 1)
        self.assertLess(text.index("Dial("), text.index("Answer()"))


class Store(unittest.TestCase):
    def test_older_versions_stay_valid_and_sound_the_same(self):
        line = {"id": 1, "name": "", "user": "asterisk", "password": "0000000a", "box": ""}
        old = {**copy.deepcopy(OLD), "schema": 4, "fritzbox": "192.168.178.1", "lines": [line], "positions": [3, 17]}
        del old["goodbye"]
        first = {k: v for k, v in old.items() if k not in ("fritzbox", "lines", "times")} | {
            "schema": 1, "pieces": [1, 2], "routes": {"whitelist": "direkt", "blacklist": "hotline", "unbekannt": "warteschleife"}}
        with tempfile.TemporaryDirectory() as folder, unittest.mock.patch("sys.stderr"):
            anlage.SOUNDS, anlage.FOLDER = REPO, os.path.join(folder, "kerberos")
            os.makedirs(anlage.path("versionen"))
            for name, config in (("aktiv.json", old), ("versionen/4.json", old), ("versionen/1.json", first)):
                anlage.write(anlage.path(name), json.dumps({"version": 4, "time": "", "user": "", "note": "", "config": config}))
            anlage.start()
            now = anlage.active()["config"]
            self.assertEqual(anlage.active()["version"], 4)
            hotline = next(f for f in now["flows"] if f["id"] == "hotline")
            self.assertEqual(hotline["end"], [{"type": "say", "sounds": ["busy"]}])
            self.assertEqual(hotline["steps"][4]["keys"]["1"][1:], [{"type": "play", "list": "hotline", "amount": "pieces", "count": 4}, {"type": "say", "sounds": ["busy"]}])
            self.assertEqual(hotline["steps"][4]["keys"]["2"], [{"type": "play", "list": "lied", "amount": "endless", "count": 1}])
            before = anlage.read("versionen", "1.json")["config"]
            self.assertEqual((before["lines"], before["lists"][0]["items"]), ([line], [["hold-1"], ["hold-2"]]))
            with open(anlage.path(anlage.DIALPLAN)) as f:
                text = f.read()
            self.assertIn("L2E1_2=position-start&position-17&position-ende\n", text)

    def test_new_installation_needs_no_sounds(self):
        with tempfile.TemporaryDirectory() as folder, unittest.mock.patch("sys.stderr"):
            anlage.SOUNDS, anlage.FOLDER = folder, os.path.join(folder, "kerberos")
            anlage.start()
            config = anlage.active()["config"]
            self.assertEqual((config, anlage.problems(config)), (anlage.DEFAULT, []))
            text = anlage.render_dialplan(config, 1) + anlage.render_music(config, {})
            self.assertNotIn("Playback(", text)
            anlage.describe(config)

    def test_start_recovers(self):
        with tempfile.TemporaryDirectory() as folder:
            anlage.SOUNDS, anlage.FOLDER = REPO, os.path.join(folder, "kerberos")
            anlage.start()
            self.assertEqual(anlage.active()["version"], 1)
            changed = copy.deepcopy(FULL)
            changed["phones"][0]["number"] = "**611"
            anlage.store(anlage.entry(changed, "x", "", version=2))
            with open(anlage.path("aktiv.json"), "w") as f:
                f.write("{kaputt")
            anlage.start()
            self.assertEqual(anlage.active()["version"], 2)
            with open(anlage.path(anlage.DIALPLAN)) as f:
                self.assertIn("**611", f.read())


if __name__ == "__main__":
    unittest.main()
