# SPDX-License-Identifier: AGPL-3.0-or-later
"""python3 -m unittest discover web"""
import copy
import json
import os
import smtplib
import tempfile
import time
import unittest
from unittest import mock

import anlage
import ansagen
import lists
import post
import server

GOOD = {**post.EMPTY, "on": True, "host": "smtp.example.org", "user": "anna", "from": "haus@example.org", "to": ["du@example.org"], "link": "https://kerberos.example.org"}


class Mail(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for module, name, value in ((anlage, "FOLDER", folder.name), (post, "RECORDINGS", folder.name), (post, "CALLS", os.path.join(folder.name, "calls.csv")),
                                    (lists, "FILE", os.path.join(folder.name, "listen.conf"))):
            patch = mock.patch.object(module, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.sent = []
        patch = mock.patch.object(post, "deliver", lambda value, message: self.sent.append(message))
        self.deliver = patch.start()
        self.addCleanup(patch.stop)

    def record(self, number, age, seconds=5, call=True):
        name = f"{number}-20270101-120000-nachricht.wav16"
        path = os.path.join(post.RECORDINGS, name)
        with open(path, "wb") as f:
            f.write(ansagen.wav(b"\1\0" * 16000 * seconds, 16000))
        end = time.time() - age
        os.utime(path, (end, end))
        if call:
            with open(post.CALLS, "a") as f:
                f.write(f"{int(end) - seconds - 10},unbekannt,{'+' + number if number else ''},{seconds + 11},,,17.5,(g722),,0/1/0/1/0/0,1,voicemail\n")
        return name

    def test_log_with_and_without_the_last_column(self):
        with open(post.CALLS, "w") as f:
            f.write("1000,unbekannt,+49441123,30,,,17.5,(g722),,0/1/0/1/0/0,1,voicemail\n2000,unbekannt,+49441123,30,,,17.6,(g722),,0/1/0/1/0/0,1,voicemail,1\n"
                    "3000,unbekannt,+49441123,1,,,17.7,(g722),,0/1/0/1/0/0,1,voicemail,\n")
        with mock.patch.object(server, "CALLS", post.CALLS):
            self.assertEqual([(c["start"], c["voicemail"]) for c in server.calls()], [(3000, False), (2000, True), (1000, None)])
        for start in (1000, 2000):
            self.assertEqual(post.call_of("+49441123", start + 10)[0], str(start))

    def test_month_counts_more_than_the_list_shows(self):
        now = int(time.time())
        with open(post.CALLS, "w") as f:
            f.writelines(f"{now - n * 60},blacklist,+49441123,30,,,17.{n},(g722),,,1,hotline,\n" for n in reversed(range(900)))
            f.write(f"{now - 40 * 86400},blacklist,+49441123,30,,,16.1,(g722),,,1,hotline,\n")
        with mock.patch.object(server, "CALLS", post.CALLS):
            self.assertEqual(len(server.calls()), server.MAX_ROWS)
            self.assertEqual(server.month(1, 1), [{"path": "blacklist", "flow": "hotline", "count": 900}])
        server.month.cache_clear()

    def start(self, **more):
        post.save({**GOOD, **more}, "geheim")
        post.remember(until=[time.time() - 600, ""])

    def test_settings(self):
        self.assertEqual(post.check(GOOD), [])
        for key, value in (("host", "127.0.0.1"), ("host", "localhost"), ("host", "a.b\nx"), ("port", 25), ("port", "465"), ("port", True), ("from", "x"), ("from", "a@b.c\r\nBcc: x@y.z"),
                           ("to", []), ("to", ["a@b.de, c@d.de"]), ("to", "a@b.de"), ("to", ["a@b.de"] * 6), ("user", ""), ("on", 1), ("link", "javascript:x"), ("link", "http://a.de")):
            self.assertTrue(post.check({**GOOD, key: value}), (key, value))

    def test_one_mail_per_message(self):
        self.start()
        lists.save({"whitelist": {"+491711234567": "Oma"}, "blacklist": {}})
        self.record("491711234567", 20)
        post.turn()
        post.turn()
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(self.sent[0]["Subject"], "Voicemail von Oma")
        text = self.sent[0].get_content()
        self.assertIn("Oma (01711234567)", text)
        self.assertIn("https://kerberos.example.org/calls/17.5", text)
        self.record("", 15)
        post.turn()
        self.assertEqual(self.sent[1]["Subject"], "Voicemail von unterdrückter Nummer")

    def test_waits_skips_and_attaches(self):
        self.start(attach=True)
        self.record("4930111111", 2)  # wird noch aufgenommen
        post.turn()
        self.record("4930222222", 30, call=False)  # Anruf laeuft noch
        post.turn()
        self.assertEqual(self.sent, [])
        self.record("4930333333", 40, seconds=1)  # aufgelegt, ohne etwas zu sagen
        os.unlink(os.path.join(post.RECORDINGS, "4930222222-20270101-120000-nachricht.wav16"))
        self.record("4930444444", 20)
        post.turn()
        self.assertEqual([m["Subject"] for m in self.sent], ["Voicemail von 030444444"])
        self.assertEqual([a.get_content_type() for a in self.sent[0].iter_attachments()], ["audio/wav"])

    def recording(self, number, age, mail=True, call=True):
        os.rename(os.path.join(post.RECORDINGS, self.record(number, age, call=call)), os.path.join(post.RECORDINGS, f"{number}-20270101-120000{'-mail' if mail else ''}.wav16"))

    def test_recordings_only_when_the_flow_wants_it(self):
        self.start(attach=True)
        self.recording("4930111111", 60)
        self.recording("4930222222", 50, mail=False)
        self.record("4930333333", 40)
        post.turn()
        post.turn()
        self.assertEqual([m["Subject"] for m in self.sent], ["Aufnahme von 030111111", "Voicemail von 030333333"])
        self.assertIn("Neue Aufnahme von 030111111", self.sent[0].get_body().get_content())
        self.assertEqual([next(m.iter_attachments()).get_filename() for m in self.sent], ["aufnahme.wav", "nachricht.wav"])

    def test_waits_for_the_end_of_a_recorded_call(self):
        self.start()
        self.recording("4930111111", 20, call=False)
        post.turn()
        self.assertEqual(self.sent, [])
        self.recording("4930111111", 20)
        post.turn()
        self.assertEqual(len(self.sent), 1)

    def test_list_knows_the_number_of_a_mailed_recording(self):
        self.recording("4930111111", 20)
        with mock.patch.object(server, "RECORDINGS", post.RECORDINGS):
            found = server.recordings()
        self.assertEqual([(r["number"], r["voicemail"]) for r in found], [("+4930111111", False)])

    def test_long_recordings_are_not_attached(self):
        self.start(attach=True)
        self.record("4930111111", 20)
        with mock.patch.object(post, "MAX_ATTACHMENT", 1000):
            post.turn()
        self.assertEqual(list(self.sent[0].iter_attachments()), [])
        self.assertIn("Zu lang für einen Anhang.", self.sent[0].get_content())

    def test_earlier_choice_for_the_hotline(self):
        """Schema 8 hatte dafuer eine Einstellung bei der E-Mail. Sie gilt fuer alte Einrichtungen weiter, auch nach dem Speichern."""
        config, told, record = copy.deepcopy(anlage.DEFAULT), {"type": "say", "sounds": ["record-warning"]}, {"type": "record"}
        for name, more in (("hotline", []), ("warten", [config["flows"][0]["steps"][0]]), ("band", [{"type": "voicemail", "seconds": 60}])):
            config["flows"].append({"id": name, "name": name, "limit": 0, "end": [], "steps": [told, record, *more]})
        config["flows"].append({"id": "tief", "name": "tief", "limit": 0, "end": [], "steps": [{"type": "switch", "by": "random", "ways": [{"when": 50, "steps": [told, record]}], "else": []}]})
        config["schema"] = 8
        before = json.dumps(config)

        def chosen():
            new = anlage.upgrade(config)
            self.assertEqual(anlage.check(new), [])
            return [flow["id"] for flow in new["flows"] if anlage.mails_recordings({"flows": [flow]})]
        self.assertEqual(chosen(), [])
        anlage.write(anlage.path(post.SETTINGS), anlage.dump({**GOOD, "hotline": True}))
        self.assertEqual(chosen(), ["hotline", "tief"])
        self.assertEqual(post.settings(), GOOD)
        post.save({**GOOD, "attach": True}, "")
        self.assertEqual(chosen(), ["hotline", "tief"])
        self.assertEqual(json.dumps(config), before)
        text = anlage.render_dialplan(anlage.upgrade(config), 1)
        self.assertEqual([text.count("Gosub(aufzeichnen,s,1(-mail))"), text.count("Gosub(aufzeichnen,s,1)\n")], [2, 2])

    def test_old_messages_are_not_sent_when_switched_on(self):
        self.record("4930111111", 60)
        post.save(GOOD, "geheim")
        post.turn()
        self.assertEqual(self.sent, [])

    def test_retries_after_failure(self):
        self.start()
        self.record("4930111111", 20)
        with mock.patch.object(post, "deliver", side_effect=smtplib.SMTPAuthenticationError(535, b"no")):
            post.turn()
        self.assertIn("abgelehnt", post.state()["last"]["error"])
        post.turn()
        self.assertEqual(self.sent, [])  # erst nach einer Pause
        post.remember(next=0)
        post.turn()
        self.assertEqual((len(self.sent), post.state()["last"]["ok"]), (1, True))

    def test_password_never_goes_to_another_server(self):
        self.start()
        self.assertEqual(os.stat(anlage.path(post.SECRET)).st_mode & 0o777, 0o600)
        post.save({**GOOD, "to": ["neu@example.org"]}, "")
        self.assertEqual(post.password(), "geheim")
        post.save({**GOOD, "host": "smtp.evil.example"}, "")
        self.assertEqual(post.password(), "")
        self.assertNotIn("geheim", str(post.view()))


if __name__ == "__main__":
    unittest.main()
