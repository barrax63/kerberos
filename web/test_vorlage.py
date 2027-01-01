# SPDX-License-Identifier: AGPL-3.0-or-later
"""Eine Einrichtung mit allen Bausteinen und passende Tondateien, fuer die anderen Tests."""
import os

import anlage

# Aufbau wie in Schema 5, mit einer Musik fuer alles
OLD = {
    "schema": 5,
    "fritzbox": "",
    "lines": [],
    "phones": [{"id": "haustelefon", "name": "Haustelefon", "number": "**610"}],
    "pieces": {"hold": [1, 2, 3, 4, 5, 6], "song": [1, 2, 3, 4, 5, 6]},  # Dateien hold-<n> und song-<n>, das erste ist der Anfang
    "spots": ["obst", "audio", "gym", "katze", "einbuergerung"],
    "positions": [["position-start", "position-3", "position-ende"], ["position-4"], ["position-17"]],
    "goodbye": "busy",
    "times": [],
    # Je Anschluss ("default": alle ohne eigene Regel) und Liste: {"": Ablauf, Zeit: abweichender Ablauf}
    "routes": {"default": {"whitelist": {"": "direkt"}, "blacklist": {"": "hotline"}, "unbekannt": {"": "warteschleife"}}},
    "flows": [
        {"id": "direkt", "name": "Direkt durch", "limit": 0, "steps": [
            {"type": "ring", "phone": "haustelefon", "seconds": 60, "music": False},
            {"type": "say", "sounds": ["busy"]}]},
        {"id": "warteschleife", "name": "Warteschleife", "limit": 0, "steps": [
            {"type": "pause", "seconds": 0.5},
            {"type": "say", "sounds": ["welcome", "redirect"]},
            {"type": "ring", "phone": "haustelefon", "seconds": 180, "music": True},
            {"type": "say", "sounds": ["busy"]}]},
        {"id": "hotline", "name": "Hotline", "limit": 600, "steps": [
            {"type": "pause", "seconds": 1},
            {"type": "say", "sounds": ["welcome", "record-warning"]},
            {"type": "pause", "seconds": 1},
            {"type": "record"},
            {"type": "menu", "sound": "menu-select", "invalid": "invalid", "seconds": 5, "tries": 3, "fallback": "1", "keys": {
                "1": [{"type": "say", "sounds": ["redirect"]},
                      {"type": "repeat", "times": 3, "steps": [{"type": "round", "music": "hold"}]},
                      {"type": "music", "music": "hold"},
                      {"type": "say", "sounds": ["busy"]}],
                "2": [{"type": "repeat", "times": 0, "steps": [{"type": "round", "music": "song"}]}]}}]},
        {"id": "voicemail", "name": "Voicemail", "limit": 0, "steps": [
            {"type": "pause", "seconds": 1},
            {"type": "say", "sounds": ["welcome", "record-warning"]},
            {"type": "voicemail", "seconds": 180}]},
    ],
}

FULL = anlage.upgrade(OLD)
SOUNDS = ["beep", *sorted(anlage.sounds_of(FULL)), "redirect"]


def sounds(folder):
    """Legt leere Tondateien an."""
    for name in SOUNDS:
        for codec in ("g722", "alaw", "ulaw"):
            with open(os.path.join(folder, f"{name}.{codec}"), "wb") as f:
                f.write(b"x" * 8000)
