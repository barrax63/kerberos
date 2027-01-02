# SPDX-License-Identifier: AGPL-3.0-or-later
"""python3 -m unittest discover web - Probelauf, Prueffaelle und Hinweise"""
import copy
import random
import unittest

import anlage
import probelauf
import sprache

WHEN = {"list": "unbekannt", "line": "1", "at": "2027-08-02T10:00", "manual": [], "keys": "", "phones": "noanswer", "dice": 50, "flow": ""}  # ein Montag
SAY, MAIL, HANG, RING = {"type": "say", "sounds": ["hinweis-aaaaaaaa"]}, {"type": "voicemail", "seconds": 60}, {"type": "hangup"}, {"type": "ring", "phones": ["haustelefon"], "seconds": 20, "list": "", "busy": []}


def config(*steps, limit=0, end=(), **more):
    value = copy.deepcopy(anlage.DEFAULT)
    value["times"] = [{"id": "urlaub", "name": "Urlaub", "kind": "manual"}, {"id": "feiertag", "name": "Feiertag", "kind": "dates", "ranges": [["2027-12-24", "2027-12-26"]]},
                      {"id": "nacht", "name": "Nacht", "kind": "week", "days": [5], "from": "22:00", "to": "07:00"}]
    value["flows"].append({"id": "test", "name": "Test", "limit": limit, "end": list(end), "steps": list(steps)})
    value["routes"]["default"]["unbekannt"] = {"": "test"}
    return copy.deepcopy({**value, **more})


def switch(by, *ways, other=()):
    return {"type": "switch", "by": by, "ways": [{"when": when, "steps": list(steps)} for when, *steps in ways], "else": list(other)}


class Trial(unittest.TestCase):
    def setUp(self):
        self.addCleanup(sprache.use, "de")

    def kinds(self, value, **when):
        self.assertEqual(anlage.check(value), [])
        return [what for _, _, what, _ in probelauf.run(value, {**WHEN, **when})][1:-1]

    def test_phone(self):
        value = config({**RING, "busy": [SAY, MAIL]}, SAY)
        self.assertEqual(self.kinds(value, phones="answered"), ["ring", "talk"])
        self.assertEqual(self.kinds(value, phones="busy"), ["ring", "busy", "say", "voicemail"])
        self.assertEqual(self.kinds(value), ["ring", "noanswer", "say"])
        self.assertEqual(self.kinds(config(RING, SAY), phones="busy"), ["ring", "busy", "say"])  # ohne eigenen Weg geht es weiter

    def test_times(self):
        value = config(switch("time", ("urlaub", HANG), ("feiertag", SAY), ("nacht", MAIL), other=[RING]))
        value["flows"][-1]["steps"][0]["ways"][2]["steps"].insert(0, SAY)
        for more, last in (({}, "noanswer"), ({"manual": ["urlaub"]}, "hangup"), ({"manual": ["urlaub", "weg"], "at": "2027-12-25T10:00"}, "hangup"), ({"at": "2027-12-24T00:00"}, "say"), ({"at": "2027-12-26T23:59"}, "say"), ({"at": "2027-12-27T00:00"}, "noanswer"),
                           ({"at": "2027-08-06T21:59"}, "noanswer"), ({"at": "2027-08-06T22:00"}, "voicemail"), ({"at": "2027-08-07T06:59"}, "voicemail"), ({"at": "2027-08-07T07:00"}, "noanswer"), ({"at": "2027-08-06T06:00"}, "noanswer")):
            self.assertEqual(self.kinds(value, **more)[-1], last, more)

    def test_rules(self):
        value = config(HANG, lines=[{"id": n, "name": "", "user": f"telefon{n}", "password": "", "box": ""} for n in (1, 2)], fritzbox="192.168.178.1")
        value["routes"]["default"]["unbekannt"] = {"": "test", "urlaub": "abweisen"}
        value["routes"]["2"] = {**copy.deepcopy(value["routes"]["default"]), "unbekannt": {"": "direkt"}}
        first = lambda **when: probelauf.run(value, {**WHEN, **when})[0][3]
        self.assertEqual([first(), first(manual=["urlaub"]), first(line="2"), first(list="blacklist"), first(line="2", flow="test")], ["test", "abweisen", "direkt", "abweisen", "test"])

    def test_menu(self):
        menu = {"type": "menu", "sound": "menu", "seconds": 5, "tries": 2, "fallback": "", "keys": {"1": [HANG], "2": [{"type": "back"}]}, "none": [RING], "wrong": [SAY]}
        value = config(menu, limit=60, end=[SAY])
        self.assertEqual(self.kinds(value, keys="1"), ["say", "key", "hangup"])
        self.assertEqual(self.kinds(value), ["say", "say", "nokey", "ring", "noanswer"])
        self.assertEqual(self.kinds(value, keys="91"), ["say", "wrong", "say", "say", "key", "hangup"])
        self.assertEqual(self.kinds(value, keys="21"), ["say", "key", "back", "say", "key", "hangup"])
        value["flows"][-1]["steps"][0].update(none=[{"type": "back"}])  # ohne Ende, bis die Hoechstdauer greift
        self.assertEqual(self.kinds(value)[-2:], ["limit", "say"])
        value["flows"][-1]["steps"][0].update(none=[], fallback="1")
        self.assertEqual(self.kinds(value), ["say", "say", "nokey", "hangup"])

    def test_endless_jump_and_chance(self):
        value = config({"type": "repeat", "times": 0, "steps": [{"type": "pause", "seconds": 1}]}, limit=60, end=[{"type": "flow", "flow": "direkt"}])
        self.assertEqual(self.kinds(value), ["repeat", "pause", "limit", "flow", "ring", "noanswer"])
        value = config(switch("random", (30, SAY), (20, HANG)), RING)
        self.assertEqual([self.kinds(value, dice=n)[1] for n in (1, 30, 31, 50, 51, 100)], ["say", "say", "hangup", "hangup", "ring", "ring"])

    def test_keys_match_the_editor(self):
        value = config(switch("time", ("urlaub", SAY), other=[{"type": "repeat", "times": 2, "steps": [SAY]}]), {**RING, "busy": [HANG]})
        keys = lambda **when: [key for _, key, _, _ in probelauf.run(value, {**WHEN, **when})][1:-1]
        self.assertEqual(keys(manual=["urlaub"]), ["b.0", "b.0.v0.0", "b.1", "b.1"])
        self.assertEqual(keys(phones="busy"), ["b.0", "b.0.e.0", "b.0.e.0.s.0", "b.1", "b.1", "b.1.b.0"])

    def test_told(self):
        value = config(switch("random", (30, SAY)), RING, SAY, MAIL)
        for language in ("de", "en"):
            sprache.use(language)
            trace = probelauf.run(value, {**WHEN, "dice": 1})
            self.assertEqual([x["text"] for x in probelauf.told(value, trace, str)][1:3], [["Weiche: 30 Prozent", "Ansage: hinweis-aaaaaaaa"], ["Switch: 30 percent", "Announcement: hinweis-aaaaaaaa"]][language == "en"])
        self.assertEqual(probelauf.told_outcome(value, probelauf.outcome(trace)), "Voicemail, Haustelefon rings")


class Cases(unittest.TestCase):
    def setUp(self):
        self.value = config(switch("time", ("urlaub", SAY, MAIL, HANG)), RING, SAY, MAIL)
        when = {**WHEN, "manual": ["urlaub"]}
        self.value["cases"] = [{"id": "zu", "name": "Im Urlaub klingelt nichts", "when": when, "expect": probelauf.outcome(probelauf.run(self.value, when))}]

    def test_fine_then_broken(self):
        self.assertEqual(anlage.check(self.value), [])
        self.assertEqual(probelauf.hints(self.value), [])
        self.value["flows"][-1]["steps"][0]["ways"][0]["steps"].pop()  # ohne "Auflegen" geht es nach der Voicemail weiter
        found = probelauf.hints(self.value)
        self.assertEqual(anlage.check(self.value), [])
        self.assertIn("Test: Nach der Voicemail klingelt noch ein Telefon", found[0])
        self.assertEqual(found[1], "Prüffall „Im Urlaub klingelt nichts“: Erwartet: Voicemail, nichts klingelt. Jetzt: Voicemail, es klingelt Haustelefon.")

    def test_things_that_are_gone(self):
        self.value["cases"][0]["when"]["flow"] = "weg"
        self.assertEqual((probelauf.cases(self.value)[0]["fine"], probelauf.cases(self.value)[0]["got"]), (False, None))
        self.value["cases"][0]["when"].update(flow="", line="5", manual=["weg"])
        self.value["cases"][0]["expect"]["rings"] = ["weg"]
        self.assertEqual(anlage.check(self.value), [])
        self.assertFalse(probelauf.cases(self.value)[0]["fine"])

    def test_wrong(self):
        case = self.value["cases"][0]
        for bad in (None, {}, [None], [case, case], [{**case, "id": "A"}], [{**case, "name": ""}], [{**case, "expect": {}}], [{**case, "expect": {**case["expect"], "ends": "x"}}], [{**case, "expect": {**case["expect"], "ends": []}}],
                    *([{**case, "when": {**case["when"], key: value}}] for key, value in (("at", "2027-02-30T10:00"), ("at", "gestern"), ("at", None), ("keys", "1a"), ("keys", 1), ("dice", 0), ("dice", True), ("manual", "x"), ("manual", ["X"]), ("phones", []), ("list", []), ("line", 1), ("flow", None), ("flow", "X")))):
            self.assertNotEqual(anlage.check({**self.value, "cases": bad}), [], bad)


class Hints(unittest.TestCase):
    def hinted(self, *steps, **more):
        value = config(*steps, **more)
        self.assertEqual(anlage.check(value), [])
        return len(anlage.hints(value))

    def test_ring_after_voicemail(self):
        jump = {"type": "flow", "flow": "direkt"}
        for count, steps in ((0, [SAY, MAIL]), (0, [RING, SAY, MAIL]), (0, [SAY, MAIL, SAY, HANG]), (1, [SAY, MAIL, RING]), (1, [SAY, MAIL, jump]), (0, [jump]),
                             (1, [switch("time", ("urlaub", SAY, MAIL)), RING]), (0, [switch("time", ("urlaub", SAY, MAIL, HANG)), RING]), (1, [switch("time", ("urlaub", SAY, MAIL), other=[HANG]), RING]),
                             (0, [{**RING, "busy": [SAY, MAIL]}]), (1, [{**RING, "busy": [SAY, MAIL, RING]}]), (1, [SAY, MAIL, {"type": "repeat", "times": 2, "steps": [RING]}]),
                             (1, [{"type": "menu", "sound": "menu", "seconds": 5, "tries": 2, "fallback": "1", "keys": {"1": [SAY, MAIL, RING]}, "none": [], "wrong": []}])):
            self.assertEqual(self.hinted(*steps), count, steps)

    def test_conversation_by_mail(self):
        record = lambda mail: {"type": "record", "mail": mail}
        for count, steps in ((1, [SAY, record(True), RING]), (0, [SAY, record(False), RING]), (0, [RING, SAY, record(True)]), (0, [SAY, record(True), HANG]), (1, [SAY, record(True), {"type": "flow", "flow": "direkt"}]),
                             (1, [SAY, record(True), MAIL, RING])):  # die Aufnahme endet an der Voicemail, es bleibt der andere Hinweis
            self.assertEqual(self.hinted(*steps), count, steps)
        self.assertEqual(anlage.hints(config(SAY, record(True), RING)), ["Test: Nach „Aufzeichnen“ klingelt ein Telefon. Auch das Gespräch wird dann per E-Mail verschickt."])

    def test_end_of_maximum_length(self):
        self.assertEqual(self.hinted(SAY, limit=60, end=[SAY, MAIL, RING]), 1)

    def test_random_configurations_agree_and_end(self):
        """Der Hinweis deckt jeden Weg ab, auf dem der Probelauf nach der Voicemail noch klingeln laesst."""
        dice = random.Random(7)

        def some(depth):
            out = []
            for _ in range(dice.randint(1, 3)):
                kind = dice.choice(["say", "mail", "ring", "hang", "switch", "busy"] if depth < 3 else ["say", "mail", "ring"])
                out += {"say": [SAY], "mail": [SAY, MAIL], "ring": [RING], "hang": [HANG]}.get(kind) or [switch("random", (50, *some(depth + 1)), other=some(depth + 1)) if kind == "switch" else {**RING, "busy": some(depth + 1)}]
            return out

        hit = 0
        for _ in range(3000):
            value = config(*some(0))
            if anlage.check(value):
                continue
            late = False
            for n, phones in ((n, p) for n in (1, 100) for p in ("noanswer", "busy")):
                kinds = [what for _, _, what, _ in probelauf.run(value, {**WHEN, "dice": n, "phones": phones})]
                self.assertEqual(kinds[-1], "end")
                late |= "voicemail" in kinds and "ring" in kinds[kinds.index("voicemail"):]
            hit += late
            if late:
                self.assertTrue(anlage.hints(value), value["flows"][-1])
        self.assertGreater(hit, 100)


if __name__ == "__main__":
    unittest.main()
