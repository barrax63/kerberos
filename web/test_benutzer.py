# SPDX-License-Identifier: AGPL-3.0-or-later
"""python3 -m unittest discover web"""
import hashlib
import os
import tempfile
import time
import unittest
from unittest import mock

os.environ.update(WEB_USER="chef", WEB_TOTP_SECRET="GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ", AGENT_SOCKET="/gibts/nicht")
import anlage  # noqa: E402
import benutzer  # noqa: E402
import server  # noqa: E402

TOTP = "A" * 32
HASH = server.Password.create("ein langes geheimnis")
digest = lambda token: hashlib.sha256(token.encode()).hexdigest()


class Users(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for target, name, value in ((anlage, "FOLDER", folder.name), (server, "READY", True)):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.accounts = server.Accounts({})

    def join(self, name="oma", role="ansicht"):
        benutzer.invite(name, role, TOTP, digest(name))
        benutzer.accept(digest(name), HASH)

    def test_invitation_works_once_and_expires(self):
        benutzer.invite("oma", "ansicht", TOTP, digest("a"))
        self.assertEqual(os.stat(anlage.path(benutzer.FILE)).st_mode & 0o777, 0o640)
        self.assertIsNone(self.accounts.get("oma"))  # ohne Passwort kein Zugang
        self.assertIsNone(benutzer.invited(digest("b")))
        self.assertIsNone(benutzer.invited(""))
        benutzer.accept(digest("a"), HASH)
        self.assertEqual(self.accounts.get("oma").rights, server.ROLES["ansicht"])
        for token in (digest("a"), ""):
            with self.assertRaises(ValueError):
                benutzer.accept(token, HASH)
        benutzer.invite("opa", "ansicht", TOTP, digest("c"))
        with mock.patch.object(time, "time", return_value=time.time() + benutzer.INVITE_SECONDS + 1):
            self.assertIsNone(benutzer.invited(digest("c")))

    def test_inviting_again_locks_the_old_password(self):
        self.join()
        self.assertIsNotNone(self.accounts.get("oma"))
        benutzer.invite("oma", "ansicht", TOTP, digest("neu"))
        self.assertIsNone(self.accounts.get("oma"))

    def test_role_and_removal_apply_at_once_and_codes_stay_used(self):
        self.join()
        self.join("opa")
        opa = self.accounts.get("opa")
        opa.second.use(int(time.time()) // 30)
        benutzer.change("oma", "bedienung")
        self.assertIn("lists", self.accounts.get("oma").rights)
        self.assertIs(self.accounts.get("opa"), opa)
        benutzer.remove("oma")
        self.assertIsNone(self.accounts.get("oma"))

    def test_bad_values(self):
        for args in (("../x", "ansicht", TOTP, digest("a")), ("oma", "gott", TOTP, digest("a")), ("oma", "ansicht", "kurz", digest("a")), ("oma", "ansicht", TOTP, ""), ("oma\n", "ansicht", TOTP, digest("a"))):
            with self.assertRaises(ValueError):
                benutzer.invite(*args)
        self.join()
        with self.assertRaises(ValueError):
            benutzer.invite("OMA", "ansicht", TOTP, digest("a"))
        with self.assertRaises(ValueError):
            benutzer.change("oma", "gott")

    def test_rules_when_changing_users(self):
        self.join("zweiter", "verwalter")
        code = mock.Mock()
        owner, other = server.OWNER, self.accounts.get("zweiter")
        with mock.patch.object(server, "agent") as helper:
            for action, name, who in (("invite", "CHEF", other), ("remove", "chef", other), ("remove", "zweiter", other), ("role", "fremd", owner), ("invite", "a b", owner)):
                with self.assertRaises(server.UserError):
                    server.change_user(action, {"name": name, "role": "ansicht"}, who, code)
            helper.assert_not_called()
            code.assert_not_called()
            token = server.SESSIONS.create("zweiter")
            server.change_user("role", {"name": "zweiter", "role": "ansicht"}, owner, code)
            code.assert_called_once()
            self.assertIsNone(server.SESSIONS.valid(token))

    def test_list_shows_no_secrets(self):
        self.join()
        self.assertNotIn(TOTP, str(server.user_list()))
        self.assertNotIn("scrypt", str(server.user_list()))


if __name__ == "__main__":
    unittest.main()
