#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Einrichtung der Telefonanlage: pruefen, beschreiben, in Asterisk-Dateien uebersetzen.

Gemeinsam fuer server.py (prueft und zeigt an) und agent.py (prueft noch einmal und
schreibt). Die Einrichtung besteht nur aus den Bausteinen in STEPS, freien Dialplan
gibt es nicht. Ids, Nummern und Tonnamen sind eng begrenzt, denn sie landen in
Asterisk-Dateien. Namen sind frei, landen dort aber nie. Kennwoerter stehen getrennt in
zugang.json, die der Webprozess nicht lesen kann; die Einrichtung nennt nur ihre Kennzeichen.

Direkt aufgerufen (docker-entrypoint.sh) erzeugt es die Dateien vor dem Start von Asterisk.
"""
import hashlib
import ipaddress
import json
import os
import random
import re
import secrets
import sys
import tempfile
import time
from datetime import date, datetime, timezone

import system
from sprache import tr


FOLDER = system.FOLDER
SOUNDS = os.environ.get("SOUNDS_DIR", "/var/lib/asterisk/sounds/de")
# Eingebunden von extensions.conf, musiconhold.conf und pjsip.conf
FRITZBOX = "fritzbox"  # Vorsilbe ihrer Abschnitte in pjsip, bei weiteren Gegenstellen das Kennzeichen
DIALPLAN, MUSIC, SIP = "ablaeufe.conf", "musik.conf", "anschluesse.conf"
SWITCHES, FOREVER = "schalter.conf", 9999999999  # bis wann jeder Schalter an ist (Unix-Zeit), liest der Waehlplan bei jedem Anruf
MAX_LINES, MAX_BOXES = 5, 2
# Interne Nummern. **7xx waehlt auf der Fritzbox das Telefonbuch, also nach draussen und auf eigene Kosten.
# Andere Anlagen: zwei bis vier Ziffern, ohne 0 am Anfang (Amt) und ohne 110, 112 und dergleichen
INTERNAL, OTHER_INTERNAL = r"\*\*[1-689][0-9]{0,2}", r"\*\*[1-689][0-9]{0,2}|(?!11[0-9]$)[1-9][0-9]{1,3}"
SCHEMA, KEEP, MAX_BYTES = 9, 50, 200 * 1024
ROUTES = {"whitelist": "Whitelist", "blacklist": "Blacklist", "unbekannt": "Alle anderen"}
NOTICES = re.compile(r"record-warning|hinweis-[0-9a-f]{8}")  # Ansagen, die auf die Aufzeichnung hinweisen, siehe ansagen.py
NOW = "${STRFTIME(,,%s.%3q)}"  # EPOCH mit Bruchteilen, damit ein Spot nicht kurz vor Schluss abbricht
MIXES, MAX_MIXES, MAX_CLASSES = 12, 60, 600  # Mischungen je Wiedergabeliste mindestens und hoechstens, insgesamt (auch fuer alte Anrufe)
ORDERS = {"songs": "zufällig, Lieder am Stück", "list": "der Reihe nach", "shuffle": "zufällig", "once": "der Reihe nach, nur einmal"}
MAX_STEPS, MAX_DEPTH = 200, 4

# Grundeinrichtung ohne eine einzige Ansage: Alle Anrufe klingeln durch, die Blacklist wird abgewiesen
DEFAULT = {
    "schema": SCHEMA,
    "fritzbox": "",
    "boxes": [],  # weitere Gegenstellen im Heimnetz. Anschluesse und Telefone nennen ihre in box, "" ist die Fritzbox
    "lines": [],
    "phones": [{"id": "haustelefon", "name": "Haustelefon", "number": "**610", "box": ""}],
    "lists": [],  # Wiedergabelisten, siehe lists_problems()
    "times": [],
    "cases": [],  # Prueffaelle, siehe probelauf.py
    # Je Anschluss ("default": alle ohne eigene Regel) und Liste: {"": Ablauf, Zeit: abweichender Ablauf}
    "routes": {"default": {"whitelist": {"": "direkt"}, "blacklist": {"": "abweisen"}, "unbekannt": {"": "direkt"}}},
    "flows": [
        {"id": "direkt", "name": "Direkt durch", "limit": 0, "end": [], "steps": [{"type": "ring", "phones": ["haustelefon"], "seconds": 60, "list": "", "busy": []}]},
        {"id": "abweisen", "name": "Abweisen", "limit": 0, "end": [], "steps": [{"type": "pause", "seconds": 1}]},
    ],
}

STEPS = {
    "say": {"sounds"}, "pause": {"seconds"}, "ring": {"phones", "seconds", "list", "busy"}, "record": {"mail"}, "voicemail": {"seconds"},
    "menu": {"sound", "seconds", "tries", "fallback", "keys", "none", "wrong"},
    "play": {"list", "amount", "count"}, "repeat": {"times", "steps"}, "back": set(),
    "switch": {"by", "ways", "else"}, "flow": {"flow"}, "hangup": set(),
}


def inner(step):
    """Alle Listen von Bausteinen, die in einem Baustein stecken."""
    return [step.get("steps", []), step.get("busy", []), *step.get("keys", {}).values(), step.get("none", []), step.get("wrong", []),
            *(way["steps"] for way in step.get("ways", [])), step.get("else", [])]


def every_step(flow):
    """Alle Bausteine eines Ablaufs, auch verschachtelte und die am Ende der Hoechstdauer."""
    waiting = [*flow["steps"], *flow["end"]]
    while waiting:
        step = waiting.pop(0)
        yield step
        waiting[:0] = [s for steps in inner(step) for s in steps]


# ---- Pruefen ----

class Invalid(Exception):
    """Aufbau falsch, kann nicht aus der Oberflaeche stammen."""


def need(condition, text):
    if not condition:
        raise Invalid(text)


def whole(value, low, high):
    return type(value) is int and low <= value <= high


def matches(pattern, value):
    return isinstance(value, str) and re.fullmatch(pattern, value, re.ASCII) is not None


ID, SOUND = r"[a-z][a-z0-9-]{0,30}", r"[a-z0-9-]{1,60}"


def check(config, sounds=None):
    """Liefert verstaendliche Maengel. sounds: vorhandene Ansagen, None prueft sie nicht.
    Falscher Aufbau ist ein Mangel, mehr wird dann nicht geprueft."""
    try:
        return structure(config, sounds)
    except Invalid as err:
        return [str(err)]
    except RecursionError:
        return [tr("Die Einrichtung ist zu tief verschachtelt.")]


def fields(value, wanted, what):
    need(isinstance(value, dict) and value.keys() == wanted, tr("{0}: Aufbau ungültig.", what))


def name_ok(value):
    return isinstance(value, str) and 0 < len(value) <= 60 and value == value.strip() and value.isprintable()


def private_address(value):
    """Nur das Heimnetz: Sonst liesse sich die Anmeldung zu einem fremden Server umleiten."""
    if value == "fritz.box":
        return True
    try:
        address = ipaddress.IPv4Address(value)
    except ValueError:
        return False
    return address.is_private and not (address.is_loopback or address.is_unspecified or address.is_link_local)


def user_ok(value):
    return matches(r"[A-Za-z0-9][A-Za-z0-9._-]{1,31}", value) and not re.fullmatch(r"leitung\d", value)


def password_ok(value):
    return isinstance(value, str) and 0 < len(value) <= 128 and value.isprintable() and value == value.strip() and "\\" not in value


def line_title(line):
    return line["name"] or tr("Anschluss {0}", line['id'])


def lines_problems(config):
    problems, lines = [], config["lines"]
    need(isinstance(config["fritzbox"], str) and isinstance(lines, list) and len(lines) <= MAX_LINES, tr("Anschlüsse: Aufbau ungültig."))
    if config["fritzbox"] and not private_address(config["fritzbox"]):
        problems.append(tr("Die Adresse der Fritzbox muss eine IPv4-Adresse im Heimnetz sein, zum Beispiel 192.168.178.1."))
    boxes = config["boxes"]
    need(isinstance(boxes, list) and len(boxes) <= MAX_BOXES, tr("Gegenstellen: Aufbau ungültig."))
    for box in boxes:
        fields(box, {"id", "name", "address"}, tr("Gegenstelle"))
        need(matches(ID, box["id"]) and box["id"] != FRITZBOX and name_ok(box["name"]) and isinstance(box["address"], str), tr("Gegenstelle: Name ungültig."))
        if box["address"] == "fritz.box" or not private_address(box["address"]):
            problems.append(tr("{0}: Die Adresse muss eine IPv4-Adresse im Heimnetz sein, zum Beispiel 192.168.178.20.", box["name"]))
    need(len({box["id"] for box in boxes}) == len(boxes), tr("Eine Gegenstelle ist doppelt."))
    # An der Adresse erkennt Asterisk, wer anruft
    if len({config["fritzbox"], *(box["address"] for box in boxes)}) != len(boxes) + 1:
        problems.append(tr("Zwei Gegenstellen haben dieselbe Adresse."))
    for line in lines:
        fields(line, {"id", "name", "user", "password", "box"}, tr("Anschluss"))
        need(isinstance(line["box"], str) and line["box"] in {"", *(box["id"] for box in boxes)}, tr("Die Gegenstelle fehlt."))
        need(whole(line["id"], 1, MAX_LINES) and (line["name"] == "" or name_ok(line["name"])), tr("Anschluss: Name ungültig."))
        need(line["password"] == "" or matches(r"[0-9a-f]{8}", line["password"]), tr("Anschluss: Kennwort ungültig."))
        if not user_ok(line["user"]):
            need(isinstance(line["user"], str), tr("Anschluss: Benutzername ungültig."))
            problems.append(tr("{0}: Der Benutzername darf nur aus 2 bis 32 Buchstaben, Ziffern, Punkt, Binde- und Unterstrich bestehen.", line_title(line)))
    for keys, text in (("id",), tr("Ein Anschluss ist doppelt.")), (("box", "user"), tr("Zwei Anschlüsse haben denselben Benutzernamen. Jeder braucht ein eigenes IP-Telefon.")):
        if len({tuple(line[key] for key in keys) for line in lines}) != len(lines):
            problems.append(text)
    if any(not line["box"] for line in lines) and not config["fritzbox"]:
        problems.append(tr("Die Adresse der Fritzbox fehlt."))
    return problems


def list_sounds(entry):
    return [s for group in (entry, *entry["inserts"]) for item in group["items"] for s in item]


def lists_problems(config):
    """Wiedergabeliste: items sind Titel, jeder eine Folge von Tondateien. inserts streuen nach jedem every-ten Titel etwas ein."""
    lists, problems = config["lists"], []
    need(isinstance(lists, list) and len(lists) <= 30, tr("Wiedergabelisten: Aufbau ungültig."))

    def items_ok(items, title):
        need(isinstance(items, list) and len(items) <= 100 and all(isinstance(i, list) and 0 < len(i) <= 5 and all(matches(SOUND, s) for s in i) for i in items),
             tr("{0}: Titel ungültig oder nicht ausgewählt.", title))
        if not items:
            problems.append(tr("{0}: Die Liste ist leer.", title))
    for entry in lists:
        fields(entry, {"id", "name", "order", "first", "items", "inserts"}, tr("Wiedergabeliste"))
        need(matches(ID, entry["id"]) and name_ok(entry["name"]), tr("Wiedergabeliste: Name ungültig."))
        need(entry["order"] in ("songs", "list", "shuffle") and type(entry["first"]) is bool, tr("{0}: Reihenfolge ungültig.", entry['name']))
        items_ok(entry["items"], entry["name"])
        need(isinstance(entry["inserts"], list) and len(entry["inserts"]) <= 4, tr("{0}: Einlagen ungültig.", entry['name']))
        for insert in entry["inserts"]:
            fields(insert, {"every", "order", "items"}, tr("{0}, Einlage", entry["name"]))
            need(whole(insert["every"], 1, 50) and insert["order"] in ("list", "shuffle", "once"), tr("{0}: Einlage ungültig.", entry['name']))
            items_ok(insert["items"], tr("{0}, Einlage", entry["name"]))
    need(len({entry["id"] for entry in lists}) == len(lists), tr("Eine Wiedergabeliste ist doppelt."))
    return problems


# Wann eine Zeit gilt: jede Woche, an bestimmten Tagen oder solange jemand den Schalter umgelegt hat
TIMES = {"week": {"days", "from", "to"}, "dates": {"ranges"}, "manual": set()}


def date_ok(value):
    if not matches(r"20[0-9]{2}-[0-9]{2}-[0-9]{2}", value):
        return False
    try:
        return bool(date.fromisoformat(value))
    except ValueError:
        return False


def times_problems(config):
    times, problems = config["times"], []
    need(isinstance(times, list) and len(times) <= 10, tr("Zeiten: Aufbau ungültig."))
    for entry in times:
        kind = entry.get("kind") if isinstance(entry, dict) else None
        need(isinstance(kind, str) and kind in TIMES, tr("Zeiten: Aufbau ungültig."))
        fields(entry, {"id", "name", "kind"} | TIMES[kind], tr("Zeit"))
        need(matches(ID, entry["id"]) and name_ok(entry["name"]), tr("Zeit: Name ungültig."))
        if kind == "dates":
            ranges = entry["ranges"]
            need(isinstance(ranges, list) and len(ranges) <= 40 and all(isinstance(r, list) and len(r) == 2 and all(map(date_ok, r)) for r in ranges), tr("Zeit: Tage ungültig."))
            if not ranges:
                problems.append(tr("{0}: Bitte mindestens einen Tag wählen.", entry['name']))
            if any(first > last for first, last in ranges):
                problems.append(tr("{0}: Ein Zeitraum endet vor seinem Anfang.", entry['name']))
        if kind != "week":
            continue
        need(all(matches(r"([01][0-9]|2[0-3]):[0-5][0-9]", entry[k]) for k in ("from", "to")), tr("Zeit: Uhrzeit ungültig."))
        days = entry["days"]
        need(isinstance(days, list) and all(whole(d, 1, 7) for d in days) and days == sorted(set(days)), tr("Zeit: Tage ungültig."))
        if not days:
            problems.append(tr("{0}: Bitte mindestens einen Tag wählen.", entry['name']))
    need(len({entry["id"] for entry in times}) == len(times), tr("Eine Zeit ist doppelt."))
    return problems


WHEN = {"list", "line", "at", "manual", "keys", "phones", "dice", "flow"}


def when_ok(when):
    """Lage eines gedachten Anrufs. Kennzeichen duerfen ins Leere zeigen, geloeschte Schalter sind aus."""
    def moment(value):
        try:
            return matches(r"20[0-9]{2}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}", value) and bool(datetime.fromisoformat(value))
        except ValueError:
            return False
    return (isinstance(when, dict) and set(when) == WHEN and isinstance(when["list"], str) and when["list"] in ROUTES and matches(r"[1-9]", when["line"]) and moment(when["at"])
            and isinstance(when["manual"], list) and len(when["manual"]) <= 10 and all(matches(ID, m) for m in when["manual"]) and matches(r"[0-9*#]{0,20}", when["keys"])
            and isinstance(when["phones"], str) and when["phones"] in ("answered", "noanswer", "busy") and whole(when["dice"], 1, 100) and (when["flow"] == "" or matches(ID, when["flow"])))


def cases_problems(config):
    cases = config["cases"]
    need(isinstance(cases, list) and len(cases) <= 30, tr("Prüffälle: Aufbau ungültig."))
    for case in cases:
        fields(case, {"id", "name", "when", "expect"}, tr("Prüffall"))
        need(matches(ID, case["id"]) and name_ok(case["name"]), tr("Prüffall: Name ungültig."))
        expect = case["expect"]
        fields(expect, {"ends", "rings", "recorded"}, tr("Prüffall"))
        need(when_ok(case["when"]) and expect["ends"] in ("talk", "voicemail", "hangup") and type(expect["recorded"]) is bool
             and isinstance(expect["rings"], list) and len(expect["rings"]) <= 20 and all(matches(ID, p) for p in expect["rings"]), tr("Prüffälle: Aufbau ungültig."))
    need(len({case["id"] for case in cases}) == len(cases), tr("Ein Prüffall ist doppelt."))
    return []


def structure(config, sounds):
    problems = []
    fields(config, set(DEFAULT), tr("Einrichtung"))
    need(type(config["schema"]) is int and config["schema"] == SCHEMA, tr("Diese Einrichtung stammt aus einer anderen Version von Kerberos."))
    need(len(json.dumps(config)) <= MAX_BYTES, tr("Die Einrichtung ist zu groß."))
    problems += lines_problems(config)
    phones, flows, boxes = config["phones"], config["flows"], {"", *(box["id"] for box in config["boxes"])}
    need(isinstance(phones, list) and len(phones) <= 20 and isinstance(flows, list) and 0 < len(flows) <= 30, tr("Zu viele oder keine Abläufe."))
    for phone in phones:
        fields(phone, {"id", "name", "number", "box"}, tr("Haustelefon"))
        need(matches(ID, phone["id"]) and name_ok(phone["name"]), tr("Haustelefon: Name ungültig."))
        need(isinstance(phone["box"], str) and phone["box"] in boxes, tr("Die Gegenstelle fehlt."))
        if phone["box"] and not matches(OTHER_INTERNAL, phone["number"]):
            problems.append(tr("{0}: Nur interne Nummern mit zwei bis vier Ziffern sind erlaubt, ohne 0 am Anfang und keine Notrufe.", phone["name"]))
        elif not phone["box"] and not matches(INTERNAL, phone["number"]):
            problems.append(tr("{0}: Nur interne Nummern wie **610 sind erlaubt, keine Kurzwahlen (**7…).", phone['name']))
    problems += lists_problems(config)
    problems += times_problems(config)
    problems += cases_problems(config)
    lists = {entry["id"] for entry in config["lists"]}
    used = {s for entry in config["lists"] for s in list_sounds(entry)}
    known = {phone["id"] for phone in phones}
    need(len(known) == len(phones), tr("Ein Haustelefon ist doppelt."))
    ids = set()
    for flow in flows:
        fields(flow, {"id", "name", "limit", "end", "steps"}, tr("Ablauf"))
        need(matches(ID, flow["id"]) and flow["id"] not in ids and name_ok(flow["name"]), tr("Ablauf: Name ungültig oder doppelt."))
        need(whole(flow["limit"], 0, 3600), tr("Ablauf: Höchstdauer ungültig."))
        ids.add(flow["id"])
        seen, fresh = {"count": 0, "lists": lists, "record": False, "flows": {f.get("id") for f in flows if isinstance(f, dict) and isinstance(f.get("id"), str)},
                       "time": {t["id"] for t in config["times"]}, "line": {str(line["id"]) for line in config["lines"]}, "list": set(ROUTES)}, {"warned": False, "record": False, "said": False, "menu": False, "ending": False}
        walk(flow, flow["steps"], known, problems, used, seen, dict(fresh), 0, False)
        need(isinstance(flow["end"], list), tr("Ablauf: Aufbau ungültig."))
        if flow["end"]:
            # Wann die Hoechstdauer zuschlaegt, ist offen: Es kann schon aufgezeichnet werden
            walk(flow, flow["end"], known, problems, used, seen, {**fresh, "record": seen["record"], "ending": True}, 0, False)
        if flow["limit"] and flow["limit"] < 30:
            problems.append(tr("{0}: Die Höchstdauer muss mindestens 30 Sekunden sein.", flow['name']))
    problems += circles(flows)
    times, lines, routes = {t["id"] for t in config["times"]}, {str(line["id"]) for line in config["lines"]}, config["routes"]
    need(isinstance(routes, dict) and "default" in routes and routes.keys() <= lines | {"default"}, tr("Zuordnung: Anschluss fehlt."))
    for rule in routes.values():
        fields(rule, set(ROUTES), tr("Zuordnung"))
        for choice in rule.values():
            need(isinstance(choice, dict) and "" in choice and choice.keys() <= times | {""}, tr("Zuordnung: Zeit fehlt."))
            need(all(isinstance(v, str) and v in ids for v in choice.values()), tr("Zuordnung: Ablauf fehlt."))
    if sounds is not None:
        problems += [tr("Die Ansage „{0}“ fehlt.", name) for name in sorted(used - set(sounds))]
    return list(dict.fromkeys(problems))


def circles(flows):
    """Spruenge im Kreis: Jeder Ablauf beginnt seine Hoechstdauer neu, so ein Anruf endete nie."""
    jumps = {flow["id"]: {s["flow"] for s in every_step(flow) if s["type"] == "flow"} for flow in flows}
    found = []
    for flow in flows:
        reached, waiting = set(), set(jumps[flow["id"]])
        while waiting:
            target = waiting.pop()
            reached.add(target)
            waiting |= jumps[target] - reached
        if flow["id"] in reached:
            found.append(tr("{0}: Dieser Ablauf springt über andere wieder zu sich selbst.", flow['name']))
    return found


def endless(title, flow, state, last, problems):
    if not last:
        problems.append(tr("{0}: Nach etwas Endlosem kommt nichts mehr, es muss am Ende stehen und darf nicht wiederholt werden.", title))
    if state["ending"]:
        problems.append(tr("{0}: Nach der Höchstdauer darf nichts Endloses laufen.", title))
    elif not flow["limit"]:
        problems.append(tr("{0}: Ohne Ende geht nur mit einer Höchstdauer.", title))


def walk(flow, steps, phones, problems, used, seen, state, depth, looped):
    """Liefert True, wenn es nach dieser Liste nicht weitergeht."""
    title, ended = flow["name"], False
    need(isinstance(steps, list) and depth <= MAX_DEPTH, tr("{0}: Aufbau ungültig.", title))
    if not steps:
        problems.append(tr("{0}: Ein Abschnitt ist leer.", title))
    for index, step in enumerate(steps):
        seen["count"] += 1
        need(seen["count"] <= MAX_STEPS, tr("{0}: zu viele Bausteine.", title))
        kind = step.get("type") if isinstance(step, dict) else None
        need(isinstance(kind, str) and kind in STEPS, tr("{0}: unbekannter Baustein.", title))
        fields(step, STEPS[kind] | {"type"}, title)
        last = index == len(steps) - 1
        if ended and steps[index - 1]["type"] in ("hangup", "flow", "switch"):
            problems.append(tr("{0}: Ein Baustein steht hinter einem, nach dem nichts mehr kommt.", title))
        sound = lambda v: need(matches(SOUND, v), tr("{0}: Ansage ungültig oder nicht ausgewählt.", title)) or used.add(v)
        if kind == "say":
            need(isinstance(step["sounds"], list) and 0 < len(step["sounds"]) <= 20, tr("{0}: Ansage fehlt.", title))
            for value in step["sounds"]:
                sound(value)
            state["said"] = True
            state["warned"] |= any(NOTICES.fullmatch(v) for v in step["sounds"])
        elif kind == "pause":
            need(type(step["seconds"]) in (int, float) and 0.1 <= step["seconds"] <= 60, tr("{0}: Eine Pause dauert 0,1 bis 60 Sekunden.", title))
        elif kind == "ring":
            need(isinstance(step["phones"], list) and all(isinstance(p, str) and p in phones for p in step["phones"]), tr("{0}: Das Haustelefon, das hier klingeln soll, gibt es nicht.", title))
            need(len(set(step["phones"])) == len(step["phones"]) <= 10 and type(step["seconds"]) is int, tr("{0}: Klingeln ungültig.", title))
            need(isinstance(step["list"], str) and step["list"] in {"", *seen["lists"]}, tr("{0}: Die Wiedergabeliste gibt es nicht.", title))
            need(isinstance(step["busy"], list), tr("{0}: Aufbau ungültig.", title))
            if not step["phones"]:
                problems.append(tr("{0}: Bitte mindestens ein Haustelefon auswählen.", title))
            if step["busy"]:
                walk(flow, step["busy"], phones, problems, used, seen, dict(state), depth + 1, False)
            if not 10 <= step["seconds"] <= 600:
                problems.append(tr("{0}: Klingeln dauert 10 bis 600 Sekunden.", title))
        elif kind == "record":
            need(type(step["mail"]) is bool, tr("{0}: Aufzeichnen ungültig.", title))
            if not state["warned"]:
                problems.append(tr("{0}: Vor der Aufzeichnung muss der Hinweis darauf laufen.", title))
            if state["record"] or looped:
                problems.append(tr("{0}: Ein Anruf kann nur einmal aufgezeichnet werden.", title))
            state["record"] = seen["record"] = True
        elif kind == "voicemail":
            need(whole(step["seconds"], 10, 600), tr("{0}: Eine Nachricht dauert höchstens 10 bis 600 Sekunden.", title))
            used.add("beep")
            if not state["said"]:
                problems.append(tr("{0}: Vor der Voicemail muss eine Ansage laufen.", title))
            if looped:
                problems.append(tr("{0}: Eine Voicemail darf nicht wiederholt werden.", title))
            state["record"] = seen["record"] = True
        elif kind == "switch":
            need(step["by"] in ("time", "list", "line", "random") and isinstance(step["ways"], list) and 0 < len(step["ways"]) <= 12, tr("{0}: Weiche ungültig.", title))
            states, chosen, total = [], [], 0
            for way in step["ways"]:
                fields(way, {"when", "steps"}, tr("{0}, Weiche", title))
                if step["by"] == "random":
                    need(whole(way["when"], 1, 100), tr("{0}: Ein Anteil liegt zwischen 1 und 100 Prozent.", title))
                    total += way["when"]
                else:
                    need(isinstance(way["when"], str) and way["when"] in seen[step["by"]] and way["when"] not in chosen, tr("{0}: Bei einer Weiche fehlt die Auswahl, oder sie ist doppelt.", title))
                    chosen.append(way["when"])
            if total > 100:
                problems.append(tr("{0}: Die Anteile der Weiche ergeben zusammen mehr als 100 Prozent.", title))
            for steps_ in (*(way["steps"] for way in step["ways"]), step["else"]):
                need(isinstance(steps_, list), tr("{0}: Aufbau ungültig.", title))
                branch = dict(state)
                # Ein leerer Weg geht einfach beim naechsten Baustein weiter
                if not steps_ or not walk(flow, steps_, phones, problems, used, seen, branch, depth + 1, looped):
                    states.append(branch)
            ended = not states
            for branch_key, join in (("warned", all), ("said", all), ("record", any)):
                state[branch_key] = join(s[branch_key] for s in states)
        elif kind == "flow":
            need(isinstance(step["flow"], str) and step["flow"] in seen["flows"], tr("{0}: Der Ablauf, zu dem es gehen soll, fehlt.", title))
            ended = True
        elif kind == "hangup":
            ended = True
        elif kind == "back":
            if not state["menu"] or looped or not last:
                problems.append(tr("{0}: Zurück zum Menü geht nur am Ende einer Taste.", title))
            if not flow["limit"] or state["ending"]:
                problems.append(tr("{0}: Zurück zum Menü braucht eine Höchstdauer, sonst endet der Anruf nie.", title))
            ended = True
        elif kind == "play":
            need(isinstance(step["list"], str) and step["list"] in seen["lists"], tr("{0}: Bitte eine Wiedergabeliste auswählen.", title))
            need(step["amount"] in ("pieces", "minutes", "endless") and whole(step["count"], 1, 100), tr("{0}: Abspielen ungültig.", title))
            if step["amount"] == "endless":
                endless(title, flow, state, last and not looped, problems)
                ended = True
        elif kind == "repeat":
            need(whole(step["times"], 0, 50), tr("{0}: Wiederholung ungültig.", title))
            if walk(flow, step["steps"], phones, problems, used, seen, state, depth + 1, True):
                problems.append(tr("{0}: Was wiederholt wird, darf den Anruf nicht beenden oder woanders hinführen.", title))
            if step["times"] == 0:
                endless(title, flow, state, last, problems)
                # Sonst raste die Schleife im Kreis, sobald eine Datei fehlt
                if not any(s["type"] == "play" or s["type"] == "pause" and s["seconds"] >= 1 for s in step["steps"]):
                    problems.append(tr("{0}: Eine endlose Wiederholung braucht eine Wiedergabeliste oder eine Pause ab einer Sekunde.", title))
        elif kind == "menu":
            sound(step["sound"])
            need(whole(step["seconds"], 1, 30) and whole(step["tries"], 1, 10), tr("{0}: Menü ungültig.", title))
            need(isinstance(step["keys"], dict) and step["keys"] and all(matches(r"[0-9*#]", k) for k in step["keys"]), tr("{0}: Tasten ungültig.", title))
            need(isinstance(step["fallback"], str) and step["fallback"] in {"", *step["keys"]} and isinstance(step["none"], list) and isinstance(step["wrong"], list), tr("{0}: Im Menü fehlt, was ohne Taste passiert.", title))
            if not last or looped:
                problems.append(tr("{0}: Ein Menü muss am Ende stehen und darf nicht wiederholt werden.", title))
            ended = True
            for branch in (*step["keys"].values(), *(b for b in (step["none"], step["wrong"]) if b)):
                walk(flow, branch, phones, problems, used, seen, {**state, "menu": True}, depth + 1, False)
    return ended


def step_sounds(flow):
    for step in every_step(flow):
        if step["type"] == "say":
            yield from step["sounds"]
        elif step["type"] == "menu":
            yield step["sound"]


def sounds_of(config):
    """Alle Tondateien, auf die sich eine Einrichtung bezieht."""
    return {s for flow in config["flows"] for s in step_sounds(flow)} | {s for entry in config["lists"] for s in list_sounds(entry)}


def available():
    """Ansagen, die es in allen drei Codecs gibt."""
    try:
        names = os.listdir(SOUNDS)
    except OSError:
        return set()
    by_codec = [{n[:-len(e)] for n in names if n.endswith(e)} for e in (".g722", ".alaw", ".ulaw")]
    return set.intersection(*by_codec)


def unannounced(flow):
    """Voicemail ohne Hinweis seit dem letzten Klingeln. Gehoert nicht in check(): Eine aeltere Version,
    die schon laeuft, soll gueltig bleiben, nur neu veroeffentlichen laesst sie sich so nicht."""
    class Missing(Exception):
        pass

    def walk(steps, told):
        """Ob der Hinweis danach gilt. Endet der Weg vorher, ist nichts mehr zu beanstanden."""
        for step in steps:
            kind = step["type"]
            if kind == "say":
                told = told or any(NOTICES.fullmatch(s) for s in step["sounds"])
            elif kind == "ring":
                told = False
                walk(step["busy"], False)
            elif kind == "voicemail" and not told:
                raise Missing
            elif kind == "repeat":
                told = walk(step["steps"], told)
            elif kind == "menu":
                for branch in inner(step):
                    walk(branch, told)
                return True
            elif kind == "switch":
                told = all([walk(branch, told) for branch in (*(way["steps"] for way in step["ways"]), step["else"])])
            elif kind in ("flow", "hangup", "back"):
                return True
        return told
    try:
        walk(flow["steps"], False), walk(flow["end"], False)
    except Missing:
        return True
    return False


def hints(config):
    """Erlaubt, aber vielleicht nicht gewollt: Nach der Voicemail klingelt noch ein Telefon, oder ein Gespraech geht per E-Mail raus."""
    flows = {flow["id"]: flow for flow in config["flows"]}

    def rings(steps, left, mail):
        """(klingelt es danach, kann es mit dem Gesuchten dahinter weitergehen), None statt des zweiten: hier ist Schluss.
        Gesucht ist die Voicemail oder, mit mail, eine Aufnahme fuer die E-Mail. Sie endet an der Voicemail."""
        found = False
        for step in steps:
            kind, branches = step["type"], []
            if kind == "ring":
                found |= left
                branches = [rings(step["busy"], left, mail)]
            elif kind == "voicemail":
                left = not mail
            elif kind == "record":
                left = left or mail and step["mail"]
            elif kind == "repeat":
                branches = [rings(step["steps"], left, mail)]
                left = bool(branches[0][1])
            elif kind == "menu":
                return found or any(rings(branch, left, mail)[0] for branch in inner(step)), None
            elif kind == "flow":
                return found or left and rings(flows[step["flow"]]["steps"], True, mail)[0], None
            elif kind in ("hangup", "back"):
                return found, None
            elif kind == "switch":
                branches = [rings(branch, left, mail) for branch in (*(way["steps"] for way in step["ways"]), step["else"])]
                going = [after for _, after in branches if after is not None]
                if not going:
                    return found or any(hit for hit, _ in branches), None
                left = any(going)
            found |= any(hit for hit, _ in branches)
        return found, left

    texts = (tr("{0}: Nach der Voicemail klingelt noch ein Telefon, sobald der Anrufer # drückt oder schweigt. Soll es das nicht, gehört „Auflegen“ dahinter."),
             tr("{0}: Nach „Aufzeichnen“ klingelt ein Telefon. Auch das Gespräch wird dann per E-Mail verschickt."))
    return [text.replace("{0}", flow["name"]) for flow in config["flows"] for mail, text in enumerate(texts) if rings(flow["steps"], False, mail)[0] or rings(flow["end"], False, mail)[0]]


def mails_recordings(config):
    return any(step["type"] == "record" and step["mail"] for flow in config["flows"] for step in every_step(flow))


def box_names(config):
    return {"": "Fritzbox", **{box["id"]: box["name"] for box in config["boxes"]}}


def silent_phones(config):
    """Telefone, die klingeln sollen, aber an einer Gegenstelle ohne Anschluss haengen."""
    with_line, wanted = {line["box"] for line in config["lines"]}, {p for flow in config["flows"] for s in every_step(flow) if s["type"] == "ring" for p in s["phones"]}
    return [p for p in config["phones"] if config["lines"] and p["id"] in wanted and p["box"] not in with_line]


def problems(config, known=None):
    """Alles, was gegen eine Veroeffentlichung spricht. known: Kennzeichen vorhandener Kennwoerter."""
    sounds = available()
    return check(config, sounds) or [
        *(tr("{0}: An „{1}“ fehlt noch ein Anschluss, deshalb kann dort nichts klingeln.", phone["name"], box_names(config)[phone["box"]]) for phone in silent_phones(config)),
        *(tr("{0}: Vor der Voicemail muss eine Ansage mit Hinweis auf die Aufzeichnung laufen, nach dem letzten Klingeln.", flow['name'])
          for flow in config["flows"] if unannounced(flow)),
        *(tr("{0}: Das Kennwort fehlt.", line_title(line)) for line in config["lines"] if known is not None and line["password"] not in known)]


# ---- Beschreiben, fuer Anzeige und Vergleich ----

def duration(seconds):
    if seconds >= 60 and seconds % 60 == 0:
        return tr("1 Minute") if seconds == 60 else tr("{0} Minuten", seconds // 60)
    return tr("1 Sekunde") if seconds == 1 else tr("{0} Sekunden", str(seconds).replace(".", tr(",")))


def days_text(days):
    known = {(1, 2, 3, 4, 5, 6, 7): tr("täglich"), (1, 2, 3, 4, 5): tr("montags bis freitags"), (6, 7): tr("samstags und sonntags")}
    return known.get(tuple(days)) or ", ".join((tr("Mo"), tr("Di"), tr("Mi"), tr("Do"), tr("Fr"), tr("Sa"), tr("So"))[d - 1] for d in days)


def time_text(entry):
    if entry["kind"] == "manual":
        return tr("{0}: Schalter, von Hand", entry["name"])
    if entry["kind"] == "dates":
        shown = lambda day: date.fromisoformat(day).strftime(tr("%d.%m.%Y"))
        return f"{entry['name']}: " + ", ".join(shown(first) if first == last else tr("{0} bis {1}", shown(first), shown(last)) for first, last in entry["ranges"])
    return tr("{0}: {1} {2} bis {3} Uhr", entry["name"], days_text(entry["days"]), entry["from"], entry["to"])


def case_text(config, when):
    """Die Lage eines gedachten Anrufs in Worten."""
    names, line = {t["id"]: t["name"] for t in config["times"]}, next((entry for entry in config["lines"] if str(entry["id"]) == when["line"]), None)
    on, flow = [names[m] for m in when["manual"] if m in names], next((f["name"] for f in config["flows"] if f["id"] == when["flow"]), "")
    return ", ".join(filter(None, (
        tr(ROUTES[when["list"]]), line_title(line) if line and len(config["lines"]) > 1 else "", datetime.fromisoformat(when["at"]).strftime(tr("%d.%m.%Y, %H:%M Uhr")),
        tr("eingeschaltet: {0}", " + ".join(on)) if on else "", tr("Tasten {0}", when["keys"]) if when["keys"] else "",
        {"answered": tr("jemand hebt ab"), "noanswer": tr("niemand hebt ab"), "busy": tr("besetzt")}[when["phones"]], tr("ab Ablauf „{0}“", flow) if flow else "")))


def describe(config, label=lambda name: name):
    """[{title, lines: [[Tiefe, Text]]}], nur fuer geprueften Aufbau. key benennt die festen Abschnitte, flow einen Ablauf."""
    phones = {p["id"]: p["name"] for p in config["phones"]}
    lists = {entry["id"]: entry["name"] for entry in config["lists"]}

    def lines(steps, depth):
        for step in steps:
            kind = step["type"]
            if kind == "say":
                yield depth, tr("Ansage: ") + ", ".join(label(s) for s in step["sounds"])
            elif kind == "pause":
                yield depth, tr("Pause, {0}", duration(step['seconds']))
            elif kind == "ring":
                heard = tr("„{0}“", lists[step["list"]]) if step["list"] else tr("das Freizeichen")
                who, long = tr(" und ").join(phones[p] for p in step["phones"]), duration(step["seconds"])
                yield depth, tr("{0} klingeln, bis zu {1}, der Anrufer hört {2}", who, long, heard) if len(step["phones"]) > 1 else \
                    tr("{0} klingelt, bis zu {1}, der Anrufer hört {2}", who, long, heard)
                if step["busy"]:
                    yield depth + 1, tr("Wenn besetzt ist:")
                    yield from lines(step["busy"], depth + 2)
            elif kind == "record":
                yield depth, tr("Aufzeichnung beginnt") + (tr(", geht per E-Mail raus") if step["mail"] else "")
            elif kind == "voicemail":
                yield depth, tr("Signalton, dann Nachricht aufnehmen, bis zu {0} oder 8 Sekunden Stille", duration(step['seconds']))
            elif kind == "back":
                yield depth, tr("Zurück zum Menü")
            elif kind == "play":
                yield depth, tr("Wiedergabeliste „{0}“, ", lists[step['list']]) + {"pieces": tr("ein Titel") if step["count"] == 1 else tr("{0} Titel", step["count"]),
                                                                            "minutes": duration(step["count"] * 60), "endless": tr("bis zur Höchstdauer")}[step["amount"]]
            elif kind == "repeat":
                yield depth, tr("{0}-mal wiederholen:", step['times']) if step["times"] else tr("Bis zur Höchstdauer wiederholen:")
                yield from lines(step["steps"], depth + 1)
            elif kind == "menu":
                yield depth, tr("Ansage: {0}, dann {1} Zeit für eine Taste", label(step['sound']), duration(step['seconds']))
                for key, branch in sorted(step["keys"].items()):
                    yield depth + 1, tr("Taste {0}:", key)
                    yield from lines(branch, depth + 2)
                if step["fallback"]:
                    yield depth + 1, tr("Keine Taste nach {0} Versuchen: weiter wie Taste {1}", step['tries'], step['fallback'])
                else:
                    yield depth + 1, tr("Keine Taste nach {0} Versuchen:", step['tries']) if step["none"] else tr("Keine Taste nach {0} Versuchen: auflegen", step['tries'])
                    yield from lines(step["none"], depth + 2)
                yield depth + 1, tr("Falsche Taste, danach das Menü noch einmal:") if step["wrong"] else tr("Falsche Taste: das Menü noch einmal")
                yield from lines(step["wrong"], depth + 2)
            elif kind == "switch":
                yield depth, {"time": tr("Weiche nach Uhrzeit:"), "list": tr("Weiche nach Liste:"), "line": tr("Weiche nach angerufener Nummer:"), "random": tr("Weiche nach Zufall:")}[step["by"]]
                for way in step["ways"]:
                    yield depth + 1, {"time": times, "list": {k: tr(v) for k, v in ROUTES.items()}, "line": names}[step["by"]][way["when"]] + ":" if step["by"] != "random" else tr("{0} Prozent:", way["when"])
                    yield from lines(way["steps"], depth + 2) if way["steps"] else [(depth + 2, tr("weiter mit dem nächsten Baustein"))]
                yield depth + 1, tr("Sonst:")
                yield from lines(step["else"], depth + 2) if step["else"] else [(depth + 2, tr("weiter mit dem nächsten Baustein"))]
            elif kind == "flow":
                yield depth, tr("Weiter mit dem Ablauf „{0}“", flows[step['flow']]['name'])
            elif kind == "hangup":
                yield depth, tr("Auflegen")

    def songs(items):
        """Die Teile eines Lieds zaehlen in der Anzeige als eines."""
        return list(dict.fromkeys(" + ".join(label(s).rpartition(", Teil ")[0] or label(s) for s in item) for item in items))

    flows = {f["id"]: f for f in config["flows"]}
    names = {str(line["id"]): line_title(line) for line in config["lines"]}
    rules, times = [], {t["id"]: t["name"] for t in config["times"]}
    for target, rule in sorted(config["routes"].items(), key=lambda e: (e[0] != "default", e[0])):
        rules.append([0, names[target] if target != "default" else tr("Alle übrigen Nummern") if len(config["routes"]) > 1 else tr("Alle Nummern")])
        for key, text in ROUTES.items():
            rules.append([1, f"{tr(text)}: {flows[rule[key]['']]['name']}" + "".join(f", {name}: {flows[rule[key][t]]['name']}" for t, name in times.items() if t in rule[key])])
    out = [{"key": "routes", "title": tr("Zuordnung"), "lines": rules},
           {"key": "times", "title": tr("Zeiten"), "lines": [[0, time_text(t)] for t in config["times"]]},
           {"key": "cases", "title": tr("Prüffälle"), "lines": [[0, f"{case['name']}: {case_text(config, case['when'])}"] for case in config["cases"]]},
           {"key": "lines", "title": tr("Anschlüsse"), "lines": [[0, "Fritzbox: " + (config["fritzbox"] or tr("noch nicht eingetragen"))], *([0, f"{box['name']}: {box['address']}"] for box in config["boxes"])] + [
               [0, line_title(line) + (f" ({box_names(config)[line['box']]})" if line["box"] else "") + tr(": Benutzer {0}, ", line["user"]) + (tr("Kennwort gespeichert ({0})", line['password'][:4]) if line["password"] else tr("Kennwort fehlt"))]
               for line in config["lines"]]},
           {"key": "phones", "title": tr("Haustelefone"), "lines": [[0, f"{p['name']}: {p['number']}" + (f" ({box_names(config)[p['box']]})" if p["box"] else "")] for p in config["phones"]]},
           {"key": "lists", "title": tr("Wiedergabelisten"), "lines": [line for entry in config["lists"] for line in (
               [0, f"{entry['name']}, {tr(ORDERS[entry['order']])}" + (tr(", der erste Titel immer zuerst") if entry["first"] and entry["order"] == "shuffle" else "")],
               [1, ", ".join(songs(entry["items"]))],
               *([1, (tr("Nach jedem Titel, {0}: ", tr(ORDERS[i["order"]])) if i["every"] == 1 else tr("Nach jedem {0}. Titel, {1}: ", i["every"], tr(ORDERS[i["order"]]))) + ", ".join(songs(i["items"]))] for i in entry["inserts"]))]}]
    for flow in config["flows"]:
        body = [list(line) for line in lines(flow["steps"], 0)]
        if flow["steps"][-1]["type"] not in ("hangup", "flow"):
            body.append([0, tr("Auflegen")])
        if flow["limit"]:
            body.append([0, tr("Nach {0}, außer im Gespräch:", duration(flow['limit'])) if flow["end"] else tr("Höchstdauer {0}, dann auflegen", duration(flow['limit']))])
            body += [list(line) for line in lines(flow["end"], 1)]
        out.append({"title": flow["name"], "lines": body, "flow": flow["id"]})
    return out


# ---- Uebersetzen ----

WARNING = "; Von Kerberos erzeugt. Aenderungen gehen beim naechsten Veroeffentlichen oder Start verloren.\n"


def song_of(item):
    """Lied, zu dem ein Titel gehoert: hold-1003 ist der dritte Teil von hold-10."""
    found = re.fullmatch(r"(hold|song)-(\d+)", item[0]) if len(item) == 1 else None
    return f"{found[1]}-{int(found[2]) // 100}" if found else None


def songs_of(items):
    """Nummern der Titel, aufeinander folgende Teile eines Lieds zusammen: [[0, 1, 2], [3], [4, 5]]"""
    out, before = [], None
    for index, item in enumerate(items):
        song = song_of(item)
        if song and song == before:
            out[-1].append(index)
        else:
            out.append([index])
        before = song
    return out


def starts(entry):
    """Wie viele Anfaenge moeglich sind: Lieder oder einzelne Titel."""
    if entry["order"] == "songs":
        return len(songs_of(entry["items"]))
    return len(entry["items"]) if entry["order"] == "shuffle" and not entry.get("first") else 1


def mix_count(entry):
    """Ein Vielfaches der Anfaenge, damit jeder gleich oft vorkommt."""
    many = starts(entry)
    return min(MAX_MIXES, -(-MIXES // many) * many)


def mix(entry, dice, begin=None, inserts_begin=()):
    """Eine Reihenfolge fuer die Zeit, in der das Telefon klingelt. Danach beginnt sie von vorn.
    begin: Nummer des Lieds oder Titels am Anfang, inserts_begin: dasselbe je Einlage."""
    def order(items, how, first=False, begin=None):
        units = songs_of(items) if how == "songs" else [[i] for i in range(len(items))]
        if how in ("songs", "shuffle"):
            head = units.pop(0 if first and how == "shuffle" else begin) if begin is not None or first and how == "shuffle" else None
            dice.shuffle(units)
            units = ([head] if head else []) + units
        return [items[i] for unit in units for i in unit]
    rounds = min(20, max([1, *(-(-len(i["items"]) * i["every"] // len(entry["items"])) for i in entry["inserts"])]))
    begins = list(inserts_begin) or [None] * len(entry["inserts"])
    inserts, out, count = [(i["every"], order(i["items"], i["order"], begin=b), i["order"] == "once") for i, b in zip(entry["inserts"], begins)], [], 0
    for number in range(rounds):
        for item in order(entry["items"], entry["order"], entry["first"] and not number, None if number else begin):
            out += item
            count += 1
            for every, items, once in inserts:
                turn = count // every - 1
                if count % every == 0 and (turn < len(items) or not once):
                    out += items[turn % len(items)]
    return out[:400]


def class_name(entry):
    """Haengt am Inhalt, nicht am Namen: Alte Anrufe zeigen weiter, was damals lief. Die 2 steht fuer die Art zu mischen."""
    return "warte-" + hashlib.sha256(json.dumps([2, *(entry[k] for k in ("order", "first", "items", "inserts"))]).encode()).hexdigest()[:8]


def mixes(config):
    """{Klasse: Dateien} fuer alle Listen, die beim Klingeln laufen. Die Anrufer bekommen sie reihum,
    deshalb beginnen aufeinander folgende Mischungen mit verschiedenen Liedern und Einlagen."""
    out, ringing = {}, {s["list"] for flow in config["flows"] for s in every_step(flow) if s["type"] == "ring"}
    for entry in config["lists"]:
        if entry["id"] in ringing and entry["items"]:
            name = class_name(entry)
            dice = random.Random(name)
            turns = [dice.sample(range(many), many) for many in (starts(e) for e in (entry, *entry["inserts"]))]
            for n in range(mix_count(entry)):
                begin, *others = (turn[n % len(turn)] for turn in turns)
                out[f"{name}-{n + 1}"] = mix(entry, dice, begin, others)
    return out


def length(name):
    """Sekunden eines Titels, 0 wenn er fehlt."""
    try:
        return os.path.getsize(f"{SOUNDS}/{name}.alaw") / 8000
    except OSError:
        return 0


def ring_time(titles, seconds):
    """So lange klingelt es mit dieser Mischung: Musik darf abbrechen, ein Spot oder eine Ansage laeuft zu Ende."""
    lengths, now = [length(t) for t in titles], 0
    if not titles or not all(lengths):
        return seconds
    while True:
        for title, long in zip(titles, lengths):
            now += long
            if now >= seconds:
                return seconds if re.match("hold-|song-", title) else round(now, 2)


def read_music():
    """Mischungen, die schon in der Datei stehen. Alte Anrufe verweisen auf ihre Namen."""
    found, name = {}, None
    try:
        with open(path(MUSIC), encoding="utf-8") as f:
            for line in map(str.strip, f):
                if match := re.fullmatch(r"\[(warte-[0-9a-f]{8}-\d+)\]", line):
                    name = match[1]
                    found[name] = []
                elif name and line.startswith("entry="):
                    found[name].append(os.path.basename(line[6:]))
    except OSError:
        pass
    return found


def render_music(config, before):
    new = mixes(config)
    old = {k: v for k, v in before.items() if k not in new and v and all(matches(SOUND, s) for s in v)}
    merged = {**dict(list(old.items())[-max(0, MAX_CLASSES - len(new)):]), **new}
    return WARNING + "".join(f"\n[{name}]\nmode=playlist\n" + "".join(f"entry={SOUNDS}/{entry}\n" for entry in entries) for name, entries in merged.items())


def render_lists(config):
    """Je Liste L<n>, je Einlage L<n>E<k>: die Nummern der Titel, dahinter _<i> die Dateien, O Reihenfolge, A erster zuerst, N jeder wievielte."""
    def pool(name, group, first=False):
        yield f"{name}={'&'.join(str(i) for i in range(1, len(group['items']) + 1))}\n{name}O={group['order']}\n{name}A={int(first)}\n"
        for i, item in enumerate(group["items"], 1):
            yield f"{name}_{i}={'&'.join(item)}\n"
    ready = mixes(config)
    for number, entry in enumerate(config["lists"], 1):
        yield from pool(f"L{number}", entry, entry["first"])
        if entry["order"] == "songs":  # G: die Lieder, dahinter die Nummern ihrer Teile
            songs = songs_of(entry["items"])
            yield f"L{number}G={'&'.join(str(i) for i in range(1, len(songs) + 1))}\n"
            for i, song in enumerate(songs, 1):
                yield f"L{number}G_{i}={'&'.join(str(part + 1) for part in song)}\n"
        # R<Sekunden>: je Mischung, wie lange es klingelt
        for seconds in sorted({s["seconds"] for flow in config["flows"] for s in every_step(flow) if s["type"] == "ring" and s["list"] == entry["id"]}):
            name = class_name(entry)
            yield f"L{number}R{seconds}={'&'.join(str(ring_time(ready[f'{name}-{n}'], seconds)) for n in range(1, mix_count(entry) + 1))}\n" if f"{name}-1" in ready else ""
        yield f"L{number}E={len(entry['inserts'])}\n"
        for k, insert in enumerate(entry["inserts"], 1):
            yield from pool(f"L{number}E{k}", insert)
            yield f"L{number}E{k}N={insert['every']}\n"


class Context:
    def __init__(self, name):
        self.name, self.lines = name, []

    def exten(self, number, first):
        self.lines.append(f"exten => {number},1,{first}")

    def add(self, app, label=""):
        self.lines.append(f" same => n{f'({label})' if label else ''},{app}")


DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


def windows(entry):
    """Zeitfenster fuer GotoIfTime. Ueber Mitternacht gehoert der Morgen zum Tag davor: "Fr 22 bis 7" endet samstags."""
    before = lambda text: "{:02d}:{:02d}".format(*divmod(int(text[:2]) * 60 + int(text[3:]) - 1, 60))  # GotoIfTime zaehlt die letzte Minute mit
    days = lambda shift: "&".join(DAYS[(d - 1 + shift) % 7] for d in entry["days"])
    if entry["from"] < entry["to"]:
        return [f"{entry['from']}-{before(entry['to'])},{days(0)}"]
    return [f"{entry['from']}-23:59,{days(0)}", *([f"00:00-{before(entry['to'])},{days(1)}"] if entry["to"] != "00:00" else [])]


def jumps(entry, target):
    """Zeilen, die zu target springen, solange die Zeit gilt."""
    if entry["kind"] == "manual":
        return [f"GotoIf($[0${{AST_CONFIG(kerberos/{SWITCHES},schalter,{entry['id']})}}>${{EPOCH}}]?{target})"]
    if entry["kind"] == "dates":  # beide Tage zaehlen mit
        today = "${STRFTIME(${EPOCH},,%Y%m%d)}"
        return [f"GotoIf($[{today}>={first.replace('-', '')} & {today}<={last.replace('-', '')}]?{target})" for first, last in entry["ranges"]]
    return [f"GotoIfTime({window},*,*?{target})" for window in windows(entry)]


def render_choice(config, route):
    """Welcher Ablauf gilt fuer diese Liste, den angerufenen Anschluss und die Uhrzeit."""
    context = Context(route)
    context.exten("s", f"NoOp(PFAD {route} ${{NUM}} ${{NAME}})")  # wertet auch server.py aus
    context.add(f"Set(PFAD={route})")
    own = [target for target in config["routes"] if target != "default"]
    for target in own:
        context.add(f'GotoIf($["${{ANSCHLUSS}}"="{target}"]?anschluss{target})')
    for target in ("default", *own):
        choice, label = config["routes"][target][route], "" if target == "default" else f"anschluss{target}"
        context.add(f"NoOp(REGEL {target})", label)
        for entry in config["times"]:  # bei Ueberschneidung gilt die erste
            for jump in jumps(entry, f"ablauf-{choice[entry['id']]},s,1") if entry["id"] in choice else ():
                context.add(jump)
        context.add(f"Goto(ablauf-{choice['']},s,1)")
    return f"\n[{route}]\n" + "\n".join(context.lines) + "\n"


def render_dialplan(config, version):
    """Je Liste ein Kontext, der den Ablauf auswaehlt, je Ablauf und Menue ein weiterer."""
    phones = {p["id"]: f"PJSIP/{p['number']}@{p['box'] or FRITZBOX}_endpoint" for p in config["phones"]}
    boxes = sorted({line["box"] for line in config["lines"]})
    flows = {f["id"]: f for f in config["flows"]}
    country = system.settings()["country"]
    lists = {entry["id"]: (f"L{n}", class_name(entry), mix_count(entry)) for n, entry in enumerate(config["lists"], 1)}
    out = [WARNING, "\n[globals](+)\n", f"KERBEROS_VERSION={version}\n", f"LAND={country}\nVORWAHL={system.COUNTRIES[country]}\n", *render_lists(config)]
    if config["lines"]:
        first = main_line(config)
        # Kontoname fuer die Anzeige am Telefon; auf ihn meldet sich der erste Anschluss auch an
        out.append(f"KONTO={first['user']}\n")
        if len(boxes) > 1:
            # Jede Gegenstelle erkennt den Anruf an ihrem eigenen Konto. Laeuft auf dem Telefon, bevor es klingelt
            out += [f"KONTO_{box or FRITZBOX}_endpoint={main_line(config, box)['user']}\n" for box in boxes]
            out.append("\n[konto]\nexten => s,1,Set(CONNECTEDLINE(num,i)=${KONTO_${CHANNEL(endpoint)}})\n same => n,Return()\n")
        if first["user"] != "asterisk":
            out.append(f"\n[incoming_calls]\nexten => {first['user']},1,Goto(leitung{first['id']},1)\n")
    jumped = {s["flow"] for flow in flows.values() for s in every_step(flow) if s["type"] == "flow"}
    for route in ROUTES:
        out.append(render_choice(config, route))
    for flow in flows.values():
        contexts, count = [], [0]

        def number():
            count[0] += 1
            return count[0]

        def branch(name, items, limited, menu, answered=True):
            """Eigener Kontext, an dessen Ende aufgelegt wird."""
            context = Context(name)
            contexts.append(context)
            context.exten("s", f"NoOp(ZWEIG {name})")
            steps(context, items, limited, menu, answered)
            context.add("Hangup()")
            return name

        resume = "Set(TIMEOUT(absolute)=${IF($[${FRIST}>${EPOCH}]?$[${FRIST}-${EPOCH}]:1)})"

        def steps(context, items, limited, back="", answered=True):
            for index, step in enumerate(items):
                kind, n = step["type"], number()
                # Klingelt es mit Freizeichen, bleibt der Anruf bis zum Abheben kostenlos: nicht vorher annehmen
                if not answered and not (kind in ("switch", "flow", "hangup", "repeat") or kind == "ring" and not step["list"]):
                    context.add("Answer()")
                    answered = True
                if kind == "say":
                    # Direkt aufeinander folgende Ansagen in einem Aufruf, sonst fehlt eine im Ereignisprotokoll
                    if index and items[index - 1]["type"] == "say":
                        continue
                    sounds = []
                    for other in items[index:]:
                        if other["type"] != "say":
                            break
                        sounds += other["sounds"]
                    after = items[index:][next((i for i, s in enumerate(items[index:]) if s["type"] != "say"), len(items)):]
                    if after and after[0]["type"] == "voicemail":
                        sounds.append("beep")
                    context.add(f"Playback({'&'.join(sounds)})")
                elif kind == "pause":
                    context.add(f"Wait({step['seconds']})")
                elif kind == "ring":
                    target = "&".join(phones[p] for p in step["phones"])
                    context.add("Gosub(anzeige,s,1)")
                    if limited:
                        context.add("Set(TIMEOUT(absolute)=0)")  # die Hoechstdauer soll kein Gespraech beenden
                    if step["list"]:
                        pool, music, many = lists[step["list"]]
                        # Reihum, nach einem Neustart von Asterisk ab einer zufaelligen Stelle
                        context.add(f'Set(GLOBAL(RUNDE_{pool})=${{IF($["${{GLOBAL(RUNDE_{pool})}}"=""]?${{RAND(1,{many})}}:$[0${{GLOBAL(RUNDE_{pool})}}%{many}+1])}})')
                        context.add(f"Set(ABLAUF={music}-${{GLOBAL(RUNDE_{pool})}})")
                        context.add(f"Set(ENDE=$[{NOW}+${{CUT({pool}R{step['seconds']},&,${{GLOBAL(RUNDE_{pool})}})}}])")
                    else:
                        context.add(f"Set(ENDE=$[{NOW}+{step['seconds']}])")
                    context.add(f"Dial({target},$[${{ENDE}}-{NOW}],{'m(${ABLAUF})' if step['list'] else 'r'}U(telefoncodec){'b(konto^s^1)' if len(boxes) > 1 else ''})", f"klingeln{n}")
                    # Beendet die Fritzbox das Klingeln vorzeitig, klingelt es weiter bis zum Ende der Wartezeit
                    context.add(f'GotoIf($["${{DIALSTATUS}}"="NOANSWER" & ${{ENDE}}-${{EPOCH}}>5]?klingeln{n})')
                    context.add("NoOp(NICHT ERREICHT ${DIALSTATUS})")
                    if limited:
                        context.add(resume)
                    if step["busy"]:
                        target = branch(f"zweig-{flow['id']}-{n}", step["busy"], limited, back, answered)
                        context.add(f'GotoIf($["${{DIALSTATUS}}"="BUSY"]?{target},s,1)')
                elif kind == "record":
                    context.add(f"Gosub(aufzeichnen,s,1{'(-mail)' if step['mail'] else ''})")
                elif kind == "back":
                    context.add(f"Goto({back},s,1)")
                elif kind == "hangup":
                    context.add("Hangup()")
                elif kind == "flow":
                    context.add(f"Goto(ablauf-{step['flow']},s,1)")
                elif kind == "switch":
                    if step["by"] == "random":
                        context.add("Set(ZUFALL=${RAND(1,100)})")
                    total = 0
                    for k, way in enumerate(step["ways"], 1):
                        target = f"weg{n}x{k}"
                        if step["by"] == "time":
                            for jump in jumps(next(e for e in config["times"] if e["id"] == way["when"]), target):
                                context.add(jump)
                        elif step["by"] == "random":
                            total += way["when"]
                            context.add(f"GotoIf($[${{ZUFALL}}<={total}]?{target})")
                        else:
                            context.add(f'GotoIf($["${{{"PFAD" if step["by"] == "list" else "ANSCHLUSS"}}}"="{way["when"]}"]?{target})')
                    for k, items_ in enumerate([step["else"], *(way["steps"] for way in step["ways"])]):
                        context.add(f"NoOp(WEICHE {k})", f"weg{n}x{k}")
                        steps(context, items_, limited, back, answered)
                        context.add(f"Goto(weg{n}ende)")
                    context.add("NoOp(WEICHE zu Ende)", f"weg{n}ende")
                elif kind == "voicemail":
                    if not index or items[index - 1]["type"] != "say":
                        context.add("Playback(beep)")
                    if limited:
                        context.add("Set(TIMEOUT(absolute)=0)")  # und keine Nachricht abschneiden, sie hat ihre eigene Grenze
                    context.add(f"Gosub(nachricht,s,1({step['seconds']}))")
                    if limited:
                        context.add(resume)
                elif kind == "play":
                    pieces, minutes = (step["count"] if step["amount"] == unit else 0 for unit in ("pieces", "minutes"))
                    context.add(f"Gosub(abspielen,s,1({lists[step['list']][0]},{pieces},{minutes * 60}))")
                elif kind == "repeat":
                    context.add(f"Set(RUNDEN{n}=0)")
                    context.add(f"Set(RUNDEN{n}=$[${{RUNDEN{n}}}+1])", f"runde{n}")
                    steps(context, step["steps"], limited, back, answered)
                    context.add(f"GotoIf($[${{RUNDEN{n}}}<{step['times']}]?runde{n})" if step["times"] else f"Goto(runde{n})")
                elif kind == "menu":
                    name = f"menue-{flow['id']}-{n}"
                    context.add(f"Goto({name},s,1)")
                    menu = Context(name)
                    contexts.append(menu)
                    menu.exten("s", "Set(VERSUCHE=0)")
                    menu.add("Set(VERSUCHE=$[${VERSUCHE}+1])", "menu")
                    menu.add(f"GotoIf($[${{VERSUCHE}}>{step['tries']}]?ohne,1)")
                    menu.add(f"Background({step['sound']})")
                    menu.add(f"WaitExten({step['seconds']})")
                    for key, inside in sorted(step["keys"].items()):
                        menu.exten(key, "NoOp(TASTE ${EXTEN})")
                        steps(menu, inside, limited, name)
                        menu.add("Hangup()")
                    if step["fallback"]:
                        menu.exten("ohne", f"Goto({step['fallback']},2)")  # ohne TASTE, es wurde ja keine gedrueckt
                    else:
                        menu.exten("ohne", "NoOp(KEINE TASTE)")
                        steps(menu, step["none"], limited, name)
                        menu.add("Hangup()")
                    menu.exten("i", "NoOp(TASTE ?)")
                    steps(menu, step["wrong"], limited, name)
                    menu.add("Goto(s,menu)")
                    menu.exten("t", "Goto(s,menu)")

        entry = Context(f"ablauf-{flow['id']}")
        contexts.append(entry)
        entry.exten("s", f"NoOp(ABLAUF {flow['id']})")
        entry.add(f'Set(WEG=${{IF($["${{WEG}}"=""]?{flow["id"]}:${{WEG}}+{flow["id"]})}})')  # nach einem Sprung mehrere
        if flow["id"] in jumped:  # Hoechstdauer des vorigen Ablaufs gilt hier nicht
            entry.add("Set(TIMEOUT(absolute)=0)")
            entry.add("Set(ENDZIEL=)")
        if flow["limit"]:
            entry.add(f"Set(TIMEOUT(absolute)={flow['limit']})")
            entry.add(f"Set(FRIST=$[${{EPOCH}}+{flow['limit']}])")
            if flow["end"]:
                target = branch(f"ende-{flow['id']}", flow["end"], False, "")
                entry.add(f"Set(ENDZIEL={target})")
        steps(entry, flow["steps"], flow["limit"] > 0, answered=False)
        entry.add("Hangup()")
        for context in contexts:
            out.append(f"\n[{context.name}]\ninclude => zeitlimit\n" + "\n".join(context.lines) + "\n")
    return "".join(out)


def main_line(config, box=None):
    return min((line for line in config["lines"] if box in (None, line["box"])), key=lambda line: line["id"])


def registration(line):
    return "fritzbox" if line["id"] == 1 else f"fritzbox{line['id']}"


def render_sip(config, known):
    """PJSIP: je Anschluss eine Anmeldung, je Gegenstelle ein Endpunkt. Enthaelt Kennwoerter."""
    out = [WARNING]
    addresses = {"": config["fritzbox"], **{box["id"]: box["address"] for box in config["boxes"]}}
    usable = [line for line in config["lines"] if line["password"] in known and addresses[line["box"]]]
    if not usable:
        return WARNING + "; Noch kein Anschluss eingerichtet\n"
    main, several = min(usable, key=lambda line: line["id"]), len({line["box"] for line in usable}) > 1

    def section(name, **values):
        out.append(f"\n[{name}]\n" + "".join(f"{k} = {v}\n" for k, v in values.items()))

    for key in sorted({line["box"] for line in usable}):
        lines, box, prefix = [line for line in usable if line["box"] == key], addresses[key], key or FRITZBOX
        first = min(lines, key=lambda line: line["id"])
        for line in lines:
            name = registration(line)
            # Nie aufgeben. Ohne diese Werte bleibt Asterisk nach einer einzigen Ablehnung oder zehn
            # Minuten ohne Fritzbox fuer immer abgemeldet, auch wenn sie laengst wieder da ist.
            section(name, type="registration", transport="transport-udp", outbound_auth=f"{name}_auth", server_uri=f"sip:{box}",
                    client_uri=f"sip:{line['user']}@{box}", contact_user=line["user"] if line is main else f"leitung{line['id']}",
                    max_retries=1000000, retry_interval=60, forbidden_retry_interval=120, fatal_retry_interval=120,
                    max_random_initial_delay=1)  # sonst bis zu zehn Sekunden Verzoegerung beim Veroeffentlichen
            section(f"{name}_auth", type="auth", auth_type="userpass", username=line["user"], password=known[line["password"]].replace(";", "\\;"))
        auth = f"{registration(first)}_auth"
        # Mit mehreren Gegenstellen laeuft der Ton immer ueber Asterisk, sie muessten sich sonst direkt erreichen (direct_media).
        # Die Fritzbox meldet sich mit dem Konto des angerufenen Anschlusses. from_user bleibt weg,
        # sonst fehlt der Anzeigename (siehe [anzeige] in extensions.conf).
        section(f"{prefix}_endpoint", type="endpoint", transport="transport-udp", context="incoming_calls", disallow="all", allow="g722,alaw,ulaw",
                direct_media="no" if several else "yes", rtp_symmetric="yes", force_rport="yes", send_pai="yes", send_rpid="yes", rewrite_contact="yes",
                auth=",".join(f"{registration(line)}_auth" for line in lines), outbound_auth=auth, aors=f"{prefix}_aor", identify_by="ip", from_domain=box)
        section(f"{prefix}_aor", type="aor", contact=f"sip:{box}:5060")
        section(f"{prefix}_identify", type="identify", endpoint=f"{prefix}_endpoint", match=box)
        # Nur Ueberwachung (Antwortzeit). Bewusst getrennt von fritzbox_aor: Antwortet die Fritzbox nicht
        # auf OPTIONS, bleiben Anrufe moeglich. Asterisk pingt nur Adressen, die zu einem Endpunkt gehoeren.
        section(f"{prefix}_monitor", type="endpoint", transport="transport-udp", context="gesperrt", disallow="all", allow="alaw", identify_by="ip",
                auth=auth, outbound_auth=auth, from_user=first["user"], from_domain=box, aors=f"{prefix}_monitor_aor")
        section(f"{prefix}_monitor_aor", type="aor", contact=f"sip:{box}:5060", qualify_frequency=30, qualify_timeout="3.0")
    return "".join(out)


# ---- Ablage: versionen/<n>.json unveraenderlich, aktiv.json, entwurf.json ----

def path(*parts):
    return os.path.join(FOLDER, *parts)


def write(target, text, mode=0o644):
    """Erst vollstaendig schreiben, dann ersetzen: niemand sieht eine halbe Datei."""
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(target), prefix=".neu-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, mode)  # 0644: der Webprozess darf lesen
        os.replace(tmp, target)
    except BaseException:
        os.unlink(tmp)
        raise


def raw(*parts):
    try:
        with open(path(*parts), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError, RecursionError):
        return None


def upgrade(config):
    """Bringt eine aeltere Einrichtung auf den heutigen Aufbau, ohne dass sich fuer Anrufer etwas aendert."""
    if not isinstance(config, dict):
        return config
    if config.get("schema") == 1:  # damals ohne Anschluesse: uebernimmt die aktiven, sonst waere die Anlage taub
        current = raw("aktiv.json")
        current = current.get("config") if isinstance(current, dict) else None
        if not isinstance(current, dict) or not {"fritzbox", "lines"} <= current.keys():
            current = DEFAULT
        config = {**config, "schema": 2, "fritzbox": current["fritzbox"], "lines": current["lines"]}
    if config.get("schema") == 2 and isinstance(config.get("routes"), dict) and isinstance(config.get("flows"), list):
        config = {**config, "schema": 3, "times": [], "routes": {"default": {k: {"": v} for k, v in config["routes"].items()}}}
    if config.get("schema") == 3 and isinstance(config.get("pieces"), list):
        config = {**config, "schema": 4, "pieces": {"hold": config["pieces"], "song": config["pieces"]}}
    if config.get("schema") == 4 and isinstance(config.get("positions"), list):
        config = {**config, "schema": 5, "goodbye": "busy", "positions": [["position-start", f"position-{n}", "position-ende"] for n in config["positions"]]}
    if config.get("schema") == 5:
        try:
            config = free(config)
        except (KeyError, TypeError, AttributeError):  # fremde oder kaputte Datei, das meldet check()
            pass
    if config.get("schema") == 6:
        try:
            config = {**config, "schema": 7, "flows": [{**f, "steps": own_ways(f["steps"]), "end": own_ways(f["end"])} for f in config["flows"]]}
        except (KeyError, TypeError, AttributeError):
            pass
    if config.get("schema") == 7 and isinstance(config.get("times"), list):
        config = {**config, "schema": 8, "cases": [], "boxes": [], **{key: [{"box": "", **x} if isinstance(x, dict) else x for x in config[key]] for key in ("lines", "phones") if isinstance(config.get(key), list)}, "times": [{**t, "kind": "week"} if isinstance(t, dict) else t for t in config["times"]]}
    if config.get("schema") == 8:
        try:
            config = {**config, "schema": 9, "flows": [choose_mail(flow) for flow in config["flows"]]}
        except (KeyError, TypeError, AttributeError, RecursionError):
            pass
    return config


def free(config):
    """Schema 5 kannte nur eine Musik, eine Folge von Durchsagen und eine Spotliste fuer alles. Daraus werden Wiedergabelisten."""
    music = {kind: [[f"{kind}-{n}"] for n in config["pieces"][kind]] for kind in ("hold", "song")}
    spots = {"every": 1, "order": "shuffle", "items": [[f"spot-{s}"] for s in config["spots"]]}
    places = {"every": 1, "order": "once", "items": config["positions"]}
    made, used = {}, []
    for key, name, kind, inserts in (("warteschleife", "Warteschleife", "hold", [spots]), ("hotline", "Hotline", "hold", [places, spots]), ("lied", "Lied", "song", [places, spots])):
        made[key] = {"id": key, "name": name, "order": "shuffle", "first": True, "items": music[kind], "inserts": [i for i in inserts if i["items"]]}

    def play(key, amount, count=1):
        used.append(key)
        return {"type": "play", "list": key, "amount": amount, "count": count}

    def steps(items):
        out, skip = [], False
        for index, step in enumerate(items):
            if skip:
                skip = False
                continue
            kind, following = step["type"], items[index + 1] if index + 1 < len(items) else {}
            if kind == "repeat" and len(step["steps"]) == 1 and step["steps"][0]["type"] == "round":
                tune = step["steps"][0]["music"]
                skip = step["times"] > 0 and following == {"type": "music", "music": tune}  # die Einlagen laufen zwischen den Titeln
                out.append(play("hotline" if tune == "hold" else "lied", "pieces" if step["times"] else "endless", step["times"] + skip or 1))
            elif kind == "round":
                out.append(play("hotline" if step["music"] == "hold" else "lied", "pieces", 2))
            elif kind == "music":
                out.append(play("hotline" if step["music"] == "hold" else "lied", "pieces"))
            elif kind == "ring":
                tune = "warteschleife" if step["music"] and music["hold"] else ""
                used.append(tune)
                out.append({"type": "ring", "phones": [step["phone"]], "seconds": step["seconds"], "list": tune, "busy": []})
            elif kind == "repeat":
                out.append({**step, "steps": steps(step["steps"])})
            elif kind == "menu":
                out.append({**step, "keys": {k: steps(v) for k, v in step["keys"].items()}})
            else:
                out.append(step)
        return out

    flows = [{**f, "steps": steps(f["steps"]), "end": [{"type": "say", "sounds": [config["goodbye"]]}] if f["limit"] and config["goodbye"] else []} for f in config["flows"]]
    rest = {k: v for k, v in config.items() if k not in ("pieces", "spots", "positions", "goodbye")}
    return {**rest, "schema": 6, "flows": flows, "lists": [entry for key, entry in made.items() if key in used]}


def choose_mail(flow):
    """Bis Schema 8 galt eine Einstellung bei der E-Mail fuer alle Ablaeufe, in denen weder ein Telefon klingelt noch eine Voicemail wartet."""
    chosen = raw("post.json")
    kinds = {step["type"] for step in every_step(flow)}
    mail = isinstance(chosen, dict) and chosen.get("hotline") is True and not kinds & {"ring", "voicemail"}
    flow = json.loads(json.dumps(flow))  # every_step() liefert die Bausteine selbst, nicht Kopien
    for step in every_step(flow):
        if step["type"] == "record":
            step.setdefault("mail", mail)
    return flow


def own_ways(steps):
    """Schema 6: Nach einer falschen Taste gab es nur eine Ansage."""
    out = []
    for step in steps:
        step = {**step}
        for key in ("steps", "busy"):
            if key in step:
                step[key] = own_ways(step[key])
        if step["type"] == "menu":
            step["keys"] = {k: own_ways(v) for k, v in step["keys"].items()}
            step["none"], step["wrong"] = [], [{"type": "say", "sounds": [step.pop("invalid")]}]
        out.append(step)
    return out


def read(*parts):
    """Eintrag mit geprueftem Aufbau oder None."""
    entry = raw(*parts)
    if not isinstance(entry, dict) or "config" not in entry:
        return None
    entry["config"] = upgrade(entry["config"])
    return None if check(entry["config"]) else entry


def passwords():
    """{Kennzeichen: Kennwort}, nur mit den Rechten von Asterisk lesbar."""
    found = raw("zugang.json")
    return found if isinstance(found, dict) else {}


def add_password(value):
    if not password_ok(value):
        raise ValueError("ungueltiges Kennwort")
    known, key = passwords(), secrets.token_hex(4)
    write(path("zugang.json"), dump({**known, key: value}), 0o600)
    return key


def forget_passwords():
    """Loescht, was weder eine Version noch der Entwurf braucht."""
    used = {line["password"] for e in (active(), draft(), *versions()) if e for line in e["config"]["lines"]}
    known = passwords()
    if not known.keys() <= used:
        write(path("zugang.json"), dump({k: v for k, v in known.items() if k in used}), 0o600)


def numbers():
    """Vorhandene Versionen, neueste zuerst."""
    try:
        found = [re.fullmatch(r"(\d{1,9})\.json", name) for name in os.listdir(path("versionen"))]
    except OSError:
        return []
    return sorted((int(m[1]) for m in found if m), reverse=True)


def versions():
    return [entry for entry in (read("versionen", f"{n}.json") for n in numbers()) if entry]


def active():
    return read("aktiv.json")


def draft():
    return read("entwurf.json")


def entry(config, user, note, **more):
    return {**more, "time": datetime.now(timezone.utc).isoformat(timespec="seconds"), "user": user, "note": note, "config": config}


def dump(value):
    return json.dumps(value, ensure_ascii=False, indent=1) + "\n"


# ---- Schalter: gelten sofort, auch waehrend eines Anrufs, und gehoeren zu keiner Version ----

def switches(config):
    """{Kennzeichen: an bis (Unix-Zeit), 0 heisst aus}. Abgelaufene sind aus."""
    try:
        with open(path(SWITCHES), encoding="utf-8") as f:
            known = {m[1]: int(m[2]) for m in re.finditer(r"(?m)^([a-z][a-z0-9-]{0,30}) = (\d{1,10})$", f.read())}
    except OSError:
        known = {}
    return {t["id"]: until if (until := known.get(t["id"], 0)) > time.time() else 0 for t in config["times"] if t["kind"] == "manual"}


def until_ok(value):
    """Aus, bis auf Widerruf oder laengstens ein gutes Jahr."""
    return type(value) is int and (value in (0, FOREVER) or time.time() < value < time.time() + 400 * 86400)


def save_switches(config, **change):
    """Schalter, die es in der Einrichtung nicht gibt, fallen dabei weg."""
    values = {**switches(config), **change}
    write(path(SWITCHES), WARNING + "[schalter]\n" + "".join(f"{key} = {until}\n" for key, until in values.items() if until))


def generate(config, version):
    write(path(MUSIC), render_music(config, read_music()))
    write(path(SIP), render_sip(config, passwords()), 0o600)
    write(path(DIALPLAN), render_dialplan(config, version))


def store(new):
    """Merkt sich eine Version als aktiv und raeumt sehr alte auf."""
    write(path("versionen", f"{new['version']}.json"), dump(new))
    write(path("aktiv.json"), dump(new))
    for number in numbers()[KEEP:]:
        os.unlink(path("versionen", f"{number}.json"))


def translate_default():
    """Auf einer neuen Anlage: Telefon und Ablaeufe in der Sprache dessen, der sie einrichtet. Die Namen stehen nicht im Waehlplan."""
    current = active()
    if current and current["config"] == DEFAULT:
        config = json.loads(json.dumps(DEFAULT))
        for named in (*config["phones"], *config["flows"]):
            named["name"] = tr(named["name"])
        store({**current, "config": config})


def start():
    os.makedirs(path("versionen"), exist_ok=True)
    current = active()
    if not current:
        older = versions()
        if older:
            print("kerberos: aktiv.json fehlt oder ist beschaedigt, nehme die letzte gueltige Version", file=sys.stderr)
            current = older[0]
            write(path("aktiv.json"), dump(current))
        else:
            current = entry(DEFAULT, "", "Grundeinrichtung", version=(numbers() or [0])[0] + 1)
            store(current)
    for text in problems(current["config"], passwords()):
        print(f"kerberos: Warnung: {text}", file=sys.stderr)
    generate(current["config"], current["version"])
    save_switches(current["config"])  # fehlt die Datei, warnt Asterisk bei jedem Anruf
    print(f"kerberos: Einrichtung Version {current['version']} erzeugt", file=sys.stderr)


if __name__ == "__main__":
    os.umask(0o022)
    start()
