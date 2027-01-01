# SPDX-License-Identifier: AGPL-3.0-or-later
"""listen.conf lesen und schreiben, gemeinsam fuer server.py und agent.py."""
import os
import re
import tempfile

import system

FILE = os.environ.get("LISTEN_FILE", "/etc/asterisk/listen.conf")
LISTS = ("whitelist", "blacklist")

HEADER = """; listen.conf - Whitelist und Blacklist
;
; Wird von der Weboberflaeche geschrieben, eigene Kommentare gehen dabei verloren.
; Format: +<Land><Vorwahl ohne 0><Nummer> = Name   (E.164, Name ist Pflicht)
"""


def normalize(raw):
    """Liefert die Nummer in E.164 oder None."""
    n = re.sub(r"[\s()/.\-]", "", raw.replace("(0)", "") if "+" in raw else raw)
    if n.startswith("00"):
        n = "+" + n[2:]
    elif not n.startswith("+"):
        code = system.settings()["country"]
        trunk = system.COUNTRIES[code]
        if n.startswith(trunk):  # Laender ohne solche Ziffer: jede Nummer gehoert dazu
            n = f"+{code}{n[len(trunk):]}"
    return n if re.fullmatch(r"\+[1-9][0-9]{5,14}", n) else None


def clean_name(raw):
    # ";" beginnt in Asterisk-Dateien einen Kommentar
    name = "".join(c if c.isprintable() else " " for c in raw).replace(";", ",").replace("\\", "/")
    return " ".join(name.split())[:60]


def load():
    data = {k: {} for k in LISTS}
    section = None
    try:
        with open(FILE, encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.split(";", 1)[0].strip()
                m = re.fullmatch(r"\[(\w+)\].*", line)
                if m:
                    section = m[1] if m[1] in LISTS else None
                elif section and "=" in line:
                    key, value = line.split("=", 1)
                    number = normalize(key)
                    if number:
                        data[section][number] = clean_name(value.lstrip(">")) or "Ohne Namen"
    except FileNotFoundError:
        pass
    return data


def render(data):
    out = [HEADER]
    for key in LISTS:
        out.append(f"\n[{key}]\n")
        for number, name in sorted(data[key].items(), key=lambda e: e[1].casefold()):
            out.append(f"{number} = {name}\n")
    return "".join(out)


def save(data):
    # Erst vollstaendig schreiben, dann ersetzen: Asterisk sieht nie eine halbe Datei
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(FILE), prefix=".listen-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(render(data))
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, 0o644)  # der Webprozess darf lesen, aber nicht schreiben
        os.replace(tmp, FILE)
    except BaseException:
        os.unlink(tmp)
        raise
