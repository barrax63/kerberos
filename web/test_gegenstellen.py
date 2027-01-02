# SPDX-License-Identifier: AGPL-3.0-or-later
"""python3 -m unittest discover web - weitere Gegenstellen neben der Fritzbox"""
import copy
import re
import unittest
from unittest import mock

import agent
import anlage
import server

KNOWN = {"aaaaaaaa": "eins", "bbbbbbbb": "zwei"}


def config():
    value = copy.deepcopy(anlage.DEFAULT)
    value.update(fritzbox="192.168.178.1", boxes=[{"id": "buero", "name": "Büro", "address": "192.168.178.20"}],
                 lines=[{"id": 1, "name": "", "user": "kerberos", "password": "aaaaaaaa", "box": ""}, {"id": 2, "name": "", "user": "kerberos", "password": "bbbbbbbb", "box": "buero"}])
    value["phones"].append({"id": "werkstatt", "name": "Werkstatt", "number": "21", "box": "buero"})
    value["flows"][0]["steps"][0]["phones"].append("werkstatt")
    return value


class Boxes(unittest.TestCase):
    def test_fine(self):
        self.assertEqual(anlage.check(config()), [])
        self.assertEqual(anlage.problems(config(), list(KNOWN)), [])

    def test_wrong(self):
        for change in (lambda c: c.update(boxes=None), lambda c: c.update(boxes=[None]), lambda c: c["boxes"][0].update(address="8.8.8.8"), lambda c: c["boxes"][0].update(address="sip.example.org"), lambda c: c["boxes"][0].update(address="192.168.178.20\nx=y"),
                       lambda c: c["boxes"][0].update(address="192.168.178.1"), lambda c: c["boxes"][0].update(address="fritz.box"), lambda c: c["boxes"][0].update(address=""), lambda c: c["boxes"][0].update(id="fritzbox"), lambda c: c["boxes"][0].update(id="a]b"),
                       lambda c: c["boxes"].append(c["boxes"][0]), lambda c: c["boxes"].clear(), lambda c: c["lines"][1].update(box="weg"), lambda c: c["lines"][1].update(box=None), lambda c: c["phones"][1].update(box=["buero"]),
                       lambda c: c["boxes"].extend({"id": f"g{n}", "name": "G", "address": f"10.0.0.{n}"} for n in (1, 2))):
            value = config()
            change(value)
            self.assertNotEqual(anlage.check(value), [], value)

    def test_only_internal_numbers(self):
        for box, numbers in (("buero", {"21": True, "100": True, "4711": True, "**610": True, "0": False, "01": False, "0171": False, "110": False, "112": False, "115": False, "12345": False, "5": False, "**701": False, "21&x": False, "+49": False, "*21": False, "21\n": False}),
                             ("", {"**610": True, "21": False, "**701": False, "112": False})):
            for number, fine in numbers.items():
                value = config()
                value["phones"][1].update(number=number, box=box)
                self.assertEqual(anlage.check(value) == [], fine, (box, number))

    def test_pjsip(self):
        text = anlage.render_sip(config(), KNOWN)
        sections = {m[1]: m[2] for m in re.finditer(r"(?m)^\[([\w-]+)\]\n((?:.+\n)*)", text)}
        for name, address, auth in (("fritzbox", "192.168.178.1", "fritzbox_auth"), ("buero", "192.168.178.20", "fritzbox2_auth")):
            self.assertIn(f"\nauth = {auth}\n", sections[f"{name}_endpoint"])
            self.assertIn("direct_media = no", sections[f"{name}_endpoint"])
            self.assertIn(f"match = {address}\n", sections[f"{name}_identify"])
            self.assertIn(f"endpoint = {name}_endpoint\n", sections[f"{name}_identify"])
        self.assertIn("contact_user = kerberos", sections["fritzbox"])
        self.assertIn("contact_user = leitung2", sections["fritzbox2"])
        self.assertIn("server_uri = sip:192.168.178.20", sections["fritzbox2"])
        self.assertEqual(len(re.findall(r"(?m)^\[", text)), len(sections))  # kein Abschnitt doppelt

    def test_dialplan(self):
        text = anlage.render_dialplan(config(), 1)
        self.assertIn("Dial(PJSIP/**610@fritzbox_endpoint&PJSIP/21@buero_endpoint,", text)
        self.assertIn("rU(telefoncodec)b(konto^s^1))", text)
        self.assertIn("KONTO_fritzbox_endpoint=kerberos\nKONTO_buero_endpoint=kerberos\n", text)

    def test_one_box_changes_nothing(self):
        value = config()
        value.update(lines=value["lines"][:1], phones=value["phones"][:1])
        value["flows"][0]["steps"][0]["phones"].pop()
        self.assertNotIn("konto^", anlage.render_dialplan(value, 1))
        self.assertIn("direct_media = yes", anlage.render_sip(value, KNOWN))
        self.assertNotIn("buero", anlage.render_sip(value, KNOWN))  # ohne Anschluss keine Gegenstelle

    def test_without_fritzbox(self):
        value = config()
        value.update(fritzbox="", lines=value["lines"][1:])
        self.assertEqual(anlage.check(value), [])
        self.assertIn("Haustelefon: An „Fritzbox“ fehlt noch ein Anschluss", anlage.problems(value, list(KNOWN))[0])
        value["flows"][0]["steps"][0]["phones"] = ["werkstatt"]
        self.assertEqual(anlage.problems(value, list(KNOWN)), [])
        self.assertNotIn("fritzbox_endpoint", anlage.render_sip(value, KNOWN))
        self.assertIn("contact_user = kerberos", anlage.render_sip(value, KNOWN))

    def test_older_configuration(self):
        old = config()
        for key in ("boxes", "cases"):
            del old[key]
        old.update(schema=7, lines=old["lines"][:1], phones=old["phones"][:1])
        for entry in (*old["lines"], *old["phones"]):
            del entry["box"]
        old["flows"][0]["steps"][0]["phones"].pop()
        new = anlage.upgrade(old)
        self.assertEqual(anlage.check(new), [])
        self.assertEqual((new["boxes"], new["lines"][0]["box"], new["phones"][0]["box"]), ([], "", ""))

    def test_moved_line_registers_again(self):
        before, after = config(), config()
        after["boxes"][0]["address"] = "192.168.178.21"
        with mock.patch.object(agent, "registered", lambda: {1}), mock.patch.object(agent, "REGISTER_SECONDS", 0):
            self.assertEqual(agent.missing_lines(before, after, {1, 2}), ["Anschluss 2"])
            self.assertEqual(agent.missing_lines(before, before, {1}), [])

    def test_helper_shows_only_endpoints(self):
        with mock.patch.object(agent, "run", lambda command: command):
            self.assertEqual(agent.ask({"ask": "endpoint", "box": "buero"}), "pjsip show endpoint buero_endpoint")
            for box in ("x y", "x\ncore stop now", "", "../x"):
                with self.assertRaises(ValueError):
                    agent.ask({"ask": "endpoint", "box": box})

    def test_monitor(self):
        contacts = ("  Contact:  buero_aor/sip:192.168.178.20:5060               dc2cbdcb68 NonQual         nan\n  Contact:  buero_monitor_aor/sip:192.168.178.20:5060       dc2cbdcb68 %s\n"
                    "  Contact:  fritzbox_monitor_aor/sip:192.168.178.1:5060     1a2b3c4d5e Avail         4.212\n")
        lines = " fritzbox/sip:192.168.178.1     fritzbox_auth     Registered        (exp. 30s)\n fritzbox2/sip:192.168.178.20     fritzbox2_auth     Registered        (exp. 30s)\n"
        for shown, reachable, state in (("Avail         9.9", True, "ok"), ("Unavail         nan", False, "unreachable")):
            monitor = server.Monitor()
            monitor.ask = lambda what, shown=shown, **more: {"registrations": lines, "contacts": contacts % shown}.get(what, "")
            value = monitor.current(max_age=0)
            self.assertEqual((value["boxes"], value["reachable"], value["rtt"], monitor.changes[-1]["state"]), ({"fritzbox": True, "buero": reachable}, reachable, 4.2, state))


if __name__ == "__main__":
    unittest.main()
