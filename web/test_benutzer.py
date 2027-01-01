# SPDX-License-Identifier: AGPL-3.0-or-later
"""python3 -m unittest discover web"""
import hashlib
import os
import tempfile
import time
import unittest
from unittest import mock

os.environ.update(WEB_USER="chef", WEB_PASSWORD_HASH="scrypt:16384:8:5:AAAA:AAAA", WEB_TOTP_SECRET="GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ", AGENT_SOCKET="/gibts/nicht")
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
        for target, name, value in ((anlage, "FOLDER", folder.name), (server, "BROKEN", [])):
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

    def test_setup_only_without_administrator(self):
        setup = server.Setup()
        self.assertFalse(setup.fits(setup.token))  # der Verwalter aus der .env reicht
        with mock.patch.object(server, "OWNER", None):
            self.assertTrue(setup.fits(setup.token))
            for wrong in ("", setup.token[:-1], setup.token + "x", "ä"):
                self.assertFalse(setup.fits(wrong))
            with mock.patch.object(server, "BROKEN", ["WEB_TOTP_SECRET"]):
                self.assertFalse(setup.open())  # halb ausgefuellte .env oeffnet nichts
            self.join("oma")
            self.assertTrue(setup.open())  # nur Ansicht
            benutzer.first("chefin", TOTP, HASH)
            self.assertFalse(setup.fits(setup.token))
        self.assertEqual(self.accounts.get("chefin").rights, server.ROLES["verwalter"])
        with self.assertRaises(ValueError):
            benutzer.first("zweite", TOTP, HASH)
        old = setup.token, setup.secret
        setup.renew()
        self.assertFalse({setup.token, setup.secret} & set(old))

    def test_lock_does_not_reveal_names(self):
        sessions = server.Sessions()
        for n in range(server.ACCOUNT_AFTER + 5):
            for name in ("chef", "?niemand"):
                sessions.record(f"198.51.{n}.{len(name)}", False, name)
        self.assertEqual(sessions.wait("203.0.113.1", "chef") > 0, sessions.wait("203.0.113.1", "?niemand") > 0)
        self.assertEqual(sessions.wait("203.0.113.1", "?andere"), 0)
        self.assertEqual(sessions.wait("203.0.113.1"), 0)  # Einladung und Einrichtung bleiben erreichbar
        for n in range(5100):
            sessions.record("203.0.113.9", False, f"?{n}")
        self.assertLess(len(sessions.account), 5001)
        self.assertGreater(sessions.wait("203.0.113.1", "chef"), 0)

    def test_half_filled_env_locks(self):
        with mock.patch.multiple(server, PASSWORD_HASH="change-me", TOTP="CHANGEME", USER="admin"):
            self.assertEqual(server.owner_from_env(), (None, ["WEB_PASSWORD_HASH", "WEB_TOTP_SECRET"]))
        with mock.patch.multiple(server, PASSWORD_HASH="", TOTP="", USER=""):
            self.assertEqual(server.owner_from_env(), (None, []))

    def test_list_shows_no_secrets(self):
        self.join()
        self.assertNotIn(TOTP, str(server.user_list()))
        self.assertNotIn("scrypt", str(server.user_list()))


if __name__ == "__main__":
    unittest.main()
