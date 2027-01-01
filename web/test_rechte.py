# SPDX-License-Identifier: AGPL-3.0-or-later
"""python3 -m unittest discover web - jede Adresse verlangt ihr Recht"""
import http.client
import json
import os
import threading
import unittest

os.environ.update(WEB_USER="chef", WEB_PASSWORD_HASH="scrypt:16384:8:5:AAAA:AAAA", WEB_TOTP_SECRET="GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ", AGENT_SOCKET="/gibts/nicht")
import server  # noqa: E402

SECRET = os.environ["WEB_TOTP_SECRET"]
server.ROLES["nichts"] = frozenset()
for right in server.RIGHTS:
    server.ROLES[right] = frozenset({right})
HASH = server.Password.create("x")
for role in server.ROLES:
    server.ACCOUNTS[role] = server.Account(role, HASH, SECRET, role)

GET = {"/api/admin": "admin", "/api/live": "calls", "/api/live/audio/1.2": "recordings", "/api/calls/1.2": "calls",
       "/lists/listen.conf": "lists", "/recordings/file/x.wav": "recordings", "/api/config": "config", "/api/config/export": "config",
       "/api/sounds": "config", "/api/sounds/file/busy": "config", "/api/users": "users"}


class Rights(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = server.Server(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.tokens = {role: server.SESSIONS.create(role) for role in server.ROLES}

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def ask(self, method, path, role=None, body=None):
        c = http.client.HTTPConnection(*self.server.server_address, timeout=10)
        headers = {"X-Requested-With": "web-ui", "Cookie": f"__Host-session={self.tokens.get(role, 'falsch')}"}
        c.request(method, path, json.dumps(body or {}) if method == "POST" else None, headers)
        answer = c.getresponse()
        raw = answer.read()
        c.close()
        return answer.status, raw

    def test_get(self):
        for path, right in GET.items():
            self.assertIn(self.ask("GET", path)[0], (401, 302), path)  # 302: zur Anmeldung
            for role, rights in server.ROLES.items():
                self.assertEqual(self.ask("GET", path, role)[0] == 403, right not in rights, (path, role))

    def test_post(self):
        for path, right in server.POST_RIGHTS.items():
            self.assertEqual(self.ask("POST", path)[0], 401, path)
            if right:
                for role, rights in server.ROLES.items():
                    if role != "admin":  # meldet sonst alle ab
                        allowed = self.ask("POST", path, role)[0] != 403 if path != "/api/logout-all" or right not in rights else True
                        self.assertEqual(allowed, right in rights, (path, role))

    def test_big_body_only_with_right(self):
        big = {"audio": "A" * 20000}
        self.assertEqual(self.ask("POST", "/api/sounds/add", "calls", big)[0], 413)
        self.assertEqual(self.ask("POST", "/api/sounds/add", None, big)[0], 413)
        self.assertEqual(self.ask("POST", "/api/sounds/add", "config", {**big, "label": "x", "kind": "ansage"})[0], 400)
        self.assertEqual(self.ask("POST", "/api/sounds/edit", "config", big)[0], 413)

    def test_unknown_address(self):
        self.assertEqual(self.ask("GET", "/api/neu", "verwalter")[0], 404)
        self.assertEqual(self.ask("POST", "/api/neu", "verwalter")[0], 404)

    def test_state_shows_only_what_is_allowed(self):
        server.calls, server.recordings = lambda: [{"id": "1"}], lambda: [{"file": "x"}]
        state = json.loads(self.ask("GET", "/api/state", "nichts")[1])
        self.assertEqual((state["calls"], state["recordings"], state["me"]), ([], [], {"name": "nichts", "rights": []}))
        state = json.loads(self.ask("GET", "/api/state", "calls")[1])
        self.assertEqual((len(state["calls"]), state["recordings"]), (1, []))

    def test_removed_account_is_out_at_once(self):
        server.ACCOUNTS["weg"] = server.Account("weg", HASH, SECRET, "verwalter")
        self.tokens["weg"] = server.SESSIONS.create("weg")
        self.assertEqual(self.ask("GET", "/api/state", "weg")[0], 200)
        del server.ACCOUNTS["weg"]
        self.assertEqual(self.ask("GET", "/api/state", "weg")[0], 401)


if __name__ == "__main__":
    unittest.main()
