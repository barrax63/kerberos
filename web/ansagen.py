# SPDX-License-Identifier: AGPL-3.0-or-later
"""Ansagen, Spots und Musik: Namen, Texte, Dateien. Gemeinsam fuer server.py und agent.py.

Eine Datei wird nie ueberschrieben, jede Aufnahme bekommt einen neuen Namen. So klingt eine
zurueckgeholte Version der Einrichtung auch wieder wie damals.
"""
import io
import json
import os
import re
import secrets
import sys
import wave
from datetime import datetime, timezone

import anlage
from lists import clean_name

META = "ansagen.json"
PREFIX = {"ansage": "eigene-", "hinweis": "hinweis-", "spot": "spot-eigen-"}
MUSIC = {"musik": "hold"}  # ein Lied in Stuecken: hold-<Lied * 100 + Nummer>, Lieder ab 10. song-<n> gibt es nur noch von frueher
CODECS = ("g722", "alaw", "ulaw")
RATE, MIN_SECONDS, MAX_SECONDS, MAX_OWN, MAX_TEXT = 16000, 0.3, 120, 400, 1000
MAX_WAV = 44 + MAX_SECONDS * RATE * 2 + 4096


def meta():
    """{Name: {label, text, ...}}"""
    found = anlage.raw(META)
    return {k: v for k, v in found.items() if isinstance(v, dict)} if isinstance(found, dict) else {}


def clean_text(raw):
    return " ".join("".join(c if c.isprintable() else " " for c in str(raw)).split())[:MAX_TEXT]


def samples(data):
    """Prueft die Aufnahme und liefert nur die Tonwerte: 16 Bit, mono, 16 kHz."""
    if len(data) > MAX_WAV:
        raise ValueError("zu gross")
    with wave.open(io.BytesIO(data)) as f:
        if (f.getnchannels(), f.getsampwidth(), f.getframerate()) != (1, 2, RATE):
            raise ValueError("falsches Format")
        raw = f.readframes(MAX_SECONDS * RATE + 1)
    if not MIN_SECONDS * RATE <= len(raw) // 2 <= MAX_SECONDS * RATE:
        raise ValueError("zu kurz oder zu lang")
    return raw


def wav(raw, rate):
    out = io.BytesIO()
    with wave.open(out, "wb") as f:
        f.setparams((1, 2, rate, 0, "NONE", ""))
        f.writeframes(raw)
    return out.getvalue()


def target(name, codec):
    return os.path.join(anlage.SOUNDS, f"{name}.{codec}")


def remember(name, label, text, **more):
    known = meta()
    label, text = clean_name(str(label)), clean_text(text)
    if not label:
        raise ValueError("Name fehlt")
    known[name] = {**known.get(name, {}), **more, "label": label, "text": text}
    anlage.write(anlage.path(META), anlage.dump(known))


def piece_name(prefix, song):
    """Naechstes Stueck eines Lieds, ohne Angabe das erste eines neuen."""
    # Auch Nummern aus alten Versionen sind vergeben, dort soll nie ein anderes Lied erklingen
    old = {s for e in anlage.versions() for s in anlage.sounds_of(e["config"])} if song is None else set()
    used = {int(m[1]) for m in (re.fullmatch(rf"{prefix}-(\d+)", n) for n in {*anlage.available(), *meta(), *old}) if m}
    if song is None:
        song = max([9, *(n // 100 for n in used)]) + 1
        return f"{prefix}-{song * 100 + 1}"
    if type(song) is not int or song < 10 or song * 100 + 1 not in used or song * 100 + 50 in used:
        raise ValueError("unbekanntes Lied")
    return f"{prefix}-{max(n for n in used if n // 100 == song) + 1}"


def add(kind, label, text, user, data, run, song=None):
    """run fuehrt einen Befehl in Asterisk aus. Liefert den Namen der neuen Ansage."""
    raw = samples(data)
    if len(anlage.available()) >= MAX_OWN:
        raise ValueError("zu viele Ansagen")
    name = piece_name(MUSIC[kind], song) if kind in MUSIC else PREFIX[kind] + secrets.token_hex(4)
    source = f"/tmp/{name}.wav16"
    try:
        with open(source, "xb") as f:
            f.write(wav(raw, RATE))
        for codec in CODECS:
            run(f"file convert {source} {target(name, codec)}")
            # alle drei Codecs brauchen 8000 Byte je Sekunde
            if abs(os.path.getsize(target(name, codec)) - len(raw) // 4) > 2000:
                raise OSError("Umwandeln fehlgeschlagen")
            os.chmod(target(name, codec), 0o644)
        remember(name, label, text, time=datetime.now(timezone.utc).isoformat(timespec="seconds"), user=user)
    except BaseException:
        erase(name)
        raise
    finally:
        if os.path.exists(source):
            os.unlink(source)
    return name


def restore(name, label, text, user, files, song=None):
    """Ansage aus einer Sicherung. Liefert ihren Namen hier: derselbe, ausser es gibt darunter schon etwas anderes."""
    if not re.fullmatch(anlage.SOUND, str(name)) or name == "beep" or files.keys() != set(CODECS):
        raise ValueError("ungueltige Ansage")
    size = len(files["alaw"])
    if not MIN_SECONDS * 8000 <= size <= MAX_SECONDS * 8000 + 2000 or any(abs(len(data) - size) > 2000 for data in files.values()):
        raise ValueError("falsche Laenge")
    if name in anlage.available() and song is None:
        with open(target(name, "alaw"), "rb") as f:
            if f.read() == files["alaw"]:
                return name
    if name in anlage.available() or song is not None:
        music = re.fullmatch(r"(hold|song)-\d+", name)
        prefix = next((p for p in PREFIX.values() if name.startswith(p)), PREFIX[kind(name)] if kind(name) in PREFIX else "")
        name = piece_name(music[1], song) if music else prefix + secrets.token_hex(4)
    if len(anlage.available()) >= MAX_OWN:
        raise ValueError("zu viele Ansagen")
    try:
        for codec, data in files.items():
            with open(target(name, codec), "xb") as f:
                f.write(data)
            os.chmod(target(name, codec), 0o644)
        remember(name, label, text, time=datetime.now(timezone.utc).isoformat(timespec="seconds"), user=user)
    except BaseException:
        erase(name)
        raise
    return name


def erase(name):
    for codec in CODECS:
        if os.path.exists(target(name, codec)):
            os.unlink(target(name, codec))


def in_use(name):
    return any(name in anlage.sounds_of(e["config"]) for e in (anlage.active(), anlage.draft()) if e)


def delete(name):
    if name not in anlage.available() or name == "beep" or in_use(name):
        raise ValueError("unbekannt oder in Benutzung")
    erase(name)
    anlage.write(anlage.path(META), anlage.dump({k: v for k, v in meta().items() if k != name}))


def kind(name):
    return ("spot" if name.startswith("spot-") else "musik" if re.match(r"(hold|song)-", name)
            else "technik" if name == "beep" else "ansage")


if __name__ == "__main__":
    # Namen und Texte aus der frueheren texte.json uebernehmen: {Name: [Name, Text]} auf der Standardeingabe
    for known, (title, words) in json.load(sys.stdin).items():
        if known in anlage.available() and known not in meta():
            remember(known, title, words)
