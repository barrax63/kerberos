# SPDX-License-Identifier: AGPL-3.0-or-later
"""Weitere Benutzer neben dem aus der .env. server.py liest, geschrieben wird nur ueber agent.py.

Wer eingeladen wird, legt sein Passwort selbst fest. Gespeichert sind nur scrypt-Hash,
TOTP-Geheimnis und der Hash der Einladung; lesen duerfen die Datei nur Asterisk und Kerberos.
"""
import re
import sys
import time

import anlage

FILE, MODE = "benutzer.json", 0o640
ROLES = {"verwalter": "Verwalter", "bedienung": "Bedienung", "ansicht": "Ansicht"}
MAX_USERS, INVITE_SECONDS = 20, 48 * 3600
FIELDS = {"role": "|".join(ROLES), "password": r"(scrypt:\d+:\d+:\d+:[\w-]+:[\w-]+)?", "totp": r"[A-Z2-7]{32}", "invite": r"([0-9a-f]{64})?"}


def name_ok(name):
    return isinstance(name, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{1,31}", name, re.ASCII) is not None


def entry_ok(entry):
    return (isinstance(entry, dict) and entry.keys() == {*FIELDS, "until"} and type(entry["until"]) is int
            and all(isinstance(entry[k], str) and re.fullmatch(p, entry[k], re.ASCII) for k, p in FIELDS.items()))


def load():
    found = anlage.raw(FILE)
    return {k: v for k, v in found.items() if name_ok(k) and entry_ok(v)} if isinstance(found, dict) else {}


def save(users):
    anlage.write(anlage.path(FILE), anlage.dump(users), MODE)


def invite(name, role, totp, token_hash):
    """Neu oder noch einmal: Ein altes Passwort gilt ab sofort nicht mehr."""
    users = load()
    if name not in users and (len(users) >= MAX_USERS or name.casefold() in map(str.casefold, users)):
        raise ValueError("zu viele Benutzer oder Name vergeben")
    entry = {"role": role, "password": "", "totp": totp, "invite": token_hash, "until": int(time.time()) + INVITE_SECONDS}
    if not name_ok(name) or not entry_ok(entry) or not token_hash:
        raise ValueError("ungueltige Angaben")
    save({**users, name: entry})


def invited(token_hash):
    """Name zu einer gueltigen Einladung."""
    return next((name for name, e in load().items() if e["invite"] and e["invite"] == token_hash and e["until"] > time.time()), None)


def accept(token_hash, password):
    name, users = invited(token_hash), load()
    if not name or not password:
        raise ValueError("Einladung ungueltig")
    entry = {**users[name], "password": password, "invite": "", "until": 0}
    if not entry_ok(entry):
        raise ValueError("ungueltiges Passwort")
    save({**users, name: entry})


def administrators():
    return [name for name, e in load().items() if e["role"] == "verwalter" and e["password"]]


def first(name, totp, password):
    """Der erste Verwalter bei der Einrichtung. Geht nur, solange es keinen gibt."""
    entry = {"role": "verwalter", "password": password, "totp": totp, "invite": "", "until": 0}
    if administrators() or not password or not name_ok(name) or not entry_ok(entry):
        raise ValueError("schon eingerichtet oder ungueltige Angaben")
    save({**load(), name: entry})


def change(name, role):
    users = load()
    if role not in ROLES or name not in users:
        raise ValueError("unbekannter Benutzer oder Rolle")
    save({**users, name: {**users[name], "role": role}})


def remove(name):
    users = load()
    del users[name]
    save(users)


if __name__ == "__main__":
    # Notausgang, wenn der einzige Verwalter Passwort oder Handy verloren hat: danach beginnt die Einrichtung neu
    if len(sys.argv) != 3 or sys.argv[1] != "remove" or sys.argv[2] not in load():
        sys.exit("Aufruf: benutzer.py remove <Name>\nVorhanden: " + (", ".join(load()) or "niemand"))
    remove(sys.argv[2])
    print(f"{sys.argv[2]} entfernt")
