# SPDX-License-Identifier: AGPL-3.0-or-later
"""python3 -m unittest discover web - Schalter und bestimmte Tage"""
import copy
import json
import os
import tempfile
import time
import unittest
from unittest import mock

import agent
import anlage
import server
import sprache
import system

URLAUB = {"id": "urlaub", "name": "Urlaub", "kind": "manual"}
FEIERTAGE = {"id": "feiertage", "name": "Feiertage", "kind": "dates", "ranges": [["2027-12-24", "2027-12-26"], ["2028-01-01", "2028-01-01"]]}
NACHT = {"id": "nacht", "name": "Nacht", "kind": "week", "days": [1, 2, 3, 4, 5, 6, 7], "from": "22:00", "to": "07:00"}


def config(*times):
    value = copy.deepcopy(anlage.DEFAULT)
    value["times"] = copy.deepcopy(list(times))
    return value


class Times(unittest.TestCase):
    def setUp(self):
        self.addCleanup(sprache.use, "de")

    def test_fine(self):
        self.assertEqual(anlage.check(config(URLAUB, FEIERTAGE, NACHT)), [])

    def test_wrong(self):
        for times in ([{**URLAUB, "days": [1]}], [{**URLAUB, "kind": "x"}], [{**URLAUB, "kind": []}], [None], [{**NACHT, "ranges": []}], [{k: v for k, v in NACHT.items() if k != "kind"}], [URLAUB, URLAUB],
                      *([{**FEIERTAGE, "ranges": r}] for r in (None, [], [["2027-12-24"]], [["2027-02-30", "2027-03-01"]], [["2027-12-26", "2027-12-24"]], [["2027-12-24", "2027-12-24]?x"]], [["20271224", "20271224"]],
                                                                [["2027-12-24\n", "2027-12-24"]], [[1, 2]], [["2027-12-24", "2027-12-24"]] * 41))):
            self.assertNotEqual(anlage.check(config(*times)), [], times)

    def test_older_configuration(self):
        old = config({k: v for k, v in NACHT.items() if k != "kind"})
        old["schema"] = 7
        self.assertEqual(anlage.upgrade(old), config(NACHT))
        for broken in (None, 5, [None], [[]]):
            self.assertNotEqual(anlage.check(anlage.upgrade({**old, "times": broken})), [])

    def test_described(self):
        found = next(b for b in anlage.describe(config(URLAUB, FEIERTAGE, NACHT)) if b["key"] == "times")["lines"]
        self.assertEqual([text for _, text in found], ["Urlaub: Schalter, von Hand", "Feiertage: 24.12.2027 bis 26.12.2027, 01.01.2028", "Nacht: täglich 22:00 bis 07:00 Uhr"])

    def test_dialplan_of_rules_and_switch_step(self):
        value = config(URLAUB, FEIERTAGE, NACHT)
        value["routes"]["default"]["unbekannt"].update({"urlaub": "abweisen", "feiertage": "abweisen", "nacht": "abweisen"})
        value["flows"][0]["steps"].insert(0, {"type": "switch", "by": "time", "ways": [{"when": t, "steps": [{"type": "hangup"}]} for t in ("urlaub", "feiertage", "nacht")], "else": []})
        self.assertEqual(anlage.check(value), [])
        text, today = anlage.render_dialplan(value, 1), "${STRFTIME(${EPOCH},,%Y%m%d)}"
        for targets in (["ablauf-abweisen,s,1"] * 3, ["weg1x1", "weg1x2", "weg1x3"]):
            lines = ["GotoIf($[0${AST_CONFIG(kerberos/schalter.conf,schalter,urlaub)}>${EPOCH}]?%s)" % targets[0],
                     f"GotoIf($[{today}>=20271224 & {today}<=20271226]?{targets[1]})", f"GotoIf($[{today}>=20280101 & {today}<=20280101]?{targets[1]})", f"GotoIfTime(22:00-23:59,mon&tue&wed&thu&fri&sat&sun,*,*?{targets[2]})"]
            self.assertIn("\n".join(f" same => n,{line}" for line in lines), text)  # die obere Zeit wird zuerst gefragt


class Switches(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(sprache.use, "de")
        os.mkdir(os.path.join(folder.name, "versionen"))
        for module in (anlage, system):
            patch = mock.patch.object(module, "FOLDER", folder.name)
            patch.start()
            self.addCleanup(patch.stop)
        self.config = config(URLAUB, {**URLAUB, "id": "pause", "name": "Pause"}, NACHT)
        anlage.store(anlage.entry(self.config, "", "", version=1))

    def file(self):
        with open(anlage.path(anlage.SWITCHES)) as f:
            return f.read()

    def test_on_and_off(self):
        self.assertEqual(anlage.switches(self.config), {"urlaub": 0, "pause": 0})  # noch keine Datei
        soon = int(time.time()) + 60
        self.assertTrue(agent.switch({"switch": "urlaub", "until": soon}))
        agent.switch({"switch": "pause", "until": anlage.FOREVER})
        self.assertEqual(anlage.switches(self.config), {"urlaub": soon, "pause": anlage.FOREVER})
        self.assertIn(f"[schalter]\nurlaub = {soon}\npause = 9999999999\n", self.file())
        with mock.patch.object(time, "time", lambda: soon + 1):
            self.assertEqual(anlage.switches(self.config), {"urlaub": 0, "pause": anlage.FOREVER})  # laeuft von selbst ab
        agent.switch({"switch": "pause", "until": 0})
        self.assertEqual(anlage.switches(self.config), {"urlaub": soon, "pause": 0})

    def test_helper_refuses(self):
        now = int(time.time())
        for name, until in (("nacht", now + 60), ("weg", now + 60), ("urlaub\n[x]", now + 60), ("urlaub", now - 1), ("urlaub", now + 500 * 86400), ("urlaub", str(now + 60)), ("urlaub", True), ("urlaub", now + 60.5), ("urlaub", None), (["urlaub"], 0)):
            with self.assertRaises((ValueError, TypeError), msg=(name, until)):
                agent.switch({"switch": name, "until": until})
        self.assertFalse(os.path.exists(anlage.path(anlage.SWITCHES)))

    def test_start_creates_the_file_and_keeps_what_is_on(self):
        with mock.patch.object(anlage, "generate"), mock.patch("sys.stderr"):
            anlage.start()
            self.assertTrue(self.file().endswith("[schalter]\n"))
            agent.switch({"switch": "urlaub", "until": anlage.FOREVER})
            anlage.start()
        self.assertEqual(anlage.switches(self.config)["urlaub"], anlage.FOREVER)

    def test_publishing_forgets_removed_switches(self):
        agent.switch({"switch": "urlaub", "until": anlage.FOREVER})
        agent.switch({"switch": "pause", "until": anlage.FOREVER})
        draft = anlage.entry(config(URLAUB), "", "", stamp="x")
        anlage.write(anlage.path("entwurf.json"), anlage.dump(draft))
        with mock.patch.object(agent, "run", lambda command: "0 active channels\n"), mock.patch.object(agent, "loaded", lambda *_: True), mock.patch.object(anlage, "generate"):
            self.assertEqual(agent.publish(draft, "", anlage.path("entwurf.json"))["state"], "ok")
        self.assertTrue(self.file().endswith("[schalter]\nurlaub = 9999999999\n"))

    def test_state(self):
        agent.switch({"switch": "pause", "until": anlage.FOREVER})
        self.assertEqual(server.switch_list(self.config), [{"id": "urlaub", "name": "Urlaub", "until": 0}, {"id": "pause", "name": "Pause", "until": anlage.FOREVER}])
        json.dumps(server.switch_list(self.config))


if __name__ == "__main__":
    unittest.main()
