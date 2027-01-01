# SPDX-License-Identifier: AGPL-3.0-or-later
"""Land und Aufbewahrung. Gilt sofort und gehoert zu keiner Version der Einrichtung.

server.py liest, geschrieben und aufgeraeumt wird nur aus agent.py.
"""
import json
import os
import time

FOLDER = os.environ.get("KERBEROS_DIR", "/etc/asterisk/kerberos")
FILE = "system.json"
KEEP = (7, 30, 90, 180, 365, 0)  # Tage, 0 loescht nie
DEFAULT_KEEP = 90
# Landesvorwahl: was vor der Ortsvorwahl steht und im Ausland wegfaellt. In Italien faellt nichts weg
COUNTRIES = {"49": "0", "43": "0", "41": "0", "423": "", "352": "", "32": "0", "31": "0", "33": "0", "39": "", "34": "", "351": "",
             "44": "0", "353": "0", "45": "", "46": "0", "47": "", "358": "0", "48": "", "420": "", "421": "0", "36": "06", "385": "0", "386": "0"}
ZONES = {"Vienna": "43", "Zurich": "41", "Vaduz": "423", "Luxembourg": "352", "Brussels": "32", "Amsterdam": "31", "Paris": "33", "Rome": "39", "Madrid": "34",
         "Lisbon": "351", "London": "44", "Dublin": "353", "Copenhagen": "45", "Stockholm": "46", "Oslo": "47", "Helsinki": "358", "Warsaw": "48", "Prague": "420",
         "Bratislava": "421", "Budapest": "36", "Zagreb": "385", "Ljubljana": "386"}


def settings():
    found = {}
    try:
        with open(os.path.join(FOLDER, FILE), encoding="utf-8") as f:
            found = json.load(f)
    except (OSError, ValueError, RecursionError):
        pass
    found = found if isinstance(found, dict) else {}
    guess = ZONES.get(os.environ.get("TZ", "").rpartition("/")[2], "49")
    return {"keep": found["keep"] if found.get("keep") in KEEP and type(found["keep"]) is int else DEFAULT_KEEP,
            "country": found["country"] if str(found.get("country")) in COUNTRIES else guess}


def check(value):
    return isinstance(value, dict) and value.keys() == {"keep", "country"} and type(value["keep"]) is int and value["keep"] in KEEP \
        and isinstance(value["country"], str) and value["country"] in COUNTRIES


def national(number):
    """+49171... wird 0171..., so wie man die Nummer im eigenen Land kennt."""
    code = settings()["country"]
    return COUNTRIES[code] + number[len(code) + 1:] if number.startswith("+" + code) else number


def outdated(path, started, keep):
    """Kuerzt ein Protokoll auf die Aufbewahrung. started liefert die Zeit einer Zeile oder None, dann gilt die der vorigen.
    Liefert, wie viele Zeilen wegfielen."""
    since, gone = time.time() - keep * 86400, 0
    with open(path, encoding="utf-8", errors="surrogateescape") as f:
        if next((begun >= since for begun in map(started, f) if begun is not None), True):
            return 0  # schon der aelteste Eintrag ist jung genug
        f.seek(0)
        with open(path + ".neu", "w", encoding="utf-8", errors="surrogateescape") as out:  # zeilenweise, das kann viel sein
            fresh = False
            for line in f:
                begun = started(line)
                fresh = fresh if begun is None else begun >= since
                if fresh:
                    out.write(line)
                else:
                    gone += 1
    os.replace(path + ".neu", path)
    return gone
