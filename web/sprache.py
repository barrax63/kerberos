# SPDX-License-Identifier: AGPL-3.0-or-later
"""Sprache der Oberflaeche. Im Code stehen deutsche Texte, en.json uebersetzt sie, auch fuer app.js.

tr("Mehr als {0} gehen nicht.", 5) liefert den Text in der Sprache des laufenden Threads.
"""
import json
import os
import re
import threading

NAMES = {"de": "Deutsch", "en": "English"}
CURRENT = threading.local()

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "en.json"), encoding="utf-8") as f:
    TEXTS = {"de": {}, "en": json.load(f)}


def use(language):
    """Gilt fuer diesen Thread, bis zum naechsten Aufruf."""
    CURRENT.language = language if language in NAMES else "de"


def language():
    return getattr(CURRENT, "language", "de")


def tr(text, *values):
    found = TEXTS[language()].get(text, text)
    return re.sub(r"\{(\d)\}", lambda m: str(values[int(m[1])]), found) if values else found


def wanted(header):
    """Aus Accept-Language: die erste Sprache, die es gibt. Wer keine davon nennt, bekommt Englisch."""
    ranked = []
    for index, part in enumerate(header[:200].split(",")):
        name, _, quality = part.strip().partition(";q=")
        ranked.append((-float(quality) if re.fullmatch(r"[01](\.\d{1,3})?", quality) else -1.0, index, name[:2].lower()))
    return next((name for quality, _, name in sorted(ranked) if quality and name in NAMES), "en" if header else "de")
